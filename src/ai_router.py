"""Tiny zero-bloat free multi-provider LLM router with deterministic fallback."""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.ai_analyst import (
    _call_gemini,
    _call_openai_compat,
    _call_with_retry,
    _discover_gemini_models,
    _extract_http_code,
    _extract_json,
    _load_ai_rules,
    _sanitize_error,
)

logger = logging.getLogger(__name__)

# Short-lived provider cooldown so repeated 429s fail over immediately instead of stalling every IPO.
_PROVIDER_COOLDOWN: Dict[str, float] = {}
_PROVIDER_LOCK = threading.Lock()
DEFAULT_PROVIDER_COOLDOWN_S = 120.0


def is_provider_cooled_down(provider: str, now_ts: Optional[float] = None) -> bool:
    cur = time.time() if now_ts is None else now_ts
    with _PROVIDER_LOCK:
        return cur < _PROVIDER_COOLDOWN.get(provider, 0.0)


def trip_provider(provider: str, cooldown_seconds: float = DEFAULT_PROVIDER_COOLDOWN_S, now_ts: Optional[float] = None) -> None:
    cur = time.time() if now_ts is None else now_ts
    with _PROVIDER_LOCK:
        _PROVIDER_COOLDOWN[provider] = cur + cooldown_seconds


def reset_provider_cooldowns() -> None:
    with _PROVIDER_LOCK:
        _PROVIDER_COOLDOWN.clear()


def enrich_batch_parallel(
    items: List[Any],
    worker_fn: Callable[[Any], Any],
    max_workers: int = 2,
) -> List[Any]:
    """Run fault-isolated bounded parallel enrichment; one failing IPO never cancels siblings."""
    if not items:
        return []
    workers = max(1, min(max_workers, len(items)))
    results: List[Any] = [None] * len(items)

    def _safe_run(pair: Tuple[int, Any]) -> Tuple[int, Any]:
        idx, item = pair
        try:
            return idx, worker_fn(item)
        except Exception as exc:
            logger.debug("Parallel enrichment item %d failed: %s", idx, exc)
            return idx, None

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for idx, res in pool.map(_safe_run, enumerate(items)):
            results[idx] = res
    return results

_PII_PATTERNS = (
    re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),  # Indian PAN format
    re.compile(r"\b[6-9]\d{9}\b"),  # Indian mobile number
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),  # email
)


def scrub_pii(text: str) -> str:
    """Ensure personal data (PAN, phone, email) is never sent to free-tier LLMs."""
    out = str(text or "")
    for pat in _PII_PATTERNS:
        out = pat.sub("[REDACTED]", out)
    return out


def _call_cloudflare_ai(
    prompt: str,
    account_id: str,
    api_token: str,
    model: str = "@cf/meta/llama-3.1-8b-instruct",
    timeout: int = 15,
) -> Dict[str, Any]:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    payload = {"messages": [{"role": "user", "content": prompt}], "temperature": 0.2}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_token}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    text = str((raw.get("result") or {}).get("response") or "")
    parsed = _extract_json(text)
    if not parsed:
        raise ValueError("Cloudflare Workers AI returned non-JSON content")
    return parsed


def _build_provider_chain(
    prompt: str,
    meta: Dict[str, Any],
    ai_cfg: Dict[str, Any],
    timeout: int,
) -> List[Tuple[str, str, Callable[[], Dict[str, Any]]]]:
    """
    Build ordered free-tier provider chain:
      1. Google Gemini (dynamically discovered / preferred model first)
      2. Groq Free (GROQ_API_KEY)
      3. OpenRouter :free (OPENROUTER_API_KEY)
      4. Cloudflare Workers AI (CF_ACCOUNT_ID + CF_API_TOKEN)
    """
    chain: List[Tuple[str, str, Callable[[], Dict[str, Any]]]] = []
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    cf_account = os.getenv("CF_ACCOUNT_ID", "").strip()
    cf_token = os.getenv("CF_API_TOKEN", "").strip()

    if gemini_key:
        models = _discover_gemini_models(gemini_key, meta=meta, cfg=ai_cfg)
        for entry in models[:2]:
            mdl = str(entry.get("model") if isinstance(entry, dict) else entry).strip()
            ver = str(entry.get("api_version") if isinstance(entry, dict) else "v1beta").strip()
            if mdl:
                chain.append((
                    "gemini",
                    mdl,
                    lambda m=mdl, v=ver: _call_gemini(prompt, gemini_key, timeout=timeout, model=m, api_version=v),
                ))

    if groq_key:
        groq_model = os.getenv("GROQ_MODEL", "").strip() or str(ai_cfg.get("openai_compat_default_model") or "llama-3.3-70b-versatile")
        chain.append((
            "groq",
            groq_model,
            lambda m=groq_model: _call_openai_compat(
                prompt, "https://api.groq.com/openai/v1", groq_key, m, timeout=timeout, provider_label="Groq"
            ),
        ))

    if openrouter_key:
        or_model = os.getenv("OPENROUTER_MODEL", "").strip() or str(ai_cfg.get("openrouter_default_model") or "google/gemma-3-27b-it:free")
        chain.append((
            "openrouter",
            or_model,
            lambda m=or_model: _call_openai_compat(
                prompt, "https://openrouter.ai/api/v1", openrouter_key, m, timeout=timeout, provider_label="OpenRouter"
            ),
        ))

    if cf_account and cf_token:
        cf_model = os.getenv("CF_AI_MODEL", "").strip() or "@cf/meta/llama-3.1-8b-instruct"
        chain.append((
            "cloudflare_ai",
            cf_model,
            lambda m=cf_model: _call_cloudflare_ai(prompt, cf_account, cf_token, model=m, timeout=timeout),
        ))

    return chain


def route_llm_json(
    prompt: str,
    meta: Dict[str, Any],
    deterministic_fallback: Optional[Dict[str, Any]] = None,
    max_retries: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Execute a JSON prompt across free-tier providers with automatic failover,
    retry+backoff on 429/5xx, fast-skip on 404, and deterministic fallback.
    """
    ai_cfg = _load_ai_rules()
    timeout = int(ai_cfg.get("request_timeout_seconds") or 15)
    retries = int(ai_cfg.get("max_retries") if max_retries is None else max_retries)
    base_delay = float(ai_cfg.get("retry_base_delay_seconds") or 1.0)
    safe_prompt = scrub_pii(prompt)

    chain = _build_provider_chain(safe_prompt, meta=meta, ai_cfg=ai_cfg, timeout=timeout)
    errors: List[str] = []

    for idx, (provider, model, fn) in enumerate(chain):
        if is_provider_cooled_down(provider):
            errors.append(f"{provider}:{model} [cooldown_skip]")
            continue
        try:
            data = _call_with_retry(fn, max_retries=retries, base_delay=base_delay)
            return {
                "ai_status": "ok" if (idx == 0 and not errors) else "degraded",
                "provider_used": provider,
                "model_used": model,
                "data": data,
                "error_notes": " | ".join(errors),
            }
        except Exception as exc:
            code = _extract_http_code(exc)
            if code == 429:
                trip_provider(provider)
            tag = f"HTTP {code}" if code else type(exc).__name__
            clean = _sanitize_error(exc)
            logger.debug("Router provider %s:%s failed (%s): %s", provider, model, tag, clean)
            errors.append(f"{provider}:{model} [{tag}]: {clean}")

    return {
        "ai_status": "fallback_deterministic",
        "provider_used": "deterministic",
        "model_used": "rules",
        "data": deterministic_fallback or {},
        "error_notes": " | ".join(errors) if errors else "no_provider_configured",
    }
