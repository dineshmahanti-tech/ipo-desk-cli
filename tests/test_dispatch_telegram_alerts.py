import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import dispatch_telegram_alerts as dispatcher
import send_telegram_alert as sender


def _opening_ipo(**overrides):
    ipo = {
        "name": "Test IPO",
        "is_sme": False,
        "lifecycle_stage": "open",
        "open_date": datetime.now(dispatcher.IST).date().isoformat(),
        "close_date": "30 Dec, 5:00 PM",
        "price_band": "₹100 – ₹106",
        "cutoff_price": "₹106",
        "shares": 100,
        "lot_cost": "₹10,000",
        "issue_size_cr": 10.0,
        "sub_total": "10.00x",
        "sub_qib": 12.0,
        "gmp_amount": 2.0,
        "gmp_text": "₹2 (+2%)",
        "delta_gmp_pct": 2.0,
        "is_late_surge": False,
        "allotment_status": "Pending",
        "listing_date": "04 Jan 2027",
    }
    ipo.update(overrides)
    return ipo


def _state():
    return {"version": 1, "alerts": {}, "ipo_previous": {}}


def test_escapes_dynamic_values_and_rejects_bad_links():
    assert sender.esc("<b>A & B</b>") == "&lt;b&gt;A &amp; B&lt;/b&gt;"
    assert sender.safe_https_url("javascript:alert(1)") == ""
    assert sender.safe_https_url("https://example.test/a") == "https://example.test/a"


def test_split_respects_limit_and_keeps_boundary_tags():
    text = "<b>" + ("word " * 2000) + "</b>"
    chunks = sender.split_telegram_text(text)
    assert all(len(chunk) <= sender.MAX_TEXT_LENGTH for chunk in chunks)
    assert chunks[0].startswith("<b>")
    assert chunks[-1].endswith("</b>")


def test_429_uses_retry_after(monkeypatch):
    calls = {"count": 0}
    sleeps = []

    def fake_api_request(token, method, payload, timeout):
        calls["count"] += 1
        if calls["count"] == 1:
            raise sender.TelegramError("429", status=429, retry_after=1)
        return True, 42, ""

    monkeypatch.setattr(sender, "_api_request", fake_api_request)
    monkeypatch.setattr(sender.time, "sleep", lambda seconds: sleeps.append(seconds))

    result = sender._send_with_retry("token", "chat", "<b>x</b>", 1)
    assert result.ok
    assert result.message_id == 42
    assert sleeps == [1]


