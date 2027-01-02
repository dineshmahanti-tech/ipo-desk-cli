# AGENTS.md — Universal Repository Instructions

This file is the single source of truth for GitHub Copilot, Gemini, Claude, Cursor, Cline, Aider, OpenCode, and other AI tools working in `ipo-desk-cli`.

## Project Identity

- Project: **WeLoveIPO** (`ipo-desk-cli`)
- Live app: `https://weloveipo.pages.dev`
- Legacy/public JSON mirror: `https://dineshmahanti-tech.github.io/ipo-desk-cli/`
- Purpose: Indian Mainboard and SME IPO education, deterministic analysis, allotment/refund tracking, and listing-day awareness.
- Scope is educational, not SEBI-registered investment advice. Never fabricate probabilities or present deterministic rules as statistical guarantees.

## Real Architecture

- `web/`: Svelte 5, Vite, TypeScript, and Tailwind CSS v4 static PWA.
- `src/`: Python ingestion, validation, scoring, alerts, AI orchestration, and atomic JSON writes.
- Alerts: read-only Telegram Channel `@weloveipo_alerts` via `TELEGRAM_BOT_TOKEN`/`TELEGRAM_CHAT_ID` GitHub secrets; `ntfy` is removed.
- `scripts/`: Python guards, schema checks, badge generation, doctor, and CI helpers.
- `docs/`: Generated static JSON feeds, legacy mirror, API documentation, and public status assets.
- `infra/cloudflare-worker-cron/`: Cloudflare Worker cron and edge endpoints.
- `.github/workflows/`: GitHub Actions CI, deploy, live sync, and weekly audit.
- `tests/`: Python pytest suite.
- Key web entry points:
  - `web/src/App.svelte`
  - `web/src/lib/components/IpoCard.svelte`
  - `web/src/lib/components/IpoDrawer.svelte`
  - `web/src/lib/components/ToolsPage.svelte`
  - `web/src/lib/components/LearnPage.svelte`
  - `web/src/lib/components/PlayPage.svelte`
  - `web/src/lib/api.ts`
  - `web/src/utils/debugLog.ts`

Do not rewrite the Svelte application as React or introduce a database/login/backend service for user state.

## Product and UI Invariants

- Use WeLoveIPO branding and never retain legacy product names or domains.
- Preserve pure OLED dark mode (`#000000` page background) and the crisp light theme.
- Optimize mobile-first layouts at `390px`; preserve keyboard and focus states.
- Keep `/play`, `/learn`, and `/tools` lazy-loaded.
- Use browser `localStorage` only for user preferences and private diary data. Never transmit PAN, email, phone, or other PII.
- Render missing or TBA live fields as `Unavailable` or `TBA`. Never guess IPO names, dates, prices, GMP, subscription values, or probabilities.
- Use a clean OLED placeholder state for unfinished routes/tabs/cards: a clear `Coming Soon` label, one-line scope description, and a link back to a working area.
- Honest statuses:
  - `✅ Done`: implemented, wired, and locally verified.
  - `🟡 Partial / Beta`: core path works; document exact missing pieces.
  - `🕒 Planned / Coming Soon`: placeholder or future work only.
  - `⚪ Skipped / Out of Scope`: explicitly excluded.

## Data, Privacy, and Safety Invariants

- Zero secrets in source or documentation; never commit `.env` values, GitHub PATs, API keys, PANs, emails, or phone numbers.
- Never hardcode live IPO names, fixed dates, GMP values, subscriptions, or production fixtures in `web/src/**`, `src/**`, or `update_data.py`. Fixtures belong in tests.
- Use IST (`Asia/Kolkata`, `+05:30`) for timestamps and include source/fetch status provenance where feeds expose it.
- Never overwrite valid `docs/data.json`, `docs/history.json`, or `docs/track_record.json` with empty/broken payloads.
- Use `src/rollback.py` and the existing atomic write/rollback helpers for data writes.
- Preserve network-first JSON behavior and `cache: "no-store"` for JSON feed requests.
- Reject `text/html` SPA fallbacks in `web/src/lib/api.ts`.
- Never expose developer setup dumps or secret names in user-facing UI.
- LLM/AI code may explain data only; it must not mutate numeric IPO fields or fabricate evidence.

## Engineering and Observability

- Prefer surgical edits and existing patterns. Do not rewrite unrelated features.
- Reuse `web/src/utils/debugLog.ts` for structured boundary logging.
- Guard numeric and date calculations against `NaN`, `Infinity`, invalid dates, and missing fields.
- Use concise JSDoc and `// Why:` comments for non-obvious math, thresholds, and date behavior.
- Keep static hosting and data feeds free of login, database, paid API requirements, and server-side PII.

## Verification and Git Workflow

Run the smallest relevant checks, then the repository gate:

```powershell
Set-Location web
npm.cmd run build
Set-Location ..
python scripts/guard_checks.py --all
python scripts/desk_ops.py --validate-schemas
python -m pytest -v
python scripts/check_ci.py
```

Before committing, inspect:

```powershell
git diff --stat
git diff --check
```

Never use `--no-verify` or `[skip ci]` to hide failures. Check CI before starting or pushing, stop on red CI, fix root causes, and verify the exact pushed commit is green.
