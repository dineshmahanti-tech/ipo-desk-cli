import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

IST = timezone(timedelta(hours=5, minutes=30))

_MONTH_MAP = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}


_WITHDRAWN_TOKENS = ("withdrawn", "cancelled", "canceled", "postponed", "deferred", "pulled")


def parse_ist_date(
    text: str,
    default_year: Optional[int] = None,
    ref_month: Optional[int] = None,
) -> Optional[datetime]:
    """
    Parse flexible date strings like '30 Dec 2026', '4 Jan 2027', 'Today, 30 Dec, 5:00 PM'
    into IST datetime, handling Dec↔Jan year rollover when year is omitted.
    Rejects far-future sentinel years (e.g. 2050, 2099).
    """
    now_ist = datetime.now(IST)
    if default_year is None:
        default_year = now_ist.year
    max_valid_year = max(default_year, now_ist.year) + 1
    if not text:
        return None
    s = str(text).strip()
    if s.upper() in ("TBD", "N/A", "NA", "-", "--", ""):
        return None

    # ISO-8601 fast path
    try:
        dt = datetime.fromisoformat(s)
        dt = dt.astimezone(IST) if dt.tzinfo else dt.replace(tzinfo=IST)
        if dt.year > max_valid_year or dt.year < 2000:
            return None
        return dt
    except ValueError:
        pass

    match = re.search(r"(\d{1,2})\s+([A-Za-z]{3,9})(?:\s+(\d{4}))?", s)
    if not match:
        return None
    day = int(match.group(1))
    mon_key = match.group(2)[:3].lower()
    if mon_key not in _MONTH_MAP:
        return None
    month = _MONTH_MAP[mon_key]
    if match.group(3):
        year = int(match.group(3))
        if year > max_valid_year or year < 2000:
            return None
    else:
        year = default_year
        if ref_month == 12 and month <= 2:
            year = default_year + 1
        elif ref_month == 1 and month >= 11:
            year = default_year - 1
    try:
        return datetime(year, month, day, 17, 0, tzinfo=IST)
    except ValueError:
        return None


def is_withdrawn_ipo(ipo: Dict[str, Any]) -> bool:
    """Return True if an IPO is marked withdrawn, cancelled, or postponed."""
    blob = " ".join([
        str(ipo.get("status") or ""),
        str(ipo.get("lifecycle_stage") or ""),
        str(ipo.get("verdict") or ""),
        str(ipo.get("close_date") or ""),
        str(ipo.get("name") or ""),
    ]).lower()
    return any(tok in blob for tok in _WITHDRAWN_TOKENS)


def classify_lifecycle_stage(ipo: Dict[str, Any], now_ist: Optional[datetime] = None) -> str:
    """
    Determine an IPO's lifecycle stage from its IST dates:
      'upcoming' | 'open' | 'closing_today' | 'allotment_pending' | 'allotment_out' | 'listed'
      | 'withdrawn' | 'unknown_date' | 'stale'
    """
    if is_withdrawn_ipo(ipo):
        return "withdrawn"

    now = (now_ist or datetime.now(IST)).astimezone(IST)
    today = now.date()

    open_dt = parse_ist_date(str(ipo.get("open_date") or ""), default_year=now.year, ref_month=now.month)
    close_dt = parse_ist_date(
        str(ipo.get("countdown_target") or ipo.get("close_date") or ""),
        default_year=now.year,
        ref_month=now.month,
    )
    allot_dt = parse_ist_date(str(ipo.get("allotment_date") or ""), default_year=now.year, ref_month=now.month)
    list_dt = parse_ist_date(str(ipo.get("listing_date") or ""), default_year=now.year, ref_month=now.month)

    if list_dt and today >= list_dt.date():
        return "listed"

    if close_dt:
        if now > close_dt:
            if (today - close_dt.date()).days > 7 and not allot_dt:
                return "stale"
            if ipo.get("allotment_status") == "Live":
                return "allotment_out"
            return "allotment_pending"
        if close_dt.date() == today:
            return "closing_today"

    if open_dt and today < open_dt.date():
        return "upcoming"

    if close_dt and (not open_dt or open_dt.date() <= today):
        return "open"

    return "unknown_date"


def graduate_listed_ipos(
    ipos: List[Dict[str, Any]],
    recent_listings: List[Dict[str, Any]],
    now_ist: Optional[datetime] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Automatically move IPOs whose lifecycle_stage == 'listed' out of active `ipos`
    into `recent_listings`, and drop withdrawn/unknown_date/stale entries from active.
    """
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    existing_names = {(r.get("name") or "").strip().lower() for r in recent_listings}
    active: List[Dict[str, Any]] = []

    for ipo in ipos:
        stage = classify_lifecycle_stage(ipo, now_ist=now)
        ipo["lifecycle_stage"] = stage
        if stage in ("allotment_pending", "allotment_out", "listed"):
            ipo["verdict_locked"] = True

        if stage in ("withdrawn", "unknown_date", "stale"):
            continue

        if stage == "listed":
            name_key = (ipo.get("name") or "").strip().lower()
            if name_key and name_key not in existing_names:
                recent_listings.insert(0, {
                    "name": ipo.get("name", ""),
                    "date": ipo.get("listing_date", now.strftime("%d %b")),
                    "issue_price": ipo.get("cutoff_price", "₹0"),
                    "listing_price": ipo.get("listing_price") or ipo.get("cutoff_price", "₹0"),
                    "current_price": ipo.get("current_price") or ipo.get("cutoff_price", "₹0"),
                    "gain": f"{float(ipo.get('gmp_pct') or 0.0):+.1f}%",
                    "current_gain": f"{float(ipo.get('gmp_pct') or 0.0):+.1f}%",
                    "trend": [float(ipo.get("gmp_pct") or 0.0), float(ipo.get("gmp_pct") or 0.0), float(ipo.get("gmp_pct") or 0.0)],
                    "previous_verdict": ipo.get("verdict", "WATCH"),
                    "good": float(ipo.get("gmp_pct") or 0.0) > 0,
                })
                existing_names.add(name_key)
        else:
            active.append(ipo)

    return active, recent_listings[:12]
