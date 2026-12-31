from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.alerts import detect_alert_events, send_whatsapp_callmebot_alert, send_whatsapp_relay_alert

IST = timezone(timedelta(hours=5, minutes=30))


def _closing_ipo(name="Alpha Tech", verdict="STRONG APPLY", close_iso="2026-12-31T17:00:00+05:30"):
    return {
        "name": name,
        "verdict": verdict,
        "lifecycle_stage": "closing_today",
        "countdown_target": close_iso,
        "sub_qib": 12.5,
        "sub_total": "18.4x",
        "gmp_text": "₹40 (+20.0%)",
        "lot_cost": "₹14,800",
    }


def test_day3_preclose_alert_fires_once_between_1430_and_1600_ist(monkeypatch):
    monkeypatch.setenv("WATCHLIST_IPOS", "Beta Foods")
    ipos = [
        _closing_ipo("Alpha Tech", verdict="STRONG APPLY"),
        _closing_ipo("Beta Foods", verdict="WATCH"),
        _closing_ipo("Gamma Skip", verdict="SKIP"),
    ]
    now_in = datetime(2026, 12, 31, 15, 10, tzinfo=IST)
    evs = detect_alert_events(ipos, sent_alerts=[], now_ist=now_in)
    pre = [e for e in evs if e["type"] == "day3_preclose"]
    assert len(pre) == 2
    assert any("Alpha Tech" in e["title"] and "₹14,800" in e["message"] for e in pre)
    assert any("Beta Foods" in e["title"] and "Watchlist" in e["title"] for e in pre)

    # Deduplication: second run same day sends 0 duplicate alerts
    sent_keys = [e["key"] for e in pre]
    evs2 = detect_alert_events(ipos, sent_alerts=sent_keys, now_ist=now_in)
    assert [e for e in evs2 if e["type"] == "day3_preclose"] == []

    # Outside window (13:00 IST) -> does not fire
    now_early = datetime(2026, 12, 31, 13, 0, tzinfo=IST)
    evs_early = detect_alert_events(ipos, sent_alerts=[], now_ist=now_early)
    assert [e for e in evs_early if e["type"] == "day3_preclose"] == []


def test_callmebot_whatsapp_alert_helper():
    assert send_whatsapp_callmebot_alert("", "", "T", "M") is False

    class _Resp:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    with patch("src.alerts.urllib.request.urlopen", return_value=_Resp()):
        assert send_whatsapp_callmebot_alert("+919876543210", "key123", "Day-3", "Alpha Tech") is True


def test_new_ipo_and_listing_exit_alerts_with_dedup():
    now_ld = datetime(2026, 12, 31, 9, 40, tzinfo=IST)
    ipo = _closing_ipo("Delta Infra", verdict="STRONG APPLY")
    ipo["is_listing_today"] = True
    ipo["max_day1_move"] = "±20%"

    evs = detect_alert_events([ipo], sent_alerts=[], now_ist=now_ld, last_state={"ipos": {}})
    types = {e["type"] for e in evs}
    assert "new_open" in types
    assert "listing_exit" in types
    exit_ev = next(e for e in evs if e["type"] == "listing_exit")
    assert "CDSL TPIN" in exit_ev["message"]

    # Deduplication on second run
    sent_keys = [e["key"] for e in evs]
    evs2 = detect_alert_events([ipo], sent_alerts=sent_keys, now_ist=now_ld, last_state={"ipos": {"delta-infra": {}}})
    assert [e for e in evs2 if e["type"] in ("new_open", "listing_exit")] == []


def test_whatsapp_relay_and_retry_on_timeout():
    assert send_whatsapp_relay_alert("", "T", "M") is False
    with patch("src.alerts.urllib.request.urlopen", side_effect=TimeoutError("timed out")):
        assert send_whatsapp_relay_alert("https://relay.example/wa", "T", "M") is False
        assert send_whatsapp_callmebot_alert("+919876543210", "key123", "T", "M") is False

