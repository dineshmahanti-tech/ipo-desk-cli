from src.sources.subscriptions import parse_subscription_html
from update_data import merge_live_ipos


def test_subscription_col_nii_excludes_bnii_snii():
    html = """
    <table>
      <tr><th>Company</th><th>QIB</th><th>bNII</th><th>sNII</th><th>NII</th><th>Retail</th><th>Total</th></tr>
      <tr><td>Delta Corp</td><td>5.0x</td><td>18.0x</td><td>7.0x</td><td>12.5x</td><td>3.0x</td><td>6.2x</td></tr>
    </table>
    """
    rows = parse_subscription_html(html, source_url="https://test.local")
    assert len(rows) == 1
    assert rows[0]["sub_bnii"] == 18.0
    assert rows[0]["sub_snii"] == 7.0
    assert rows[0]["sub_nii"] == 12.5


def test_merge_live_ipos_overwrites_placeholders_and_upgrades_sme():
    existing = [
        {
            "name": "Conceptia Technologies",
            "sector": "Mainboard",
            "is_sme": False,
            "price_band": "TBD",
            "cutoff_price": "₹0",
            "listing_date": "TBD",
            "allotment_date": "TBD",
            "shares": 1600,
        }
    ]
    live = [
        {
            "name": "Conceptia Technologies NSE SME",
            "is_sme": True,
            "price_band": "₹81",
            "cutoff_price": "₹81",
            "listing_date": "4 Jan 2027",
            "allotment_date": "31 Dec 2026",
            "shares": 1600,
        }
    ]
    merged = merge_live_ipos(existing, live)
    item = merged[0]
    assert item["is_sme"] is True
    assert item["sector"] == "SME"
    assert item["max_day1_move"] == "5% Circuit"
    assert item["price_band"] == "₹81"
    assert item["cutoff_price"] == "₹81"
    assert item["listing_date"] == "4 Jan 2027"
    assert item["allotment_date"] == "31 Dec 2026"
