# GEMINI.md — `WeLoveIPO` (`ipo-desk-cli`)

> Mirror of `AGENTS.md` for Gemini-based agents. Keep both files in sync.

## Mission
End-to-end Indian **Mainboard & SME IPO** analysis (`We❤️IPO` — **Choose smarter. Invest better.**), dynamic Apply/Wait/Skip scoring, allotment/refund tracking, and listing-day exit desk.
- **Live Svelte 5 App (Cloudflare Pages):** `https://weloveipo.pages.dev` (built from `web/` → `web/dist/`)
- **Data Feed & Legacy Mirror (GitHub Pages):** `https://dineshmahanti-tech.github.io/ipo-desk-cli/` (`docs/`)

## Hard Guardrails (Never Violate)
1. **Zero Hardcoding:** Never hardcode IPO names, fixed dates, GMPs, subscriptions, or mock fixtures in production code (`src/`, `update_data.py`, `web/`, `docs/index.html`). Keep fixtures strictly inside `tests/fixtures/`.
2. **Strict IST Provenance:** All timestamps must use `Asia/Kolkata` (`UTC+05:30`, IST) with explicit `source_url`, `fetched_at_ist`, and `fetch_status`.
3. **Non-Destructive Writes:** Never swallow scrape/API errors or overwrite valid `docs/data.json`, `docs/history.json`, or `docs/track_record.json` with empty payloads. Always write JSON via `src/rollback.py` (`save_backup`, `atomic_write_json`/`atomic_write_text`, `should_reject_wipe`).
4. **Network-First PWA & Live Data:** `docs/sw.js` must stay strictly network-first (`cache: "no-store"`) for `*.json` files. `web/src/lib/api.ts` must reject `text/html` SPA fallbacks when fetching JSON.
5. **Lifecycle-Aware Copy & Cache Invalidation:** Never emit intraday `"before 4:15 PM"` / waiting copy on `allotment_pending`, `allotment_out`, or `listed` IPOs. Regenerate `summary_en`/`summary_te`/`summary_hi` via `src/summary_gen.py` whenever `lifecycle_stage` changes or material deltas hit (`QIB >= 0.25x`, `total_sub >= 0.5x`, `GMP >= 2%`).
6. **Multi-Source Review Schema Discipline:** Keep `community_buzz` (`brokerage_reviews`, `youtube_reviews`, `reddit_chatter`, `consensus`, plus legacy `bullish`/`red_flags`/`sources`/`summary`) tolerant of empty/rate-limited feeds with graceful fallback messaging.
7. **AI Isolation & No Retired Models:** `src/ai_analyst.py` may only produce qualitative insights—never mutate numeric IPO fields. Do not hardcode deprecated Gemini model IDs (`gemini-1.5-flash`, `gemini-2.0-flash`, `gemini-2.5-flash`) in runtime code; use 24h cached dynamic discovery (`rules.yaml` + `ListModels`).
8. **Zero Secrets & Zero Dev Jargon in UI:** Never commit API keys, tokens, `.env`, webhook URLs, or GitHub PATs. Never expose GitHub Secret names or developer setup dumps inside `web/` or `docs/index.html` user-facing modals — keep them strictly in `README.md`.

## Architecture Principles — Polyglot / Best-Tool-for-the-Job
- **Data Ingestion / Math / Consensus:** Python (`src/`, `update_data.py`).
- **Edge Scheduling / Webhooks / Refresh Proxy:** Cloudflare Workers (`infra/cloudflare-worker-cron/`).
- **Frontend / PWA:** Svelte 5 + TypeScript + Tailwind v4 (`web/`), with `docs/index.html` kept as legacy mirror.
- **Automation / Hooks:** PowerShell (`.ps1`), GitHub Actions YAML, Python scripts.

## Standard Verification Commands
- `python scripts/check_ci.py` — check GitHub Actions status of the latest non-bot commit on `main`
- `python -m pytest -v` — full offline test suite
- `python scripts/guard_checks.py --all` — secret, JSON syntax, sentinel-date, and deprecated-model scan
- `python scripts/desk_ops.py --validate-schemas` — strict contract checks on `docs/*.json`
- `python -m src.cli doctor` — invariant & data-integrity check
- `cd web && npm run build` — Svelte 5 production build check (zero errors/warnings)

## STRICT CI & PUSH GATE (MANDATORY FOR EVERY COMMIT/PUSH)
1. **Before starting new work or pushing:** Check the status of the latest non-bot commit on `main` using `python scripts/check_ci.py` (or `gh run list --branch main --limit 3` / `gh run view`).
2. **If ANY check is red/failing (`failure`, `timed_out`, `action_required`, `startup_failure`):**
   - STOP pushing new feature commits immediately.
   - Read the failing job logs, identify the root cause, debug, and fix it cleanly.
   - Re-run local checks (`npm run build` in `web/`, `python scripts/guard_checks.py --all`, and relevant `pytest` tests).
   - Push the fix and **wait/verify** that the new commit passes ALL checks before starting or pushing anything else.
3. **After every push:** Verify the remote CI checks for that exact commit finish **100% green** (ignore `[skip ci]` bot commits only if no code changed; never ignore failures on your own commits).
4. **Never skip checks** with `--no-verify` or `[skip ci]` to hide a failure.

## Reusable Skills (`.agent/skills/`)
- `ipo-desk-qa` — overarching dynamic maintenance & invariant guardrails
- `ipo-source-debug` — broken scrapers, HTTP 403/404/429s, `gmp: partial (0 rows)`
- `ipo-scoring-audit` — flat/clamped scores, tiny QIB bucket trap, OFS, ±5% circuit risk
- `ai-model-health` — dynamic Gemini discovery, failover chain, sanitized telemetry
- `ui-sync-qa` — `web/` + `docs/index.html` + `docs/sw.js`, Live Data Age, AllotHub, mobile QA
- `release-preflight` — tests, schemas, secret scan, diff summary before push
