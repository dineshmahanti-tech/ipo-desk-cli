from datetime import datetime, timedelta, timezone

from src.ev import compute_ev_metrics
from src.investor_intel import compute_anchor_lockin_dates, compute_smart_money_signal
from src.reconcile import compute_gmp_spread_rs, reconcile_ipo_fields
from src.sync_utils import get_adaptive_poll_interval_minutes
from src.validators import check_subscription_monotonicity, detect_row_count_anomaly

IST = timezone(timedelta(hours=5, minutes=30))


def test_reconcile_flags_divergent_qib_and_gmp_spread():
    assert compute_gmp_spread_rs(10.0, 22.0) == 12.0
    base = {
        "name": "Divergent IPO",
        "is_sme": False,
        "sub_qib": 10.0,
        "sub_total": "5.00x",
        "gmp_amount": 20.0,
        "gmp_min": 10.0,
        "gmp_max": 30.0,
        "gmp_spread_warning": "GMP varies across 2 sources",
    }
    sources = [{"name": "Divergent IPO", "is_sme": False, "sub_qib": 15.0, "sub_total": "8.00x", "source_url": "https://b"}]
    conf, conflicts = reconcile_ipo_fields(base, sources)
    assert conf == "divergent"
    assert any("QIB divergence" in c for c in conflicts)
    assert any("Total sub divergence" in c for c in conflicts)


def test_monotonicity_guard_and_row_anomaly():
    assert check_subscription_monotonicity(10.0, 12.0) is True
    assert check_subscription_monotonicity(10.0, 9.0) is True
    assert check_subscription_monotonicity(10.0, 7.0) is False
    assert check_subscription_monotonicity(10.0, 7.0, is_correction=True) is True

    assert detect_row_count_anomaly("gmp", 35, 40) == ""
    assert "anomaly" in detect_row_count_anomaly("gmp", 5, 40)


def test_ev_uses_exact_retail_applications_when_available():
    ipo = {
        "sub_retail": 5.0,
        "retail_applications": 100000,
        "retail_lots_offered": 10000,
        "shares": 100,
        "gmp_amount": 20.0,
    }
    ev = compute_ev_metrics(ipo, charges_rs=40.0)
    assert ev["retail_odds_prob"] == 0.1
    assert ev["retail_odds_label"] == "~1 in 10 (10%)"


def test_smart_money_bnii_vs_snii_and_anchor_lockin():
    ipo = {"sub_qib": 1.5, "sub_bnii": 9.0, "sub_snii": 4.0, "sub_nii": 7.0, "sub_retail": 3.0, "sub_total": "4.0x"}
    assert compute_smart_money_signal(ipo) == "bNII Smart Money"
    locks = compute_anchor_lockin_dates("28 Dec 2026", now_dt=datetime(2026, 12, 31, 10, 0, tzinfo=IST))
    assert locks["anchor_lockin_30d"] == "27 Jan 2027"
    assert locks["anchor_lockin_90d"] == "28 Mar 2027"


def test_adaptive_poll_interval_windows():
    assert get_adaptive_poll_interval_minutes(datetime(2026, 12, 30, 9, 45, tzinfo=IST)) == 10   # Listing morning
    assert get_adaptive_poll_interval_minutes(datetime(2026, 12, 30, 15, 30, tzinfo=IST)) == 10  # Day-3 closing rush
    assert get_adaptive_poll_interval_minutes(datetime(2026, 12, 30, 12, 0, tzinfo=IST)) == 30   # Normal market
    assert get_adaptive_poll_interval_minutes(datetime(2026, 12, 30, 19, 30, tzinfo=IST)) == 15  # Allotment evening
    assert get_adaptive_poll_interval_minutes(datetime(2026, 12, 27, 12, 0, tzinfo=IST)) is None # Sunday
