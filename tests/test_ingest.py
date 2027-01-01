import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.ingest import (
    fetch_live_ipo_telemetry,
    parse_subscription_html,
    validate_dashboard_schema,
)


def test_validate_dashboard_schema_valid():
    fixture_path = Path("tests/fixtures/sample_ipo.json")
    assert fixture_path.exists()
    data = json.loads(fixture_path.read_text(encoding="utf-8"))
    assert validate_dashboard_schema(data) is True


def test_validate_dashboard_schema_invalid():
    assert validate_dashboard_schema(None) is False
    assert validate_dashboard_schema({}) is False
    assert validate_dashboard_schema({"ipos": "not-a-list"}) is False
    assert validate_dashboard_schema({"ipos": [{"not-name": 123}]}) is False
    assert validate_dashboard_schema({"ipos": [{"name": ""}]}) is False
    assert validate_dashboard_schema({"ipos": [{"name": 123}]}) is False


def test_parse_subscription_html_extracts_rows():
    html = """
    <html><body>
      <table>
        <tr><th>Company</th><th>QIB</th><th>NII</th><th>Retail</th><th>Total</th><th>Size (Cr)</th><th>Close</th></tr>
        <tr><td>Acme Tech Ltd</td><td>14.5x</td><td>9.2x</td><td>3.1x</td><td>8.4x</td><td>₹520 Cr</td><td>31 Dec</td></tr>
        <tr><td>Mini Foods SME</td><td>2.0x</td><td>4.5x</td><td>6.0x</td><td>4.2x</td><td>42</td><td>2 Jan</td></tr>
      </table>
    </body></html>
    """
    rows = parse_subscription_html(html, source_url="https://example.test")
    assert len(rows) == 2
    assert rows[0]["name"] == "Acme Tech Ltd"
    assert rows[0]["is_sme"] is False
    assert rows[0]["sub_qib"] == 14.5
    assert rows[0]["sub_total"] == "8.40x"
    assert rows[1]["is_sme"] is True
    assert rows[1]["issue_size_cr"] == 42.0


def test_fetch_live_ipo_telemetry_handles_offline_without_network():
    with patch("src.ingest.urllib.request.urlopen", side_effect=OSError("network down")):
        telemetry = fetch_live_ipo_telemetry(timeout=1, retries=0)
    assert telemetry["fetch_status"] == "failed"
    assert telemetry["status"] == "stale"
    assert telemetry["ipos"] == []
    assert telemetry["error_message"]


def test_fetch_live_ipo_telemetry_partial_when_html_unparseable():
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.read.return_value = b"<html><body>No table here</body></html>"
    mock_resp.__enter__.return_value = mock_resp
    with patch("src.ingest.urllib.request.urlopen", return_value=mock_resp):
        telemetry = fetch_live_ipo_telemetry(timeout=1, retries=0)
    assert telemetry["fetch_status"] == "partial"
    assert telemetry["ipos"] == []
