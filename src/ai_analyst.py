import hashlib
import json
import logging
import os
import random
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))

RULES_PATH = Path(__file__).resolve().parent.parent / "rules.yaml"


def _load_ai_rules() -> Dict[str, Any]:
    """Load AI configuration from rules.yaml with safe structural defaults (no retired model names)."""
    defaults: Dict[str, Any] = {
        "api_versions": ["v1beta", "v1"],
        "model_cache_ttl_seconds": 86400,
        "preferred_model_patterns": ["flash", "pro"],
        "excluded_model_patterns": ["tts", "image", "thinking", "embedding", "imagen", "veo", "aqa"],
        "max_discovered_models": 6,
        "request_timeout_seconds": 15,
        "max_retries": 2,
        "retry_base_delay_seconds": 1.0,
        "interval_minutes": 30,
        "openai_compat_default_model": "llama-3.3-70b-versatile",
        "openrouter_default_model": "google/gemma-3-27b-it:free",
    }
    try:
        import yaml  # type: ignore

        if RULES_PATH.exists():
            raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8")) or {}
            ai_cfg = raw.get("ai")
            if isinstance(ai_cfg, dict):
                defaults.update({k: v for k, v in ai_cfg.items() if v is not None})
    except Exception as exc:
        logger.debug("Could not load ai config from rules.yaml: %s", exc)
    return defaults


def _sanitize_error(err: Any, max_len: int = 160) -> str:
    """Strip any potential API keys/tokens from error messages before logging or persisting."""
    text = str(err or "")
    text = re.sub(r"(key|token|bearer|secret|password)\s*[=:]\s*[A-Za-z0-9._\-]+", r"\1=***", text, flags=re.I)
    text = re.sub(r"AIza[0-9A-Za-z\-_]{10,}", "AIza***", text)
    text = re.sub(r"gsk_[0-9A-Za-z\-_]{10,}", "gsk_***", text)
    text = re.sub(r"sk-[0-9A-Za-z\-_]{10,}", "sk-***", text)
    return text.strip()[:max_len]


def _extract_http_code(exc: Exception) -> Optional[int]:
    if isinstance(exc, urllib.error.HTTPError):
        return int(exc.code)
    m = re.search(r"HTTP Error (\d{3})", str(exc))
    return int(m.group(1)) if m else None


def compute_ipos_fingerprint(ipos: List[Dict[str, Any]]) -> str:
    """Compute a short deterministic hash of key IPO numbers to avoid redundant AI calls."""
    payload = [
        {
            "n": i.get("name"),
            "q": round(float(i.get("sub_qib") or 0.0), 1),
            "r": round(float(i.get("sub_retail") or 0.0), 1),
            "g": round(float(i.get("gmp_pct") or 0.0), 1),
            "v": i.get("verdict"),
            "s": i.get("score_num"),
        }
        for i in sorted(ipos, key=lambda x: str(x.get("name") or ""))
    ]
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def check_ai_hallucination(ai_text: str, ipo: Dict[str, Any]) -> bool:
    """
    Lightweight numeric groundedness check: flags True (verified) unless the AI text
    mentions a suspiciously large percentage (>= 10%) that matches none of the IPO's known numbers.
    """
    if not ai_text:
        return True
    known = {
        round(float(ipo.get("gmp_pct") or 0.0), 1),
        round(float(ipo.get("fresh_pct") or 0.0), 1),
        round(float(ipo.get("ofs_pct") or 0.0), 1),
        round(float(ipo.get("sub_qib") or 0.0), 1),
        round(float(ipo.get("sub_nii") or 0.0), 1),
        round(float(ipo.get("sub_retail") or 0.0), 1),
        5.0, 20.0, 50.0, 100.0,
    }
    cited_pcts = [float(m) for m in re.findall(r"(\d+(?:\.\d+)?)\s*%", ai_text)]
    for pct in cited_pcts:
        if pct >= 10.0 and not any(abs(pct - k) <= 1.5 for k in known):
            return False
    return True


def should_run_ai(
    meta: Dict[str, Any],
    now_ist: Optional[datetime] = None,
    interval_minutes: int = 30,
) -> bool:
    """Return True if at least `interval_minutes` have elapsed since the last AI run."""
    last_iso = meta.get("ai_last_run_iso") or meta.get("last_ai_success_iso")
    if not last_iso:
        return True
    try:
        last_dt = datetime.fromisoformat(str(last_iso))
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=IST)
        now = (now_ist or datetime.now(IST)).astimezone(IST)
        return (now - last_dt) >= timedelta(minutes=interval_minutes)
    except ValueError:
        return True


