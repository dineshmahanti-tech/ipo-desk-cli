import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any

import yaml
from pydantic import BaseModel, Field
from src.utils import parse_cr_number, parse_gmp_pct, parse_inr_number
from src.sentiment import fetch_ipo_sentiment
from src.ingest import fetch_live_ipo_telemetry, validate_dashboard_schema
from src.analyzer import evaluate_ipo, IPOMetrics

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

IST = timezone(timedelta(hours=5, minutes=30))
DATA_PATH = Path("docs/data.json")
HISTORY_PATH = Path("docs/history.json")
RULES_PATH = Path("rules.yaml")


class IpoEntry(BaseModel):
    name: str
    sector: str = "Mainboard"
    is_sme: bool = False
    verdict: str
    badge_color: str
    verdict_locked: bool = False
    plain_reason: str
    issue_size: str
    issue_size_cr: float = 0.0
    fresh_pct: int = Field(ge=0, le=100)
    ofs_pct: int = Field(ge=0, le=100)
    price_band: str
    cutoff_price: str
    lot_cost: str
    lot_cost_num: int = 0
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
    allotment_url: Optional[str] = None
    gmp_text: str = "₹0 (0%)"
    gmp_pct: float = 0.0
    gmp_profit: str = "₹0 / lot"
    gmp_warning: str = ""
    pros: List[str] = []
    cons: List[str] = []
    crowd_mood: str = "Neutral"
    sentiment_data: Dict[str, Any] = Field(default_factory=dict)
    score_out_of_5: str = "3/5"
    breakdown: Dict[str, float] = Field(default_factory=dict)
    fetched_at_ist: str = ""
    source_url: str = ""
    fetch_status: str = "ok"


class DashboardPayload(BaseModel):
    last_updated_ist: str
    status: str = "live"
    fetch_status: str = "ok"
    source_url: str = ""
    error_message: Optional[str] = None
    market_mood: str
    market_mood_plain: str
    recent_listings: List[dict] = []
    ipos: List[IpoEntry]


def load_rules() -> dict:
    if RULES_PATH.exists():
        return yaml.safe_load(RULES_PATH.read_text(encoding="utf-8")) or {}
    return {"scoring": {}}


def compute_verdict(ipo: dict, rules: dict) -> tuple[str, str]:
    s = rules.get("scoring", {})
    qib = float(ipo.get("sub_qib", 0.0))
    gmp_pct = float(ipo.get("gmp_pct", 0.0))
    ofs_pct = int(ipo.get("ofs_pct", 0))
    size_cr = float(ipo.get("issue_size_cr", 999.0))
    is_sme = ipo.get("is_sme", False)

    if is_sme:
        if gmp_pct < 25.0:
            return "SKIP / SME RISK", "red"
        if qib >= 20.0 and gmp_pct >= 40.0:
            return "STRONG APPLY (SME)", "green"
        return "WATCH SME", "amber"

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
        "fetch_status": payload.fetch_status,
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
    history = history[-500:]
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    rules = load_rules()
    telemetry = fetch_live_ipo_telemetry()

    try:
        existing = {}
        if DATA_PATH.exists():
            try:
                existing = json.loads(DATA_PATH.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                existing = {}

        if not existing or not validate_dashboard_schema(existing):
            logging.warning("Existing data.json missing or invalid schema. Initializing base structure.")
            existing = {
                "last_updated_ist": now_ist,
                "status": "live",
                "fetch_status": telemetry["fetch_status"],
                "source_url": telemetry["source_url"],
                "error_message": telemetry.get("error_message"),
                "market_mood": "NEUTRAL",
                "market_mood_plain": "Awaiting active market telemetry.",
                "recent_listings": [],
                "ipos": []
            }

        existing["last_updated_ist"] = now_ist
        existing["status"] = "live"
        existing["fetch_status"] = telemetry["fetch_status"]
        existing["source_url"] = telemetry["source_url"]
        existing["error_message"] = telemetry.get("error_message")

        for ipo in existing.get("ipos", []):
            if not ipo.get("lot_cost_num"):
                ipo["lot_cost_num"] = parse_inr_number(ipo.get("lot_cost", ""))
            if not ipo.get("issue_size_cr"):
                ipo["issue_size_cr"] = parse_cr_number(ipo.get("issue_size", ""))
            
            current_gmp = ipo.get("gmp_pct", 0.0)
            if current_gmp == 0.0:
                ipo["gmp_pct"] = parse_gmp_pct(ipo.get("gmp_text", ""))

            # Fetch live sentiment & dynamic scoring
            try:
                sent = fetch_ipo_sentiment(ipo.get("name", ""))
                ipo["sentiment_data"] = sent
                mood = sent.get("mood", "Neutral")
                if sent.get("mentions", 0) > 0:
                    ipo["crowd_mood"] = f"{mood} ({sent['mentions']} mentions)"
                
                # Evaluate via dynamic analyzer
                metrics = IPOMetrics(
                    name=ipo.get("name", ""),
                    board="sme" if ipo.get("is_sme") else "mainboard",
                    issue_price=float(ipo.get("lot_cost_num", 15000) / max(1, ipo.get("shares", 1))),
                    gmp_pct=ipo["gmp_pct"],
                    qib_subscription=float(ipo.get("sub_qib", 0.0)),
                    nii_subscription=float(ipo.get("sub_nii", 0.0)),
                    retail_subscription=float(ipo.get("sub_retail", 0.0)),
                    lot_size=ipo.get("shares", 1),
                    ofs_pct=ipo.get("ofs_pct", 0),
                    issue_size_cr=ipo.get("issue_size_cr", 100.0),
                    sentiment_mood=mood
                )
                eval_res = evaluate_ipo(metrics)
                ipo["score_out_of_5"] = eval_res["score"]
                ipo["breakdown"] = eval_res["breakdown"]
            except Exception as e:
                logging.debug(f"Dynamic evaluation failed for {ipo.get('name')}: {e}")

            ipo["fetched_at_ist"] = now_ist
            ipo["source_url"] = telemetry["source_url"]
            ipo["fetch_status"] = telemetry["fetch_status"]

            if not ipo.get("verdict_locked", False):
                verdict, color = compute_verdict(ipo, rules)
                ipo["verdict"] = verdict
                ipo["badge_color"] = color

        validated = DashboardPayload(**existing)
        DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        DATA_PATH.write_text(validated.model_dump_json(indent=2), encoding="utf-8")
        append_history(validated)
        logging.info(f"Updated {DATA_PATH} and {HISTORY_PATH} at {now_ist} [fetch_status: {telemetry['fetch_status']}]")
    except Exception as exc:
        logging.error(f"Update failed ({exc}); safeguarding last-known-good {DATA_PATH}")
        if DATA_PATH.exists():
            try:
                fallback = json.loads(DATA_PATH.read_text(encoding="utf-8"))
                fallback["status"] = "stale"
                fallback["fetch_status"] = "failed"
                fallback["error_message"] = str(exc)
                DATA_PATH.write_text(json.dumps(fallback, indent=2, ensure_ascii=False), encoding="utf-8")
            except:
                pass


if __name__ == "__main__":
    main()
