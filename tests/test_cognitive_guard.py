from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.cognitive_guard import (
    build_fact_packet,
    detect_contradictions,
    verify_numbers_against_fact_packet,
)
from src.ipo_agent import generate_cognitive_analysis
from src.summary_gen import compute_summary_fingerprint

IST = timezone(timedelta(hours=5, minutes=30))


def _sample_ipo():
    return {
        "name": "GuardTest Industries",
        "lifecycle_stage": "open",
        "is_sme": False,
        "sub_qib": 1.2,
        "sub_nii": 4.5,
        "sub_retail": 3.1,
        "sub_total": "2.8x",
        "gmp_pct": 22.0,
        "gmp_amount": 44.0,
        "fresh_pct": 30,
        "ofs_pct": 70,
        "lot_cost_num": 14800,
        "ev_per_pan": 450.0,
        "allotment_date": "02 Jan 2027",
        "listing_date": "05 Jan 2027",
        "community_buzz": {
            "consensus": {"verdict": "Cautious"},
            "youtube_reviews": [{"sentiment": "Bullish"}],
            "reddit_chatter": [{"sentiment": "Bearish"}],
        },
    }


def test_fact_packet_and_contradiction_detection():
    fp = build_fact_packet(_sample_ipo())
    assert fp["qib"] == 1.2
    assert fp["gmp_pct"] == 22.0
    assert fp["youtube_sentiment"] == "Bullish"
    assert fp["reddit_sentiment"] == "Bearish"

    warnings = detect_contradictions(fp)
    assert any("High GMP" in w for w in warnings)
    assert any("YouTube" in w for w in warnings)
    assert any("OFS" in w for w in warnings)


def test_verify_numbers_catches_hallucinations():
    fp = build_fact_packet(_sample_ipo())
    assert verify_numbers_against_fact_packet(["QIB at 1.2x with +22% GMP and 70% OFS."], fp) == []
    bad = verify_numbers_against_fact_packet(["QIB surged to 9.8x with +47% GMP!"], fp)
    assert "9.8x" in bad
    assert "47%" in bad


def test_generate_cognitive_analysis_rejects_hallucinated_llm_numbers():
    now_dt = datetime(2026, 12, 31, 14, 55, tzinfo=IST)
    ipo = _sample_ipo()
    with patch("src.ipo_agent.route_llm_json") as mock_route:
        mock_route.return_value = {
            "provider_used": "gemini",
            "data": {
                "bull_thesis": ["Massive 88.5x QIB demand!"],
                "bear_thesis": ["Minor liquidity risk."],
                "decision_judge": {
                    "verdict": "STRONG_APPLY",
                    "conviction_pct": 90,
                    "reasoning_narrative": "Looks unstoppable at 88.5x.",
                    "what_would_change_my_mind": "Sharp GMP drop.",
                    "missing_evidence": [],
                },
            },
        }
        out = generate_cognitive_analysis(ipo, lessons_memory="Test.", meta={}, now_ist=now_dt, use_llm=True)
    assert out["provider_used"] == "deterministic"
    assert any("High GMP" in b for b in out["bear_thesis"])


def test_summary_fingerprint_includes_consensus_bucket():
    base = _sample_ipo()
    fp1 = compute_summary_fingerprint(base)
    other = dict(base, community_buzz={"consensus": {"verdict": "Bullish"}})
    assert compute_summary_fingerprint(other) != fp1
