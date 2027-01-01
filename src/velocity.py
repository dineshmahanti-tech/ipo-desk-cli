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


def compute_divergence_and_surge_signals(
    ipo: Dict[str, Any],
    qib_velocity_per_hr: float = 0.0,
    now_ist: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Deterministically classify GMP-vs-QIB divergence and Day-3 late-surge probability.

    Returns dict with:
      - `gmp_qib_divergence`: 'hype_risk' | 'smart_money' | 'aligned' | 'unknown'
      - `divergence_warning`: plain-English note (empty if aligned)
      - `late_surge_probability_pct`: bounded integer [0, 95]
    """
    qib = float(ipo.get("sub_qib") or 0.0)
    gmp_pct = float(ipo.get("gmp_pct") or 0.0)
    vel = float(qib_velocity_per_hr or 0.0)
    ofs_pct = int(ipo.get("ofs_pct") or 0)
    now = (now_ist or datetime.now(IST)).astimezone(IST)

    if qib <= 0.0 and gmp_pct == 0.0:
        divergence = "unknown"
        warning = ""
    elif gmp_pct >= 15.0 and qib < 2.0:
        divergence = "hype_risk"
        warning = f"High GMP ({gmp_pct:+.1f}%) vs low QIB ({qib:.2f}x) — hype risk."
    elif gmp_pct >= 15.0 and ofs_pct >= 60:
        divergence = "hype_risk"
        warning = f"Elevated OFS ({ofs_pct}%) despite +{gmp_pct:.1f}% GMP — insider exit risk."
    elif qib >= 10.0 and gmp_pct >= 5.0:
        divergence = "smart_money"
        warning = f"Institutional QIB ({qib:.2f}x) aligns with positive GMP ({gmp_pct:+.1f}%)."
    else:
        divergence = "aligned"
        warning = ""

    # Deterministic late-surge probability (0-95) based on QIB base, velocity, and IST afternoon progress
    cur_m = now.hour * 60 + now.minute
    afternoon_factor = 1.0 if cur_m >= (13 * 60 + 30) else 0.7
    base = 10.0
    if qib >= 10.0:
        base += 45.0
    elif qib >= 3.0:
        base += 25.0
    elif qib >= 1.0:
        base += 10.0
    if vel > 0:
        base += min(30.0, vel * 6.0)
    if gmp_pct >= 15.0:
        base += 10.0
    prob = int(round(max(0.0, min(95.0, base * afternoon_factor))))

    return {
        "gmp_qib_divergence": divergence,
        "divergence_warning": warning,
        "late_surge_probability_pct": prob,
    }
