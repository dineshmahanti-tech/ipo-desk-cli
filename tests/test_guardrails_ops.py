import json
import subprocess
import sys
from pathlib import Path

from unittest.mock import patch

from scripts.desk_ops import compact_history_file, dry_run_sync, format_health_report, validate_schemas
from scripts.step_log import finish_step, start_step
from scripts.guard_checks import (
    _collect_names,
    run_guards,
    scan_text_for_deprecated_models,
    scan_text_for_secrets,
    scan_text_for_sentinel_dates,
)

ROOT = Path(__file__).resolve().parent.parent


def test_step_log_emits_timestamped_ist_events_and_duration(capsys):
    started_at = start_step("test.step", item_count=2)
    finish_step("test.step", "OK", started_at, item_count=2)

    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [event["status"] for event in events] == ["[START]", "[OK]"]
    assert all(event["timestamp_ist"].endswith("+05:30") for event in events)
    assert events[1]["fields"]["duration_ms"] >= 0


def test_secret_and_deprecated_model_scanners():
    assert scan_text_for_secrets("clean text here", "a.py") == []
    fake_tok = "ghp_" + "A" * 24
    assert any("github_pat" in i for i in scan_text_for_secrets(fake_tok, "a.py"))
    assert any("gemini-2.0-flash" in i for i in scan_text_for_deprecated_models('mdl = "gemini-2.0-flash"', "src/x.py"))
    assert any("gemini-2.5-flash-lite" in i for i in scan_text_for_deprecated_models('mdl = "gemini-2.5-flash-lite"', "src/x.py"))
    assert scan_text_for_deprecated_models('mdl = "dynamic-model"', "src/x.py") == []
    assert any("sentinel_2050" in i for i in scan_text_for_sentinel_dates('"close_date": "01 Jan 2050"', "docs/data.json"))
    assert any("sentinel_2099" in i for i in scan_text_for_sentinel_dates('"close_date": "2099-12-31"', "docs/data.json"))
    assert scan_text_for_sentinel_dates('"close_date": "30 Dec 2026"', "docs/data.json") == []


def test_repo_passes_all_guards_and_schemas():
    assert run_guards(staged_only=False) == []
    assert validate_schemas() == []


def test_hardcoding_guard_collects_names_from_nested_live_data():
    names = _collect_names({"ipos": [{"name": "Current IPO"}, {"nested": {"name": "Historical IPO"}}]})
    assert names == ["Current IPO", "Historical IPO"]


def test_desk_ops_check_health_output():
    report = format_health_report()
    assert "WeLoveIPO Health Summary" in report
    assert "fetch_status" in report
    assert "ai_status" in report
    assert "stale_warning" in report

    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "desk_ops.py"), "--check-health"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert proc.returncode == 0
    assert "WeLoveIPO Health Summary" in proc.stdout


def test_desk_ops_dry_run_sync_uses_ingest_bundle():
    fake_bundle = {
        "fetch_status": "ok",
        "ipos": [{"name": "Sample"}],
        "sources_health": {"subscriptions": {"status": "ok", "count": 1}},
    }
    with patch("src.ingest.fetch_multi_source_bundle", return_value=fake_bundle):
        assert dry_run_sync() == 0


def test_desk_ops_dry_run_rejects_failed_or_empty_scrape():
    fake_bundle = {
        "fetch_status": "failed",
        "ipos": [],
        "sources_health": {"subscriptions": {"status": "failed", "count": 0}},
    }
    with patch("src.ingest.fetch_multi_source_bundle", return_value=fake_bundle):
        assert dry_run_sync() == 1


def test_compact_history_refuses_empty_input_without_rewriting(tmp_path, monkeypatch):
    history_path = tmp_path / "history.json"
    history_path.write_text("[]", encoding="utf-8")
    monkeypatch.setattr("scripts.desk_ops.HISTORY_PATH", history_path)

    assert compact_history_file() == 1
    assert history_path.read_text(encoding="utf-8") == "[]"
