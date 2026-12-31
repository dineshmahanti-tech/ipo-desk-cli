import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from src.ai_router import route_llm_json
from src.reflection import critique_draft, run_bounded_reflection
from src.self_heal import fetch_with_self_heal, write_health_log

IST = timezone(timedelta(hours=5, minutes=30))


def _sample_ipo():
    return {
        "name": "ReflectTest Ltd",
        "lifecycle_stage": "allotment_pending",
        "is_sme": False,
        "sub_qib": 1.5,
        "sub_nii": 3.2,
        "sub_retail": 2.4,
        "sub_total": "2.6x",
        "gmp_pct": 18.0,
        "gmp_amount": 36.0,
        "fresh_pct": 40,
        "ofs_pct": 60,
        "lot_cost_num": 14800,
        "ev_per_pan": 520.0,
        "allotment_date": "02 Jan 2027",
        "listing_date": "05 Jan 2027",
    }


def test_router_failover_on_429_timeout_and_bad_json():
    with (
        patch("src.ai_router._build_provider_chain") as mock_chain,
        patch("src.ai_router.time.sleep") if hasattr(__import__("src.ai_router", fromlist=["time"]), "time") else patch("src.ai_analyst.time.sleep"),
    ):
        def fail_429():
            raise RuntimeError("HTTP 429 rate limited")

        def fail_timeout():
            raise TimeoutError("timed out")

        def fail_json():
            raise ValueError("malformed JSON")

        mock_chain.return_value = [
            ("gemini", "gemini-3.1-flash-lite", fail_429),
            ("groq", "llama-3.3-70b-versatile", fail_timeout),
            ("openrouter", "gemma:free", fail_json),
        ]
        res = route_llm_json("test", meta={}, deterministic_fallback={"ok": True}, max_retries=0)
    assert res["ai_status"] == "fallback_deterministic"
    assert res["provider_used"] == "deterministic"
    assert res["data"] == {"ok": True}
    assert "429" in res["error_notes"]


def test_critique_draft_flags_hype_stale_copy_and_hallucinations():
    ipo = _sample_ipo()
    bad_draft = {
        "bull_thesis": ["Guaranteed 99.5% jackpot gain! Watch before 4:15 PM today."],
        "bear_thesis": ["No major issues."],
        "decision_judge": {
            "verdict": "STRONG_APPLY",
            "conviction_pct": 95,
            "reasoning_narrative": "Looks unstoppable at 77.4x QIB.",
            "what_would_change_my_mind": "Nothing.",
            "missing_evidence": [],
        },
        "lessons_applied": "N/A",
        "provider_used": "gemini",
        "generated_at_ist": "31 Dec 2026, 03:00 PM IST",
    }
    from src.cognitive_guard import build_fact_packet

    issues = critique_draft(bad_draft, build_fact_packet(ipo))
    assert any("unverified_numbers" in i for i in issues)
    assert any("stale_intraday_copy" in i for i in issues)
    assert any("hype_tone_detected" in i for i in issues)
    assert any("missed_contradiction" in i for i in issues)


def test_reflection_loop_caps_at_2_passes_and_falls_back():
    now_dt = datetime(2026, 12, 31, 15, 0, tzinfo=IST)
    ipo = _sample_ipo()
    hallucinated_resp = {
        "provider_used": "gemini",
        "data": {
            "bull_thesis": ["Surged to 55.2x QIB!"],
            "bear_thesis": ["High GMP vs low QIB risk."],
            "decision_judge": {
                "verdict": "STRONG_APPLY",
                "conviction_pct": 88,
                "reasoning_narrative": "Massive 55.2x institutional demand.",
                "what_would_change_my_mind": "GMP reversal.",
                "missing_evidence": [],
            },
        },
    }
    with patch("src.reflection.route_llm_json", return_value=hallucinated_resp) as mock_route:
        res = run_bounded_reflection(ipo, meta={}, now_ist=now_dt, max_passes=5, use_llm=True)
    # Hard capped at 2 passes even when caller asks for 5
    assert mock_route.call_count == 2
    assert res["passes_used"] == 2
    assert res["used_fallback"] is True
    assert res["analysis"]["provider_used"] == "deterministic"


def test_self_heal_preserves_last_known_good_and_writes_health_log(tmp_path: Path):
    def boom():
        raise RuntimeError("HTTP 429")

    def empty():
        return []

    lkg = [{"name": "Cached IPO", "gmp_pct": 12.0}]
    data, entry = fetch_with_self_heal(
        "ipowatch",
        primary_fn=boom,
        secondary_fn=empty,
        last_known_good=lkg,
        backoff_seconds=0.0,
    )
    assert data == lkg
    assert entry["status"] == "stale_lkg"
    assert entry["stale_source"] is True

    # Secondary recovers cleanly
    sec = [{"name": "Recovered IPO", "gmp_pct": 15.0}]
    data2, entry2 = fetch_with_self_heal(
        "chittorgarh",
        primary_fn=boom,
        secondary_fn=lambda: sec,
        last_known_good=lkg,
        backoff_seconds=0.0,
    )
    assert data2 == sec
    assert entry2["status"] == "fallback_ok"
    assert entry2["fallback_used"] is True

    hp = tmp_path / "health.json"
    write_health_log([entry, entry2], path=hp)
    loaded = json.loads(hp.read_text(encoding="utf-8"))
    assert loaded["degraded_count"] == 2
    assert len(loaded["sources"]) == 2
