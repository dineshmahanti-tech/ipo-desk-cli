"""Intraday QIB & GMP velocity curve detector (identifies late smart-money surges)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

IST = timezone(timedelta(hours=5, minutes=30))


def _parse_snapshot_ist(ts_str: str) -> Optional[datetime]:
    s = str(ts_str or "").strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s)
        return dt.astimezone(IST) if dt.tzinfo else dt.replace(tzinfo=IST)
    except ValueError:
        pass
    for fmt in ("%d %b %Y, %I:%M %p IST", "%d %b %Y, %I:%M %p"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=IST)
        except ValueError:
            continue
    return None


def compute_velocity_metrics(
    ipo_name: str,
    current_qib: float,
    history: List[Dict[str, Any]],
    now_ist: Optional[datetime] = None,
    min_hours: float = 0.25,
    surge_qib_per_hr: float = 2.0,
) -> Dict[str, Any]:
    """
    Compute QIB subscription acceleration (`x / hour`) from recent history snapshots.
    Flags `is_late_surge=True` when QIB accelerates >= `surge_qib_per_hr` during the
    afternoon window (13:30+ IST) or crosses strong intraday momentum.
    """
    if not ipo_name or not history:
        return {"qib_velocity_per_hr": 0.0, "is_late_surge": False}

    target_key = ipo_name.strip().lower()
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    window = history[-16:]

    baseline_qib: Optional[float] = None
    baseline_dt: Optional[datetime] = None
    for snap in window:
        snap_dt = _parse_snapshot_ist(str(snap.get("timestamp_ist") or ""))
        for entry in snap.get("ipos") or []:
            if str(entry.get("name") or "").strip().lower() == target_key:
                baseline_qib = float(entry.get("qib") or 0.0)
                baseline_dt = snap_dt
                break
        if baseline_qib is not None:
            break

    if baseline_qib is None or baseline_dt is None:
        return {"qib_velocity_per_hr": 0.0, "is_late_surge": False}

    elapsed_hrs = (now - baseline_dt).total_seconds() / 3600.0
    if elapsed_hrs < min_hours:
        return {"qib_velocity_per_hr": 0.0, "is_late_surge": False}

    velocity = round((float(current_qib or 0.0) - baseline_qib) / elapsed_hrs, 2)
    in_afternoon = (now.hour * 60 + now.minute) >= (13 * 60 + 30)
    is_late_surge = bool(velocity >= surge_qib_per_hr and (in_afternoon or float(current_qib or 0.0) >= 5.0))
    return {
        "qib_velocity_per_hr": velocity,
        "is_late_surge": is_late_surge,
    }
