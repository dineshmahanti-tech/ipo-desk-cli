import json
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import BaseModel, Field

from src.ai_analyst import run_ai_analysis
from src.ai_postmortem import enrich_track_record_postmortems
from src.alerts import dispatch_alerts
from src.analyzer import IPOMetrics, evaluate_ipo
from src.briefing import generate_briefing
from src.ev import (
    compute_ev_metrics,
    compute_red_flags,
    compute_track_record_summary,
    compute_velocity_deltas,
)
from src.history_ops import compact_history
from src.ingest import fetch_multi_source_bundle, validate_dashboard_schema
from src.investor_intel import (
    compute_anchor_lockin_dates,
    compute_category_strategy,
    compute_smart_money_signal,
)
from src.lifecycle import graduate_listed_ipos, parse_ist_date
from src.listing_day import compute_listing_day_playbook
from src.reconcile import reconcile_ipo_fields
from src.rollback import (
    atomic_write_json,
    atomic_write_text,
    rollback_from_backup,
    save_backup,
    should_reject_wipe,
)
from src.sentiment import fetch_ipo_sentiment
from src.sources.allotment import check_allotment_statuses
from src.sources.cmp import refresh_recent_listings_cmp
from src.sources.regime import compute_market_regime, fetch_nifty_5d_change_pct
from src.sources.rhp_digest import build_rhp_digest, needs_rhp_digest
from src.utils import (
    clean_ipo_display_name,
    normalize_ipo_name,
    parse_cr_number,
    parse_gmp_amount,
    parse_gmp_pct,
    parse_inr_number,
)
from src.validators import recompute_lot_cost, validate_ipo_invariants

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

IST = timezone(timedelta(hours=5, minutes=30))
DATA_PATH = Path("docs/data.json")
HISTORY_PATH = Path("docs/history.json")
TRACK_RECORD_PATH = Path("docs/track_record.json")
META_PATH = Path("docs/meta.json")
BRIEFING_PATH = Path("docs/briefing.json")
RULES_PATH = Path("rules.yaml")


class IpoEntry(BaseModel):
    name: str
    sector: str = "Mainboard"
    is_sme: bool = False
    lifecycle_stage: str = "open"
    verdict: str
    badge_color: str
    verdict_locked: bool = False
    plain_reason: str
    summary_fingerprint: str = ""
    summary_en: str = ""
    summary_te: str = ""
    summary_hi: str = ""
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
    open_date: Optional[str] = None
    close_date: str
    countdown_target: Optional[str] = None
    allotment_date: str = "TBD"
    refund_date: str = "TBD"
    listing_date: str
    upi_deadline: Optional[str] = None
    upi_status: Optional[str] = None
    sub_total: str
    sub_qib: float = 0.0
    sub_nii: float = 0.0
    sub_bnii: Optional[float] = None
    sub_snii: Optional[float] = None
    sub_employee: Optional[float] = None
    sub_retail: float = 0.0
    retail_odds: str = "TBD"
    retail_odds_prob: float = 0.0
    retail_odds_label: str = "TBD"
    net_gain_per_lot: float = 0.0
    ev_per_pan: float = 0.0
    delta_qib: Optional[float] = None
    delta_gmp_pct: Optional[float] = None
    registrar: Optional[str] = None
    allotment_status: Optional[str] = None
    allotment_url: Optional[str] = None
    rhp_url: Optional[str] = None
    gmp_text: str = "₹0 (0%)"
    gmp_amount: float = 0.0
    gmp_pct: float = 0.0
    gmp_min: Optional[float] = None
    gmp_max: Optional[float] = None
    gmp_source_count: int = 0
    gmp_sources: List[str] = Field(default_factory=list)
    gmp_spread_warning: str = ""
    gmp_profit: str = "₹0 / lot"
    gmp_warning: str = ""
    gmp_spread_rs: float = 0.0
    field_freshness: Dict[str, str] = Field(default_factory=dict)
    pros: List[str] = Field(default_factory=list)
    cons: List[str] = Field(default_factory=list)
    red_flags: List[str] = Field(default_factory=list)
    data_warnings: List[str] = Field(default_factory=list)
    data_confidence: str = "medium"
    source_conflicts: List[str] = Field(default_factory=list)
    crowd_mood: str = "Neutral"
    sentiment_data: Dict[str, Any] = Field(default_factory=dict)
    score_out_of_5: str = "0.0/5"
    score_num: float = 0.0
    confidence_reason: str = ""
    breakdown: Dict[str, float] = Field(default_factory=dict)
    exit_guidance: str = ""
    ai_bull_case: Optional[str] = None
    ai_bear_case: Optional[str] = None
    ai_judge_verdict: Optional[str] = None
    ai_summary: Optional[str] = None
    ai_risk_flags: List[str] = Field(default_factory=list)
    ai_exit_plan: Optional[str] = None
    ai_confidence: Optional[str] = None
    ai_verified: Optional[bool] = None
    ai_provider: Optional[str] = None
    ai_updated_at_ist: Optional[str] = None
    smart_money_signal: str = ""
    anchor_lockin_30d: Optional[str] = None
    anchor_lockin_90d: Optional[str] = None
    category_strategy: Dict[str, Any] = Field(default_factory=dict)
    is_listing_today: bool = False
    listing_playbook: str = ""
    rhp_digest: Dict[str, Any] = Field(default_factory=dict)
    community_buzz: Dict[str, Any] = Field(default_factory=dict)
    cognitive_analysis: Dict[str, Any] = Field(default_factory=dict)
    qib_velocity_per_hr: float = 0.0
    is_late_surge: bool = False
    fetched_at_ist: str = ""
    source_url: str = ""
    fetch_status: str = "ok"


