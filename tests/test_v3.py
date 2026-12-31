from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.ai_analyst import (
    check_ai_hallucination,
    compute_ipos_fingerprint,
    run_ai_analysis,
)
from src.investor_intel import (
    compute_anchor_lockin_dates,
    compute_category_strategy,
    compute_smart_money_signal,
)
from src.sources.allotment import check_allotment_statuses, detect_live_allotment_in_html

IST = timezone(timedelta(hours=5, minutes=30))


def test_allotment_detection_and_poller():
    html = "<select><option>Oswal Cables Limited</option><option>Other Co</option></select>"
    assert detect_live_allotment_in_html("Oswal Cables", html) is True
    assert detect_live_allotment_in_html("Transline Technologies", html) is False

    ipos = [
        {"name": "Oswal Cables", "allotment_date": "31 Dec 2026", "allotment_status": "Pending", "allotment_url": "https://reg.test"}
    ]
    with patch("src.sources.allotment.fetch_url_text", return_value=(html, None)):
        flipped = check_allotment_statuses(ipos, now_ist=datetime(2026, 12, 31, 10, 0, tzinfo=IST))
    assert flipped == 1
    assert ipos[0]["allotment_status"] == "Live"
    assert ipos[0]["lifecycle_stage"] == "allotment_out"


def test_anchor_lockin_dates():
    dates = compute_anchor_lockin_dates("31 Dec 2026", now_dt=datetime(2026, 12, 31, 9, 0, tzinfo=IST))
    assert dates["anchor_lockin_30d"] == "30 Jan 2027"
    assert dates["anchor_lockin_90d"] == "31 Mar 2027"


def test_smart_money_signal():
    assert compute_smart_money_signal({"sub_qib": 23.0, "sub_nii": 18.0, "sub_bnii": 21.8, "sub_retail": 4.3}) == "Institutional-Led"
    assert compute_smart_money_signal({"sub_qib": 1.2, "sub_nii": 20.0, "sub_bnii": 30.0, "sub_snii": 10.0, "sub_retail": 3.0}) == "bNII Smart Money"
    assert compute_smart_money_signal({"sub_qib": 0.5, "sub_nii": 1.0, "sub_retail": 15.0}) == "Retail-Crowded"
    assert compute_smart_money_signal({"sub_qib": 0.4, "sub_nii": 0.5, "sub_retail": 0.8}) == "Quiet Demand"


def test_category_strategy_mainboard():
    ipo = {
        "is_sme": False,
        "lot_cost_num": 14946,
        "shares": 141,
        "gmp_amount": 25.0,
        "sub_retail": 6.0,
        "sub_snii": 3.0,
        "sub_bnii": 4.0,
    }
    strat = compute_category_strategy(ipo, charges_rs=40.0)
    assert strat["retail_capital"] == 14946
    assert strat["snii_capital"] > 200000
    assert strat["bnii_capital"] > 1000000
    assert strat["recommended"] == "sNII (>₹2L) favorable"


def test_ai_fingerprint_skips_unchanged_and_hallucination_guard(monkeypatch):
    ipos = [{"name": "Alpha", "sub_qib": 12.0, "sub_retail": 3.0, "gmp_pct": 18.0, "verdict": "STRONG APPLY", "score_num": 4.2}]
    fp = compute_ipos_fingerprint(ipos)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    old_iso = (datetime.now(IST) - timedelta(minutes=60)).isoformat()
    res = run_ai_analysis(ipos, {"ai_last_run_iso": old_iso, "ai_last_fingerprint": fp, "ai_status": "ok"})
    assert res["status"] == "skipped"
    assert res["reason"] == "unchanged_data_quota_saved"

    assert check_ai_hallucination("GMP is 18.0% with strong 12.0x QIB.", ipos[0]) is True
    assert check_ai_hallucination("Guaranteed 85% listing pop!", ipos[0]) is False
