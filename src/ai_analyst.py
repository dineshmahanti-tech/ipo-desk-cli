import hashlib
import json
import logging
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))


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
    mentions a suspiciously large percentage (> 10%) that matches none of the IPO's known numbers.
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
    last_iso = meta.get("ai_last_run_iso")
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


GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-2.5-flash-lite",
    "gemini-1.5-flash",
]


def _discover_gemini_models(api_key: str, timeout: int = 8) -> List[str]:
    """
    Query Google's ListModels API for the exact Flash/Pro models enabled on this key
    supporting generateContent. Falls back to GEMINI_MODELS on any error.
    """
    url = "https://generativelanguage.googleapis.com/v1beta/models"
    req = urllib.request.Request(url, headers={"x-goog-api-key": api_key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        candidates: List[str] = []
        for m in raw.get("models") or []:
            methods = m.get("supportedGenerationMethods") or []
            if "generateContent" not in methods:
                continue
            name = str(m.get("name") or "")
            if name.startswith("models/"):
                name = name[len("models/"):]
            if "gemini" in name.lower():
                candidates.append(name)
        if not candidates:
            return list(GEMINI_MODELS)
        # Prefer flash models first (faster + generous free quota), avoid experimental/tts/image variants
        def _rank(n: str) -> tuple:
            nl = n.lower()
            is_flash = 0 if "flash" in nl else 1
            is_special = 1 if any(x in nl for x in ("tts", "image", "thinking", "exp", "preview", "lite")) else 0
            return (is_special, is_flash, n)
        candidates.sort(key=_rank)
        return candidates[:6]
    except Exception as exc:
        logger.debug("Gemini ListModels discovery failed: %s", exc)
        return list(GEMINI_MODELS)


def _call_gemini(prompt: str, api_key: str, timeout: int = 15, model: str = "gemini-2.0-flash") -> Dict[str, Any]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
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


def _call_groq(prompt: str, api_key: str, timeout: int = 15) -> Dict[str, Any]:
    url = "https://api.groq.com/openai/v1/chat/completions"
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    text = raw["choices"][0]["message"]["content"]
    parsed = _extract_json(text)
    if not parsed:
        raise ValueError("Groq returned non-JSON content")
    return parsed


def run_ai_analysis(
    ipos: List[Dict[str, Any]],
    meta: Dict[str, Any],
    now_ist: Optional[datetime] = None,
    interval_minutes: int = 30,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Optionally call a free AI API (Gemini first, Groq fallback) every 30 minutes
    to produce qualitative summaries, risk flags, and listing-day exit plans.
    NEVER mutates numeric IPO fields. Gracefully skips when no API key is set.
    """
    if not ipos:
        return {"status": "skipped", "reason": "no_active_ipos", "insights": {}}

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if not gemini_key and not groq_key:
        return {"status": "skipped", "reason": "no_api_key_configured", "insights": {}}

    if not force and not should_run_ai(meta, now_ist=now_ist, interval_minutes=interval_minutes):
        return {"status": "skipped", "reason": "cooldown_active", "insights": {}}

    fingerprint = compute_ipos_fingerprint(ipos)
    if not force and meta.get("ai_last_fingerprint") == fingerprint and meta.get("ai_status") == "ok":
        return {"status": "skipped", "reason": "unchanged_data_quota_saved", "insights": {}}

    prompt = _build_prompt(ipos)
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    errors: List[str] = []

    providers = []
    if gemini_key:
        for mdl in _discover_gemini_models(gemini_key):
            providers.append((mdl, lambda m=mdl: _call_gemini(prompt, gemini_key, model=m)))
    if groq_key:
        providers.append(("groq-llama-3.3-70b", lambda: _call_groq(prompt, groq_key)))

    for provider_name, fn in providers:
        try:
            result = fn()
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
                    "ai_updated_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
                }
            return {
                "status": "ok",
                "provider": provider_name,
                "fingerprint": fingerprint,
                "run_iso": now.isoformat(),
                "run_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
                "top_pick": str(result.get("top_pick") or ""),
                "insights": insights_map,
            }
        except Exception as exc:
            logger.warning("AI provider %s failed: %s", provider_name, exc)
            errors.append(f"{provider_name}: {exc}")

    return {"status": "error", "reason": " | ".join(errors), "insights": {}}