class DashboardPayload(BaseModel):
    schema_version: str = "2.0"
    last_updated_ist: str
    generated_at_ist: str = ""
    status: str = "live"
    fetch_status: str = "ok"
    source_url: str = ""
    error_message: Optional[str] = None
    market_mood: str
    market_mood_plain: str
    summary: Dict[str, Any] = Field(default_factory=dict)
    recent_listings: List[Dict[str, Any]] = Field(default_factory=list)
    agent_meta: Dict[str, Any] = Field(default_factory=dict)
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
    is_sme = bool(ipo.get("is_sme", False))

    if is_sme:
        if gmp_pct < s.get("sme_min_gmp_pct_watch", 25.0):
            return "SKIP / SME RISK", "red"
        if qib >= s.get("sme_min_qib_strong_apply", 20.0) and gmp_pct >= s.get("sme_min_gmp_pct_apply", 40.0):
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


_NON_IPO_TOKENS = ("invit", "reit", "ncd", "bond", "rights issue", "debenture")


def _is_recent_or_upcoming(live: Dict[str, Any], now_dt: datetime, max_age_days: int = 3) -> bool:
    """Keep only active, upcoming, or very recently closed IPO rows (skip old, withdrawn, or sentinel dates)."""
    name_lower = str(live.get("name") or "").lower()
    if any(tok in name_lower for tok in _NON_IPO_TOKENS):
        return False
    blob_lower = " ".join([
        name_lower,
        str(live.get("status") or "").lower(),
        str(live.get("close_date") or "").lower(),
    ])
    if any(tok in blob_lower for tok in ("withdrawn", "cancelled", "canceled", "postponed", "deferred")):
        return False
    raw_close = str(live.get("countdown_target") or live.get("close_date") or "").strip()
    close_dt = parse_ist_date(
        raw_close,
        default_year=now_dt.year,
        ref_month=now_dt.month,
    )
    if close_dt is None:
        return raw_close == ""
    return close_dt.date() >= (now_dt.date() - timedelta(days=max_age_days))


_PLACEHOLDER_VALUES = {"", "tbd", "n/a", "na", "-", "--", "₹0", "0", "0.0"}


def _is_placeholder(val: Any) -> bool:
    if val is None:
        return True
    return str(val).strip().lower() in _PLACEHOLDER_VALUES


