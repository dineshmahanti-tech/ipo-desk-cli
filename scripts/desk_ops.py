"""One-command repetitive-work automation CLI for ipo-desk-cli."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.alerts import dispatch_alerts
from src.sync_utils import compute_data_age_status
from update_data import DashboardPayload

DATA_PATH = ROOT / "docs" / "data.json"
HISTORY_PATH = ROOT / "docs" / "history.json"
TRACK_PATH = ROOT / "docs" / "track_record.json"
META_PATH = ROOT / "docs" / "meta.json"
ALERT_FIXTURE_PATH = ROOT / "tests" / "fixtures" / "sample_ipo.json"


def validate_schemas() -> List[str]:
    """Run strict contract checks across docs/data.json, history.json, and track_record.json."""
    errors: List[str] = []
    if DATA_PATH.exists():
        try:
            raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
            DashboardPayload(**raw)
        except Exception as exc:
            errors.append(f"docs/data.json schema invalid: {exc}")
    else:
        errors.append("docs/data.json missing")

    if HISTORY_PATH.exists():
        try:
            hist = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
            if not isinstance(hist, list):
                errors.append("docs/history.json must be a JSON array")
        except Exception as exc:
            errors.append(f"docs/history.json invalid: {exc}")
    else:
        errors.append("docs/history.json missing")

    if TRACK_PATH.exists():
        try:
            tr = json.loads(TRACK_PATH.read_text(encoding="utf-8"))
            if not isinstance(tr, list):
                errors.append("docs/track_record.json must be a JSON array")
        except Exception as exc:
            errors.append(f"docs/track_record.json invalid: {exc}")
    else:
        errors.append("docs/track_record.json missing")

    return errors


def format_health_report() -> str:
    """Return a concise health summary table read from docs/meta.json and docs/data.json."""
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
    """Run schema validation + live telemetry check without overwriting docs/*.json."""
    from src.ingest import fetch_multi_source_bundle

    print("[dry-run] Fetching multi-source bundle (read-only, zero writes)...")
    bundle = fetch_multi_source_bundle()
    print(f"[dry-run] fetch_status={bundle.get('fetch_status')} rows={len(bundle.get('ipos') or [])}")
    for k, v in (bundle.get("sources_health") or {}).items():
        print(f"  - {k}: {v.get('status')} ({v.get('count')} rows)")
    errs = validate_schemas()
    if errs:
        print("[dry-run] Existing schema errors:")
        for e in errs:
            print(f"  - {e}")
        return 1
    print("[dry-run] Completed cleanly — no docs/*.json files modified.")
    return 0


def test_alert(send: bool = False) -> int:
    fixture = json.loads(ALERT_FIXTURE_PATH.read_text(encoding="utf-8"))
    sample_ipos = fixture.get("ipos") if isinstance(fixture, dict) else None
    if not isinstance(sample_ipos, list) or not sample_ipos:
        raise ValueError(f"Alert fixture must contain a non-empty ipos array: {ALERT_FIXTURE_PATH}")
    if not send:
        print("[test-alert] Dry-run preview (pass --send to dispatch live):")
        print(json.dumps(sample_ipos[0], indent=2))
        return 0
    sent = dispatch_alerts(sample_ipos[:1], meta={})
    print(f"[test-alert] Dispatched {len(sent)} alert(s): {sent}")
    return 0


def compact_history_file(max_entries: int = 250) -> int:
    """Compact docs/history.json in place using atomic_write_json and return (before, after) count message."""
    from src.history_ops import compact_history
    from src.rollback import atomic_write_json, save_backup

    if not HISTORY_PATH.exists():
        print("[compact-history] docs/history.json not found.")
        return 1
    raw = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        print("[compact-history] docs/history.json is not a JSON array.")
        return 1
    compacted = compact_history(raw, max_entries=max_entries)
    save_backup(HISTORY_PATH)
    atomic_write_json(HISTORY_PATH, compacted)
    print(f"[compact-history] {len(raw)} -> {len(compacted)} snapshots.")
    return 0


def main() -> int:
    """CLI entrypoint for health checks, dry-run sync, alert previews, schema validation, and compaction."""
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
        print(format_health_report())
    if args.validate_schemas:
        errs = validate_schemas()
        if errs:
            print("SCHEMA VALIDATION FAILED:")
            for e in errs:
                print(f"  - {e}")
            exit_code = 1
        else:
            print("SCHEMA VALIDATION PASSED: data.json, history.json, and track_record.json valid.")
    if args.dry_run_sync:
        exit_code = max(exit_code, dry_run_sync())
    if args.test_alert:
        exit_code = max(exit_code, test_alert(send=args.send))
    if args.compact_history:
        exit_code = max(exit_code, compact_history_file())
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
