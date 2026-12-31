from datetime import datetime, timedelta, timezone

from src.listing_day import compute_listing_day_playbook
from src.sources.gmp import parse_gmp_html

IST = timezone(timedelta(hours=5, minutes=30))


def test_listing_day_playbook_detects_listing_today():
    now = datetime(2027, 1, 4, 9, 15, tzinfo=IST)
    ipo = {"name": "Oswal Cables", "listing_date": "4 Jan 2027", "gmp_pct": 28.0, "is_sme": False, "issue_size_cr": 435.0}
    info = compute_listing_day_playbook(ipo, now_ist=now)
    assert info["is_listing_today"] is True
    assert info["listing_circuit"] == "20% Max Move"
    assert "50%" in info["listing_playbook"]


def test_listing_day_playbook_5pct_small_cap():
    now = datetime(2027, 1, 4, 9, 15, tzinfo=IST)
    ipo = {"name": "Shriram Food Industry", "listing_date": "4 Jan 2027", "gmp_pct": 0.0, "is_sme": False, "issue_size_cr": 150.43}
    info = compute_listing_day_playbook(ipo, now_ist=now)
    assert info["is_listing_today"] is True
    assert info["listing_circuit"] == "5% Circuit"
    assert "[5% Circuit]" in info["listing_playbook"]


def test_parse_gmp_html_inline_json_fallback():
    html = '<script>window.__DATA__ = [{"company_name":"Nova Energy","gmp":"42.5"}];</script>'
    rows = parse_gmp_html(html, source_url="https://example.test")
    assert len(rows) == 1
    assert rows[0]["name"] == "Nova Energy"
    assert rows[0]["gmp_amount"] == 42.5
