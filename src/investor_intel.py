from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from src.lifecycle import parse_ist_date

IST = timezone(timedelta(hours=5, minutes=30))


def compute_anchor_lockin_dates(
    allotment_date_str: str,
    now_dt: Optional[datetime] = None,
) -> Dict[str, Optional[str]]:
    """
    Compute SEBI anchor investor lock-in expiry dates (30-day & 90-day) from allotment date.
    50% of anchor shares unlock at Day 30; remaining 50% unlock at Day 90.
    """
    ref = (now_dt or datetime.now(IST)).astimezone(IST)
    dt = parse_ist_date(str(allotment_date_str or ""), default_year=ref.year, ref_month=ref.month)
    if dt is None:
        return {"anchor_lockin_30d": None, "anchor_lockin_90d": None}
    return {
        "anchor_lockin_30d": (dt + timedelta(days=30)).strftime("%d %b %Y"),
        "anchor_lockin_90d": (dt + timedelta(days=90)).strftime("%d %b %Y"),
    }


def compute_smart_money_signal(ipo: Dict[str, Any]) -> str:
    """Classify institutional / HNI demand composition plainly."""
    qib = float(ipo.get("sub_qib") or 0.0)
    bnii = float(ipo.get("sub_bnii") or 0.0)
    snii = float(ipo.get("sub_snii") or 0.0)
    nii = float(ipo.get("sub_nii") or 0.0)
    retail = float(ipo.get("sub_retail") or 0.0)
    is_sme = bool(ipo.get("is_sme", False))
    size_cr = float(ipo.get("issue_size_cr") or 0.0)
    raw_total = str(ipo.get("sub_total") or "").lower().replace("x", "").replace(",", "").strip()
    try:
        sub_total = float(raw_total) if raw_total else 0.0
    except ValueError:
        sub_total = 0.0

    if 0.0 < sub_total < 1.0:
        return "Undersubscribed"
    tiny_qib_bucket = is_sme or (0.0 < size_cr < 60.0)
    if qib >= 10.0 and tiny_qib_bucket:
        return "Small-Bucket QIB"
    if qib >= 10.0 and (bnii >= 10.0 or nii >= 10.0):
        return "Institutional-Led"
    if qib >= 10.0:
        return "Strong QIB"
    if bnii > 0 and bnii > snii * 1.4 and bnii >= 5.0:
        return "bNII Smart Money"
    if retail >= 10.0 and qib < 2.0:
        return "Retail-Crowded"
    if nii >= 10.0 and qib < 2.0:
        return "HNI-Driven (Low QIB)"
    if qib < 1.0 and nii < 2.0 and retail < 2.0:
        return "Quiet Demand"
    return "Balanced"


def compute_category_strategy(ipo: Dict[str, Any], charges_rs: float = 40.0) -> Dict[str, Any]:
    """
    Compare Retail (1 lot), sNII (> ₹2L), and bNII (> ₹10L) capital requirements
    and simple risk/reward odds for Mainboard IPOs.
    """
    is_sme = bool(ipo.get("is_sme", False))
    lot_cost = max(0, int(ipo.get("lot_cost_num") or 0))
    shares = max(1, int(ipo.get("shares") or 1))
    gmp_amt = float(ipo.get("gmp_amount") or 0.0)
    sub_retail = max(0.0, float(ipo.get("sub_retail") or 0.0))
    sub_snii = max(0.0, float(ipo.get("sub_snii") or ipo.get("sub_nii") or 0.0))
    sub_bnii = max(0.0, float(ipo.get("sub_bnii") or ipo.get("sub_nii") or 0.0))

    if is_sme or lot_cost <= 0:
        return {
            "recommended": "Single SME lot (if high GMP)" if is_sme else "TBD",
            "retail_capital": lot_cost,
            "snii_capital": 0,
            "bnii_capital": 0,
        }

    snii_lots = max(1, (200001 + lot_cost - 1) // lot_cost)
    bnii_lots = max(1, (1000001 + lot_cost - 1) // lot_cost)

    retail_ev = round((min(1.0, 1.0 / sub_retail) if sub_retail > 0 else 0.0) * max(0.0, gmp_amt * shares - charges_rs), 0)
    snii_ev = round((min(1.0, 1.0 / sub_snii) if sub_snii > 0 else 0.0) * max(0.0, gmp_amt * shares * snii_lots - charges_rs), 0)
    bnii_ev = round((min(1.0, 1.0 / sub_bnii) if sub_bnii > 0 else 0.0) * max(0.0, gmp_amt * shares * bnii_lots - charges_rs), 0)

    if gmp_amt <= 0:
        recommended = "Skip / Wait (flat GMP)"
    elif snii_ev > retail_ev * 3 and sub_snii > 0 and sub_snii < sub_retail:
        recommended = "sNII (>₹2L) favorable"
    else:
        recommended = "Retail (1 lot / PAN)"

    return {
        "recommended": recommended,
        "retail_capital": lot_cost,
        "retail_ev": retail_ev,
        "snii_capital": snii_lots * lot_cost,
        "snii_ev": snii_ev,
        "bnii_capital": bnii_lots * lot_cost,
        "bnii_ev": bnii_ev,
    }


def detect_slot_collisions(ipos: list[Dict[str, Any]]) -> list[Dict[str, Any]]:
    """
    Detect overlapping allotment dates where retail bank capital remains blocked
    simultaneously (cannot rotate the same ₹15k across colliding IPOs).
    """
    by_allot: Dict[str, list[Dict[str, Any]]] = {}
    for ipo in ipos:
        allot = str(ipo.get("allotment_date") or "").strip()
        if not allot or allot.upper() == "TBD":
            continue
        by_allot.setdefault(allot, []).append(ipo)

    collisions: list[Dict[str, Any]] = []
    for allot_date, group in by_allot.items():
        if len(group) < 2:
            continue
        total_one_lot = sum(int(i.get("lot_cost_num") or 0) for i in group)
        collisions.append({
            "allotment_date": allot_date,
            "names": [str(i.get("name") or "") for i in group],
            "count": len(group),
            "combined_one_lot_rs": total_one_lot,
        })
    return collisions
