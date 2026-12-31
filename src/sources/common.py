import logging
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

RULES_PATH = Path(__file__).resolve().parent.parent.parent / "rules.yaml"


def load_source_urls(key: str, default: List[str]) -> List[str]:
    """Load source URL list from rules.yaml (`sources.<key>`), falling back to `default`."""
    try:
        import yaml  # type: ignore

        if RULES_PATH.exists():
            raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8")) or {}
            vals = (raw.get("sources") or {}).get(key)
            if isinstance(vals, list) and vals:
                cleaned = [str(u).strip() for u in vals if str(u).strip()]
                if cleaned:
                    return cleaned
    except Exception as exc:
        logger.debug("Could not load sources.%s from rules.yaml: %s", key, exc)
    return list(default)

logger = logging.getLogger(__name__)

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
}

# Host-level HTTP circuit breaker: host -> unix timestamp until which requests are skipped
_HOST_COOLDOWN: Dict[str, float] = {}
DEFAULT_COOLDOWN_SECONDS = 6 * 3600


def _host_of(url: str) -> str:
    return (urllib.parse.urlparse(url).netloc or "").lower()


def is_host_open(url: str, now_ts: Optional[float] = None) -> bool:
    """Return True if the host is currently tripped in the circuit breaker."""
    host = _host_of(url)
    if not host:
        return False
    until = _HOST_COOLDOWN.get(host, 0.0)
    cur = time.time() if now_ts is None else now_ts
    return cur < until


def trip_host(url: str, cooldown_seconds: int = DEFAULT_COOLDOWN_SECONDS, now_ts: Optional[float] = None) -> None:
    host = _host_of(url)
    if host:
        cur = time.time() if now_ts is None else now_ts
        _HOST_COOLDOWN[host] = cur + cooldown_seconds


def reset_circuit_breaker() -> None:
    _HOST_COOLDOWN.clear()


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
    Fetch URL body text with timeout, limited retries, and host circuit breaker on 403/404.
    Automatically tries optional curl_cffi TLS impersonation if urllib gets 403.
    Returns (body_text, error_message). Never raises.
    """
    if is_host_open(url):
        return None, f"circuit_open:{_host_of(url)}"

    last_err: Optional[str] = None
    got_403 = False
    got_404 = False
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
            if "404" in last_err:
                got_404 = True
                break
            if attempt < retries:
                time.sleep(0.4)
    if got_403:
        cffi_text, cffi_err = _try_curl_cffi(url, timeout=timeout)
        if cffi_text:
            return cffi_text, None
        if cffi_err:
            last_err = f"{last_err} | {cffi_err}"
        trip_host(url)
    elif got_404:
        trip_host(url)
    logger.debug("fetch_url_text failed for %s: %s", url, last_err)
    return None, last_err
