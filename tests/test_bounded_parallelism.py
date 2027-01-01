from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.ai_router import (
    enrich_batch_parallel,
    is_provider_cooled_down,
    reset_provider_cooldowns,
    route_llm_json,
    trip_provider,
)
from src.alerts import dispatch_alerts
from src.sources.common import _host_semaphore, fetch_url_text, is_host_open, reset_circuit_breaker

IST = timezone(timedelta(hours=5, minutes=30))


def test_per_host_semaphore_reused_per_domain():
    s1 = _host_semaphore("https://example.com/a")
    s2 = _host_semaphore("https://example.com/b")
    s3 = _host_semaphore("https://other.example/a")
    assert s1 is s2
    assert s1 is not s3


def test_fetch_url_text_fast_trips_404_without_retry():
    reset_circuit_breaker()
    url = "https://no-retry-test.invalid/missing"
    with patch("src.sources.common.urllib.request.urlopen", side_effect=OSError("HTTP Error 404: Not Found")) as mock_open:
        body, err = fetch_url_text(url, retries=2)
        assert body is None
        assert err and "404" in err
        assert mock_open.call_count == 1
        assert is_host_open(url) is True
    reset_circuit_breaker()


def test_enrich_batch_parallel_isolates_failures():
    def worker(x):
        if x == 2:
            raise RuntimeError("boom")
        return x * 10

    out = enrich_batch_parallel([1, 2, 3, 4], worker, max_workers=2)
    assert out == [10, None, 30, 40]


def test_ai_router_skips_cooled_down_provider():
    reset_provider_cooldowns()
    trip_provider("gemini", cooldown_seconds=120)
    assert is_provider_cooled_down("gemini") is True

    called = {"gemini": 0, "groq": 0}

    def fake_chain(prompt, meta, ai_cfg, timeout):
        return [
            ("gemini", "gemini-3.1-flash-lite", lambda: (called.__setitem__("gemini", called["gemini"] + 1) or {})),
            ("groq", "llama-3.3-70b-versatile", lambda: (called.__setitem__("groq", called["groq"] + 1) or {"ok": True})),
        ]

    with patch("src.ai_router._build_provider_chain", side_effect=fake_chain):
        res = route_llm_json("test prompt", meta={})
        assert called["gemini"] == 0
        assert called["groq"] == 1
        assert res["provider_used"] == "groq"
        assert res["ai_status"] == "degraded"
    reset_provider_cooldowns()


def test_concurrent_alert_dispatch_sends_each_key_once(monkeypatch):
    monkeypatch.setenv("WHATSAPP_RELAY_URL", "https://example.invalid/notify-whatsapp")
    monkeypatch.delenv("NTFY_TOPIC", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("CALLMEBOT_PHONE", raising=False)
    monkeypatch.delenv("WHATSAPP_PHONE", raising=False)

    now = datetime(2027, 1, 1, 15, 0, tzinfo=IST)
    ipos = [
        {
            "name": "Race Test IPO",
            "is_sme": False,
            "lifecycle_stage": "open",
            "verdict": "Strong Apply",
            "sub_qib": 15.0,
            "gmp_pct": 25.0,
            "lot_cost": "₹15,000",
            "countdown_target": "2027-01-01T17:00:00+05:30",
        }
    ]
    shared_meta = {"sent_alerts": [], "last_alerted_state": {"ipos": {}}}
    sent_calls = []

    def fake_send(_url, title, _msg):
        sent_calls.append(title)
        return True

    with patch("src.alerts.send_whatsapp_relay_alert", side_effect=fake_send):
        with ThreadPoolExecutor(max_workers=2) as pool:
            r1, r2 = list(pool.map(lambda _: dispatch_alerts(ipos, meta=shared_meta, now_ist=now), [1, 2]))

    total_dispatched = r1 + r2
    assert len(total_dispatched) == len(set(total_dispatched))
    assert len(sent_calls) == len(set(total_dispatched))
