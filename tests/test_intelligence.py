import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from src.ai_analyst import run_ai_analysis, should_run_ai
from src.ev import (
    compute_ev_metrics,
    compute_red_flags,
    compute_track_record_summary,
    compute_velocity_deltas,
)
from src.lifecycle import classify_lifecycle_stage, graduate_listed_ipos, parse_ist_date
from src.validators import recompute_lot_cost, validate_ipo_invariants

IST = timezone(timedelta(hours=5, minutes=30))


def test_recompute_lot_cost_fixes_drift():
    ipo = {"name": "Shriram Food Industry", "shares": 260, "cutoff_price": "₹57", "lot_cost_num": 160000, "lot_cost": "₹1,60,000"}
    recompute_lot_cost(ipo)
    assert ipo["lot_cost_num"] == 14820
    assert ipo["lot_cost"] == "₹14,820"


def test_recompute_lot_cost_preserves_decimal_cutoff():
    ipo = {"name": "Decimal Price IPO", "shares": 141, "cutoff_price": "₹106.50", "lot_cost_num": 0}
    recompute_lot_cost(ipo)
    assert ipo["lot_cost_num"] == 15016


def test_parse_ist_date_handles_year_rollover():
    dec_dt = parse_ist_date("30 Dec", default_year=2027, ref_month=1)
    assert dec_dt is not None and dec_dt.year == 2026 and dec_dt.month == 12
    jan_dt = parse_ist_date("4 Jan", default_year=2026, ref_month=12)
    assert jan_dt is not None and jan_dt.year == 2027 and jan_dt.month == 1


def test_validate_invariants_catches_bad_mainboard_lot():
    bad = {
        "name": "Wrong IPO",
        "is_sme": False,
        "shares": 2000,
        "cutoff_price": "₹80",
        "lot_cost_num": 160000,
        "fresh_pct": 100,
        "ofs_pct": 0,
        "issue_size_cr": 150.0,
        "max_day1_move": "20% Max Move",
    }
    warnings = validate_ipo_invariants(bad)
    assert any("Mainboard lot cost" in w for w in warnings)
    assert any("5% Day-1 circuit" in w for w in warnings)


def test_docs_data_json_has_zero_invariant_warnings():
    data = json.loads(Path("docs/data.json").read_text(encoding="utf-8"))
    for ipo in data["ipos"]:
        warnings = validate_ipo_invariants(ipo)
        assert warnings == [], f"Invariant warnings for {ipo.get('name')}: {warnings}"
    shriram = next(i for i in data["ipos"] if i["name"] == "Shriram Food Industry")
    assert shriram["is_sme"] is False
    assert shriram["lot_cost_num"] == 14820
    assert shriram["shares"] == 260


def test_lifecycle_stage_and_graduation():
    now = datetime(2026, 12, 30, 14, 0, tzinfo=IST)
    closing = {"name": "Today IPO", "countdown_target": "2026-12-30T17:00:00+05:30", "listing_date": "4 Jan 2027"}
    upcoming = {"name": "Next IPO", "open_date": "2 Jan 2027", "close_date": "5 Jan 2027", "listing_date": "8 Jan 2027"}
    listed = {"name": "Done IPO", "close_date": "20 Dec 2026", "listing_date": "28 Dec 2026", "cutoff_price": "₹100", "gmp_pct": 25.0, "verdict": "STRONG APPLY"}

    assert classify_lifecycle_stage(closing, now) == "closing_today"
    assert classify_lifecycle_stage(upcoming, now) == "upcoming"
    assert classify_lifecycle_stage(listed, now) == "listed"

    active, recent = graduate_listed_ipos([closing, upcoming, listed], [], now_ist=now)
    assert len(active) == 2
    assert len(recent) == 1
    assert recent[0]["name"] == "Done IPO"


def test_ev_velocity_and_red_flags():
    ipo = {
        "name": "Alpha IPO",
        "is_sme": False,
        "issue_size_cr": 180.0,
        "ofs_pct": 100,
        "sub_retail": 4.0,
        "shares": 100,
        "gmp_amount": 30.0,
        "gmp_pct": 15.0,
        "sub_qib": 12.0,
    }
    ev = compute_ev_metrics(ipo, charges_rs=40.0)
    assert ev["retail_odds_prob"] == 0.25
    assert ev["net_gain_per_lot"] == 2960.0
    assert ev["ev_per_pan"] == 740.0

    history = [{"ipos": [{"name": "Alpha IPO", "qib": 2.0, "gmp_pct": 22.0}]}]
    vel = compute_velocity_deltas("Alpha IPO", 12.0, 15.0, history)
    assert vel["delta_qib"] == 10.0
    assert vel["delta_gmp_pct"] == -7.0

    ipo.update(vel)
    flags = compute_red_flags(ipo)
    assert "100% OFS" in flags
    assert any("5% Circuit" in f for f in flags)
    assert any("Fading GMP" in f for f in flags)


def test_track_record_summary():
    records = [
        {"verdict": "STRONG APPLY", "actual_listing_pct": 40.0, "hit": True},
        {"verdict": "SKIP", "actual_listing_pct": 2.0, "hit": True},
        {"verdict": "STRONG APPLY", "actual_listing_pct": -3.0, "hit": False},
    ]
    summary = compute_track_record_summary(records)
    assert summary["total"] == 3
    assert summary["hits"] == 2
    assert summary["hit_rate_pct"] == 66.7
    assert summary["avg_apply_gain_pct"] == 18.5
    assert summary["avg_skip_gain_pct"] == 2.0


def test_ai_analyst_cooldown_and_mocked_response(monkeypatch):
    now = datetime(2026, 12, 30, 15, 0, tzinfo=IST)
    recent_iso = (now - timedelta(minutes=10)).isoformat()
    old_iso = (now - timedelta(minutes=35)).isoformat()

    assert should_run_ai({"ai_last_run_iso": recent_iso}, now_ist=now, interval_minutes=30) is False
    assert should_run_ai({"ai_last_run_iso": old_iso}, now_ist=now, interval_minutes=30) is True

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    fake_output = {
        "top_pick": "Alpha IPO",
        "insights": [
            {
                "name": "Alpha IPO",
                "ai_summary": "Balanced demand with healthy listing buffer.",
                "ai_risk_flags": ["Moderate valuation"],
                "ai_exit_plan": "Book 50% on open spike.",
                "ai_confidence": "medium",
            }
        ],
    }
    with (
        patch("src.ai_analyst._discover_gemini_models", return_value=["gemini-2.5-flash"]),
        patch("src.ai_analyst._call_gemini", return_value=fake_output),
    ):
        res = run_ai_analysis([{"name": "Alpha IPO"}], {"ai_last_run_iso": old_iso}, now_ist=now)
    assert res["status"] == "ok"
    assert res["top_pick"] == "Alpha IPO"
    assert "alpha ipo" in res["insights"]
