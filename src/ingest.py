import logging
import urllib.request  # Retained as patch target for tests/test_ingest.py
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from src.sources.calendar import fetch_upcoming_calendar
from src.sources.common import fetch_url_text
from src.sources.gmp import fetch_live_gmp
from src.sources.subscriptions import (
    SUBSCRIPTION_SOURCES,
    parse_subscription_html as _parse_sub_html,
)

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))

SOURCES = list(SUBSCRIPTION_SOURCES)


def parse_subscription_html(html: str, source_url: str = "") -> List[Dict[str, Any]]:
    """Backward-compatible wrapper around src.sources.subscriptions.parse_subscription_html."""
    return _parse_sub_html(html, source_url=source_url)


def fetch_multi_source_bundle(timeout: int = 8, retries: int = 1) -> Dict[str, Any]:
    """
    Concurrently fetch subscriptions, reconciled GMP quotes, and upcoming IPO calendar rows
    across independent adapters with honest per-source health reporting.
    """
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_sub = pool.submit(fetch_live_ipo_telemetry, timeout=timeout, retries=retries)
        f_gmp = pool.submit(fetch_live_gmp, timeout=timeout, retries=retries)
        f_cal = pool.submit(fetch_upcoming_calendar, timeout=timeout, retries=retries)
        sub_res = f_sub.result()
        gmp_res = f_gmp.result()
        cal_res = f_cal.result()

    return {
        "last_updated_ist": now_ist,
        "status": sub_res["status"],
        "fetch_status": sub_res["fetch_status"],
        "source_url": sub_res["source_url"],
        "error_message": sub_res.get("error_message"),
        "ipos": sub_res.get("ipos", []),
        "gmp_map": gmp_res.get("gmp_map", {}),
        "calendar_ipos": cal_res.get("ipos", []),
        "sources_health": {
            "subscriptions": {"status": sub_res["fetch_status"], "count": len(sub_res.get("ipos", []))},
            "gmp": {"status": gmp_res["status"], "count": len(gmp_res.get("gmp_map", {})), "details": gmp_res.get("sources", [])},
            "calendar": {"status": cal_res["status"], "count": len(cal_res.get("ipos", [])), "details": cal_res.get("sources", [])},
        },
    }


def fetch_live_ipo_telemetry(timeout: int = 8, retries: int = 1) -> Dict[str, Any]:
    """
    Fetch and parse live IPO subscription telemetry using shared `fetch_url_text()`
    (circuit breaker + optional curl_cffi 403 fallback) and honest provenance reporting.
    """
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    result: Dict[str, Any] = {
        "last_updated_ist": now_ist,
        "status": "live",
        "fetch_status": "failed",
        "source_url": SOURCES[0],
        "error_message": None,
        "ipos": [],
    }

    any_http_ok = False
    errors: List[str] = []

    for src in SOURCES:
        html, err = fetch_url_text(src, timeout=timeout, retries=retries)
        if html is None:
            errors.append(f"{src}: {err or 'fetch failed'}")
            continue
        any_http_ok = True
        parsed_ipos = parse_subscription_html(html, source_url=src)
        if parsed_ipos:
            result["source_url"] = src
            result["fetch_status"] = "ok"
            result["status"] = "live"
            result["ipos"] = parsed_ipos
            result["error_message"] = None
            return result
        errors.append(f"{src}: HTTP 200 but 0 parseable IPO table rows")

    if any_http_ok:
        result["fetch_status"] = "partial"
        result["status"] = "live"
        result["error_message"] = (
            "Source responded without parseable live subscription tables; "
            "keeping persisted data with refreshed sentiment & scoring."
        )
    else:
        result["fetch_status"] = "failed"
        result["status"] = "stale"
        result["error_message"] = (
            "All live IPO gateways failed or timed out; "
            "serving last-known-good persisted data."
        )
    if errors:
        logger.warning("Telemetry fetch issues: %s", " | ".join(errors[:3]))

    return result


def validate_dashboard_schema(data: Dict[str, Any]) -> bool:
    """Validate dashboard payload schema contracts."""
    if not isinstance(data, dict):
        return False
    if "ipos" not in data or not isinstance(data["ipos"], list):
        return False
    for ipo in data["ipos"]:
        if not isinstance(ipo, dict) or not isinstance(ipo.get("name"), str) or not ipo["name"].strip():
            return False
    return True
