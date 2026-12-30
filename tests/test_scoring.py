from update_data import DashboardPayload, IpoEntry, compute_verdict
from src.analyzer import IPOMetrics, evaluate_ipo


def test_small_cap_below_250cr_flagged():
    rules = {"scoring": {"small_cap_circuit_cr": 250.0, "min_gmp_pct_apply": 15.0}}
    verdict, color = compute_verdict({"issue_size_cr": 150.0, "gmp_pct": 5.3, "ofs_pct": 20, "sub_qib": 15.2}, rules)
    assert verdict == "SKIP / SMALL CAP"
    assert color == "amber"


def test_full_ofs_low_gmp_skipped():
    rules = {"scoring": {"small_cap_circuit_cr": 250.0, "min_gmp_pct_apply": 15.0}}
    verdict, color = compute_verdict({"issue_size_cr": 429.0, "gmp_pct": 1.5, "ofs_pct": 100, "sub_qib": 0.79}, rules)
    assert verdict == "SKIP FOR NOW"
    assert color == "red"


def test_strong_apply_threshold():
    rules = {"scoring": {"min_qib_strong_apply": 10.0, "min_gmp_pct_apply": 15.0}}
    verdict, color = compute_verdict({"issue_size_cr": 800.0, "gmp_pct": 22.0, "ofs_pct": 10, "sub_qib": 14.0}, rules)
    assert verdict == "STRONG APPLY"
    assert color == "green"


def test_analyzer_scoring_breakdown():
    sample = IPOMetrics(
        name="Test Strong IPO",
        board="mainboard",
        issue_price=100.0,
        gmp=30.0,
        gmp_pct=30.0,
        qib_subscription=15.0,
        nii_subscription=12.0,
        retail_subscription=4.0,
        lot_size=100,
        ofs_pct=10,
        sentiment_mood="Bullish"
    )
    result = evaluate_ipo(sample)
    assert result["score_num"] >= 4
    assert "breakdown" in result
    assert result["breakdown"]["gmp"] == 1.0


def test_dashboard_payload_validation():
    ipo = IpoEntry(
        name="Test IPO",
        verdict="WATCH TILL 4 PM",
        badge_color="amber",
        plain_reason="Sample check",
        issue_size="₹500 Cr",
        fresh_pct=70,
        ofs_pct=30,
        price_band="₹100 - ₹110",
        cutoff_price="₹110",
        lot_cost="₹14,960",
        max_day1_move="20% Max Move",
        close_date="30 Dec",
        listing_date="04 Jan",
        sub_total="2.0x",
    )
    payload = DashboardPayload(
        last_updated_ist="30 Dec 2026, 10:30 AM IST",
        market_mood="NEUTRAL",
        market_mood_plain="Steady tape",
        ipos=[ipo],
    )
    assert payload.status == "live"
    assert payload.ipos[0].name == "Test IPO"
