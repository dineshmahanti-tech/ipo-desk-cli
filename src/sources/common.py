import logging
import random
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)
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


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
}

# Host-level HTTP circuit breaker: host -> unix timestamp until which requests are skipped
_HOST_COOLDOWN: Dict[str, float] = {}
_COOLDOWN_LOCK = threading.Lock()
DEFAULT_COOLDOWN_SECONDS = 6 * 3600

# Per-host concurrency cap prevents parallel scrapers from hammering one domain into 429/403 bans.
_HOST_SEMAPHORES: Dict[str, threading.Semaphore] = {}
_SEM_LOCK = threading.Lock()
MAX_CONCURRENT_PER_HOST = 2


def _host_semaphore(url: str) -> threading.Semaphore:
    host = _host_of(url) or "_default"
    with _SEM_LOCK:
        sem = _HOST_SEMAPHORES.get(host)
        if sem is None:
            sem = threading.Semaphore(MAX_CONCURRENT_PER_HOST)
            _HOST_SEMAPHORES[host] = sem
        return sem


def _host_of(url: str) -> str:
    return (urllib.parse.urlparse(url).netloc or "").lower()


def is_host_open(url: str, now_ts: Optional[float] = None) -> bool:
    """Return True if the host is currently tripped in the circuit breaker."""
    host = _host_of(url)
    if not host:
        return False
    cur = time.time() if now_ts is None else now_ts
    with _COOLDOWN_LOCK:
        until = _HOST_COOLDOWN.get(host, 0.0)
    return cur < until


def trip_host(url: str, cooldown_seconds: int = DEFAULT_COOLDOWN_SECONDS, now_ts: Optional[float] = None) -> None:
    """Trip the circuit breaker for a host for `cooldown_seconds` (thread-safe)."""
    host = _host_of(url)
    if host:
        cur = time.time() if now_ts is None else now_ts
        with _COOLDOWN_LOCK:
            _HOST_COOLDOWN[host] = cur + cooldown_seconds


def reset_circuit_breaker() -> None:
    """Clear all host circuit-breaker cooldowns (thread-safe)."""
    with _COOLDOWN_LOCK:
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
    last_403 = False
    last_404 = False
    sem = _host_semaphore(url)
    for attempt in range(retries + 1):
        last_403 = False
        last_404 = False
        try:
            req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
            with sem:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    if resp.status == 200:
                        return resp.read().decode("utf-8", errors="ignore"), None
                    last_err = f"HTTP {resp.status}"
                    if (resp.status == 429 or 500 <= resp.status < 600) and attempt < retries:
                        time.sleep(1.2 * (attempt + 1) + random.uniform(0.05, 0.35))
                        continue
        except Exception as exc:
            last_err = str(exc)
            if "403" in last_err:
                last_403 = True
                break
            elif "404" in last_err:
                last_404 = True
                break
            elif ("429" in last_err or "500" in last_err or "502" in last_err or "503" in last_err or "504" in last_err) and attempt < retries:
                time.sleep(1.2 * (attempt + 1) + random.uniform(0.05, 0.35))
                continue
            if attempt < retries:
                time.sleep(0.3 + random.uniform(0.05, 0.25))
    if last_403:
        cffi_text, cffi_err = _try_curl_cffi(url, timeout=timeout)
        if cffi_text:
            return cffi_text, None
        if cffi_err:
            last_err = f"{last_err} | {cffi_err}"
        trip_host(url)
    elif last_404:
        trip_host(url)
    logger.debug("fetch_url_text failed for %s: %s", url, last_err)
    return None, last_err
