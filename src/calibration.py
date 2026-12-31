"""Honest Track-Record Analytics & Model Calibration Engine (zero external dependencies)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

IST = timezone(timedelta(hours=5, minutes=30))


def _to_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        return float(str(val).replace("%", "").replace("+", "").replace(",", "").strip())
    except ValueError:
        return None


def compute_calibration_analytics(
    track_records: List[Dict[str, Any]],
    now_ist: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Compute verifiable performance stats from `docs/track_record.json`:
      - Overall & APPLY-specific hit rate
      - SKIP discipline (weak/negative listings avoided)
      - Mean absolute GMP forecast error (`±%`)
      - Average actual listing gain %
      - Best & worst calls
    """
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    evaluated = [r for r in (track_records or []) if isinstance(r.get("hit"), bool)]
    hits = sum(1 for r in evaluated if r["hit"])
    hit_rate = round((hits / len(evaluated)) * 100.0, 1) if evaluated else None

    apply_recs = [
        r for r in evaluated
        if "apply" in str(r.get("verdict") or "").lower()
    ]
    apply_hits = sum(1 for r in apply_recs if r["hit"])
    apply_hit_rate = round((apply_hits / len(apply_recs)) * 100.0, 1) if apply_recs else None

    skip_recs = [
        r for r in (track_records or [])
        if "skip" in str(r.get("verdict") or "").lower()
    ]
    skip_saved = sum(
        1 for r in skip_recs
        if r.get("hit") is True or ((_to_float(r.get("actual_listing_pct")) or 999.0) <= 5.0)
    )

    gmp_errors: List[float] = []
    listing_gains: List[float] = []
    scored_calls: List[Dict[str, Any]] = []

    for r in (track_records or []):
        actual = _to_float(r.get("actual_listing_pct"))
        gmp_d3 = _to_float(r.get("gmp_day3_pct"))
        if actual is not None:
            listing_gains.append(actual)
            scored_calls.append({"name": str(r.get("name") or ""), "listing_pct": actual, "verdict": str(r.get("verdict") or "")})
        if actual is not None and gmp_d3 is not None:
            gmp_errors.append(abs(actual - gmp_d3))

    avg_gmp_err = round(sum(gmp_errors) / len(gmp_errors), 1) if gmp_errors else None
    avg_gain = round(sum(listing_gains) / len(listing_gains), 1) if listing_gains else None
    best_call = max(scored_calls, key=lambda x: x["listing_pct"], default=None)
    worst_call = min(scored_calls, key=lambda x: x["listing_pct"], default=None)

    suggestion = "Keep balanced QIB + GMP weights."
    if avg_gmp_err is not None and avg_gmp_err > 12.0:
        suggestion = f"GMP forecast drifted ±{avg_gmp_err}% — lean heavier on QIB velocity than raw GMP."
    elif apply_hit_rate is not None and apply_hit_rate >= 70.0:
        suggestion = f"Strong APPLY discipline ({apply_hit_rate}% hit rate) — current thresholds well calibrated."

    return {
        "generated_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
        "total_records": len(track_records or []),
        "total_evaluated": len(evaluated),
        "hits": hits,
        "hit_rate_pct": hit_rate,
        "apply_hit_rate_pct": apply_hit_rate,
        "skip_saved_count": skip_saved,
        "avg_gmp_error_pct": avg_gmp_err,
        "avg_listing_gain_pct": avg_gain,
        "best_call": best_call,
        "worst_call": worst_call,
        "calibration_note": suggestion,
    }
