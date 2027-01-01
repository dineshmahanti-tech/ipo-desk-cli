"""Grounded Cognitive Fact Packet, contradiction detector, and anti-hallucination verifier.

All numeric IPO math stays strictly immutable in Python. Any LLM-generated narrative
must pass `verify_numbers_against_fact_packet()` before entering docs/data.json.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set, Tuple

# Harmless structural tokens commonly appearing in prose/circuit rules/dates (never hallucinated metrics).
_SAFE_INTEGERS: Set[float] = {
    0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 60.0, 90.0, 100.0
}


def _parse_float(val: Any) -> float:
    m = re.search(r"-?\d+(?:\.\d+)?", str(val or "").replace(",", ""))
    return float(m.group(0)) if m else 0.0


def _pillar_sentiment(items: Any) -> str:
    if not isinstance(items, list) or not items:
        return "none"
    counts = {"Bullish": 0, "Bearish": 0, "Neutral": 0}
    for it in items:
        s = str((it or {}).get("sentiment") or "Neutral")
        counts[s] = counts.get(s, 0) + 1
    return max(counts, key=lambda k: counts[k])


def build_fact_packet(ipo: Dict[str, Any]) -> Dict[str, Any]:
    """Build the canonical immutable Fact Packet passed to Bull/Bear/Judge reasoning."""
    buzz = ipo.get("community_buzz") or {}
    consensus = buzz.get("consensus") or {}
    return {
        "name": str(ipo.get("name") or ""),
        "lifecycle_stage": str(ipo.get("lifecycle_stage") or "open"),
        "is_sme": bool(ipo.get("is_sme", False)),
        "qib": round(_parse_float(ipo.get("sub_qib")), 2),
        "nii": round(_parse_float(ipo.get("sub_nii")), 2),
        "retail": round(_parse_float(ipo.get("sub_retail")), 2),
        "total_sub": round(_parse_float(ipo.get("sub_total")), 2),
        "gmp_pct": round(_parse_float(ipo.get("gmp_pct")), 2),
        "gmp_amount": round(_parse_float(ipo.get("gmp_amount")), 2),
        "fresh_pct": int(ipo.get("fresh_pct") or 0),
        "ofs_pct": int(ipo.get("ofs_pct") or 0),
        "lot_cost_num": int(ipo.get("lot_cost_num") or 0),
        "ev_per_pan": round(_parse_float(ipo.get("ev_per_pan")), 2),
        "allotment_date": str(ipo.get("allotment_date") or "TBD"),
        "listing_date": str(ipo.get("listing_date") or "TBD"),
        "brokerage_consensus": str(consensus.get("verdict") or _pillar_sentiment(buzz.get("brokerage_reviews"))),
        "youtube_sentiment": _pillar_sentiment(buzz.get("youtube_reviews")),
        "reddit_sentiment": _pillar_sentiment(buzz.get("reddit_chatter")),
    }


def detect_contradictions(fact_packet: Dict[str, Any]) -> List[str]:
    """Detect concrete disagreements between GMP, institutional QIB, OFS, and review pillars."""
    warnings: List[str] = []
    gmp_pct = float(fact_packet.get("gmp_pct") or 0.0)
    qib = float(fact_packet.get("qib") or 0.0)
    ofs_pct = int(fact_packet.get("ofs_pct") or 0)
    brok = str(fact_packet.get("brokerage_consensus") or "none")
    yt = str(fact_packet.get("youtube_sentiment") or "none")
    rd = str(fact_packet.get("reddit_sentiment") or "none")

    if gmp_pct >= 15.0 and qib < 2.0:
        warnings.append(f"High GMP ({gmp_pct:+.1f}%) vs. low institutional QIB ({qib:.2f}x) — hype risk.")
    if yt == "Bullish" and (brok in ("Bearish", "Cautious") or rd == "Bearish"):
        warnings.append("Bullish YouTube chatter contradicts cautious brokerage/Reddit sentiment.")
    if ofs_pct >= 60 and gmp_pct >= 15.0:
        warnings.append(f"Elevated OFS ({ofs_pct}%) despite strong GMP ({gmp_pct:+.1f}%) — insider exit risk.")
    return warnings


def verify_numbers_against_fact_packet(
    texts: List[str],
    fact_packet: Dict[str, Any],
    tolerance: float = 0.25,
) -> List[str]:
    """Verify every numeric token in LLM-generated text matches the immutable Fact Packet.

    Returns list of unverified numeric strings (empty list means passed).
    """
    fact_values: Set[float] = set()
    for k in ("qib", "nii", "retail", "total_sub", "gmp_pct", "gmp_amount", "fresh_pct", "ofs_pct", "lot_cost_num", "ev_per_pan"):
        val = fact_packet.get(k)
        if isinstance(val, (int, float)):
            fact_values.add(float(val))
            fact_values.add(round(float(val), 1))

    # Allow day/year tokens present inside allotment_date / listing_date strings
    date_values: Set[float] = set()
    for dk in ("allotment_date", "listing_date"):
        for num in re.findall(r"\d+(?:\.\d+)?", str(fact_packet.get(dk) or "")):
            date_values.add(float(num))

    allowed_plain = fact_values | date_values | _SAFE_INTEGERS
    # For unit-qualified numbers (`x` or `%`), match strictly against Fact Packet + 0/5/20/100 circuit bounds
    allowed_pct_or_x = fact_values | {0.0, 5.0, 20.0, 100.0}

    bad: List[str] = []
    for txt in texts:
        # Ignore ISO/IST timestamps like 2026 or clock times 4:15
        cleaned = re.sub(r"\b20[2-3]\d\b", "", str(txt or ""))
        cleaned = re.sub(r"\b\d{1,2}:\d{2}\b", "", cleaned)
        for m in re.finditer(r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*(%|x)?", cleaned, re.I):
            raw = m.group(1)
            unit = (m.group(2) or "").lower()
            val = float(raw.replace(",", ""))
            pool = allowed_pct_or_x if unit in ("%", "x") else allowed_plain
            if any(abs(val - ref) <= tolerance for ref in pool):
                continue
            bad.append(m.group(0).strip())
    return bad


def build_deterministic_ask_answer(question: str, fact_packets: List[Dict[str, Any]]) -> str:
    """Return a clean, stage-aware deterministic answer grounded solely in immutable Fact Packets."""
    if not fact_packets:
        return "No active IPOs are available in the live snapshot right now. Check back during IST market hours. (Not SEBI advice.)"
    q = str(question or "").lower()
    if any(tok in q for tok in ("ev", "best", "top")):
        top = max(fact_packets, key=lambda fp: float(fp.get("ev_per_pan") or 0.0))
        board = "SME" if top.get("is_sme") else "Mainboard"
        return (
            f"{top['name']} ({board}) leads with EV ₹{float(top.get('ev_per_pan') or 0):,.0f}/PAN, "
            f"QIB {top.get('qib', 0)}x, GMP {top.get('gmp_pct', 0)}%, and stage {top.get('lifecycle_stage', 'open')}. "
            "(Not SEBI advice.)"
        )
    if any(tok in q for tok in ("risk", "skip", "bear")):
        parts = [
            f"{fp['name']}: QIB {fp.get('qib', 0)}x, GMP {fp.get('gmp_pct', 0)}%, OFS {fp.get('ofs_pct', 0)}%"
            for fp in fact_packets[:3]
        ]
        return " | ".join(parts) + ". Watch low QIB and high OFS traps. (Not SEBI advice.)"
    parts = [
        f"{fp['name']}: QIB {fp.get('qib', 0)}x, GMP {fp.get('gmp_pct', 0)}%, EV ₹{float(fp.get('ev_per_pan') or 0):,.0f}"
        for fp in fact_packets[:3]
    ]
    return " · ".join(parts) + ". (Not SEBI advice.)"


def answer_ask_question(
    question: str,
    ipos: List[Dict[str, Any]],
    provider_fns: Optional[List[Tuple[str, Any]]] = None,
    updated_ist: str = "",
) -> Dict[str, Any]:
    """Run grounded Ask AI across multi-provider failover with numeric verification & deterministic fallback.

    Each entry in `provider_fns` is `(provider_name, callable(question, fact_packets) -> str)`.
    """
    fact_packets = [build_fact_packet(i) for i in (ipos or [])[:6]]
    fallback_reason = "all_providers_failed" if provider_fns else "no_provider_configured"
    bad_tokens: List[str] = []

    for pname, fn in (provider_fns or []):
        try:
            candidate = str(fn(question, fact_packets) or "").strip()
            if not candidate:
                continue
            unverified: List[str] = []
            # Verify candidate numbers against the union of all Fact Packets
            combined_vals = set()
            for fp in fact_packets:
                for k in ("qib", "nii", "retail", "total_sub", "gmp_pct", "gmp_amount", "fresh_pct", "ofs_pct", "lot_cost_num", "ev_per_pan"):
                    val = fp.get(k)
                    if isinstance(val, (int, float)):
                        combined_vals.add(float(val))
            merged_packet: Dict[str, Any] = {
                "allotment_date": " ".join(str(fp.get("allotment_date") or "") for fp in fact_packets),
                "listing_date": " ".join(str(fp.get("listing_date") or "") for fp in fact_packets),
            }
            if fact_packets:
                # Check strictly against any Fact Packet value
                raw_bad = verify_numbers_against_fact_packet([candidate], merged_packet)
                for tok in raw_bad:
                    num_m = re.search(r"(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)", tok)
                    if not num_m:
                        continue
                    v = float(num_m.group(1).replace(",", ""))
                    if any(abs(v - ref) <= 0.25 for ref in combined_vals):
                        continue
                    unverified.append(tok)
            if not unverified:
                return {
                    "answer": candidate,
                    "updated_ist": updated_ist,
                    "provider": pname,
                    "verified": True,
                    "unverified_tokens": [],
                }
            bad_tokens = unverified[:6]
            fallback_reason = "numeric_verification_failed"
        except Exception:
            continue

    return {
        "answer": build_deterministic_ask_answer(question, fact_packets),
        "updated_ist": updated_ist,
        "provider": "deterministic",
        "verified": True,
        "fallback_reason": fallback_reason,
        "unverified_tokens": bad_tokens,
    }
