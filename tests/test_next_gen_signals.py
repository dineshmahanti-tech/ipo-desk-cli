from datetime import datetime, timedelta, timezone

from src.case_match import match_similar_past_cases
from src.self_heal import evaluate_source_drift
from src.velocity import compute_divergence_and_surge_signals

IST = timezone(timedelta(hours=5, minutes=30))


def test_divergence_hype_risk_and_smart_money():
    now_pm = datetime(2027, 1, 1, 14, 30, tzinfo=IST)

    hype = compute_divergence_and_surge_signals(
        {"sub_qib": 0.5, "gmp_pct": 25.0, "ofs_pct": 30},
        qib_velocity_per_hr=0.2,
        now_ist=now_pm,
    )
    assert hype["gmp_qib_divergence"] == "hype_risk"
    assert "hype risk" in hype["divergence_warning"].lower()
    assert 0 <= hype["late_surge_probability_pct"] <= 95

    ofs_trap = compute_divergence_and_surge_signals(
        {"sub_qib": 4.0, "gmp_pct": 20.0, "ofs_pct": 75},
        qib_velocity_per_hr=0.5,
        now_ist=now_pm,
    )
    assert ofs_trap["gmp_qib_divergence"] == "hype_risk"
    assert "ofs" in ofs_trap["divergence_warning"].lower()

    smart = compute_divergence_and_surge_signals(
        {"sub_qib": 18.0, "gmp_pct": 12.0, "ofs_pct": 15},
        qib_velocity_per_hr=4.0,
        now_ist=now_pm,
    )
    assert smart["gmp_qib_divergence"] == "smart_money"
    assert smart["late_surge_probability_pct"] >= 70


def test_historical_case_match_ranks_similar_gmp_and_verdict():
    records = [
        {"name": "Past Winner", "verdict": "STRONG APPLY", "gmp_day3_pct": 28.0, "actual_listing_pct": 31.0, "hit": True, "lesson": "Strong pop."},
        {"name": "Past Skip", "verdict": "SKIP", "gmp_day3_pct": 2.0, "actual_listing_pct": -1.5, "hit": True, "lesson": "Flat list."},
    ]
    res = match_similar_past_cases(
        {"name": "New Co", "verdict": "STRONG APPLY", "gmp_pct": 26.0},
        records,
        top_k=1,
    )
    assert len(res["matches"]) == 1
    assert res["matches"][0]["name"] == "Past Winner"
    assert "Past Winner" in res["summary"]

    empty_res = match_similar_past_cases({"name": "New Co", "gmp_pct": 10.0}, [])
    assert empty_res["matches"] == []


def test_evaluate_source_drift_auto_degrades_after_streak():
    entries = [
        {"source": "subscriptions", "status": "ok", "stale_source": False},
        {"source": "gmp", "status": "partial", "stale_source": True},
        {"source": "calendar", "status": "failed", "stale_source": True},
    ]
    out = evaluate_source_drift(entries, streak_map={"subscriptions": 0, "gmp": 3, "calendar": 1}, auto_degrade_threshold=3)
    by_src = {e["source"]: e for e in out}
    assert by_src["subscriptions"]["auto_degraded"] is False
    assert by_src["gmp"]["auto_degraded"] is True
    assert by_src["gmp"]["stale_streak"] == 3
    assert by_src["calendar"]["auto_degraded"] is True
