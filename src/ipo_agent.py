"""Lightweight stateful autonomous IPO agent with change-detection gating & quota cap."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from src.ai_router import route_llm_json

IST = timezone(timedelta(hours=5, minutes=30))
DEFAULT_MAX_LLM_CALLS = 4


def compute_agent_state_snapshot(
    ipos: List[Dict[str, Any]],
    sources_health: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build compact state snapshot for 0-token change-detection gating."""
    sh = sources_health or {}
    degraded_sources = sorted(
        k for k, v in sh.items()
        if str((v or {}).get("status") or "") in ("partial", "failed") or int((v or {}).get("count") or 0) == 0
    )
    snap_ipos = {}
    for i in ipos:
        nm = str(i.get("name") or "").strip().lower()
        if not nm:
            continue
        snap_ipos[nm] = {
            "stage": str(i.get("lifecycle_stage") or ""),
            "qib_ge_10": float(i.get("sub_qib") or 0.0) >= 10.0,
            "gmp_pct": round(float(i.get("gmp_pct") or 0.0), 0),
            "verdict": str(i.get("verdict") or ""),
        }
    return {
        "ipos": snap_ipos,
        "degraded_sources": degraded_sources,
    }


def detect_meaningful_change(
    prev_state: Optional[Dict[str, Any]],
    curr_state: Dict[str, Any],
) -> Tuple[bool, List[str]]:
    """Return (changed, reasons). Zero LLM tokens spent when nothing meaningful changed."""
    if not prev_state or not isinstance(prev_state, dict):
        return True, ["initial_snapshot"]
    reasons: List[str] = []
    if prev_state.get("ipos") != curr_state.get("ipos"):
        reasons.append("ipo_state_changed")
    if prev_state.get("degraded_sources") != curr_state.get("degraded_sources"):
        reasons.append("source_health_changed")
    return bool(reasons), reasons


def _snapshot_hash(snapshot: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _build_deterministic_cutoff_brief(closing_ipos: List[Dict[str, Any]]) -> Dict[str, Any]:
    lines = []
    for i in closing_ipos[:5]:
        circuit = " [±5% Circuit]" if ("5%" in str(i.get("max_day1_move") or "")) else ""
        lines.append(
            f"{i.get('name')}: {i.get('verdict')} ({i.get('score_out_of_5', '')}) | "
            f"QIB {i.get('sub_qib', 0)}x | Fresh {i.get('fresh_pct', 0)}% / OFS {i.get('ofs_pct', 0)}%{circuit}"
        )
    return {"lines": lines[:5]}


def run_ipo_agent(
    ipos: List[Dict[str, Any]],
    meta: Dict[str, Any],
    track_records: Optional[List[Dict[str, Any]]] = None,
    prev_state: Optional[Dict[str, Any]] = None,
    now_ist: Optional[datetime] = None,
    max_calls: int = DEFAULT_MAX_LLM_CALLS,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Run the 4-workflow stateful IPO Agent within a strict per-run LLM call budget:
      1. Live IPO Analyst (only on state change)
      2. Day-3 3:15 PM IST Cutoff Brief (closing_today IPOs)
      3. Scraper Health Doctor (partial / 0-row / error feeds)
      4. Weekly Accuracy Retro (Sundays)
    Returns (agent_meta, new_state_snapshot).
    """
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    now_str = now.strftime("%d %b %Y, %I:%M %p IST")
    sh = meta.get("sources_health") or {}
    curr_state = compute_agent_state_snapshot(ipos, sources_health=sh)
    changed, reasons = detect_meaningful_change(prev_state, curr_state)

    calls_used = 0
    prior_saved = int((meta.get("agent_meta") or {}).get("tokens_saved_runs") or 0)
    agent_meta: Dict[str, Any] = {
        "last_run_ist": now_str,
        "state_hash": _snapshot_hash(curr_state),
        "changed": changed,
        "change_reasons": reasons,
        "budget_cap": max_calls,
        "calls_used": 0,
        "tokens_saved_runs": prior_saved,
        "provider_used": str(meta.get("ai_provider") or "deterministic"),
        "model_used": str(meta.get("model_used") or "rules"),
        "ai_status": str(meta.get("ai_status") or "fallback_deterministic"),
        "cutoff_brief": [],
        "health_diagnosis": "",
        "weekly_retro": "",
    }

    if not changed and now.weekday() != 6:
        agent_meta["tokens_saved_runs"] = prior_saved + 1
        agent_meta["ai_status"] = "skipped_unchanged"
        return agent_meta, curr_state

    # Workflow 2: Day-3 3:15 PM IST Cutoff Brief
    closing_today = [i for i in ipos if i.get("lifecycle_stage") == "closing_today"]
    now_mins = now.hour * 60 + now.minute
    if closing_today and now_mins >= (15 * 60 + 15) and calls_used < max_calls:
        fallback = _build_deterministic_cutoff_brief(closing_today)
        prompt = (
            "Write a crisp 5-line Go/No-Go Day-3 IPO cutoff brief (include QIB, Fresh vs OFS, "
            "and ±5% circuit risk). Respond strictly in JSON: {\"lines\": [\"...\"]}\n"
            f"IPOs: {json.dumps(closing_today[:5], ensure_ascii=False)}"
        )
        res = route_llm_json(prompt, meta=meta, deterministic_fallback=fallback)
        calls_used += 1
        agent_meta["provider_used"] = res["provider_used"]
        agent_meta["model_used"] = res["model_used"]
        agent_meta["ai_status"] = res["ai_status"]
        agent_meta["cutoff_brief"] = list((res["data"] or {}).get("lines") or fallback["lines"])[:5]

    # Workflow 3: Scraper Health Doctor
    degraded = curr_state.get("degraded_sources") or []
    if degraded and calls_used < max_calls:
        details = {k: sh.get(k, {}) for k in degraded}
        fallback = {"diagnosis": f"Feed(s) degraded: {', '.join(degraded)}. Check upstream layout or HTTP status."}
        prompt = (
            "In 1 concise sentence, diagnose why these IPO scraper feeds returned partial/0 rows/errors. "
            "Respond strictly in JSON: {\"diagnosis\": \"...\"}\n"
            f"Health: {json.dumps(details, ensure_ascii=False)}"
        )
        res = route_llm_json(prompt, meta=meta, deterministic_fallback=fallback)
        calls_used += 1
        agent_meta["provider_used"] = res["provider_used"]
        agent_meta["model_used"] = res["model_used"]
        agent_meta["ai_status"] = res["ai_status"]
        agent_meta["health_diagnosis"] = str((res["data"] or {}).get("diagnosis") or fallback["diagnosis"])[:200]

    # Workflow 4: Weekly Accuracy Retro (Sundays)
    if now.weekday() == 6 and track_records and calls_used < max_calls:
        hits = sum(1 for r in track_records if r.get("hit") is True)
        total = sum(1 for r in track_records if isinstance(r.get("hit"), bool))
        fallback = {"retro": f"Weekly retro: {hits}/{total} calls hit target direction."}
        prompt = (
            "Write 1 concise calibration takeaway comparing frozen Day-3 IPO calls vs actual listing gains. "
            "Respond strictly in JSON: {\"retro\": \"...\"}\n"
            f"Records: {json.dumps(track_records[:10], ensure_ascii=False)}"
        )
        res = route_llm_json(prompt, meta=meta, deterministic_fallback=fallback)
        calls_used += 1
        agent_meta["weekly_retro"] = str((res["data"] or {}).get("retro") or fallback["retro"])[:240]

    agent_meta["calls_used"] = calls_used
    return agent_meta, curr_state
