import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.alerts import detect_alert_events
from src.cli import cmd_compare, cmd_doctor, cmd_ev, cmd_status
from src.reconcile import reconcile_ipo_fields

IST = timezone(timedelta(hours=5, minutes=30))


def test_reconcile_detects_board_and_lot_conflicts():
    base = {
        "name": "Shriram Food Industry",
        "is_sme": False,
        "shares": 260,
        "cutoff_price": "₹57",
        "issue_size_cr": 150.43,
        "gmp_source_count": 1,
    }
    conflicting = [{"name": "Shriram Food Industry", "is_sme": True, "shares": 2000, "cutoff_price": "₹80", "issue_size_cr": 48.0, "source_url": "https://bad.test"}]
    conf, conflicts = reconcile_ipo_fields(base, conflicting)
    assert conf == "low"
    assert any("Board mismatch" in c for c in conflicts)
    assert any("Lot size mismatch" in c for c in conflicts)


def test_reconcile_high_confidence_when_sources_agree():
    base = {"name": "Clean IPO", "is_sme": False, "shares": 100, "cutoff_price": "₹150", "issue_size_cr": 500.0}
    rows = [
        {"name": "Clean IPO", "is_sme": False, "shares": 100, "cutoff_price": "₹150", "issue_size_cr": 500.0, "source_url": "https://a.test"},
        {"name": "Clean IPO Ltd", "is_sme": False, "shares": 100, "cutoff_price": "₹150", "issue_size_cr": 505.0, "source_url": "https://b.test"},
    ]
    conf, conflicts = reconcile_ipo_fields(base, rows)
    assert conf == "high"
    assert conflicts == []


def test_detect_alert_events_deduplicates():
    now = datetime(2026, 12, 30, 16, 20, tzinfo=IST)
    ipos = [
        {
            "name": "Alpha IPO",
            "sub_qib": 14.0,
            "gmp_text": "₹10 (+5%)",
            "delta_gmp_pct": -22.0,
            "countdown_target": "2026-12-30T17:00:00+05:30",
            "allotment_status": "Live",
            "registrar": "KFinTech",
        }
    ]
    events = detect_alert_events(ipos, sent_alerts=[], now_ist=now)
    keys = [e["key"] for e in events]
    assert len(events) == 4
    assert detect_alert_events(ipos, sent_alerts=keys, now_ist=now) == []


def test_cli_commands_and_doctor(capsys):
    data = json.loads(Path("docs/data.json").read_text(encoding="utf-8"))
    assert cmd_status(data) == 0
    assert cmd_ev(data, budget=50000, pans=2) == 0
    assert cmd_compare(data, ["Oswal", "Transline"]) == 0
    assert cmd_doctor() == 0
    out = capsys.readouterr().out
    assert "DOCTOR CHECK PASSED" in out
