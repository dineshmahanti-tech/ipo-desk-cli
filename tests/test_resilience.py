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


def test_fetch_url_text_429_backoff_and_final_403_only():
    from src.sources import common

    common.reset_circuit_breaker()

    class _FakeResp:
        def __init__(self, status, body=""):
            self.status = status
            self._body = body.encode("utf-8")

        def read(self):
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    # First attempt 403, second attempt 200 -> must NOT trip host or invoke curl_cffi
    calls = [_FakeResp(403), _FakeResp(200, "ok-body")]
    with (
        patch("src.sources.common.urllib.request.urlopen", side_effect=calls),
        patch("src.sources.common._try_curl_cffi") as mock_cffi,
        patch("src.sources.common.time.sleep"),
    ):
        # HTTP 403 status returned without exception on attempt 0, succeeds on attempt 1
        text, err = common.fetch_url_text("https://retry-test.example/data", retries=1)
    assert text == "ok-body"
    assert err is None
    assert mock_cffi.call_count == 0
    assert common.is_host_open("https://retry-test.example/data") is False

    # HTTP 429 triggers 1.2s backoff
    calls_429 = [_FakeResp(429), _FakeResp(200, "after-429")]
    with (
        patch("src.sources.common.urllib.request.urlopen", side_effect=calls_429),
        patch("src.sources.common.time.sleep") as mock_sleep,
    ):
        text2, err2 = common.fetch_url_text("https://rate-test.example/data", retries=1)
    assert text2 == "after-429"
    assert err2 is None
    assert mock_sleep.call_count == 1
    assert mock_sleep.call_args[0][0] >= 1.2


def test_worker_security_timeout_and_cors_contracts():
    worker = Path("infra/cloudflare-worker-cron/worker.js").read_text(encoding="utf-8")
    assert "TRIGGER_SECRET" in worker
    assert "TELEGRAM_WEBHOOK_SECRET" in worker
    assert "AbortSignal.timeout" in worker
    assert "Access-Control-Allow-Origin" in worker
    assert "OPTIONS" in worker
    assert "timingSafeEqual" in worker

