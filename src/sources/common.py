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


def _try_curl_cffi(url: str, timeout: int = 8) -> Tuple[Optional[str], Optional[str]]:
    """Optional TLS-impersonation HTTP fallback using curl_cffi (if installed)."""
    try:
        from curl_cffi import requests as cffi_requests  # type: ignore
    except ImportError:
        return None, None
    try:
        resp = cffi_requests.get(url, impersonate="chrome", timeout=timeout)
        if resp.status_code == 200:
            return resp.text, None
        return None, f"curl_cffi HTTP {resp.status_code}"
    except Exception as exc:
        return None, f"curl_cffi: {exc}"


def fetch_url_text(url: str, timeout: int = 8, retries: int = 1) -> Tuple[Optional[str], Optional[str]]:
    """
    Fetch URL body text with timeout and limited retries.
    Automatically tries optional curl_cffi TLS impersonation if urllib gets 403.
    Returns (body_text, error_message). Never raises.
    """
    last_err: Optional[str] = None
    got_403 = False
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    return resp.read().decode("utf-8", errors="ignore"), None
                last_err = f"HTTP {resp.status}"
        except Exception as exc:
            last_err = str(exc)
            if "403" in last_err:
                got_403 = True
            if attempt < retries:
                time.sleep(0.4)
    if got_403:
        cffi_text, cffi_err = _try_curl_cffi(url, timeout=timeout)
        if cffi_text:
            return cffi_text, None
        if cffi_err:
            last_err = f"{last_err} | {cffi_err}"
    logger.debug("fetch_url_text failed for %s: %s", url, last_err)
    return None, last_err
