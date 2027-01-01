from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from src.alerts import dispatch_alerts, send_whatsapp_relay_alert
from src.cognitive_guard import answer_ask_question

IST = timezone(timedelta(hours=5, minutes=30))

SAMPLE_IPOS = [
    {
        "name": "Alpha Cables",
        "is_sme": False,
        "lifecycle_stage": "open",
        "verdict": "Strong Apply",
        "score_out_of_5": "4.2/5",
        "sub_qib": 12.5,
        "sub_nii": 8.0,
        "sub_retail": 4.2,
        "sub_total": "7.5x",
        "gmp_pct": 22.0,
        "gmp_amount": 44.0,
        "fresh_pct": 80,
        "ofs_pct": 20,
        "lot_cost": "₹14,800",
        "lot_cost_num": 14800,
        "ev_per_pan": 750.0,
        "allotment_date": "05 Jan 2027",
        "listing_date": "08 Jan 2027",
        "countdown_target": "2027-01-01T17:00:00+05:30",
        "community_buzz": {"consensus": {"verdict": "Bullish"}},
    }
]


def test_ask_ai_failover_and_verification_pass():
    def bad_provider(_q, _fps):
        raise RuntimeError("429 rate limited")

    def good_provider(_q, _fps):
        return "Alpha Cables has QIB 12.5x and GMP 22% with EV ₹750."

    out = answer_ask_question(
        "Which IPO has the best EV?",
        SAMPLE_IPOS,
        provider_fns=[("primary", bad_provider), ("secondary", good_provider)],
        updated_ist="01 Jan 2027, 09:30 AM IST",
    )
    assert out["provider"] == "secondary"
    assert out["verified"] is True
    assert out["unverified_tokens"] == []
    assert "12.5x" in out["answer"]


def test_ask_ai_rejects_hallucinated_number_and_falls_back_deterministic():
    def hallucinating_provider(_q, _fps):
        return "Alpha Cables has GMP 89% and QIB 94x — guaranteed profit!"

    out = answer_ask_question(
        "Which IPO has the best EV?",
        SAMPLE_IPOS,
        provider_fns=[("primary", hallucinating_provider)],
        updated_ist="01 Jan 2027, 09:30 AM IST",
    )
    assert out["provider"] == "deterministic"
    assert out["verified"] is True
    assert out["fallback_reason"] == "numeric_verification_failed"
    assert any("89" in t or "94" in t for t in out["unverified_tokens"])
    assert "Alpha Cables" in out["answer"]


def test_ask_ai_all_providers_failed_returns_deterministic():
    out = answer_ask_question(
        "Summarize active risks",
        SAMPLE_IPOS,
        provider_fns=[("primary", lambda _q, _fps: (_ for _ in ()).throw(TimeoutError("timeout")))],
        updated_ist="01 Jan 2027, 09:30 AM IST",
    )
    assert out["provider"] == "deterministic"
    assert out["verified"] is True
    assert out["fallback_reason"] == "all_providers_failed"
    assert "Alpha Cables" in out["answer"]


def test_whatsapp_alert_duplicate_suppression_and_health(monkeypatch):
    monkeypatch.setenv("WHATSAPP_RELAY_URL", "https://example.invalid/notify-whatsapp")
    monkeypatch.delenv("NTFY_TOPIC", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("CALLMEBOT_PHONE", raising=False)
    monkeypatch.delenv("WHATSAPP_PHONE", raising=False)

    now = datetime(2027, 1, 1, 15, 0, tzinfo=IST)  # 3:00 PM IST (Day-3 window)
    meta = {"sent_alerts": [], "last_alerted_state": {"ipos": {}}}

    with patch("src.alerts.send_whatsapp_relay_alert", return_value=True) as mock_send:
        first_keys = dispatch_alerts(SAMPLE_IPOS, meta=meta, now_ist=now)
        assert len(first_keys) >= 1
        assert meta["whatsapp_health"]["status"] == "ok"
        assert meta["whatsapp_health"]["sent_count"] == len(first_keys)
        assert meta["whatsapp_health"]["suppressed_duplicates"] == 0
        first_calls = mock_send.call_count

        # Second run with identical state -> strictly suppressed
        second_keys = dispatch_alerts(SAMPLE_IPOS, meta=meta, now_ist=now)
        assert second_keys == []
        assert mock_send.call_count == first_calls
        assert meta["whatsapp_health"]["status"] == "ok"
        assert meta["whatsapp_health"]["suppressed_duplicates"] >= 1


def test_whatsapp_alert_quiet_hours_suppression(monkeypatch):
    monkeypatch.setenv("WHATSAPP_RELAY_URL", "https://example.invalid/notify-whatsapp")
    now = datetime(2027, 1, 1, 23, 30, tzinfo=IST)
    meta = {"sent_alerts": []}

    with patch("src.alerts.send_whatsapp_relay_alert", return_value=True) as mock_send:
        keys = dispatch_alerts(SAMPLE_IPOS, meta=meta, now_ist=now)
        assert keys == []
        assert mock_send.call_count == 0
        assert meta["whatsapp_health"]["status"] == "skipped_quiet_hours"


def test_whatsapp_relay_retries_once_and_sends_bearer():
    fake_resp = MagicMock()
    fake_resp.status = 200
    fake_resp.__enter__.return_value = fake_resp
    fake_resp.__exit__.return_value = False

    with patch("src.alerts.urllib.request.urlopen", side_effect=[OSError("reset"), fake_resp]) as mock_open:
        ok = send_whatsapp_relay_alert(
            "https://example.invalid/notify-whatsapp",
            "Test Title",
            "Test Body",
            bearer_token="secret-xyz",
        )
        assert ok is True
        assert mock_open.call_count == 2
        req_sent = mock_open.call_args_list[1][0][0]
        assert req_sent.get_header("Authorization") == "Bearer secret-xyz"