def test_missing_secrets_skip_without_network(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    result = sender.send_message("<b>x</b>")
    assert result.skipped
    assert not result.ok


def test_opening_today_fires_and_dedupes():
    now = datetime(2027, 1, 2, 16, 0, tzinfo=dispatcher.IST)
    data = {"ipos": [_opening_ipo(open_date=now.date().isoformat())]}
    state = _state()

    alerts = dispatcher._build_alerts(data, state, set(), now)
    assert len(alerts) == 1
    assert alerts[0]["type"] == "ipo_opening_today"
    key = alerts[0]["key"]
    assert key == f"ipo_opening_today:test-ipo:{now:%Y-%m-%d}"

    state["alerts"][key] = {"status": "sent", "sent_at_ist": now.isoformat()}
    assert dispatcher._build_alerts(data, state, set(), now) == []


def test_legacy_gmp_spike_dedupes_day3_spike():
    now = datetime(2027, 1, 2, 16, 0, tzinfo=dispatcher.IST)
    ipo = _opening_ipo(
        open_date=now.date().isoformat(),
        sub_qib=50.0,
        sub_total="500.00x",
        delta_gmp_pct=50.0,
        gmp_amount=50.0,
    )
    data = {"ipos": [ipo]}
    state = _state()
    state["ipo_previous"]["test-ipo"] = {
        "sub_qib": 1.0,
        "sub_total": 10.0,
        "gmp_amount": 1.0,
        "delta_gmp_pct": 1.0,
        "is_late_surge": False,
        "allotment_status": "Pending",
        "listing_date": "2027-01-04",
        "last_seen_ist": "01 Jan 2027, 10:00:00 AM IST",
    }
    legacy = {"2027-01-02:gmpspike:test-ipo"}

    alert_types = [alert["type"] for alert in dispatcher._build_alerts(data, state, legacy, now)]
    assert "day3_spike" not in alert_types
    assert "ipo_opening_today" in alert_types


def test_closing_reminder_uses_recent_close_window():
    now = datetime(2027, 1, 2, 14, 0, tzinfo=dispatcher.IST)
    ipo = _opening_ipo(
        lifecycle_stage="closing_today",
        open_date=(now - timedelta(days=3)).date().isoformat(),
        countdown_target=(now + timedelta(hours=1)).isoformat(),
    )
    data = {"ipos": [ipo]}
    alerts = dispatcher._build_alerts(data, _state(), set(), now)
    assert [alert["type"] for alert in alerts] == ["closing_reminder"]


def test_allotment_transition_fires_once():
    now = datetime(2027, 1, 2, 16, 0, tzinfo=dispatcher.IST)
    ipo = _opening_ipo(
        lifecycle_stage="allotment_pending",
        open_date=(now - timedelta(days=3)).date().isoformat(),
        allotment_status="Live",
        allotment_date="31 Dec 2026",
        refund_date="01 Jan 2027",
        registrar="KFin Technologies",
        allotment_url="https://example.test/status",
    )
    data = {"ipos": [ipo]}
    state = _state()
    state["ipo_previous"]["test-ipo"] = {
        "sub_qib": 12.0,
        "sub_total": 10.0,
        "gmp_amount": 2.0,
        "delta_gmp_pct": 2.0,
        "is_late_surge": False,
        "allotment_status": "Pending",
        "listing_date": "2027-01-04",
        "last_seen_ist": "01 Jan 2027, 10:00:00 AM IST",
    }

    alerts = dispatcher._build_alerts(data, state, set(), now)
    assert [alert["type"] for alert in alerts] == ["allotment_out"]

    key = alerts[0]["key"]
    state["alerts"][key] = {"status": "sent", "sent_at_ist": now.isoformat()}
    assert dispatcher._build_alerts(data, state, set(), now) == []


def test_listing_today_fires():
    now = datetime(2027, 1, 2, 16, 0, tzinfo=dispatcher.IST)
    ipo = _opening_ipo(
        lifecycle_stage="listed",
        open_date=(now - timedelta(days=3)).date().isoformat(),
        listing_date=now.date().isoformat(),
        is_listing_today=True,
    )
    data = {"ipos": [ipo]}
    alerts = dispatcher._build_alerts(data, _state(), set(), now)
    assert [alert["type"] for alert in alerts] == ["listing_today"]


def test_dry_run_does_not_mutate_state(tmp_path, capsys, monkeypatch):
    now = datetime(2027, 1, 2, 16, 0, tzinfo=dispatcher.IST)
    data = {
        "schema_version": "2.0",
        "last_updated_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
        "ipos": [_opening_ipo(open_date=now.date().isoformat())],
    }
    meta = {"sent_alerts": []}
    state = _state()
    data_path = tmp_path / "data.json"
    meta_path = tmp_path / "meta.json"
    state_path = tmp_path / "state.json"
    data_path.write_text(json.dumps(data), encoding="utf-8")
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    state_path.write_text(json.dumps(state) + "\n", encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "dispatch",
            "--data",
            str(data_path),
            "--meta",
            str(meta_path),
            "--state",
            str(state_path),
            "--dry-run",
        ],
    )
    assert dispatcher.main() == 0
    assert state_path.read_text(encoding="utf-8") == json.dumps(state) + "\n"
    output = capsys.readouterr().out
    assert "would fire" in output
    assert "ipo_opening_today" in output


def test_real_run_records_sent_and_dedupes_next_time(tmp_path, monkeypatch):
    now = datetime(2027, 1, 2, 16, 0, tzinfo=dispatcher.IST)
    data = {
        "schema_version": "2.0",
        "last_updated_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
        "ipos": [_opening_ipo(open_date=now.date().isoformat())],
    }
    meta = {"sent_alerts": []}
    state = _state()
    data_path = tmp_path / "data.json"
    meta_path = tmp_path / "meta.json"
    state_path = tmp_path / "state.json"
    data_path.write_text(json.dumps(data), encoding="utf-8")
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    state_path.write_text(json.dumps(state) + "\n", encoding="utf-8")

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123456:test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "@test_channel")
    monkeypatch.setattr(
        dispatcher,
        "send_message",
        lambda text, **kwargs: SimpleNamespace(ok=True, message_id=1, error="", skipped=False),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "dispatch",
            "--data",
            str(data_path),
            "--meta",
            str(meta_path),
            "--state",
            str(state_path),
        ],
    )

    assert dispatcher.main() == 0
    sent_state = json.loads(state_path.read_text(encoding="utf-8"))
    assert any(entry.get("status") == "sent" for entry in sent_state["alerts"].values())

    assert dispatcher.main() == 0
    deduped_state = json.loads(state_path.read_text(encoding="utf-8"))
    assert len(deduped_state["alerts"]) == len(sent_state["alerts"])


def test_sender_dry_run_never_calls_network(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError("network call during dry run")

    monkeypatch.setattr(sender.urllib.request, "urlopen", forbidden)
    result = sender.send_message("<b>Hello</b> & <i>world</i>", dry_run=True)
    assert result.ok
    assert result.chunks == 1
    assert "DRY RUN" in capsys.readouterr().out