def merge_live_ipos(
    existing_ipos: List[Dict[str, Any]],
    live_ipos: List[Dict[str, Any]],
    allow_new: bool = True,
    max_new: int = 12,
    now_dt: Optional[datetime] = None,
) -> List[Dict[str, Any]]:
    """Merge live-parsed subscription/calendar telemetry into existing IPO entries by normalized name."""
    if not live_ipos:
        return existing_ipos

    by_key: Dict[str, Dict[str, Any]] = {}
    for item in existing_ipos:
        by_key[normalize_ipo_name(item.get("name", ""))] = item

    added = 0
    ref_now = now_dt or datetime.now(IST)
    for live in live_ipos:
        clean_name = clean_ipo_display_name(live.get("name", ""))
        key = normalize_ipo_name(clean_name)
        if not key:
            continue
        if key in by_key:
            target = by_key[key]
            # Upgrade board classification if authoritative source detects SME
            if bool(live.get("is_sme", False)) and not bool(target.get("is_sme", False)):
                target["is_sme"] = True
                target["max_day1_move"] = "5% Circuit"
                if str(target.get("sector") or "") == "Mainboard":
                    target["sector"] = "SME"
            from src.validators import check_subscription_monotonicity
            for field in ("sub_qib", "sub_nii", "sub_bnii", "sub_snii", "sub_employee", "sub_retail", "sub_total", "retail_applications"):
                val = live.get(field)
                if val in (None, "", 0, 0.0, "0.00x"):
                    continue
                if field in ("sub_qib", "sub_nii", "sub_retail") and target.get("lifecycle_stage") in ("open", "closing_today"):
                    if not check_subscription_monotonicity(float(target.get(field) or 0.0), float(val or 0.0)):
                        continue
                target[field] = val
            if live.get("issue_size_cr", 0.0) > 0 and not target.get("issue_size_cr"):
                target["issue_size_cr"] = live["issue_size_cr"]
                target["issue_size"] = f"₹{live['issue_size_cr']:.0f} Cr"
            for cal_field in ("open_date", "close_date", "allotment_date", "listing_date", "price_band", "cutoff_price", "registrar"):
                if not _is_placeholder(live.get(cal_field)) and _is_placeholder(target.get(cal_field)):
                    target[cal_field] = live[cal_field]
            if live.get("shares", 0) > 0 and (not target.get("shares") or target.get("shares") == 1):
                target["shares"] = int(live["shares"])
        elif allow_new and added < max_new and _is_recent_or_upcoming(live, ref_now):
            size_cr = float(live.get("issue_size_cr", 0.0))
            is_sme = bool(live.get("is_sme", False))
            # Respect 5% circuit cap invariant for SME and Mainboard issues < ₹250 Cr
            day1_move = "5% Circuit" if (is_sme or (0 < size_cr < 250.0)) else "20% Max Move"
            existing_ipos.append({
                "name": clean_name,
                "sector": "General",
                "is_sme": is_sme,
                "verdict": "WAIT / SKIP",
                "badge_color": "amber",
                "verdict_locked": False,
                "plain_reason": "Auto-discovered from live multi-source feed — review RHP before applying.",
                "issue_size": f"₹{size_cr:.2f} Cr" if size_cr else "TBD",
                "issue_size_cr": size_cr,
                "fresh_pct": 100,
                "ofs_pct": 0,
                "price_band": live.get("price_band") or "TBD",
                "cutoff_price": live.get("cutoff_price") or "₹0",
                "lot_cost": "TBD",
                "lot_cost_num": 0,
                "shares": max(1, int(live.get("shares") or 1)),
                "max_day1_move": day1_move,
                "open_date": live.get("open_date") or None,
                "close_date": live.get("close_date") or "TBD",
                "listing_date": live.get("listing_date") or "TBD",
                "registrar": live.get("registrar") or None,
                "sub_total": live.get("sub_total", "0.00x"),
                "sub_qib": float(live.get("sub_qib", 0.0)),
                "sub_nii": float(live.get("sub_nii", 0.0)),
                "sub_bnii": live.get("sub_bnii"),
                "sub_snii": live.get("sub_snii"),
                "sub_employee": live.get("sub_employee"),
                "sub_retail": float(live.get("sub_retail", 0.0)),
                "allotment_status": "Pending",
            })
            by_key[key] = existing_ipos[-1]
            added += 1

    return existing_ipos


def merge_gmp_quotes(ipos: List[Dict[str, Any]], gmp_map: Dict[str, Dict[str, Any]]) -> int:
    """Apply reconciled multi-source GMP quotes to matching IPO entries."""
    if not gmp_map:
        return 0
    matched = 0
    for ipo in ipos:
        key = normalize_ipo_name(ipo.get("name", ""))
        quote = gmp_map.get(key)
        if not quote:
            continue
        ipo["gmp_amount"] = float(quote["gmp_amount"])
        ipo["gmp_pct"] = float(quote["gmp_pct"])
        ipo["gmp_text"] = quote["gmp_text"]
        ipo["gmp_min"] = float(quote["gmp_min"])
        ipo["gmp_max"] = float(quote["gmp_max"])
        ipo["gmp_source_count"] = int(quote["gmp_source_count"])
        ipo["gmp_sources"] = list(quote.get("gmp_sources") or [])
        ipo["gmp_spread_warning"] = str(quote.get("gmp_spread_warning") or "")
        from src.reconcile import compute_gmp_spread_rs
        ipo["gmp_spread_rs"] = compute_gmp_spread_rs(float(ipo["gmp_min"]), float(ipo["gmp_max"]))
        shares = max(1, int(ipo.get("shares") or 1))
        est_profit = round(ipo["gmp_amount"] * shares)
        ipo["gmp_profit"] = f"~₹{est_profit:,} / lot"
        matched += 1
    return matched


def append_history(payload: DashboardPayload, history_path: Path = HISTORY_PATH) -> None:
    """Append the current validated dashboard snapshot to history.json atomically."""
    history: List[Dict[str, Any]] = []
    if history_path.exists():
        try:
            history = json.loads(history_path.read_text(encoding="utf-8"))
            if not isinstance(history, list):
                history = []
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
                "score_num": i.score_num,
                "verdict": i.verdict,
            }
            for i in payload.ipos
        ],
    }

    # Deduplicate consecutive identical timestamp or identical IPO telemetry snapshots
    if history:
        last = history[-1]
        if last.get("timestamp_ist") == snapshot["timestamp_ist"]:
            history[-1] = snapshot
        else:
            history.append(snapshot)
    else:
        history.append(snapshot)

    history = compact_history(history, max_entries=250)
    atomic_write_json(history_path, history)


