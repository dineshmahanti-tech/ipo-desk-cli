from pathlib import Path
from unittest.mock import patch

from src.ingest import fetch_multi_source_bundle
from src.sources.allotment import REGISTRAR_URLS, check_allotment_statuses
from src.sources.common import load_source_urls

ROOT = Path(__file__).resolve().parent.parent


def test_load_source_urls_reads_rules_yaml_and_falls_back():
    gmp_urls = load_source_urls("gmp", ["https://fallback.example"])
    assert any("investorgain.com" in u for u in gmp_urls)
    assert load_source_urls("nonexistent_key_xyz", ["https://fallback.example"]) == ["https://fallback.example"]


def test_registrar_urls_include_skyline_and_maashitla():
    assert "skyline" in REGISTRAR_URLS
    assert "maashitla" in REGISTRAR_URLS


def test_fetch_multi_source_bundle_runs_cleanly_in_parallel():
    with (
        patch("src.ingest.fetch_live_ipo_telemetry", return_value={"status": "live", "fetch_status": "ok", "source_url": "https://s", "ipos": [{"name": "A"}]}),
        patch("src.ingest.fetch_live_gmp", return_value={"status": "ok", "gmp_map": {"a": {}}, "sources": []}),
        patch("src.ingest.fetch_upcoming_calendar", return_value={"status": "ok", "ipos": [{"name": "B"}], "sources": []}),
    ):
        bundle = fetch_multi_source_bundle(timeout=1, retries=0)
    assert bundle["fetch_status"] == "ok"
    assert bundle["sources_health"]["subscriptions"]["count"] == 1
    assert bundle["sources_health"]["gmp"]["count"] == 1
    assert bundle["sources_health"]["calendar"]["count"] == 1


def test_check_allotment_statuses_deduplicates_and_fetches_parallel():
    ipos = [
        {"name": "Alpha Test", "allotment_date": "30 Dec 2026", "allotment_status": "Pending", "allotment_url": "https://reg.example/a"},
        {"name": "Beta Test", "allotment_date": "30 Dec 2026", "allotment_status": "Pending", "allotment_url": "https://reg.example/a"},
    ]
    with patch("src.sources.allotment.fetch_url_text", return_value=("<div>Alpha Test is live</div>", None)) as mock_fetch:
        flipped = check_allotment_statuses(ipos, timeout=1)
    assert mock_fetch.call_count == 1
    assert flipped == 1
    assert ipos[0]["allotment_status"] == "Live"
    assert ipos[1]["allotment_status"] == "Pending"


def test_index_html_has_no_hardcoded_15000_lot_fallback():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "|| 15000;" not in html
