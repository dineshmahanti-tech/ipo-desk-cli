import json
from unittest.mock import patch

from src.ingest import fetch_multi_source_bundle
from src.sources.calendar import parse_calendar_html
from src.sources.cmp import fetch_symbol_cmp, refresh_recent_listings_cmp
from src.sources.gmp import parse_gmp_html, reconcile_gmp_quotes
from src.sources.subscriptions import parse_subscription_html
from update_data import merge_gmp_quotes


def test_parse_gmp_html_and_reconcile_spread():
    html_a = """
    <table>
      <tr><th>IPO</th><th>Price</th><th>GMP</th></tr>
      <tr><td>Alpha Tech Ltd</td><td>₹100 - ₹110</td><td>₹30 (+27.3%)</td></tr>
      <tr><td>Beta Foods</td><td>₹50</td><td>₹5</td></tr>
    </table>
    """
    html_b = """
    <table>
      <tr><th>Name</th><th>Price Band</th><th>GMP</th></tr>
      <tr><td>Alpha Tech IPO</td><td>110</td><td>₹45 (+40.9%)</td></tr>
    </table>
    """
    qa = parse_gmp_html(html_a, source_url="https://src-a.test")
    qb = parse_gmp_html(html_b, source_url="https://src-b.test")
    assert len(qa) == 2
    assert qa[1]["gmp_pct"] == 10.0  # inferred from ₹5 / ₹50

    rec = reconcile_gmp_quotes(qa + qb)
    alpha = rec["alpha tech"]
    assert alpha["gmp_source_count"] == 2
    assert alpha["gmp_min"] == 30.0
    assert alpha["gmp_max"] == 45.0
    assert alpha["gmp_amount"] == 37.5
    assert "GMP varies" in alpha["gmp_spread_warning"]


def test_parse_subscription_html_with_sub_buckets():
    html = """
    <table>
      <tr><th>Company</th><th>QIB</th><th>bNII</th><th>sNII</th><th>NII</th><th>Retail</th><th>Emp</th><th>Total</th></tr>
      <tr><td>Gamma Infra</td><td>12.5x</td><td>18.2x</td><td>9.4x</td><td>15.0x</td><td>4.2x</td><td>1.8x</td><td>9.1x</td></tr>
    </table>
    """
    rows = parse_subscription_html(html, source_url="https://sub.test")
    assert len(rows) == 1
    assert rows[0]["sub_bnii"] == 18.2
    assert rows[0]["sub_snii"] == 9.4
    assert rows[0]["sub_employee"] == 1.8


def test_parse_calendar_html_discovers_upcoming_ipo():
    html = """
    <table>
      <tr><th>Issuer Company</th><th>Open</th><th>Close</th><th>Listing</th><th>Price Band</th><th>Lot</th><th>Size (Cr)</th><th>Exchange</th><th>Registrar</th></tr>
      <tr><td>Nova Energy Ltd</td><td>2 Jan 2027</td><td>5 Jan 2027</td><td>8 Jan 2027</td><td>₹200 - ₹210</td><td>71</td><td>₹600 Cr</td><td>BSE, NSE</td><td>KFinTech</td></tr>
      <tr><td>Micro Spark SME</td><td>3 Jan 2027</td><td>6 Jan 2027</td><td>9 Jan 2027</td><td>₹80</td><td>1600</td><td>₹32 Cr</td><td>NSE SME</td><td>Bigshare</td></tr>
    </table>
    """
    rows = parse_calendar_html(html, source_url="https://cal.test")
    assert len(rows) == 2
    assert rows[0]["is_sme"] is False
    assert rows[0]["cutoff_price"] == "₹210"
    assert rows[0]["shares"] == 71
    assert rows[1]["is_sme"] is True


def test_fetch_symbol_cmp_and_refresh():
    fake_chart = json.dumps({"chart": {"result": [{"meta": {"regularMarketPrice": 192.45}}]}})
    with patch("src.sources.cmp.fetch_url_text", return_value=(fake_chart, None)):
        price = fetch_symbol_cmp("ANJALILAB")
        assert price == 192.45
        recent = [{"name": "Anjali Labtech", "symbol": "ANJALILAB", "issue_price": "₹120", "current_price": "₹180"}]
        count = refresh_recent_listings_cmp(recent)
        assert count == 1
        assert recent[0]["current_price"] == "₹192.45"
        assert recent[0]["current_gain"] == "+60.4%"


def test_merge_gmp_quotes_updates_profit():
    ipos = [{"name": "Oswal Cables", "shares": 141, "gmp_amount": 0.0, "gmp_pct": 0.0}]
    gmp_map = {
        "oswal cables": {
            "gmp_amount": 10.0,
            "gmp_pct": 9.4,
            "gmp_min": 9.0,
            "gmp_max": 11.0,
            "gmp_source_count": 2,
            "gmp_sources": ["https://a", "https://b"],
            "gmp_spread_warning": "",
            "gmp_text": "₹10 (+9.4%)",
        }
    }
    matched = merge_gmp_quotes(ipos, gmp_map)
    assert matched == 1
    assert ipos[0]["gmp_profit"] == "~₹1,410 / lot"
    assert ipos[0]["gmp_source_count"] == 2


def test_fetch_multi_source_bundle_reports_health():
    with (
        patch("src.ingest.fetch_live_ipo_telemetry", return_value={"status": "stale", "fetch_status": "failed", "source_url": "https://s", "error_message": "err", "ipos": []}),
        patch("src.ingest.fetch_live_gmp", return_value={"status": "failed", "gmp_map": {}, "sources": []}),
        patch("src.ingest.fetch_upcoming_calendar", return_value={"status": "failed", "ipos": [], "sources": []}),
    ):
        bundle = fetch_multi_source_bundle(timeout=1, retries=0)
    assert "sources_health" in bundle
    assert bundle["sources_health"]["subscriptions"]["status"] == "failed"
    assert bundle["sources_health"]["gmp"]["status"] == "failed"
    assert bundle["sources_health"]["calendar"]["status"] == "failed"


def test_parse_gmp_html_nextjs_rsc_escaped_json():
    html = (
        '<script>self.__next_f.push([1,"data:[{\\"~ipo_name\\":\\"Sample Cables\\",'
        '\\"~ipo_status1\\":\\"C\\",\\"Price (₹)\\":\\"200\\",'
        '\\"~gmp_percent_calc\\":\\"12.5\\",\\"GMP\\":\\"<b>&#8377;25</b>\\"},'
        '{\\"~ipo_name\\":\\"Withdrawn Co\\",\\"~ipo_status1\\":\\"W\\",'
        '\\"Price (₹)\\":\\"100\\",\\"~gmp_percent_calc\\":\\"5.0\\"}]"])</script>'
    )
    rows = parse_gmp_html(html, source_url="https://www.investorgain.com/report/live-ipo-gmp/331/")
    assert len(rows) == 1
    assert rows[0]["name"] == "Sample Cables"
    assert rows[0]["gmp_amount"] == 25.0
    assert rows[0]["gmp_pct"] == 12.5
    assert rows[0]["price_high"] == 200.0
