import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

IST = timezone(timedelta(hours=5, minutes=30))


def is_ist_active_sync_window(
    now_ist: Optional[datetime] = None,
    force_run: bool = False,
) -> bool:
    """
    Return True when the pipeline should execute:
      - Always True when `force_run=True`
      - Weekdays (Mon-Fri): 08:45-17:45 IST (market + bidding + UPI cutoff)
        and 19:00-22:00 IST (allotment release window)
    """
    if force_run:
        return True
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    if now.weekday() >= 5:
        return False
    cur_m = now.hour * 60 + now.minute
    in_market = (8 * 60 + 45) <= cur_m <= (17 * 60 + 45)
    in_allotment = (19 * 60) <= cur_m <= (22 * 60)
    return in_market or in_allotment


def compute_data_age_status(
    last_updated_iso: Optional[str],
    now_ist: Optional[datetime] = None,
    stale_minutes: int = 45,
) -> Dict[str, Any]:
    """
    Compute data age in minutes and staleness level:
      - 'fresh': <= stale_minutes (or outside IST market hours <= 180m)
      - 'warn': > stale_minutes during IST market hours
      - 'stale': > 2 * stale_minutes during IST market hours or unparseable timestamp
    """
    if not last_updated_iso:
        return {"age_minutes": None, "level": "stale", "label": "Age unknown"}
    try:
        dt = datetime.fromisoformat(str(last_updated_iso))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST)
    except ValueError:
        return {"age_minutes": None, "level": "stale", "label": "Age unknown"}

    now = (now_ist or datetime.now(IST)).astimezone(IST)
    age_min = max(0, int((now - dt.astimezone(IST)).total_seconds() // 60))
    in_market = is_ist_active_sync_window(now_ist=now, force_run=False)

    if age_min < 60:
        label = f"Updated {age_min}m ago IST"
    else:
        hrs, rem = divmod(age_min, 60)
        label = f"Updated {hrs}h {rem}m ago IST" if rem else f"Updated {hrs}h ago IST"

    if in_market:
        if age_min > stale_minutes * 2:
            level = "stale"
        elif age_min > stale_minutes:
            level = "warn"
        else:
            level = "fresh"
    else:
        level = "warn" if age_min > 360 else "fresh"

    return {"age_minutes": age_min, "level": level, "label": label}


def build_cache_busted_url(path: str, ts_ms: Optional[int] = None) -> str:
    """Append a deterministic `?v=<timestamp>` (or `&v=<timestamp>`) query parameter."""
    stamp = int(ts_ms if ts_ms is not None else time.time() * 1000)
    sep = "&" if "?" in path else "?"
    return f"{path}{sep}v={stamp}"
