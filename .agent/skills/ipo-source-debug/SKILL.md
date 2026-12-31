---
name: ipo-source-debug
description: Diagnose broken IPO scrapers, HTTP 403/404/429 errors, gmp partial (0 rows), and parser drift across ipoji.com and backup feeds without breaking JSON schemas.
---

# IPO Source Debug Playbook

## Triggers
- `fetch_status == "partial"` or `"failed"` in `docs/meta.json`
- `gmp: partial (0 rows)` or `feed_zero_streak >= 3`
- HTTP `403`, `404`, `429`, Cloudflare/bot-wall, or parser returning empty rows

## Checklist
1. Inspect live telemetry first: `python scripts/desk_ops.py --check-health`.
2. Read the failing adapter in `src/sources/` (and fallback chain in `update_data.py`).
3. Verify table header / column-index drift (e.g., `bNII`/`sNII` colliding with `NII`, placeholder rows).
4. Test offline parser fixtures under `tests/fixtures/` before changing regex/HTML selectors.
5. Confirm non-destructive guard (`src/rollback.py` `should_reject_wipe`) keeps existing `docs/*.json` intact on empty feeds.
6. Run `python scripts/desk_ops.py --dry-run-sync` and `python -m pytest tests/test_sources.py tests/test_parsers.py tests/test_ingest.py -v`.

## Expected Output
- Root cause (`file:line`), affected feed, minimal parser fix, and verified row count + test status.
