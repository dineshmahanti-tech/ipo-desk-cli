from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from src.sync_utils import (
    build_cache_busted_url,
    compute_data_age_status,
    is_ist_active_sync_window,
)

IST = timezone(timedelta(hours=5, minutes=30))


def test_ist_market_window_gating():
    # Wednesday 10:30 IST -> market hours -> True
    assert is_ist_active_sync_window(datetime(2026, 12, 30, 10, 30, tzinfo=IST)) is True
    # Wednesday 20:15 IST -> allotment window -> True
    assert is_ist_active_sync_window(datetime(2026, 12, 30, 20, 15, tzinfo=IST)) is True
    # Wednesday 03:00 IST -> off-hours -> False
    assert is_ist_active_sync_window(datetime(2026, 12, 30, 3, 0, tzinfo=IST)) is False
    # Sunday 11:00 IST -> runs every day including weekends -> True
    assert is_ist_active_sync_window(datetime(2026, 12, 27, 11, 0, tzinfo=IST)) is True
    # force_run overrides off-hours and weekends
    assert is_ist_active_sync_window(datetime(2026, 12, 27, 3, 0, tzinfo=IST), force_run=True) is True


def test_compute_data_age_status_thresholds():
    now = datetime(2026, 12, 30, 14, 0, tzinfo=IST)  # Wednesday market hours
    fresh = compute_data_age_status((now - timedelta(minutes=20)).isoformat(), now_ist=now, stale_minutes=45)
    assert fresh["level"] == "fresh"
    assert fresh["label"] == "Updated 20m ago IST"

    warn = compute_data_age_status((now - timedelta(minutes=60)).isoformat(), now_ist=now, stale_minutes=45)
    assert warn["level"] == "warn"
    assert warn["label"] == "Updated 1h ago IST"

    stale = compute_data_age_status((now - timedelta(minutes=105)).isoformat(), now_ist=now, stale_minutes=45)
    assert stale["level"] == "stale"

    unknown = compute_data_age_status(None, now_ist=now)
    assert unknown["level"] == "stale"
    assert unknown["age_minutes"] is None


def test_build_cache_busted_url():
    assert build_cache_busted_url("data.json", ts_ms=1700000000) == "data.json?v=1700000000"
    assert build_cache_busted_url("data.json?a=1", ts_ms=1700000000) == "data.json?a=1&v=1700000000"


def test_workflow_yaml_valid_and_has_dispatch_and_concurrency():
    wf_path = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "update-ipo.yml"
    parsed = yaml.safe_load(wf_path.read_text(encoding="utf-8"))
    # PyYAML parses bare 'on' key as boolean True
    triggers = parsed.get("on") or parsed.get(True)
    assert "workflow_dispatch" in triggers
    assert "force_run" in triggers["workflow_dispatch"]["inputs"]
    assert parsed["concurrency"]["cancel-in-progress"] is False
    # Single odd-minute hourly backup safety net (primary 10-min cron runs via Cloudflare Worker)
    cron_expr = triggers["schedule"][0]["cron"]
    assert cron_expr.startswith("7 ")
    assert parsed["concurrency"]["group"] == "update-ipo-data"
