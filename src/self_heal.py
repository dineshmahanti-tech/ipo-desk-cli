"""Self-healing scraper wrapper and compact docs/health.json diagnostic logger.

Never overwrites valid last-known-good values with empty payloads on 403/429/selector drift.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.rollback import atomic_write_json

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT_HEALTH_PATH = Path("docs/health.json")


def fetch_with_self_heal(
    source_name: str,
    primary_fn: Callable[[], Any],
    secondary_fn: Optional[Callable[[], Any]] = None,
    last_known_good: Any = None,
    is_empty: Optional[Callable[[Any], bool]] = None,
    backoff_seconds: float = 0.5,
    now_ist: Optional[datetime] = None,
) -> Tuple[Any, Dict[str, Any]]:
    """Execute primary source with 1 backoff retry, secondary fallback, and LKG preservation.

    Returns `(data, health_entry)`.
    """
    now_str = (now_ist or datetime.now(IST)).astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")
    empty_check = is_empty or (lambda x: x is None or x == [] or x == {})

    # Primary attempt + 1 backoff retry
    last_err = ""
    for attempt in range(2):
        try:
            data = primary_fn()
            if not empty_check(data):
                return data, {
                    "source": source_name,
                    "status": "ok",
                    "last_ok_at": now_str,
                    "fallback_used": False,
                    "stale_source": False,
                    "error": "",
                }
            last_err = "empty_payload"
        except Exception as exc:
            last_err = str(exc)[:140]
        if attempt == 0 and backoff_seconds > 0:
            time.sleep(backoff_seconds)

    # Secondary fallback source
    if secondary_fn is not None:
        try:
            sec_data = secondary_fn()
            if not empty_check(sec_data):
                return sec_data, {
                    "source": source_name,
                    "status": "fallback_ok",
                    "last_ok_at": now_str,
                    "fallback_used": True,
                    "stale_source": False,
                    "error": last_err,
                }
        except Exception as exc:
            last_err = f"{last_err} | secondary: {str(exc)[:100]}"

    # Preserve last-known-good rather than wiping with empty/null
    has_lkg = not empty_check(last_known_good)
    return last_known_good, {
        "source": source_name,
        "status": "stale_lkg" if has_lkg else "failed",
        "last_ok_at": "" if not has_lkg else "preserved_lkg",
        "fallback_used": bool(secondary_fn),
        "stale_source": True,
        "error": last_err or "unavailable",
    }


def evaluate_source_drift(
    entries: List[Dict[str, Any]],
    streak_map: Optional[Dict[str, int]] = None,
    auto_degrade_threshold: int = 3,
) -> List[Dict[str, Any]]:
    """Annotate health entries with consecutive-failure streaks and auto-degradation flags.

    Prevents noisy/drifting scrapers from silently poisoning Apply Scores.
    """
    streaks = streak_map or {}
    annotated: List[Dict[str, Any]] = []
    for e in entries:
        src = str(e.get("source") or "")
        st = str(e.get("status") or "")
        cur_streak = int(streaks.get(src) or 0)
        auto_degraded = bool(cur_streak >= auto_degrade_threshold or (e.get("stale_source") and st == "failed"))
        item = dict(e)
        item["stale_streak"] = cur_streak
        item["auto_degraded"] = auto_degraded
        annotated.append(item)
    return annotated


def write_health_log(entries: List[Dict[str, Any]], path: Path = DEFAULT_HEALTH_PATH, now_ist: Optional[datetime] = None) -> None:
    """Atomically persist compact diagnostic log to docs/health.json."""
    now_str = (now_ist or datetime.now(IST)).astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")
    payload = {
        "updated_at_ist": now_str,
        "sources": entries,
        "degraded_count": sum(1 for e in entries if e.get("stale_source") or e.get("fallback_used") or e.get("auto_degraded")),
        "auto_degraded_sources": [str(e.get("source") or "") for e in entries if e.get("auto_degraded")],
    }
    atomic_write_json(path, payload)
