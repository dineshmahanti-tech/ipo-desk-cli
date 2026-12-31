from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.ev import compute_ev_metrics
from src.investor_intel import compute_smart_money_signal
from src.lifecycle import (
    classify_lifecycle_stage,
    graduate_listed_ipos,
    parse_ist_date,
)
from src.sources.subscriptions import parse_subscription_html

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime(2026, 12, 31, 10, 0, tzinfo=IST)


def test_sentinel_2050_and_missing_dates_rejected_from_active():
    assert parse_ist_date("01 Jan 2050", default_year=2026, ref_month=12) is None
    assert parse_ist_date("31 Dec 2099", default_year=2026, ref_month=12) is None
    assert parse_ist_date("TBD", default_year=2026, ref_month=12) is None

    fake_ipo = {
        "name": "Ghost Sentinel IPO",
        "is_sme": False,
        "close_date": "01 Jan 2050",
        "lot_cost": "TBD",
        "lot_cost_num": 0,
    }
    assert classify_lifecycle_stage(fake_ipo, now_ist=NOW) == "unknown_date"
    active, _ = graduate_listed_ipos([fake_ipo], [], now_ist=NOW)
    assert active == []


def test_withdrawn_ipo_never_appears_in_active_list():
    withdrawn_ipo = {
        "name": "Example Withdrawn IPO",
        "status": "withdrawn",
        "close_date": "31 Dec 2026",
    }
    assert classify_lifecycle_stage(withdrawn_ipo, now_ist=NOW) == "withdrawn"
    active, _ = graduate_listed_ipos([withdrawn_ipo], [], now_ist=NOW)
    assert active == []


def test_sme_detection_checks_full_row_text():
    html = """
    <table>
      <tr><th>Company</th><th>Exchange</th><th>QIB</th><th>NII</th><th>Retail</th><th>Total</th><th>Size (Cr)</th><th>Close</th></tr>
      <tr><td>Alpha Paper</td><td>BSE SME</td><td>2.1x</td><td>0.5x</td><td>0.2x</td><td>0.4x</td><td>25</td><td>30 Dec 2026</td></tr>
    </table>
    """
    rows = parse_subscription_html(html)
    assert len(rows) == 1
    assert rows[0]["is_sme"] is True


def test_strong_qib_and_odds_guards_for_incomplete_or_undersubscribed():
    undersub = {
        "name": "Tiny Under IPO",
        "is_sme": False,
        "issue_size_cr": 90.0,
        "sub_qib": 13.14,
        "sub_total": "0.34x",
        "sub_retail": 0.12,
    }
    assert compute_smart_money_signal(undersub) == "Undersubscribed"

    sme_tiny = {
        "name": "Tiny SME IPO",
        "is_sme": True,
        "issue_size_cr": 25.0,
        "sub_qib": 15.0,
        "sub_total": "3.2x",
    }
    assert compute_smart_money_signal(sme_tiny) == "Small-Bucket QIB"

    incomplete = {
        "name": "Bad Date IPO",
        "lifecycle_stage": "unknown_date",
        "sub_retail": 0.2,
        "lot_cost_num": 0,
        "close_date": "TBD",
    }
    ev = compute_ev_metrics(incomplete)
    assert ev["retail_odds_label"] == "N/A (data incomplete)"
    assert ev["retail_odds_prob"] == 0.0


def test_index_html_suppresses_duplicate_badge_and_tbd_3x():
    html = (Path(__file__).resolve().parent.parent / "docs" / "index.html").read_text(encoding="utf-8")
    assert "sl === 'mainboard' || sl === 'sme' || sl === 'general'" in html
    assert "Lot/Price: <strong>Unavailable</strong>" in html
