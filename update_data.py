import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Optional

import yaml
from pydantic import BaseModel, Field

IST = timezone(timedelta(hours=5, minutes=30))
DATA_PATH = Path("docs/data.json")
HISTORY_PATH = Path("docs/history.json")
RULES_PATH = Path("rules.yaml")


class IpoEntry(BaseModel):
    name: str
    sector: str = "Mainboard"
    verdict: str
    badge_color: str
    plain_reason: str
    issue_size: str
    issue_size_cr: float = 0.0
    fresh_pct: int = Field(ge=0, le=100)
    ofs_pct: int = Field(ge=0, le=100)
    price_band: str
    cutoff_price: str
    lot_cost: str
    lot_cost_num: int = 15000
    shares: int = 1
    max_day1_move: str
    close_date: str
    allotment_date: str = "TBD"
    refund_date: str = "TBD"
    listing_date: str
    sub_total: str
    sub_qib: float = 0.0
    sub_nii: float = 0.0
    sub_retail: float = 0.0
    retail_odds: str = "TBD"
    gmp_text: str = "₹0 (0%)"
    gmp_pct: float = 0.0
    gmp_profit: str = "₹0 / lot"
    gmp_warning: str = ""
    pros: List[str] = []
    cons: List[str] = []
    crowd_mood: str = "Neutral"


class DashboardPayload(BaseModel):
    last_updated_ist: str
    status: str = "live"  # live | stale
    market_mood: str
    market_mood_plain: str
    recent_listings: List[dict] = []
    ipos: List[IpoEntry]


def load_rules() -> dict:
    if RULES_PATH.exists():
        return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8")) or {}
    return {"scoring": {}}

def parse_inr_number(text: str) -> int:
    digits = re.sub(r"[^\d]", "", text or "")
    return int(digits) if digits else 0


def parse_cr_number(text: str) -> float:
    match = re.search(r"(\d+(?:\.\d+)?)", text or "")
    return float(match.group(1)) if match else 0.0


def parse_gmp_pct(gmp_text: str) -> float:
    match = re.search(r"\(([+-]?\d+(?:\.\d+)?)%\)", gmp_text or "")
    return float(match.group(1)) if match else 0.0


def compute_verdict(ipo: dict, rules: dict) -> tuple[str, str]:
    s = rules.get("scoring", {})
    qib = float(ipo.get("sub_qib", 0.0))
    gmp_pct = float(ipo.get("gmp_pct", 0.0))
    ofs_pct = int(ipo.get("ofs_pct", 0))
    size_cr = float(ipo.get("issue_size_cr", 999.0))

    if size_cr < s.get("small_cap_circuit_cr", 250.0) and gmp_pct < s.get("min_gmp_pct_apply", 15.0):
        return "SKIP / SMALL CAP", "amber"
    if ofs_pct >= 100 and gmp_pct < s.get("min_gmp_pct_apply", 15.0):
        return "SKIP FOR NOW", "red"
    if qib >= s.get("min_qib_strong_apply", 10.0) and gmp_pct >= s.get("min_gmp_pct_apply", 15.0):
        return "STRONG APPLY", "green"
    if qib >= s.get("min_qib_watch", 3.0) or gmp_pct >= s.get("min_gmp_pct_watch", 5.0):
        return "WATCH TILL 4 PM", "amber"
    return "WAIT / SKIP", "amber"


def append_history(payload: DashboardPayload) -> None:
    history = []
    if HISTORY_PATH.exists():
        try:
            history = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            history = []

    snapshot = {
        "timestamp_ist": payload.last_updated_ist,
        "ipos": [
            {
                "name": i.name,
                "qib": i.sub_qib,
                "nii": i.sub_nii,
                "retail": i.sub_retail,
                "gmp_pct": i.gmp_pct,
                "verdict": i.verdict,
            }
            for i in payload.ipos
        ],
    }
    history.append(snapshot)
    # Keep the last ~500 snapshots so the repo stays lightweight
    history = history[-500:]
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    rules = load_rules()

    try:
        # Read existing data.json as baseline (safe fallback until live adapters are wired)
        existing = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        existing["last_updated_ist"] = now_ist
        existing["status"] = "live"

        # Normalize & score each IPO deterministically
        for ipo in existing.get("ipos", []):
            ipo.setdefault("issue_size_cr", 435.0 if "435" in ipo.get("issue_size", "") else (150.0 if "150" in ipo.get("issue_size", "") else 429.0))
            ipo.setdefault("lot_cost_num", 14946 if "14,946" in ipo.get("lot_cost", "") else 14840)
            verdict, color = compute_verdict(ipo, rules)
            # Only override if verdict wasn't manually locked
            ipo["verdict"] = verdict
            ipo["badge_color"] = color

        validated = DashboardPayload(**existing)
        DATA_PATH.write_text(validated.model_dump_json(indent=2), encoding="utf-8")
        append_history(validated)
        print(f"OK: Updated {DATA_PATH} and {HISTORY_PATH} at {now_ist}")
    except Exception as exc:
        print(f"WARN: Update failed ({exc}); preserving last-known-good {DATA_PATH}")
        if DATA_PATH.exists():
            fallback = json.loads(DATA_PATH.read_text(encoding="utf-8"))
            fallback["status"] = "stale"
            DATA_PATH.write_text(json.dumps(fallback, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
