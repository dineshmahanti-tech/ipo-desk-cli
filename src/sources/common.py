import logging
import time
import urllib.request
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
}


def fetch_url_text(url: str, timeout: int = 8, retries: int = 1) -> Tuple[Optional[str], Optional[str]]:
    """
    Fetch URL body text with timeout and limited retries.
    Returns (body_text, error_message). Never raises.
    """
    last_err: Optional[str] = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    return resp.read().decode("utf-8", errors="ignore"), None
                last_err = f"HTTP {resp.status}"
        except Exception as exc:
            last_err = str(exc)
            if attempt < retries:
                time.sleep(0.4)
    logger.debug("fetch_url_text failed for %s: %s", url, last_err)
    return None, last_err
