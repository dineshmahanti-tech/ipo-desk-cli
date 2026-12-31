"""Bounded 2-pass self-review reflection loop (`Generate -> Grounded Critique -> Revise`).

Strictly keeps Python in control of all math, facts, and loop bounds (`max_passes=2`).
If Pass 2 still fails deterministic factual verification, emits the verified deterministic fallback.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from src.ai_router import route_llm_json
from src.cognitive_guard import (
    build_fact_packet,
    detect_contradictions,
    verify_numbers_against_fact_packet,
)
from src.ipo_agent import build_deterministic_cognitive_analysis
from src.summary_gen import is_stale_intraday_copy
from src.validators import validate_cognitive_analysis

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))

_HYPE_PHRASES = ("guaranteed", "jackpot", "sure shot", "100% safe", "easy money", "free money", "cannot lose")


def critique_draft(
    draft: Dict[str, Any],
    fact_packet: Dict[str, Any],
    calibration_note: str = "",
) -> List[str]:
    """Deterministic 4-point rubric critic over a candidate cognitive draft.

    Returns a list of concrete issue strings (empty list == passed).
    """
    issues: List[str] = []
    schema_errs = validate_cognitive_analysis(draft)
    if schema_errs:
        issues.extend(f"schema: {e}" for e in schema_errs[:3])
        return issues

    judge = draft.get("decision_judge") or {}
    texts = (
        list(draft.get("bull_thesis") or [])
        + list(draft.get("bear_thesis") or [])
        + [str(judge.get("reasoning_narrative") or ""), str(judge.get("what_would_change_my_mind") or "")]
    )
    joined_low = " ".join(texts).lower()

    # 1. Numeric grounding check against immutable Fact Packet
    hallucinated = verify_numbers_against_fact_packet(texts, fact_packet)
    if hallucinated:
        issues.append(f"unverified_numbers: {', '.join(hallucinated)}")

    # 2. Stale intraday phrasing check on closed/allotment/listed IPOs
    stage = str(fact_packet.get("lifecycle_stage") or "").lower()
    if any(is_stale_intraday_copy(t, stage) for t in texts):
        issues.append(f"stale_intraday_copy_for_stage: {stage}")

    # 3. Contradiction surfacing check
    contradictions = detect_contradictions(fact_packet)
    if contradictions:
        bear_blob = " ".join(draft.get("bear_thesis") or []).lower()
        if not any(kw in bear_blob for kw in ("gmp", "qib", "ofs", "youtube", "reddit", "hype", "insider")):
            issues.append(f"missed_contradiction: {contradictions[0]}")

    # 4. Calm, non-hype tone check
    hype_hits = [p for p in _HYPE_PHRASES if p in joined_low]
    if hype_hits:
        issues.append(f"hype_tone_detected: {', '.join(hype_hits)}")

    if calibration_note and "gmp error" in calibration_note.lower() and "gmp" not in joined_low:
        issues.append("calibration_note: consider historical GMP error in reasoning")

    return issues


def run_bounded_reflection(
    ipo: Dict[str, Any],
    meta: Dict[str, Any],
    lessons_memory: str = "",
    calibration_note: str = "",
    now_ist: Optional[datetime] = None,
    max_passes: int = 2,
    use_llm: bool = False,
) -> Dict[str, Any]:
    """Run bounded Generate -> Grounded Critique -> Revise (hard cap: 2 passes).

    Returns `{analysis, passes_used, critic_issues, used_fallback}`.
    """
    hard_cap = max(1, min(2, int(max_passes)))
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    fact_packet = build_fact_packet(ipo)
    contradictions = detect_contradictions(fact_packet)
    deterministic = build_deterministic_cognitive_analysis(ipo, lessons_memory=lessons_memory, now_ist=now)
    if contradictions:
        deterministic["bear_thesis"] = (list(contradictions) + list(deterministic["bear_thesis"]))[:3]

    if not use_llm:
        issues = critique_draft(deterministic, fact_packet, calibration_note=calibration_note)
        return {
            "analysis": deterministic,
            "passes_used": 1,
            "critic_issues": issues,
            "used_fallback": True,
        }

    base_prompt = (
        "Act as Bull/Bear/Judge for this Indian IPO. Use ONLY numbers from FACT_PACKET. "
        f"Contradictions: {contradictions or 'None'}. Calibration: {calibration_note or lessons_memory}\n"
        "Respond strictly with JSON keys: bull_thesis (1-3 strings), bear_thesis (1-3 strings), "
        "decision_judge ({verdict, conviction_pct, reasoning_narrative, what_would_change_my_mind, missing_evidence}).\n"
        f"FACT_PACKET: {json.dumps(fact_packet, ensure_ascii=False)}"
    )

    best_analysis = deterministic
    last_issues: List[str] = []
    prompt = base_prompt

    for step in range(1, hard_cap + 1):
        res = route_llm_json(prompt, meta=meta, deterministic_fallback=deterministic)
        cand = dict(res.get("data") or {})
        cand["lessons_applied"] = lessons_memory or deterministic["lessons_applied"]
        cand["provider_used"] = res.get("provider_used", "deterministic")
        cand["generated_at_ist"] = now.strftime("%d %b %Y, %I:%M %p IST")

        last_issues = critique_draft(cand, fact_packet, calibration_note=calibration_note)
        if not last_issues:
            return {
                "analysis": cand,
                "passes_used": step,
                "critic_issues": [],
                "used_fallback": cand.get("provider_used") == "deterministic",
            }
        # Feed concrete critic issues back for ONE targeted revision pass
        prompt = (
            f"{base_prompt}\n\n"
            f"REVISE your previous draft to fix ALL critic issues: {last_issues}\n"
            f"PREVIOUS_DRAFT: {json.dumps(cand, ensure_ascii=False)}"
        )

    logger.warning(
        "Reflection loop exhausted %d passes for %s (remaining issues: %s); emitting deterministic fallback.",
        hard_cap,
        fact_packet.get("name"),
        last_issues,
    )
    return {
        "analysis": best_analysis,
        "passes_used": hard_cap,
        "critic_issues": last_issues,
        "used_fallback": True,
    }
