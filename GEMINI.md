# GEMINI.md — `ipo-desk-cli`

> Mirror of `AGENTS.md` for Gemini-based agents. Keep both files in sync.

## Mission
End-to-end Indian **Mainboard & SME IPO** analysis, dynamic Apply/Wait/Skip scoring, allotment/refund tracking, and listing-day exit desk (`https://dineshmahanti-tech.github.io/ipo-desk-cli/`).

## Hard Guardrails (Never Violate)
1. **Zero Hardcoding:** Never hardcode IPO names, fixed dates, GMPs, subscriptions, or mock fixtures in production code (`src/`, `update_data.py`, `docs/index.html`). Keep fixtures strictly inside `tests/fixtures/`.
2. **Strict IST Provenance:** All timestamps must use `Asia/Kolkata` (`UTC+05:30`, IST) with explicit `source_url`, `fetched_at_ist`, and `fetch_status`.
3. **Non-Destructive Writes:** Never swallow scrape/API errors or overwrite valid `docs/data.json`, `docs/history.json`, or `docs/track_record.json` with empty payloads. Always write JSON via `src/rollback.py` (`save_backup`, `atomic_write_json`/`atomic_write_text`, `should_reject_wipe`).
4. **Network-First PWA:** `docs/sw.js` must stay strictly network-first (`cache: "no-store"`) for `*.json` files.
5. **AI Isolation & No Retired Models:** `src/ai_analyst.py` may only produce qualitative insights—never mutate numeric IPO fields. Do not hardcode deprecated Gemini model IDs (`gemini-1.5-flash`, `gemini-2.0-flash`, `gemini-2.5-flash`) in runtime code; use 24h cached dynamic discovery (`rules.yaml` + `ListModels`).
6. **Zero Secrets:** Never commit API keys, tokens, `.env`, webhook URLs, or GitHub PATs. Use env/GitHub Secrets (or browser `localStorage` for optional mobile trigger).

## Standard Verification Commands
- `python -m pytest -v` — full offline test suite
- `python scripts/guard_checks.py --all` — secret, JSON syntax, and deprecated-model scan
- `python scripts/desk_ops.py --validate-schemas` — strict contract checks on `docs/*.json`
- `python -m src.cli doctor` — invariant & data-integrity check

## Reusable Skills (`.agent/skills/`)
- `ipo-desk-qa` — overarching dynamic maintenance & invariant guardrails
- `ipo-source-debug` — broken scrapers, HTTP 403/404/429s, `gmp: partial (0 rows)`
- `ipo-scoring-audit` — flat/clamped scores, tiny QIB bucket trap, OFS, ±5% circuit risk
- `ai-model-health` — dynamic Gemini discovery, failover chain, sanitized telemetry
- `ui-sync-qa` — `docs/index.html` + `docs/sw.js`, Live Data Age, AllotHub, mobile QA
- `release-preflight` — tests, schemas, secret scan, diff summary before push
