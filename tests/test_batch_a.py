from pathlib import Path

from src.sources.gmp import parse_gmp_html
from update_data import DashboardPayload

ROOT = Path(__file__).resolve().parent.parent


def test_dashboard_payload_has_schema_version_2():
    payload = DashboardPayload(
        last_updated_ist="31 Dec 2026, 10:00 AM IST",
        market_mood="NEUTRAL",
        market_mood_plain="Balanced",
        ipos=[],
    )
    assert payload.schema_version == "2.0"


def test_golden_fixture_investorgain_rsc():
    fixture = ROOT / "tests" / "fixtures" / "investorgain_rsc_sample.html"
    rows = parse_gmp_html(fixture.read_text(encoding="utf-8"), source_url="fixture://investorgain")
    names = [r["name"] for r in rows]
    assert names == ["Golden Mainboard IPO", "Golden SME IPO"]
    assert rows[0]["gmp_amount"] == 27.0
    assert rows[1]["gmp_pct"] == 35.0


def test_index_html_has_registrars_og_tags_disclaimer_and_shortcuts():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "skylinerta.com" in html
    assert "maashitla.com" in html
    assert 'property="og:title"' in html
    assert "not SEBI-registered investment advice" in html
    assert 'id="shortcuts-modal"' in html
