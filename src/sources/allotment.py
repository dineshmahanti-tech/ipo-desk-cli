import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from src.lifecycle import parse_ist_date
from src.sources.common import fetch_url_text
from src.utils import normalize_ipo_name

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))

REGISTRAR_URLS = {
    "kfintech": "https://kosmic.kfintech.com/ipostatus/",
    "mufg": "https://in.mpms.mufg.com/Initial_Offer/public-issues.html",
    "bigshare": "https://www.bigshareonline.com/ipo_allotment.html",
    "skyline": "https://www.skylinerta.com/ipo.php",
    "maashitla": "https://maashitla.com/allotment-status/public-issues",
}


def detect_live_allotment_in_html(ipo_name: str, html: str) -> bool:
    """Return True if the registrar HTML visibly lists the normalized IPO name."""
    key = normalize_ipo_name(ipo_name)
    if not key or not html:
        return False
    tokens = [t for t in key.split() if len(t) >= 3]
    if not tokens:
        return False
    hay = html.lower()
    if len(tokens) == 1:
        return tokens[0] in hay
    return tokens[0] in hay and tokens[1] in hay


def check_allotment_statuses(
    ipos: List[Dict[str, Any]],
    now_ist: Optional[datetime] = None,
    timeout: int = 5,
) -> int:
    """
    On or after each IPO's allotment date, concurrently fetch unique registrar URLs
    and flip allotment_status to 'Live' when detected. Returns count flipped to Live.
    """
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    today = now.date()

    pending: List[tuple[Dict[str, Any], str]] = []
    unique_urls: List[str] = []
    seen_urls = set()

    for ipo in ipos:
        if ipo.get("allotment_status") == "Live":
            continue
        allot_dt = parse_ist_date(str(ipo.get("allotment_date") or ""), default_year=now.year, ref_month=now.month)
        if allot_dt is None or today < allot_dt.date():
            continue
        url = str(ipo.get("allotment_url") or "").strip()
        if not url.startswith(("http://", "https://")):
            continue
        pending.append((ipo, url))
        if url not in seen_urls:
            seen_urls.add(url)
            unique_urls.append(url)

    if not pending:
        return 0

    html_cache: Dict[str, str] = {}
    with ThreadPoolExecutor(max_workers=min(4, len(unique_urls))) as pool:
        futures = {u: pool.submit(fetch_url_text, u, timeout=timeout, retries=0) for u in unique_urls}
        for u, fut in futures.items():
            body, _ = fut.result()
            html_cache[u] = body or ""

    flipped = 0
    for ipo, url in pending:
        if detect_live_allotment_in_html(str(ipo.get("name") or ""), html_cache.get(url, "")):
            ipo["allotment_status"] = "Live"
            ipo["lifecycle_stage"] = "allotment_out"
            flipped += 1
            logger.info("Allotment detected LIVE for %s", ipo.get("name"))

    return flipped
