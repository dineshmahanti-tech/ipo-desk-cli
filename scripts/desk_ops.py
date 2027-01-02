"""One-command repetitive-work automation CLI for ipo-desk-cli."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

from pydantic import ValidationError

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.step_log import finish_step, start_step
from src.alerts import dispatch_alerts
from src.sync_utils import compute_data_age_status
from update_data import DashboardPayload

DATA_PATH = ROOT / "docs" / "data.json"
HISTORY_PATH = ROOT / "docs" / "history.json"
TRACK_PATH = ROOT / "docs" / "track_record.json"
META_PATH = ROOT / "docs" / "meta.json"
ALERT_FIXTURE_PATH = ROOT / "tests" / "fixtures" / "sample_ipo.json"


def validate_schemas() -> List[str]:
    """Validate critical JSON contracts without modifying feed files."""
    errors: List[str] = []
    if DATA_PATH.exists():
        try:
            raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
            DashboardPayload(**raw)
        except (OSError, json.JSONDecodeError, TypeError, ValidationError) as exc:
            errors.append(f"docs/data.json schema invalid: {exc}")
    else:
        errors.append("docs/data.json missing")

    if HISTORY_PATH.exists():
        try:
            hist = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            if not isinstance(hist, list):
                errors.append("docs/history.json must be a JSON array")
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"docs/history.json invalid: {exc}")
    else:
        errors.append("docs/history.json missing")

    if TRACK_PATH.exists():
        try:
            tr = json.loads(TRACK_PATH.read_text(encoding="utf-8"))
            if not isinstance(tr, list):
                errors.append("docs/track_record.json must be a JSON array")
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"docs/track_record.json invalid: {exc}")
    else:
        errors.append("docs/track_record.json missing")

    return errors


def format_health_report() -> str:
    """Return a concise health summary derived from current metadata and feed files."""
    meta = json.loads(META_PATH.read_text(encoding="utf-8")) if META_PATH.exists() else {}
    data = json.loads(DATA_PATH.read_text(encoding="utf-8")) if DATA_PATH.exists() else {}
    age = compute_data_age_status(meta.get("ai_last_run_iso") or data.get("last_updated_iso"))
    lines = [
        "=== WeLoveIPO Health Summary ===",
        f"last_run_ist   : {meta.get('last_run_ist') or data.get('last_updated_ist') or 'Unknown'}",
        f"fetch_status   : {meta.get('fetch_status') or data.get('fetch_status') or 'unknown'}",
        f"ai_status      : {meta.get('ai_status') or 'unknown'}",
        f"model_used     : {meta.get('model_used') or meta.get('ai_provider') or 'fallback/none'}",
        f"last_attempt   : {meta.get('last_ai_attempt_ist') or 'Not recorded'}",
        f"last_success   : {meta.get('last_ai_success_ist') or meta.get('ai_last_run_ist') or 'None'}",
        f"stale_warning  : {age['level']} ({age['label']})",
    ]
    sh = meta.get("sources_health") or {}
    if sh:
        lines.append("sources:")
        for feed, info in sh.items():
            lines.append(f"  - {feed}: {info.get('status', 'unknown')} ({info.get('count', 0)} rows)")
    return "\n".join(lines)


def dry_run_sync() -> int:
    """Fetch telemetry read-only, validate existing schemas, and report dynamic item counts."""
    from src.ingest import fetch_multi_source_bundle

    started_at = start_step("desk_ops.dry_run_sync", writes_enabled=False)
    try:
        bundle = fetch_multi_source_bundle()
    except (OSError, TimeoutError, ValueError) as exc:
        print(f"[dry-run] Live telemetry fetch failed: {type(exc).__name__}.")
        finish_step("desk_ops.dry_run_sync", "FAIL", started_at, error_type=type(exc).__name__)
        return 1
    if not isinstance(bundle, dict):
        print("[dry-run] Live telemetry fetch returned an invalid bundle.")
        finish_step("desk_ops.dry_run_sync", "FAIL", started_at, reason="invalid_bundle")
        return 1
    raw_ipos = bundle.get("ipos")
    ipos = raw_ipos if isinstance(raw_ipos, list) else []
    fetch_status = bundle.get("fetch_status") or "unknown"
    print(f"[dry-run] fetch_status={fetch_status} rows={len(ipos)}")
    for k, v in (bundle.get("sources_health") or {}).items():
        print(f"  - {k}: {v.get('status')} ({v.get('count')} rows)")
    if fetch_status != "ok" or not ipos or not isinstance(raw_ipos, list):
        print("[dry-run] Live subscription scrape was empty or degraded; no writes performed.")
        finish_step(
            "desk_ops.dry_run_sync",
            "FAIL",
            started_at,
            fetch_status=fetch_status,
            ipo_count=len(ipos),
        )
        return 1
    errs = validate_schemas()
    if errs:
        print("[dry-run] Existing schema errors:")
        for e in errs:
            print(f"  - {e}")
        finish_step("desk_ops.dry_run_sync", "FAIL", started_at, error_count=len(errs), ipo_count=len(ipos))
        return 1
    finish_step("desk_ops.dry_run_sync", "OK", started_at, ipo_count=len(ipos), source_count=len(bundle.get("sources_health") or {}))
    return 0


def test_alert(send: bool = False) -> int:
    """Preview a fixture alert or dispatch one explicitly requested test alert."""
    started_at = start_step("desk_ops.test_alert", send=send)
    try:
        fixture = json.loads(ALERT_FIXTURE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        finish_step("desk_ops.test_alert", "FAIL", started_at, error_type=type(exc).__name__)
        return 1
    sample_ipos = fixture.get("ipos") if isinstance(fixture, dict) else None
    if not isinstance(sample_ipos, list) or not sample_ipos:
        finish_step("desk_ops.test_alert", "FAIL", started_at, reason="fixture_invalid")
        raise ValueError(f"Alert fixture must contain a non-empty ipos array: {ALERT_FIXTURE_PATH}")
    if not send:
        print("[test-alert] Dry-run preview (pass --send to dispatch live):")
        print(json.dumps(sample_ipos[0], indent=2))
        finish_step("desk_ops.test_alert", "OK", started_at, preview_count=1)
        return 0
    sent = dispatch_alerts(sample_ipos[:1], meta={})
    finish_step("desk_ops.test_alert", "OK", started_at, dispatched_count=len(sent))
    return 0


def compact_history_file(max_entries: int = 250) -> int:
    """Compact history snapshots using backup and atomic replacement before reporting counts."""
    from src.history_ops import compact_history
    from src.rollback import atomic_write_json, save_backup

    started_at = start_step("desk_ops.compact_history", max_entries=max_entries)
    if not HISTORY_PATH.exists():
        print("[compact-history] docs/history.json not found.")
        finish_step("desk_ops.compact_history", "FAIL", started_at, reason="file_missing")
        return 1
    try:
        raw = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[compact-history] Could not read docs/history.json: {type(exc).__name__}.")
        finish_step("desk_ops.compact_history", "FAIL", started_at, error_type=type(exc).__name__)
        return 1
    if not isinstance(raw, list):
        print("[compact-history] docs/history.json is not a JSON array.")
        finish_step("desk_ops.compact_history", "FAIL", started_at, reason="invalid_shape")
        return 1
    if not raw:
        print("[compact-history] docs/history.json is empty; refusing to rewrite it.")
        finish_step("desk_ops.compact_history", "FAIL", started_at, reason="empty_history")
        return 1
    try:
        compacted = compact_history(raw, max_entries=max_entries)
    except (TypeError, ValueError) as exc:
        print(f"[compact-history] Could not compact docs/history.json: {type(exc).__name__}.")
        finish_step("desk_ops.compact_history", "FAIL", started_at, error_type=type(exc).__name__)
        return 1
    try:
        save_backup(HISTORY_PATH)
        atomic_write_json(HISTORY_PATH, compacted)
    except OSError as exc:
        print(f"[compact-history] Could not write docs/history.json: {type(exc).__name__}.")
        finish_step("desk_ops.compact_history", "FAIL", started_at, error_type=type(exc).__name__)
        return 1
    print(f"[compact-history] {len(raw)} -> {len(compacted)} snapshots.")
    finish_step("desk_ops.compact_history", "OK", started_at, before_count=len(raw), after_count=len(compacted))
    return 0


def main() -> int:
    """Dispatch selected health, sync, alert, validation, and history maintenance operations."""
    parser = argparse.ArgumentParser(description="WeLoveIPO daily automation CLI")
    parser.add_argument("--check-health", action="store_true", help="Print concise pipeline & AI health summary")
    parser.add_argument("--dry-run-sync", action="store_true", help="Test ingestion & schemas without writing docs/*.json")
    parser.add_argument("--test-alert", action="store_true", help="Preview sample alert payload (add --send to fire live)")
    parser.add_argument("--send", action="store_true", help="Actually dispatch with --test-alert")
    parser.add_argument("--validate-schemas", action="store_true", help="Validate docs/*.json contracts")
    parser.add_argument("--compact-history", action="store_true", help="Compact docs/history.json plateaus atomically")
    args = parser.parse_args()

    if not any((args.check_health, args.dry_run_sync, args.test_alert, args.validate_schemas, args.compact_history)):
        parser.print_help()
        return 0

    exit_code = 0
    if args.check_health:
        started_at = start_step("desk_ops.health_report")
        try:
            report = format_health_report()
        except (OSError, json.JSONDecodeError, TypeError, KeyError) as exc:
            print(f"HEALTH REPORT FAILED: {type(exc).__name__}.")
            finish_step("desk_ops.health_report", "FAIL", started_at, error_type=type(exc).__name__)
            report = ""
            exit_code = 1
        print(report)
        if report:
            finish_step("desk_ops.health_report", "OK", started_at)
    if args.validate_schemas:
        started_at = start_step("desk_ops.validate_schemas")
        errs = validate_schemas()
        if errs:
            print("SCHEMA VALIDATION FAILED:")
            for e in errs:
                print(f"  - {e}")
            exit_code = 1
            finish_step("desk_ops.validate_schemas", "FAIL", started_at, error_count=len(errs))
        else:
            print("SCHEMA VALIDATION PASSED: data.json, history.json, and track_record.json valid.")
            finish_step("desk_ops.validate_schemas", "OK", started_at)
    if args.dry_run_sync:
        exit_code = max(exit_code, dry_run_sync())
    if args.test_alert:
        exit_code = max(exit_code, test_alert(send=args.send))
    if args.compact_history:
        exit_code = max(exit_code, compact_history_file())
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
