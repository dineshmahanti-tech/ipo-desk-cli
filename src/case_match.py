"""Lightweight historical case-match retrieval over docs/track_record.json.

Grounds "similar past setups" strictly in verified past outcomes (zero LLM invention).
"""
from __future__ import annotations

from typing import Any, Dict, List


def match_similar_past_cases(
    ipo: Dict[str, Any],
    track_records: List[Dict[str, Any]],
    top_k: int = 2,
) -> Dict[str, Any]:
    """Return top-k historically similar IPOs ranked by Day-3 GMP & verdict similarity."""
    if not track_records or top_k <= 0:
        return {"matches": [], "summary": "Insufficient track record history yet."}

    target_gmp = float(ipo.get("gmp_pct") or 0.0)
    target_verdict = str(ipo.get("verdict") or "").upper()
    target_name = str(ipo.get("name") or "").strip().lower()

    scored = []
    for rec in track_records:
        r_name = str(rec.get("name") or "").strip()
        if not r_name or r_name.lower() == target_name:
            continue
        r_gmp = float(rec.get("gmp_day3_pct") or 0.0)
        r_verdict = str(rec.get("verdict") or "").upper()
        gmp_dist = abs(target_gmp - r_gmp)
        verdict_bonus = -10.0 if (r_verdict and r_verdict == target_verdict) else 0.0
        scored.append((gmp_dist + verdict_bonus, gmp_dist, rec))

    scored.sort(key=lambda t: (t[0], t[1]))
    matches: List[Dict[str, Any]] = []
    for _, _, rec in scored[:top_k]:
        matches.append({
            "name": str(rec.get("name") or ""),
            "verdict": str(rec.get("verdict") or ""),
            "gmp_day3_pct": float(rec.get("gmp_day3_pct") or 0.0),
            "actual_listing_pct": float(rec.get("actual_listing_pct") or 0.0),
            "hit": bool(rec.get("hit", False)),
            "lesson": str(rec.get("lesson") or ""),
        })

    if not matches:
        return {"matches": [], "summary": "No comparable past setups found yet."}

    lead = matches[0]
    summary = (
        f"Closest past setup: {lead['name']} ({lead['verdict']}, GMP {lead['gmp_day3_pct']:+.1f}% → "
        f"listed {lead['actual_listing_pct']:+.1f}%)."
    )
    return {"matches": matches, "summary": summary}
