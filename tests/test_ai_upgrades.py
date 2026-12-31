from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.ai_analyst import run_ai_analysis
from src.ai_postmortem import build_deterministic_lesson, enrich_track_record_postmortems
from src.briefing import classify_briefing_phase, generate_briefing
from src.sources.rhp_digest import build_rhp_digest, needs_rhp_digest

IST = timezone(timedelta(hours=5, minutes=30))


def test_rhp_digest_builds_once_and_caches():
    ipo = {
        "name": "Shriram Food Industry",
        "sector": "FMCG & Agri-Products",
        "is_sme": False,
        "fresh_pct": 100,
        "ofs_pct": 0,
        "issue_size_cr": 150.43,
        "cons": ["Flat GMP"],
    }
    assert needs_rhp_digest(ipo) is True
    digest = build_rhp_digest(ipo, now_ist=datetime(2026, 12, 30, 16, 0, tzinfo=IST))
    assert "Mainboard" in digest["business_summary"]
    assert "100% fresh" in digest["proceeds_use"]
    assert any("5% Day-1 circuit" in r for r in digest["key_risks"])
    ipo["rhp_digest"] = digest
    assert needs_rhp_digest(ipo) is False


def test_briefing_phases_and_bullets():
    assert classify_briefing_phase(datetime(2026, 12, 30, 9, 15, tzinfo=IST)) == "morning"
    assert classify_briefing_phase(datetime(2026, 12, 30, 13, 0, tzinfo=IST)) == "midday"
    assert classify_briefing_phase(datetime(2026, 12, 30, 15, 45, tzinfo=IST)) == "closing_call"
    assert classify_briefing_phase(datetime(2026, 12, 30, 18, 0, tzinfo=IST)) == "post_market"

    data = {
        "market_mood": "MIXED / CAREFUL",
        "summary": {"top_ev_name": "Alpha IPO", "top_ev_value": 520.0, "ai_top_pick": "Alpha IPO"},
        "ipos": [{"name": "Alpha IPO", "lifecycle_stage": "closing_today"}],
    }
    brief = generate_briefing(data, now_ist=datetime(2026, 12, 30, 15, 50, tzinfo=IST))
    assert brief["phase"] == "closing_call"
    assert any("4:15 PM" in b for b in brief["bullets"])
    assert any("Alpha IPO" in b for b in brief["bullets"])


def test_postmortem_lessons():
    records = [
        {"verdict": "STRONG APPLY", "gmp_day3_pct": 38.0, "actual_listing_pct": 49.8, "current_gain_pct": 54.6, "hit": True},
        {"verdict": "SKIP", "gmp_day3_pct": 4.0, "actual_listing_pct": 3.8, "current_gain_pct": 2.4, "hit": True},
    ]
    assert enrich_track_record_postmortems(records) == 2
    assert "Verdict validated" in records[0]["lesson"]
    assert "Discipline paid off" in records[1]["lesson"]
    assert enrich_track_record_postmortems(records) == 0


def test_ai_committee_fields_preserved(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    fake_output = {
        "top_pick": "Oswal Cables",
        "insights": [
            {
                "name": "Oswal Cables",
                "ai_bull_case": "Strong fresh-issue capital mix.",
                "ai_bear_case": "Muted QIB participation so far.",
                "ai_judge_verdict": "Watch till 4 PM",
                "ai_summary": "Balanced setup awaiting late QIB flow.",
                "ai_risk_flags": ["Low GMP"],
                "ai_exit_plan": "Avoid chasing open.",
                "ai_confidence": "medium",
            }
        ],
    }
    with (
        patch("src.ai_analyst._discover_gemini_models", return_value=["gemini-2.5-flash"]),
        patch("src.ai_analyst._call_gemini", return_value=fake_output),
    ):
        res = run_ai_analysis([{"name": "Oswal Cables"}], {}, force=True)
    assert res["status"] == "ok"
    item = res["insights"]["oswal cables"]
    assert item["ai_bull_case"] == "Strong fresh-issue capital mix."
    assert item["ai_bear_case"] == "Muted QIB participation so far."
    assert item["ai_judge_verdict"] == "Watch till 4 PM"
