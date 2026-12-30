import logging
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from bs4 import BeautifulSoup

from src.sources.calendar import fetch_upcoming_calendar
from src.sources.gmp import fetch_live_gmp
from src.sources.subscriptions import (
    SUBSCRIPTION_SOURCES,
    parse_subscription_html as _parse_sub_html,
)
from src.utils import parse_cr_number, parse_multiplier

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))

SOURCES = list(SUBSCRIPTION_SOURCES)


def parse_subscription_html(html: str, source_url: str = "") -> List[Dict[str, Any]]:
    """Backward-compatible wrapper around src.sources.subscriptions.parse_subscription_html."""
    return _parse_sub_html(html, source_url=source_url)


def fetch_multi_source_bundle(timeout: int = 8, retries: int = 1) -> Dict[str, Any]:
    """
    Fetch subscriptions, reconciled GMP quotes, and upcoming IPO calendar rows
    across independent adapters with honest per-source health reporting.
    """
    now_ist = datetime.now(IST).strftime("%d %b %Y, %I:%M %p IST")
    sub_res = fetch_live_ipo_telemetry(timeout=timeout, retries=retries)
    gmp_res = fetch_live_gmp(timeout=timeout, retries=retries)
    cal_res = fetch_upcoming_calendar(timeout=timeout, retries=retries)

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

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


    # Existing parse_subscription_html body replaced by delegated wrapper above.


def fetch_live_ipo_telemetry(timeout: int = 8, retries: int = 1) -> Dict[str, Any]:
    """
    Fetch and parse live IPO subscription telemetry with timeout, retries,
    User-Agent headers, and honest provenance reporting:
      - 'ok'      : HTTP 200 and >= 1 IPO row parsed
      - 'partial' : HTTP 200 reached but 0 parseable IPO rows (or gateway layout changed)
      - 'failed'  : All external sources timed out or errored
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
        for attempt in range(retries + 1):
            try:
                req = urllib.request.Request(src, headers=_HEADERS)
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    if resp.status == 200:
                        any_http_ok = True
                        html = resp.read().decode("utf-8", errors="ignore")
                        parsed_ipos = parse_subscription_html(html, source_url=src)
                        if parsed_ipos:
                            result["source_url"] = src
                            result["fetch_status"] = "ok"
                            result["status"] = "live"
                            result["ipos"] = parsed_ipos
                            result["error_message"] = None
                            return result
                        errors.append(f"{src}: HTTP 200 but 0 parseable IPO table rows")
                        break
            except Exception as exc:
                errors.append(f"{src} (attempt {attempt + 1}): {exc}")
                if attempt < retries:
                    time.sleep(0.5)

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
        if not isinstance(ipo, dict) or "name" not in ipo:
            return False
    return True