def sync_track_record(
    recent_listings: List[Dict[str, Any]],
    track_path: Path = TRACK_RECORD_PATH,
) -> List[Dict[str, Any]]:
    """Keep docs/track_record.json synchronized with docs/data.json recent_listings."""
    if not recent_listings:
        if track_path.exists():
            try:
                return json.loads(track_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return []
        return []

    records: List[Dict[str, Any]] = []
    for r in recent_listings:
        issue_p = float(parse_inr_number(str(r.get("issue_price", ""))))
        list_p = float(parse_inr_number(str(r.get("listing_price", ""))))
        curr_raw = str(r.get("current_price", "")).replace(",", "").replace("₹", "").strip()
        try:
            curr_p = float(curr_raw) if curr_raw else list_p
        except ValueError:
            curr_p = list_p
        list_pct = round(((list_p - issue_p) / issue_p) * 100.0, 1) if issue_p > 0 else 0.0
        curr_pct = round(((curr_p - issue_p) / issue_p) * 100.0, 1) if issue_p > 0 else 0.0
        records.append({
            "name": r.get("name", ""),
            "list_date": r.get("date", r.get("list_date", "")),
            "issue_price": issue_p,
            "listing_price": list_p,
            "current_price": curr_p,
            "verdict": r.get("previous_verdict", r.get("verdict", "WATCH")),
            "gmp_day3_pct": float(r["trend"][1]) if isinstance(r.get("trend"), list) and len(r["trend"]) >= 2 else list_pct,
            "actual_listing_pct": list_pct,
            "current_gain_pct": curr_pct,
            "trend": r.get("trend", [list_pct, list_pct, curr_pct]),
            "hit": bool(r.get("good", list_pct > 0)),
        })

    track_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(track_path, records)
    return records


def _update_feed_provenance(existing: Dict[str, Any], telemetry: Dict[str, Any], generated_at_ist: str) -> None:
    """Keep the feed timestamp tied to successful subscription data, not a failed job run."""
    existing["generated_at_ist"] = generated_at_ist
    if telemetry.get("fetch_status") == "ok":
        existing["last_updated_ist"] = telemetry.get("last_updated_ist") or generated_at_ist
    existing["status"] = telemetry.get("status", "live")
    existing["fetch_status"] = telemetry["fetch_status"]
    existing["source_url"] = telemetry["source_url"]
    existing["error_message"] = telemetry.get("error_message")


def load_meta() -> Dict[str, Any]:
    if META_PATH.exists():
        try:
            data = json.loads(META_PATH.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def main() -> int:
    """Run the end-to-end IST ingestion, scoring, AI, track-record, alerts, and atomic write pipeline."""
    now_dt = datetime.now(IST)
    now_ist = now_dt.strftime("%d %b %Y, %I:%M %p IST")
    rules = load_rules()
    meta = load_meta()
    telemetry = fetch_multi_source_bundle(timeout=5, retries=0)
    charges_rs = float(rules.get("scoring", {}).get("dp_and_statutory_charges_rs", 40.0))

    history_cache: List[Dict[str, Any]] = []
    if HISTORY_PATH.exists():
        try:
            loaded_hist = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded_hist, list):
                history_cache = loaded_hist
        except json.JSONDecodeError:
            history_cache = []

    try:
        existing: Dict[str, Any] = {}
        if DATA_PATH.exists():
            try:
                existing = json.loads(DATA_PATH.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                logging.error(f"Corrupt JSON in {DATA_PATH}: {exc}")
                existing = {}

        if not existing or not validate_dashboard_schema(existing):
            if telemetry["fetch_status"] != "ok" and not telemetry.get("ipos") and not telemetry.get("calendar_ipos"):
                raise RuntimeError("Cannot initialize data.json without a valid prior snapshot or usable IPO feed.")
            logging.warning("Existing data.json missing or invalid schema. Initializing base structure.")
            existing = {
                "last_updated_ist": telemetry.get("last_updated_ist", "") if telemetry["fetch_status"] == "ok" else "",
                "generated_at_ist": now_ist,
                "status": telemetry.get("status", "live"),
                "fetch_status": telemetry["fetch_status"],
                "source_url": telemetry["source_url"],
                "error_message": telemetry.get("error_message"),
                "market_mood": "NEUTRAL",
                "market_mood_plain": "Awaiting active market telemetry.",
                "summary": {},
                "recent_listings": [],
                "ipos": [],
            }

        _update_feed_provenance(existing, telemetry, now_ist)

        previous_ipos_snapshot = list(existing.get("ipos", []))
        # Filter calendar rows dynamically using IST date window (no hardcoded year/months)
        fresh_calendar = [
            c for c in telemetry.get("calendar_ipos", [])
            if _is_recent_or_upcoming(c, now_dt, max_age_days=5)
        ]
        existing["ipos"] = merge_live_ipos(existing.get("ipos", []), fresh_calendar, allow_new=False, now_dt=now_dt)
        existing["ipos"] = merge_live_ipos(existing.get("ipos", []), telemetry.get("ipos", []), allow_new=True, max_new=10, now_dt=now_dt)
        # Prune stale non-IPO / old closed rows (> 5 days past close) from active data.json
        existing["ipos"] = [
            i for i in existing["ipos"]
            if _is_recent_or_upcoming(i, now_dt, max_age_days=5)
        ]
        gmp_matched = merge_gmp_quotes(existing["ipos"], telemetry.get("gmp_map", {}))
        cmp_updated = refresh_recent_listings_cmp(existing.get("recent_listings", []))

        # Auto-graduate listed IPOs into recent_listings (preserving frozen verdicts)
        prev_recent_count = len(existing.get("recent_listings", []))
        active_ipos, recent_listings = graduate_listed_ipos(
            existing.get("ipos", []),
            existing.get("recent_listings", []),
            now_ist=now_dt,
        )
        graduated_count = max(0, len(recent_listings) - prev_recent_count)
        if should_reject_wipe(previous_ipos_snapshot, active_ipos, graduated_count=graduated_count):
            raise RuntimeError("Wipe guard triggered: active IPO list unexpectedly dropped to 0.")
        existing["ipos"] = active_ipos
        existing["recent_listings"] = recent_listings

        all_warnings_count = 0

        for ipo in existing["ipos"]:
            recompute_lot_cost(ipo)
            if not ipo.get("issue_size_cr"):
                ipo["issue_size_cr"] = parse_cr_number(ipo.get("issue_size", ""))

            parsed_gmp_pct = parse_gmp_pct(ipo.get("gmp_text", ""))
            if parsed_gmp_pct != 0.0 or ipo.get("gmp_pct") is None:
                ipo["gmp_pct"] = parsed_gmp_pct
            ipo["gmp_amount"] = parse_gmp_amount(ipo.get("gmp_text", ""))

            cutoff_price = parse_cr_number(ipo.get("cutoff_price", ""))
            issue_price = cutoff_price if cutoff_price > 0 else float(
                ipo.get("lot_cost_num", 0) / max(1, int(ipo.get("shares", 1)))
            )

            mood = "Neutral"
            try:
                sent = fetch_ipo_sentiment(ipo.get("name", ""))
                ipo["sentiment_data"] = sent
                mood = sent.get("mood", "Neutral")
                ipo["crowd_mood"] = f"{mood} ({sent.get('mentions', 0)} mentions)"
            except Exception as exc:
                logging.warning(f"Sentiment fetch failed for {ipo.get('name')}: {exc}")

            try:
                metrics = IPOMetrics(
                    name=ipo.get("name", ""),
                    board="sme" if ipo.get("is_sme") else "mainboard",
                    issue_price=issue_price,
                    gmp=float(ipo.get("gmp_amount", 0.0)),
                    gmp_pct=float(ipo.get("gmp_pct", 0.0)),
                    qib_subscription=float(ipo.get("sub_qib", 0.0)),
                    nii_subscription=float(ipo.get("sub_nii", 0.0)),
                    retail_subscription=float(ipo.get("sub_retail", 0.0)),
                    lot_size=max(1, int(ipo.get("shares", 1))),
                    ofs_pct=int(ipo.get("ofs_pct", 0)),
                    issue_size_cr=float(ipo.get("issue_size_cr", 0.0)),
                    sentiment_mood=mood,
                )
                eval_res = evaluate_ipo(metrics, rules=rules)
                ipo["score_out_of_5"] = eval_res["score"]
                ipo["score_num"] = eval_res["score_num"]
                ipo["confidence_reason"] = eval_res.get("confidence_reason", "")
                ipo["breakdown"] = eval_res["breakdown"]
                ipo["exit_guidance"] = eval_res["exit_guidance"]
                if not ipo.get("verdict_locked", False):
                    ipo["verdict"] = eval_res["verdict"]
                    ipo["badge_color"] = eval_res["badge_color"]
            except Exception as exc:
                logging.warning(f"Scoring failed for {ipo.get('name')}: {exc}")
                if not ipo.get("verdict_locked", False):
                    verdict, color = compute_verdict(ipo, rules)
                    ipo["verdict"] = verdict
                    ipo["badge_color"] = color

            # EV, allotment odds, intraday velocity, invariant warnings & red flags
            ev_info = compute_ev_metrics(ipo, charges_rs=charges_rs)
            ipo.update(ev_info)
            if ev_info["retail_odds_label"] != "Awaiting retail bids":
                ipo["retail_odds"] = ev_info["retail_odds_label"]

            vel_info = compute_velocity_deltas(
                ipo.get("name", ""),
                float(ipo.get("sub_qib", 0.0)),
                float(ipo.get("gmp_pct", 0.0)),
                history_cache,
            )
            ipo.update(vel_info)
            from src.velocity import compute_velocity_metrics
            ipo.update(compute_velocity_metrics(ipo.get("name", ""), float(ipo.get("sub_qib", 0.0)), history_cache, now_ist=now_dt))

            data_warnings = validate_ipo_invariants(ipo)
            ipo["data_warnings"] = data_warnings
            all_warnings_count += len(data_warnings)
            combined_rows = list(telemetry.get("calendar_ipos", [])) + list(telemetry.get("ipos", []))
            confidence, conflicts = reconcile_ipo_fields(ipo, combined_rows, data_warnings=data_warnings)
            ipo["data_confidence"] = confidence
            ipo["source_conflicts"] = conflicts
            ipo["red_flags"] = compute_red_flags(ipo, rules=rules, data_warnings=data_warnings + conflicts)

            if ipo.get("lifecycle_stage") in ("allotment_pending", "allotment_out", "listed"):
                ipo["upi_status"] = "Closed"
                if str(ipo.get("close_date") or "").lower().startswith("today,"):
                    ipo["close_date"] = str(ipo["close_date"]).split(",", 1)[1].strip()
            ipo["fetched_at_ist"] = now_ist
            ipo["source_url"] = telemetry["source_url"]
            ipo["fetch_status"] = telemetry["fetch_status"]
            sh_now = telemetry.get("sources_health") or {}
            prev_ff = dict(ipo.get("field_freshness") or {})
            if (sh_now.get("subscriptions") or {}).get("status") == "ok":
                prev_ff["subscription"] = now_ist
            if (sh_now.get("gmp") or {}).get("status") == "ok":
                prev_ff["gmp"] = now_ist
            if (sh_now.get("calendar") or {}).get("status") == "ok":
                prev_ff["calendar"] = now_ist
            if ipo.get("allotment_status") == "Live":
                prev_ff["allotment"] = now_ist
            ipo["field_freshness"] = prev_ff
            ipo["smart_money_signal"] = compute_smart_money_signal(ipo)
            ipo.update(compute_anchor_lockin_dates(str(ipo.get("allotment_date") or ""), now_dt=now_dt))
            ipo["category_strategy"] = compute_category_strategy(ipo, charges_rs=charges_rs)
            ld_info = compute_listing_day_playbook(ipo, now_ist=now_dt)
            ipo["is_listing_today"] = ld_info["is_listing_today"]
            ipo["listing_playbook"] = ld_info["listing_playbook"]
            if needs_rhp_digest(ipo):
                ipo["rhp_digest"] = build_rhp_digest(ipo, now_ist=now_dt)

        # Automatic allotment live poller (on or after allotment date)
        allotment_flipped = check_allotment_statuses(existing["ipos"], now_ist=now_dt)

        # Optional free AI Analyst (30-min cooldown, never modifies numeric fields)
        ai_result = run_ai_analysis(existing["ipos"], meta=meta, now_ist=now_dt, interval_minutes=30)
        ai_status = ai_result.get("status", "skipped")
        if ai_result.get("last_ai_attempt_ist"):
            meta["last_ai_attempt_ist"] = ai_result["last_ai_attempt_ist"]
        if ai_status in ("ok", "degraded"):
            insights_map = ai_result.get("insights", {})
            for ipo in existing["ipos"]:
                ins = insights_map.get(ipo.get("name", "").strip().lower())
                if ins:
                    ipo.update(ins)
            meta["ai_last_run_iso"] = ai_result["run_iso"]
            meta["ai_last_run_ist"] = ai_result["run_ist"]
            meta["last_ai_success_ist"] = ai_result.get("last_ai_success_ist") or ai_result["run_ist"]
            meta["last_ai_success_iso"] = ai_result.get("last_ai_success_iso") or ai_result["run_iso"]
            meta["ai_last_fingerprint"] = ai_result.get("fingerprint", "")
            meta["ai_provider"] = ai_result["provider"]
            meta["model_used"] = ai_result.get("model_used", "")
            meta["ai_status"] = ai_status
            meta["ai_last_reason"] = ai_result.get("reason", "")
            meta["ai_top_pick"] = ai_result.get("top_pick", "")
        else:
            meta["ai_status"] = ai_status
            meta["ai_last_reason"] = ai_result.get("reason", "")
            if ai_result.get("last_ai_success_ist"):
                meta["last_ai_success_ist"] = ai_result["last_ai_success_ist"]

        # Cached Google-Search-grounded + 3-pillar public reviews (Brokerages + YouTube + Reddit)
        from src.ai_analyst import fetch_community_buzz
        from src.sources.reviews import fetch_multi_source_reviews
        from src.summary_gen import refresh_ipo_summaries
        buzz_map = fetch_community_buzz(existing["ipos"], meta=meta, now_ist=now_dt)
        rev_cache = dict(meta.get("reviews_cache") or {}) if isinstance(meta.get("reviews_cache"), dict) else {}
        for ipo in existing["ipos"]:
            refresh_ipo_summaries(ipo)
            key = str(ipo.get("name") or "").strip().lower()
            b_entry = buzz_map.get(key)
            has_grounded = bool(b_entry and (b_entry.get("bullish") or b_entry.get("red_flags") or b_entry.get("sources")))
            if has_grounded:
                ipo["community_buzz"] = b_entry
                continue
            cached_rev = rev_cache.get(key)
            cache_fresh = False
            if isinstance(cached_rev, dict) and cached_rev.get("fetched_at_iso"):
                try:
                    fdt = datetime.fromisoformat(str(cached_rev["fetched_at_iso"]))
                    if fdt.tzinfo is None:
                        fdt = fdt.replace(tzinfo=IST)
                    if (now_dt - fdt).total_seconds() < 21600:  # 6h TTL
                        cache_fresh = True
                except ValueError:
                    cache_fresh = False
            if cache_fresh:
                ipo["community_buzz"] = cached_rev
            else:
                multi = fetch_multi_source_reviews(str(ipo.get("name") or ""), now_ist=now_dt, timeout=5)
                rev_cache[key] = multi
                ipo["community_buzz"] = multi
        meta["reviews_cache"] = rev_cache

        track_records = sync_track_record(existing.get("recent_listings", []))
        for tr_rec in track_records:
            if not tr_rec.get("anchor_lockin_30d") and tr_rec.get("list_date"):
                tr_rec.update(compute_anchor_lockin_dates(str(tr_rec["list_date"]), now_dt=now_dt))
        enrich_track_record_postmortems(track_records)
        atomic_write_json(TRACK_RECORD_PATH, track_records)
        track_summary = compute_track_record_summary(track_records)
        from src.calibration import compute_calibration_analytics
        analytics_payload = compute_calibration_analytics(track_records, now_ist=now_dt)
        atomic_write_json(DATA_PATH.parent / "analytics.json", analytics_payload)

        # Attach schema-validated Hybrid Cognitive Analyst debate memo (read-only on numeric fields)
        from src.ipo_agent import build_lessons_memory, generate_cognitive_analysis
        lessons_memory = build_lessons_memory(track_records=track_records, analytics=analytics_payload)
        for ipo in existing["ipos"]:
            ipo["cognitive_analysis"] = generate_cognitive_analysis(
                ipo,
                lessons_memory=lessons_memory,
                meta=meta,
                now_ist=now_dt,
                use_llm=False,
            )

        # Objective Nifty 50 + listing hit-rate market regime
        nifty_5d = fetch_nifty_5d_change_pct()
        regime = compute_market_regime(nifty_5d, track_records=track_records)
        existing["market_mood"] = regime["market_mood"]
        existing["market_mood_plain"] = regime["market_mood_plain"]

        top_ev_ipo = max(existing["ipos"], key=lambda x: float(x.get("ev_per_pan", 0.0)), default=None)
        existing["summary"] = {
            "open_count": sum(1 for i in existing["ipos"] if i.get("lifecycle_stage") in ("open", "closing_today")),
            "closing_today_count": sum(1 for i in existing["ipos"] if i.get("lifecycle_stage") == "closing_today"),
            "upcoming_count": sum(1 for i in existing["ipos"] if i.get("lifecycle_stage") == "upcoming"),
            "allotment_count": sum(1 for i in existing["ipos"] if i.get("lifecycle_stage") in ("allotment_pending", "allotment_out")),
            "top_ev_name": top_ev_ipo.get("name") if top_ev_ipo else "",
            "top_ev_value": float(top_ev_ipo.get("ev_per_pan", 0.0)) if top_ev_ipo else 0.0,
            "ai_top_pick": meta.get("ai_top_pick", ""),
            "track_record": track_summary,
        }

        meta["last_run_ist"] = now_ist
        meta["fetch_status"] = telemetry["fetch_status"]
        meta["source_url"] = telemetry["source_url"]
        meta["error_message"] = telemetry.get("error_message")
        meta["invariant_warnings_count"] = all_warnings_count
        meta["sources_health"] = telemetry.get("sources_health", {})
        meta["gmp_matched_count"] = gmp_matched
        meta["cmp_updated_count"] = cmp_updated
        meta["allotment_flipped_count"] = allotment_flipped
        # Canary: count consecutive 0-row runs & rolling row-count anomalies per feed
        from src.validators import detect_row_count_anomaly
        streaks = dict(meta.get("feed_zero_streak") or {})
        baselines = dict(meta.get("feed_row_baselines") or {})
        anomalies: List[str] = []
        for feed_key, feed_info in (telemetry.get("sources_health") or {}).items():
            cur_cnt = int(feed_info.get("count") or 0)
            if cur_cnt == 0:
                streaks[feed_key] = int(streaks.get(feed_key) or 0) + 1
            else:
                streaks[feed_key] = 0
                prev_base = int(baselines.get(feed_key) or 0)
                if prev_base > 0:
                    warn = detect_row_count_anomaly(feed_key, cur_cnt, prev_base)
                    if warn:
                        anomalies.append(warn)
                baselines[feed_key] = max(cur_cnt, int(prev_base * 0.8)) if prev_base > 0 else cur_cnt
        meta["feed_zero_streak"] = streaks
        meta["feed_row_baselines"] = baselines
        meta["anomaly_warnings"] = anomalies
        alerts_sent = dispatch_alerts(existing["ipos"], meta=meta, now_ist=now_dt)
        meta["last_alerts_count"] = len(alerts_sent)
        meta["nifty_5d_pct"] = nifty_5d

        # Stateful autonomous IPO agent (change-gated, max 4 LLM calls/run, deterministic fallback)
        from src.ipo_agent import run_ipo_agent
        agent_state_path = DATA_PATH.parent / "last_agent_state.json"
        prev_agent_state = None
        if agent_state_path.exists():
            try:
                prev_agent_state = json.loads(agent_state_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                prev_agent_state = None
        agent_meta, next_agent_state = run_ipo_agent(
            existing["ipos"],
            meta=meta,
            track_records=track_records,
            prev_state=prev_agent_state,
            now_ist=now_dt,
            max_calls=4,
        )
        meta["agent_meta"] = agent_meta
        existing["agent_meta"] = agent_meta
        atomic_write_json(agent_state_path, next_agent_state)

        validated = DashboardPayload(**existing)
        save_backup(DATA_PATH)
        save_backup(META_PATH)
        atomic_write_text(DATA_PATH, validated.model_dump_json(indent=2))
        atomic_write_json(META_PATH, meta)
        from src.self_heal import evaluate_source_drift, write_health_log
        health_entries = [
            {
                "source": str(k),
                "status": str((v or {}).get("status") or "unknown"),
                "count": int((v or {}).get("count") or 0),
                "last_ok_at": now_ist if str((v or {}).get("status") or "") == "ok" else "",
                "fallback_used": str((v or {}).get("status") or "") == "partial",
                "stale_source": str((v or {}).get("status") or "") not in ("ok",),
            }
            for k, v in (telemetry.get("sources_health") or {}).items()
        ]
        wa_h = meta.get("whatsapp_health")
        if isinstance(wa_h, dict):
            wa_status = str(wa_h.get("status") or "skipped_no_channel")
            health_entries.append(
                {
                    "source": "whatsapp_alerts",
                    "status": wa_status,
                    "count": int(wa_h.get("sent_count") or 0),
                    "last_ok_at": now_ist if wa_status == "ok" else "",
                    "fallback_used": wa_status == "partial",
                    "stale_source": wa_status == "failed",
                    "suppressed_duplicates": int(wa_h.get("suppressed_duplicates") or 0),
                }
            )
        health_entries = evaluate_source_drift(health_entries, streak_map=meta.get("feed_zero_streak"))
        write_health_log(health_entries, now_ist=now_dt)
        briefing = generate_briefing(validated.model_dump(), now_ist=now_dt)
        atomic_write_json(BRIEFING_PATH, briefing)
        append_history(validated)
        logging.info(
            f"Updated {DATA_PATH}, {HISTORY_PATH}, {TRACK_RECORD_PATH}, and {META_PATH} "
            f"at {now_ist} [fetch_status: {telemetry['fetch_status']}, ai: {meta.get('ai_status')}, warnings: {all_warnings_count}]"
        )
        return 0
    except Exception as exc:
        logging.error(f"Update failed ({exc}); rolling back last-known-good {DATA_PATH}")
        restored = rollback_from_backup(DATA_PATH)
        if DATA_PATH.exists():
            try:
                fallback = json.loads(DATA_PATH.read_text(encoding="utf-8"))
                fallback["status"] = "stale"
                fallback["fetch_status"] = "failed"
                fallback["error_message"] = f"{exc} (rollback={'ok' if restored else 'kept_existing'})"
                atomic_write_json(DATA_PATH, fallback)
            except (OSError, json.JSONDecodeError) as write_exc:
                logging.error(f"Could not mark fallback stale: {write_exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
