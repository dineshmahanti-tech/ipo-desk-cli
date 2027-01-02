"""Emit compact, structured IST step events for repository maintenance scripts."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from time import perf_counter
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    IST = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")

VALID_STATUSES = {"START", "OK", "SKIP", "FAIL"}


def log_step(status: str, name: str, **fields: Any) -> None:
    """Print one timestamped event without including source payloads by default."""
    if status not in VALID_STATUSES:
        raise ValueError(f"Unsupported step status: {status}")
    event: Dict[str, Any] = {
        "timestamp_ist": datetime.now(IST).isoformat(timespec="seconds"),
        "status": f"[{status}]",
        "step": name,
        "fields": fields,
    }
    print(json.dumps(event, ensure_ascii=True, separators=(",", ":")), flush=True)


def start_step(name: str, **fields: Any) -> float:
    """Log a step start and return its monotonic timer for finish_step."""
    started_at = perf_counter()
    log_step("START", name, **fields)
    return started_at


def finish_step(name: str, status: str, started_at: Optional[float] = None, **fields: Any) -> None:
    """Log a step result and elapsed milliseconds when a start timer is supplied."""
    if started_at is not None:
        fields["duration_ms"] = round((perf_counter() - started_at) * 1000, 2)
    log_step(status, name, **fields)
