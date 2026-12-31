import io
import json
import urllib.error
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.ai_analyst import (
    _discover_gemini_models,
    _sanitize_error,
    run_ai_analysis,
)
from src.alerts import (
    compute_alert_state_snapshot,
    detect_alert_events,
    dispatch_alerts,
    is_quiet_hours_ist,
)
from src.rollback import atomic_write_json, should_reject_wipe

IST = timezone(timedelta(hours=5, minutes=30))


class _FakeResp:
    def __init__(self, payload):
        self._bytes = json.dumps(payload).encode("utf-8")
        self.status = 200

    def read(self):
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_dynamic_model_discovery_caches_24h_and_filters_excluded(monkeypatch):
    monkeypatch.delenv("GEMINI_MODELS_OVERRIDE", raising=False)
    monkeypatch.delenv("GEMINI_API_VERSION", raising=False)

    fake_models = {
        "models": [
            {"name": "models/gemini-alpha-tts", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-alpha-pro", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-alpha-flash", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/gemini-embed", "supportedGenerationMethods": ["embedContent"]},
        ]
    }
    meta = {}
    t0 = datetime(2026, 12, 31, 10, 0, tzinfo=IST)

    with patch("urllib.request.urlopen", return_value=_FakeResp(fake_models)) as mock_open:
        first = _discover_gemini_models("dummy-key", meta=meta, now_ist=t0)
        assert [m["model"] for m in first] == ["gemini-alpha-flash", "gemini-alpha-pro"]
        assert "ai_model_cache" in meta
        calls_after_first = mock_open.call_count
        assert calls_after_first >= 1

        # Within 24h TTL -> served from cache with ZERO network calls
        t1 = t0 + timedelta(hours=12)
        second = _discover_gemini_models("dummy-key", meta=meta, now_ist=t1)
        assert second == first
        assert mock_open.call_count == calls_after_first


def test_404_skips_immediately_and_fails_over_degraded(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini")
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_COMPAT_BASE_URL", raising=False)

    gemini_calls = []

    def fake_gemini(prompt, api_key, timeout=15, model="", api_version="v1beta"):
        gemini_calls.append(model)
        raise urllib.error.HTTPError(
            url="https://generativelanguage.googleapis.com/v1beta/models/retired",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=io.BytesIO(b""),
        )

    fake_groq_output = {
        "top_pick": "Test IPO",
        "insights": [
            {
                "name": "Test IPO",
                "ai_bull_case": "Solid fresh issue.",
                "ai_bear_case": "Watch late QIB.",
                "ai_judge_verdict": "Watch till 4 PM",
                "ai_summary": "Balanced setup.",
                "ai_risk_flags": [],
                "ai_exit_plan": "Review on open.",
                "ai_confidence": "medium",
            }
        ],
    }

    with (
        patch("src.ai_analyst._discover_gemini_models", return_value=[{"model": "retired-model", "api_version": "v1beta"}]),
        patch("src.ai_analyst._call_gemini", side_effect=fake_gemini),
        patch("src.ai_analyst._call_groq", return_value=fake_groq_output),
    ):
        res = run_ai_analysis([{"name": "Test IPO"}], {}, now_ist=datetime(2026, 12, 31, 10, 0, tzinfo=IST), force=True)

    # 404 must NOT retry
    assert gemini_calls == ["retired-model"]
    assert res["status"] == "degraded"
    assert res["provider"].startswith("groq:")
    assert res["model_used"] == "llama-3.3-70b-versatile"
    assert res["last_ai_attempt_ist"]
    assert res["last_ai_success_ist"]
    assert "404" in res["reason"]


def test_all_ai_fail_returns_failed_status_and_sanitizes_secrets(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSECRETKEYVALUE123456")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_COMPAT_BASE_URL", raising=False)

    def boom(*args, **kwargs):
        raise RuntimeError("Request failed with key=AIzaSECRETKEYVALUE123456")

    with (
        patch("src.ai_analyst._discover_gemini_models", return_value=[{"model": "bad-model", "api_version": "v1beta"}]),
        patch("src.ai_analyst._call_gemini", side_effect=boom),
        patch("src.ai_analyst.time.sleep"),
    ):
        res = run_ai_analysis([{"name": "Test IPO"}], {}, now_ist=datetime(2026, 12, 31, 10, 30, tzinfo=IST), force=True)

    assert res["status"] == "failed"
    assert res["insights"] == {}
    assert res["last_ai_attempt_ist"] == "31 Dec 2026, 10:30 AM IST"
    assert "AIzaSECRETKEYVALUE123456" not in res["reason"]
    assert "***" in _sanitize_error("token=abc123456")


def test_non_destructive_json_guard(tmp_path):
    p = tmp_path / "data.json"
    existing = [{"name": "Alpha"}, {"name": "Beta"}]
    atomic_write_json(p, {"ipos": existing})
    assert should_reject_wipe(existing, [], graduated_count=0) is True
    assert should_reject_wipe(existing, existing, graduated_count=0) is False
    assert should_reject_wipe(existing, [], graduated_count=2) is False
    assert json.loads(p.read_text(encoding="utf-8"))["ipos"][0]["name"] == "Alpha"


def test_quiet_hours_ist_midnight_wrap():
    assert is_quiet_hours_ist(datetime(2026, 12, 31, 23, 30, tzinfo=IST), "23:00-07:00") is True
    assert is_quiet_hours_ist(datetime(2026, 12, 31, 2, 15, tzinfo=IST), "23:00-07:00") is True
    assert is_quiet_hours_ist(datetime(2026, 12, 31, 10, 0, tzinfo=IST), "23:00-07:00") is False


def test_alert_triggers_and_state_diff_dedup(monkeypatch):
    now = datetime(2026, 12, 31, 15, 45, tzinfo=IST)
    ipos = [
        {
            "name": "Alpha IPO",
            "is_sme": False,
            "lifecycle_stage": "closing_today",
            "sub_qib": 14.5,
            "delta_gmp_pct": 18.0,
            "gmp_text": "₹40 (+22%)",
            "lot_cost": "₹14,800",
            "verdict": "APPLY",
            "allotment_status": "Live",
            "registrar": "KFinTech",
            "countdown_target": "2026-12-31T17:00:00+05:30",
        }
    ]
    meta = {
        "ai_status": "failed",
        "ai_last_reason": "HTTP 404",
        "sources_health": {"gmp": {"status": "partial", "count": 0}},
    }

    events = detect_alert_events(ipos, sent_alerts=[], now_ist=now, meta=meta, last_state={})
    event_types = {e["type"] for e in events}
    assert "new_open" in event_types
    assert "qib_spike" in event_types
    assert "closing_cutoff" in event_types
    assert "gmp_spike" in event_types
    assert "allotment_live" in event_types
    assert "pipeline_failure" in event_types

    # Deduplication: re-running with sent keys & snapshotted state yields ZERO events
    sent_keys = [e["key"] for e in events]
    snap = compute_alert_state_snapshot(ipos, meta=meta)
    repeat_events = detect_alert_events(ipos, sent_alerts=sent_keys, now_ist=now, meta=meta, last_state=snap)
    assert repeat_events == []

    # dispatch_alerts suppresses during quiet hours
    monkeypatch.setenv("NTFY_TOPIC", "test-topic")
    monkeypatch.setenv("ALERT_QUIET_HOURS_IST", "15:00-16:00")
    with patch("src.alerts.send_ntfy_alert", return_value=True) as mock_ntfy:
        sent_quiet = dispatch_alerts(ipos, meta={}, now_ist=now)
        assert sent_quiet == []
        mock_ntfy.assert_not_called()

    # dispatch_alerts sends across multiple channels when outside quiet hours
    monkeypatch.setenv("ALERT_QUIET_HOURS_IST", "23:00-07:00")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "tg-tok")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "12345")
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.example/hook")
    meta_dispatch = dict(meta)
    with (
        patch("src.alerts.send_ntfy_alert", return_value=True) as mock_ntfy,
        patch("src.alerts.send_telegram_alert", return_value=True) as mock_tg,
        patch("src.alerts.send_webhook_alert", return_value=True) as mock_wh,
    ):
        dispatched = dispatch_alerts(ipos, meta=meta_dispatch, now_ist=now)
        assert len(dispatched) >= 5
        assert mock_ntfy.called
        assert mock_tg.called
        assert mock_wh.called
        assert "last_alerted_state_hash" in meta_dispatch
