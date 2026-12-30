import logging
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from bs4 import BeautifulSoup

from src.utils import parse_cr_number, parse_multiplier

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))

SOURCES = [
    "https://www.chittorgarh.com/report/ipo-subscription-status-live/21/",
    "https://www.investorgain.com/ipo/live-ipo-subscription/",
]

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def parse_subscription_html(html: str, source_url: str = "") -> List[Dict[str, Any]]:
    """
    Parse live IPO subscription table rows from Chittorgarh/InvestorGain HTML.
    Returns a normalized list of partial IPO dicts (name, is_sme, sub_qib, sub_nii,
    sub_retail, sub_total, issue_size_cr, close_date, source_url).
    """
    if not html or "<table" not in html.lower():
        return []

    soup = BeautifulSoup(html, "html.parser")
    parsed: List[Dict[str, Any]] = []

    for table in soup.find_all("table"):
        headers = [th.get_text(" ", strip=True).lower() for th in table.find_all("th")]
        if not headers:
            first_tr = table.find("tr")
            if first_tr:
                headers = [c.get_text(" ", strip=True).lower() for c in first_tr.find_all(["th", "td"])]
        header_blob = " ".join(headers)
        if not ("qib" in header_blob and ("nii" in header_blob or "hni" in header_blob) and "retail" in header_blob):
            continue

        def _find_col(keywords: List[str]) -> int:
            for idx, h in enumerate(headers):
                if any(kw in h for kw in keywords):
                    return idx
            return -1

        col_name = _find_col(["company", "ipo name", "name"])
        col_qib = _find_col(["qib"])
        col_nii = _find_col(["nii", "hni"])
        col_retail = _find_col(["retail", "rii"])
        col_total = _find_col(["total"])
        col_size = _find_col(["size", "cr"])
        col_close = _find_col(["close"])
        if col_name < 0:
            col_name = 0

        for tr in table.find_all("tr")[1:]:
            cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(cells) <= max(col_name, col_qib, col_nii, col_retail):
                continue
            raw_name = cells[col_name].strip()
            if not raw_name or raw_name.lower() in ("company", "total", "ipo"):
                continue

            is_sme = "sme" in raw_name.lower()
            sub_qib = parse_multiplier(cells[col_qib]) if col_qib >= 0 else 0.0
            sub_nii = parse_multiplier(cells[col_nii]) if col_nii >= 0 else 0.0
            sub_retail = parse_multiplier(cells[col_retail]) if col_retail >= 0 else 0.0
            sub_total_num = parse_multiplier(cells[col_total]) if col_total >= 0 and col_total < len(cells) else 0.0
            size_cr = parse_cr_number(cells[col_size]) if col_size >= 0 and col_size < len(cells) else 0.0
            close_date = cells[col_close] if col_close >= 0 and col_close < len(cells) else ""

            parsed.append({
                "name": raw_name,
                "is_sme": is_sme,
                "sub_qib": round(sub_qib, 2),
                "sub_nii": round(sub_nii, 2),
                "sub_retail": round(sub_retail, 2),
                "sub_total": f"{sub_total_num:.2f}x" if sub_total_num > 0 else "0.00x",
                "issue_size_cr": size_cr,
                "close_date": close_date,
                "source_url": source_url,
            })
        if parsed:
            break

    return parsed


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