def _build_prompt(ipos: List[Dict[str, Any]]) -> str:
    compact = []
    for i in ipos:
        compact.append({
            "name": i.get("name"),
            "board": "SME" if i.get("is_sme") else "Mainboard",
            "issue_size_cr": i.get("issue_size_cr"),
            "fresh_pct": i.get("fresh_pct"),
            "ofs_pct": i.get("ofs_pct"),
            "lot_cost_num": i.get("lot_cost_num"),
            "max_day1_move": i.get("max_day1_move"),
            "sub_qib": i.get("sub_qib"),
            "sub_nii": i.get("sub_nii"),
            "sub_retail": i.get("sub_retail"),
            "gmp_pct": i.get("gmp_pct"),
            "score_num": i.get("score_num"),
            "verdict": i.get("verdict"),
            "ev_per_pan": i.get("ev_per_pan"),
            "red_flags": i.get("red_flags", []),
            "crowd_mood": i.get("crowd_mood"),
        })
    return (
        "You are a 3-person Indian IPO Research Committee (Bull Analyst, Forensic Bear, Execution Judge). "
        "Analyze ONLY the verified JSON below. Do NOT invent or change any price, lot size, board type, "
        "subscription, GMP, or date. Respond strictly with valid JSON matching this shape:\n"
        '{"top_pick": "<IPO name or None>", "insights": [{"name": "<exact IPO name>", '
        '"ai_bull_case": "<1 crisp sentence: strongest catalyst>", '
        '"ai_bear_case": "<1 crisp sentence: biggest risk/trap>", '
        '"ai_judge_verdict": "<Apply|Watch till 4 PM|Mandate Only|Skip>", '
        '"ai_summary": "<max 2 crisp sentences comparing risk/reward>", '
        '"ai_risk_flags": ["<short risk>"], '
        '"ai_exit_plan": "<1 short listing-day plan>", '
        '"ai_confidence": "high|medium|low"}]}\n\n'
        f"IPOs:\n{json.dumps(compact, ensure_ascii=False)}"
    )


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            try:
                obj = json.loads(cleaned[start:end + 1])
                return obj if isinstance(obj, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def _configured_gemini_api_versions(cfg: Dict[str, Any]) -> List[str]:
    env_ver = os.getenv("GEMINI_API_VERSION", "").strip()
    if env_ver:
        return [env_ver]
    vers = cfg.get("api_versions") or ["v1beta", "v1"]
    return [str(v).strip() for v in vers if str(v).strip()] or ["v1beta", "v1"]


def _configured_gemini_override_models() -> List[str]:
    raw = os.getenv("GEMINI_MODELS_OVERRIDE", "").strip()
    if not raw:
        return []
    return [m.strip() for m in raw.split(",") if m.strip()]


def _extract_version_tuple(name: str) -> Tuple[int, int]:
    """Extract numeric (major, minor) version from model IDs so newer models rank higher."""
    m = re.search(r"(\d+)(?:\.(\d+))?", name)
    if not m:
        return (0, 0)
    return (int(m.group(1)), int(m.group(2) or 0))


def _rank_model(name: str, preferred: List[str], excluded: List[str]) -> Tuple[int, int, int, int, int, str]:
    nl = name.lower()
    is_excl = 1 if any(p.lower() in nl for p in excluded) else 0
    is_preview = 1 if any(k in nl for k in ("exp", "preview")) else 0
    pref_idx = len(preferred)
    for idx, pat in enumerate(preferred):
        if pat.lower() in nl:
            pref_idx = idx
            break
    maj, mn = _extract_version_tuple(nl)
    return (is_excl, is_preview, pref_idx, -maj, -mn, name)


QUARANTINE_TTL_SECONDS = 7 * 86400


def _get_active_quarantine(meta: Optional[Dict[str, Any]], now_ist: datetime) -> Dict[str, str]:
    """Return active (non-expired) 404-quarantined model names -> ISO timestamp."""
    if meta is None or not isinstance(meta.get("ai_model_quarantine"), dict):
        return {}
    active: Dict[str, str] = {}
    for mdl, ts_iso in meta["ai_model_quarantine"].items():
        try:
            qdt = datetime.fromisoformat(str(ts_iso))
            if qdt.tzinfo is None:
                qdt = qdt.replace(tzinfo=IST)
            if (now_ist - qdt).total_seconds() < QUARANTINE_TTL_SECONDS:
                active[str(mdl)] = str(ts_iso)
        except ValueError:
            continue
    meta["ai_model_quarantine"] = active
    return active


def _quarantine_model(meta: Optional[Dict[str, Any]], model_name: str, now_ist: datetime) -> None:
    if meta is None or not model_name:
        return
    active = _get_active_quarantine(meta, now_ist)
    active[model_name] = now_ist.isoformat()
    meta["ai_model_quarantine"] = active


def _discover_gemini_models(
    api_key: str,
    meta: Optional[Dict[str, Any]] = None,
    now_ist: Optional[datetime] = None,
    timeout: int = 8,
    cfg: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    """
    Dynamically discover Gemini models supporting `generateContent` via ListModels
    across configured API versions (e.g., v1beta, v1) with a 24h TTL cache stored in meta.
    Returns a list of {"model": <name>, "api_version": <v1beta|v1>} entries.
    No hardcoded deprecated model names are embedded in runtime code.
    """
    ai_cfg = cfg or _load_ai_rules()
    override = _configured_gemini_override_models()
    versions = _configured_gemini_api_versions(ai_cfg)
    if override:
        return [{"model": m, "api_version": versions[0]} for m in override]

    now = (now_ist or datetime.now(IST)).astimezone(IST)
    quarantined = _get_active_quarantine(meta, now)
    ttl_seconds = int(ai_cfg.get("model_cache_ttl_seconds") or 86400)
    if meta is not None:
        cache = meta.get("ai_model_cache")
        if isinstance(cache, dict) and cache.get("models") and cache.get("fetched_at_iso"):
            try:
                fetched_dt = datetime.fromisoformat(str(cache["fetched_at_iso"]))
                if fetched_dt.tzinfo is None:
                    fetched_dt = fetched_dt.replace(tzinfo=IST)
                if (now - fetched_dt).total_seconds() < ttl_seconds:
                    cached = [
                        {"model": str(x["model"]), "api_version": str(x.get("api_version") or versions[0])}
                        for x in cache["models"]
                        if isinstance(x, dict) and x.get("model") and str(x["model"]) not in quarantined
                    ]
                    if cached:
                        return cached
            except (ValueError, TypeError):
                pass

    preferred = [str(p) for p in (ai_cfg.get("preferred_model_patterns") or ["flash", "pro"])]
    excluded = [str(p) for p in (ai_cfg.get("excluded_model_patterns") or [])]
    max_models = int(ai_cfg.get("max_discovered_models") or 6)

    discovered: List[Dict[str, str]] = []
    seen_models = set()

    for ver in versions:
        url = f"https://generativelanguage.googleapis.com/{ver}/models"
        req = urllib.request.Request(url, headers={"x-goog-api-key": api_key})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            for m in raw.get("models") or []:
                methods = m.get("supportedGenerationMethods") or []
                if "generateContent" not in methods:
                    continue
                name = str(m.get("name") or "").strip()
                if name.startswith("models/"):
                    name = name[len("models/"):]
                if not name or "gemini" not in name.lower():
                    continue
                if any(ex.lower() in name.lower() for ex in excluded):
                    continue
                if name in seen_models or name in quarantined:
                    continue
                seen_models.add(name)
                discovered.append({"model": name, "api_version": ver})
        except Exception as exc:
            logger.debug("Gemini ListModels (%s) discovery failed: %s", ver, _sanitize_error(exc))

    discovered.sort(key=lambda item: _rank_model(item["model"], preferred, excluded))
    result = discovered[:max_models]

    if meta is not None and result:
        meta["ai_model_cache"] = {
            "fetched_at_iso": now.isoformat(),
            "fetched_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
            "ttl_seconds": ttl_seconds,
            "models": result,
        }
    return result


def _call_with_retry(
    fn: Callable[[], Dict[str, Any]],
    max_retries: int = 2,
    base_delay: float = 1.0,
) -> Dict[str, Any]:
    """
    Execute a provider call with exponential backoff + jitter on 429/5xx.
    Immediately re-raises 404/retired or non-retryable client errors so failover skips fast.
    """
    attempt = 0
    while True:
        try:
            return fn()
        except Exception as exc:
            code = _extract_http_code(exc)
            if code in (400, 401, 403, 404, 410):
                raise
            retryable = code in (429, 500, 502, 503, 504) or isinstance(exc, (TimeoutError, urllib.error.URLError))
            if not retryable or attempt >= max_retries:
                raise
            delay = base_delay * (2 ** attempt) + random.uniform(0.05, 0.35)
            time.sleep(delay)
            attempt += 1


def _call_gemini(
    prompt: str,
    api_key: str,
    timeout: int = 15,
    model: str = "",
    api_version: str = "v1beta",
) -> Dict[str, Any]:
    if not model:
        raise ValueError("Gemini model name is required")
    url = f"https://generativelanguage.googleapis.com/{api_version}/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    text = raw["candidates"][0]["content"]["parts"][0]["text"]
    parsed = _extract_json(text)
    if not parsed:
        raise ValueError(f"{model} returned non-JSON content")
    return parsed


def _call_openai_compat(
    prompt: str,
    base_url: str,
    api_key: str,
    model: str,
    timeout: int = 15,
    provider_label: str = "openai-compat",
) -> Dict[str, Any]:
    """Generic adapter for Groq, OpenRouter, OpenAI-compatible APIs, or local Ollama."""
    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = f"{url}/chat/completions"
    payload: Dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
    }
    if "groq.com" in url or "api.openai.com" in url:
        payload["response_format"] = {"type": "json_object"}
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    text = raw["choices"][0]["message"]["content"]
    parsed = _extract_json(text)
    if not parsed:
        raise ValueError(f"{provider_label} returned non-JSON content")
    return parsed


def _call_groq(prompt: str, api_key: str, timeout: int = 15, model: str = "llama-3.3-70b-versatile") -> Dict[str, Any]:
    return _call_openai_compat(
        prompt=prompt,
        base_url="https://api.groq.com/openai/v1",
        api_key=api_key,
        model=model,
        timeout=timeout,
        provider_label="Groq",
    )


def _normalize_insights(
    result: Dict[str, Any],
    ipos: List[Dict[str, Any]],
    provider_name: str,
    now_ist_str: str,
) -> Dict[str, Dict[str, Any]]:
    insights_map: Dict[str, Dict[str, Any]] = {}
    ipo_by_name = {str(x.get("name") or "").strip().lower(): x for x in ipos}
    for item in result.get("insights") or []:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        nm_key = str(item["name"]).strip().lower()
        combined_text = " ".join([
            str(item.get("ai_summary") or ""),
            str(item.get("ai_bull_case") or ""),
            str(item.get("ai_bear_case") or ""),
        ])
        is_verified = check_ai_hallucination(combined_text, ipo_by_name.get(nm_key, {}))
        insights_map[nm_key] = {
            "ai_bull_case": str(item.get("ai_bull_case") or "").strip(),
            "ai_bear_case": str(item.get("ai_bear_case") or "").strip(),
            "ai_judge_verdict": str(item.get("ai_judge_verdict") or "").strip(),
            "ai_summary": str(item.get("ai_summary") or "").strip(),
            "ai_risk_flags": [str(f) for f in (item.get("ai_risk_flags") or [])][:4],
            "ai_exit_plan": str(item.get("ai_exit_plan") or "").strip(),
            "ai_confidence": str(item.get("ai_confidence") or "medium").lower(),
            "ai_verified": is_verified,
            "ai_provider": provider_name,
            "ai_updated_at_ist": now_ist_str,
        }
    return insights_map


def run_ai_analysis(
    ipos: List[Dict[str, Any]],
    meta: Dict[str, Any],
    now_ist: Optional[datetime] = None,
    interval_minutes: Optional[int] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Run dynamic multi-provider AI analysis with 24h cached Gemini discovery,
    retry/jitter on 429/5xx, fast skip on 404/retired, and OpenAI-compatible
    failover (OpenRouter / Groq / Ollama). NEVER mutates numeric IPO fields.
    Always records attempt telemetry so health UI never stalls on misleading "Never".
    """
    from src.sources.reviews import EMPTY_REVIEWS_MESSAGE

    ai_cfg = _load_ai_rules()
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    now_iso = now.isoformat()
    now_str = now.strftime("%d %b %Y, %I:%M %p IST")
    cooldown = int(interval_minutes if interval_minutes is not None else ai_cfg.get("interval_minutes") or 30)
    timeout = int(ai_cfg.get("request_timeout_seconds") or 15)
    max_retries = int(ai_cfg.get("max_retries") or 2)
    base_delay = float(ai_cfg.get("retry_base_delay_seconds") or 1.0)

    if not ipos:
        return {"status": "skipped", "reason": "no_active_ipos", "insights": {}}

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    compat_base = os.getenv("OPENAI_COMPAT_BASE_URL", "").strip()
    compat_key = os.getenv("OPENAI_COMPAT_API_KEY", "").strip()
    compat_model = os.getenv("OPENAI_COMPAT_MODEL", "").strip() or str(ai_cfg.get("openai_compat_default_model") or "llama-3.3-70b-versatile")

    has_any_provider = bool(gemini_key or groq_key or openrouter_key or compat_base)
    if not has_any_provider:
        return {"status": "skipped", "reason": "no_api_key_configured", "insights": {}}

    if not force and not should_run_ai(meta, now_ist=now, interval_minutes=cooldown):
        return {"status": "skipped", "reason": "cooldown_active", "insights": {}}

    fingerprint = compute_ipos_fingerprint(ipos)
    if not force and meta.get("ai_last_fingerprint") == fingerprint and meta.get("ai_status") == "ok":
        return {"status": "skipped", "reason": "unchanged_data_quota_saved", "insights": {}}

    prompt = _build_prompt(ipos)
    errors: List[str] = []
    providers: List[Tuple[str, str, Callable[[], Dict[str, Any]]]] = []

    if gemini_key:
        discovered = _discover_gemini_models(gemini_key, meta=meta, now_ist=now, cfg=ai_cfg)
        if isinstance(discovered, list):
            for entry in discovered:
                if isinstance(entry, dict):
                    mdl = str(entry.get("model") or "").strip()
                    ver = str(entry.get("api_version") or "v1beta").strip()
                else:
                    mdl = str(entry).strip()
                    ver = "v1beta"
                if mdl:
                    providers.append((
                        f"gemini:{mdl}",
                        mdl,
                        lambda m=mdl, v=ver: _call_gemini(prompt, gemini_key, timeout=timeout, model=m, api_version=v),
                    ))
        if not providers:
            errors.append("gemini_discovery: no generateContent models available")

    if openrouter_key:
        or_model = os.getenv("OPENROUTER_MODEL", "").strip() or str(ai_cfg.get("openrouter_default_model") or "google/gemma-3-27b-it:free")
        providers.append((
            f"openrouter:{or_model}",
            or_model,
            lambda m=or_model: _call_openai_compat(
                prompt, "https://openrouter.ai/api/v1", openrouter_key, m, timeout=timeout, provider_label="OpenRouter"
            ),
        ))

    if groq_key:
        groq_model = os.getenv("GROQ_MODEL", "").strip() or str(ai_cfg.get("openai_compat_default_model") or "llama-3.3-70b-versatile")
        providers.append((
            f"groq:{groq_model}",
            groq_model,
            lambda m=groq_model: _call_groq(prompt, groq_key, timeout=timeout, model=m),
        ))

    if compat_base:
        providers.append((
            f"openai-compat:{compat_model}",
            compat_model,
            lambda: _call_openai_compat(
                prompt, compat_base, compat_key, compat_model, timeout=timeout, provider_label="OpenAI-Compat"
            ),
        ))

    for attempt_idx, (provider_name, model_used, fn) in enumerate(providers):
        try:
            result = _call_with_retry(fn, max_retries=max_retries, base_delay=base_delay)
            insights_map = _normalize_insights(result, ipos, provider_name, now_str)
            status = "degraded" if (attempt_idx > 0 or errors) else "ok"
            return {
                "status": status,
                "provider": provider_name,
                "model_used": model_used,
                "fingerprint": fingerprint,
                "run_iso": now_iso,
                "run_ist": now_str,
                "last_ai_attempt_ist": now_str,
                "last_ai_success_ist": now_str,
                "last_ai_success_iso": now_iso,
                "reason": " | ".join(errors) if errors else "",
                "top_pick": str(result.get("top_pick") or ""),
                "insights": insights_map,
            }
        except Exception as exc:
            code = _extract_http_code(exc)
            if code == 404 and provider_name.startswith("gemini:"):
                _quarantine_model(meta, model_used, now)
            tag = f"HTTP {code}" if code else type(exc).__name__
            clean = _sanitize_error(exc)
            logger.warning("AI provider %s failed (%s): %s", provider_name, tag, clean)
            errors.append(f"{provider_name} [{tag}]: {clean}")

    return {
        "status": "failed",
        "provider": "",
        "model_used": "",
        "last_ai_attempt_ist": now_str,
        "last_ai_success_ist": str(meta.get("last_ai_success_ist") or meta.get("ai_last_run_ist") or ""),
        "reason": " | ".join(errors) or "no_providers_available",
        "insights": {},
    }


def _call_gemini_grounded(
    prompt: str,
    api_key: str,
    model: str,
    api_version: str = "v1beta",
    timeout: int = 18,
) -> Dict[str, Any]:
    """Call Gemini with Google Search grounding (no Reddit scraping/API)."""
    url = f"https://generativelanguage.googleapis.com/{api_version}/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.2},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    cand = (raw.get("candidates") or [{}])[0]
    parts = (cand.get("content") or {}).get("parts") or []
    text = " ".join(str(p.get("text") or "") for p in parts)
    parsed = _extract_json(text) or {}

    sources: List[Dict[str, str]] = []
    grounding = cand.get("groundingMetadata") or {}
    for ch in (grounding.get("groundingChunks") or [])[:5]:
        web = ch.get("web") or {}
        u = str(web.get("uri") or "").strip()
        if u.startswith(("http://", "https://")) and "reddit.com" not in u.lower():
            sources.append({"title": str(web.get("title") or u)[:70], "url": u})
    return {
        "bullish": [str(x)[:140] for x in (parsed.get("bullish") or [])][:3],
        "red_flags": [str(x)[:140] for x in (parsed.get("red_flags") or [])][:3],
        "sources": sources,
    }


def fetch_community_buzz(
    ipos: List[Dict[str, Any]],
    meta: Dict[str, Any],
    now_ist: Optional[datetime] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Fetch AI-synthesized YouTube & public web reviewer buzz via Gemini Google Search grounding.
    Cached per IPO for 24h (`community_cache_ttl_seconds`) in `meta["community_cache"]`.
    Never scrapes Reddit directly or uses Reddit RSS/Data API.
    """
    from src.sources.reviews import EMPTY_REVIEWS_MESSAGE

    ai_cfg = _load_ai_rules()
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    ttl = int(ai_cfg.get("community_cache_ttl_seconds") or 86400)
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    cache = dict(meta.get("community_cache") or {}) if isinstance(meta.get("community_cache"), dict) else {}
    enabled = bool(ai_cfg.get("enable_search_grounding", True))
    model_used = str(meta.get("model_used") or "").strip()

    results: Dict[str, Dict[str, Any]] = {}
    for ipo in ipos:
        stage = str(ipo.get("lifecycle_stage") or "")
        if stage not in ("open", "closing_today", "allotment_pending", "allotment_out"):
            continue
        name = str(ipo.get("name") or "").strip()
        if not name:
            continue
        key = name.lower()
        cached = cache.get(key)
        if isinstance(cached, dict) and cached.get("fetched_at_iso"):
            try:
                fdt = datetime.fromisoformat(str(cached["fetched_at_iso"]))
                if fdt.tzinfo is None:
                    fdt = fdt.replace(tzinfo=IST)
                if (now - fdt).total_seconds() < ttl:
                    results[key] = cached
                    continue
            except ValueError:
                pass

        if not (enabled and gemini_key and model_used):
            fallback = {
                "bullish": [],
                "red_flags": [],
                "sources": [],
                "summary": EMPTY_REVIEWS_MESSAGE,
                "fetched_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
                "fetched_at_iso": now.isoformat(),
            }
            results[key] = fallback
            continue

        board = "SME" if ipo.get("is_sme") else "Mainboard"
        prompt = (
            f"Summarize public YouTube IPO review videos and Indian broker notes (do NOT use Reddit) "
            f"for the Indian {board} IPO '{name}'. Respond strictly in JSON:\n"
            '{"bullish": ["<short point>"], "red_flags": ["<short warning>"]}'
        )
        try:
            buzz = _call_gemini_grounded(prompt, gemini_key, model=model_used)
            has_any = bool(buzz["bullish"] or buzz["red_flags"] or buzz["sources"])
            entry = {
                "bullish": buzz["bullish"],
                "red_flags": buzz["red_flags"],
                "sources": buzz["sources"],
                "summary": "" if has_any else EMPTY_REVIEWS_MESSAGE,
                "fetched_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
                "fetched_at_iso": now.isoformat(),
            }
        except Exception as exc:
            logger.debug("Community buzz lookup failed for %s: %s", name, _sanitize_error(exc))
            entry = {
                "bullish": [],
                "red_flags": [],
                "sources": [],
                "summary": EMPTY_REVIEWS_MESSAGE,
                "fetched_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
                "fetched_at_iso": now.isoformat(),
            }
        cache[key] = entry
        results[key] = entry

    meta["community_cache"] = cache
    return results
