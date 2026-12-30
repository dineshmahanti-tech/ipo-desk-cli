import json
from pathlib import Path
from unittest.mock import patch

from src.rollback import (
    atomic_write_json,
    backup_path_for,
    rollback_from_backup,
    save_backup,
    should_reject_wipe,
)
from src.sources.browser import fetch_rendered_html
from src.sources.regime import compute_market_regime, fetch_nifty_5d_change_pct


def test_atomic_write_and_rollback(tmp_path: Path):
    target = tmp_path / "data.json"
    atomic_write_json(target, {"status": "live", "ipos": [{"name": "A"}]})
    save_backup(target)
    assert backup_path_for(target).exists()

    # Simulate corruption / bad write
    target.write_text("{corrupt", encoding="utf-8")
    assert rollback_from_backup(target) is True
    restored = json.loads(target.read_text(encoding="utf-8"))
    assert restored["status"] == "live"
    assert restored["ipos"][0]["name"] == "A"


def test_should_reject_wipe():
    assert should_reject_wipe([{"name": "A"}], [], graduated_count=0) is True
    assert should_reject_wipe([{"name": "A"}], [], graduated_count=1) is False
    assert should_reject_wipe([], [], graduated_count=0) is False
    assert should_reject_wipe([{"name": "A"}], [{"name": "A"}], graduated_count=0) is False


def test_playwright_graceful_fallback_when_unavailable():
    with patch("src.sources.browser.is_playwright_available", return_value=False):
        html, err = fetch_rendered_html("https://example.test")
    assert html is None
    assert err == "playwright_not_installed"


def test_compute_market_regime_and_nifty_parse():
    bull = compute_market_regime(2.4, [{"hit": True}, {"hit": True}])
    assert bull["market_mood"] == "BULLISH"

    bear = compute_market_regime(-2.1, [{"hit": False}])
    assert bear["market_mood"] == "CAUTIOUS / WEAK"

    offline = compute_market_regime(None, [{"hit": True}, {"hit": True}])
    assert "MIXED" in offline["market_mood"]

    fake_nifty = json.dumps({"chart": {"result": [{"indicators": {"quote": [{"close": [24000.0, None, 24480.0]}]}}]}})
    with patch("src.sources.regime.fetch_url_text", return_value=(fake_nifty, None)):
        pct = fetch_nifty_5d_change_pct()
    assert pct == 2.0
