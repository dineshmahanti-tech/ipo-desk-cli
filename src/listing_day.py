from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from src.lifecycle import parse_ist_date

IST = timezone(timedelta(hours=5, minutes=30))


def compute_listing_day_playbook(
    ipo: Dict[str, Any],
    now_ist: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Detect if an IPO lists today (IST) and generate a disciplined listing-morning
    playbook calibrated to circuit cap (5% vs 20%) and GMP buffer.
    """
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    list_dt = parse_ist_date(str(ipo.get("listing_date") or ""), default_year=now.year, ref_month=now.month)
    is_today = bool(list_dt and list_dt.date() == now.date())

    gmp_pct = float(ipo.get("gmp_pct") or 0.0)
    is_sme = bool(ipo.get("is_sme", False))
    size_cr = float(ipo.get("issue_size_cr") or 0.0)
    is_5pct = is_sme or (0 < size_cr < 250.0)
    circuit_label = "5% Circuit" if is_5pct else "20% Max Move"

    if gmp_pct >= 25.0:
        playbook = "Strong implied open: consider booking 50% near open spike; trail stop-loss on rest below VWAP."
    elif gmp_pct >= 10.0:
        playbook = "Moderate implied open: hold trailing SL just below opening price; lock gains if volume fades."
    elif gmp_pct > 0.0:
        playbook = "Thin cushion: protect capital — avoid averaging down and exit quickly if below issue price."
    else:
        playbook = "Flat/weak GMP: prioritize capital protection on listing; strict exit if opening is negative."

    if is_5pct:
        playbook = f"[{circuit_label}] {playbook}"

    return {
        "is_listing_today": is_today,
        "listing_circuit": circuit_label,
        "listing_playbook": playbook,
    }
