import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from src.ipo_agent import (
    build_deterministic_cognitive_analysis,
    build_lessons_memory,
    generate_cognitive_analysis,
)
from src.validators import validate_cognitive_analysis

IST = timezone(timedelta(hours=5, minutes=30))
SCHEMA_PATH = Path("schemas/cognitive_analysis.schema.json")


def _sample_ipo():
    return {
        "name": "Example Test Corp",
        "is_sme": False,
        "sub_qib": 14.5,
        "sub_nii": 8.2,
        "sub_retail": 3.4,
        "gmp_pct": 26.0,
        "gmp_amount": 52.0,
        "fresh_pct": 75,
        "ofs_pct": 25,
        "lot_cost_num": 14800,
        "ev_per_pan": 1240.0,
        "retail_odds_prob": 0.31,
        "max_day1_move": "±20%",
    }


def test_cognitive_schema_file_is_valid_json_contract():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert schema["title"] == "CognitiveAnalysis"
    assert schema["additionalProperties"] is False
    for key in (
        "bull_thesis",
        "bear_thesis",
        "decision_judge",
        "lessons_applied",
        "provider_used",
        "generated_at_ist",
    ):
        assert key in schema["required"]
    assert schema["properties"]["decision_judge"]["additionalProperties"] is False


def test_build_lessons_memory_variants():
    msg_an = build_lessons_memory(
        analytics={"hit_rate_pct": 72, "apply_hit_rate_pct": 80, "avg_gmp_error_pct": 6.5}
    )
    assert "72%" in msg_an and "80%" in msg_an and "6.5%" in msg_an

    msg_rec = build_lessons_memory(track_records=[{"hit": True}, {"hit": False}, {"hit": True}])
    assert "2/3" in msg_rec

    msg_empty = build_lessons_memory()
    assert "Insufficient listed history" in msg_empty


def test_deterministic_cognitive_analysis_matches_contract():
    now_dt = datetime(2026, 12, 31, 13, 30, tzinfo=IST)
    ipo = _sample_ipo()
    res = build_deterministic_cognitive_analysis(ipo, lessons_memory="Past accuracy 70%.", now_ist=now_dt)
    assert validate_cognitive_analysis(res) == []
    assert res["decision_judge"]["verdict"] == "STRONG_APPLY"
    assert res["provider_used"] == "deterministic"
    assert res["lessons_applied"] == "Past accuracy 70%."


def test_validate_cognitive_analysis_rejects_bad_payloads():
    now_dt = datetime(2026, 12, 31, 13, 30, tzinfo=IST)
    base = build_deterministic_cognitive_analysis(_sample_ipo(), now_ist=now_dt)

    # Extra numeric mutation key on root
    bad_root = dict(base, gmp_amount=999)
    assert validate_cognitive_analysis(bad_root)

    # Extra key inside decision_judge
    bad_judge_key = dict(base, decision_judge=dict(base["decision_judge"], ev_per_pan=5000))
    assert validate_cognitive_analysis(bad_judge_key)

    # Bad verdict enum
    bad_verdict = dict(base, decision_judge=dict(base["decision_judge"], verdict="YOLO_BUY"))
    assert validate_cognitive_analysis(bad_verdict)

    # Out-of-range conviction
    bad_conv = dict(base, decision_judge=dict(base["decision_judge"], conviction_pct=150))
    assert validate_cognitive_analysis(bad_conv)

    # Bool disguised as int
    bad_bool = dict(base, decision_judge=dict(base["decision_judge"], conviction_pct=True))
    assert validate_cognitive_analysis(bad_bool)


def test_generate_cognitive_analysis_falls_back_on_invalid_llm_and_preserves_numbers():
    now_dt = datetime(2026, 12, 31, 13, 30, tzinfo=IST)
    ipo = _sample_ipo()
    before_nums = (ipo["lot_cost_num"], ipo["gmp_amount"], ipo["ev_per_pan"], ipo["retail_odds_prob"])

    with patch("src.ipo_agent.route_llm_json") as mock_route:
        mock_route.return_value = {
            "data": {"bull_thesis": [], "bear_thesis": [], "lot_cost_num": 1},
            "provider_used": "gemini",
        }
        out = generate_cognitive_analysis(
            ipo,
            lessons_memory="Calibrated.",
            meta={},
            now_ist=now_dt,
            use_llm=True,
        )

    assert validate_cognitive_analysis(out) == []
    assert out["provider_used"] == "deterministic"
    assert (ipo["lot_cost_num"], ipo["gmp_amount"], ipo["ev_per_pan"], ipo["retail_odds_prob"]) == before_nums


def test_generate_cognitive_analysis_skip_verdict_for_weak_sme():
    now_dt = datetime(2026, 12, 31, 13, 30, tzinfo=IST)
    weak_ipo = {
        "name": "Weak SME Example",
        "is_sme": True,
        "sub_qib": 0.0,
        "gmp_pct": 0.0,
        "fresh_pct": 30,
        "ofs_pct": 70,
        "max_day1_move": "±5%",
    }
    out = generate_cognitive_analysis(weak_ipo, lessons_memory="Be selective.", meta={}, now_ist=now_dt, use_llm=False)
    assert validate_cognitive_analysis(out) == []
    assert out["decision_judge"]["verdict"] == "SKIP"
    assert any("±5%" in r for r in out["bear_thesis"])
    assert any("QIB" in m for m in out["decision_judge"]["missing_evidence"])
