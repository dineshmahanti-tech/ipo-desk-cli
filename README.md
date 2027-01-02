# WeLoveIPO (`ipo-desk-cli`)

**Choose smarter. Invest better.**

WeLoveIPO is a $0-hosting, static educational app for Indian Mainboard and SME IPOs. It combines live/cached JSON feeds, deterministic scoring, allotment tools, a private local diary, and a learning hub.

- Live app: https://weloveipo.pages.dev
- Public JSON mirror: https://dineshmahanti-tech.github.io/ipo-desk-cli/
- Repository instructions: [AGENTS.md](AGENTS.md)
- Technical handover: [docs/HANDOVER.md](docs/HANDOVER.md)

[![CI Tests](https://img.shields.io/github/actions/workflow/status/dineshmahanti-tech/ipo-desk-cli/ci.yml?branch=main&label=CI%20Tests&style=flat-square)](https://github.com/dineshmahanti-tech/ipo-desk-cli/actions/workflows/ci.yml)

```mermaid
flowchart LR
  CF["Cloudflare Worker / Scheduler"] --> GH["GitHub Actions"]
  GH --> PY["Python Ingestion + Validation"]
  PY --> JSON["docs/*.json"]
  JSON --> WEB["Svelte 5 + Vite PWA"]
  JSON --> LEGACY["GitHub Pages Legacy Mirror"]
```

## Status Key

- `✅ Done` — implemented, wired, and build/guard verified
- `🟡 Partial / Beta` — core path exists; exact gaps are documented
- `🕒 Planned / Coming Soon` — not implemented
- `⚪ Skipped / Out of Scope` — intentionally excluded

## Implemented Features

| Area | Status | Highlights |
|---|---|---|
| Live IPO terminal | ✅ Done | Live/cached cards, tabs, filters, detail drawer, freshness and offline fallback |
| `/play` IPO Runner | ✅ Done | Lazy-loaded Canvas runner, modes, audio, glossary, local progress |
| `/learn` Learning Hub | ✅ Done | IPO guides, quick check, pre-open simulator, speech support |
| `/tools` calculators | ✅ Done | Odds, GMP reality, rewind, opportunity cost, sector view, waiting room |
| Capital rotation | ✅ Done | Liquid capital, PAN count, category split, live lot-cost allocation, T+ mandate card |
| Registrar helper | ✅ Done | Official registrar links, PAN format helper, masked browser-local PAN, wipe and clipboard |
| Listing momentum matrix | ✅ Done | Deterministic QIB, anchor, issue-size, and market-regime signal breakdown |
| RHP/peer valuation callouts | ✅ Done | P/E and OFS Good/Catch/Red-Flag callouts when feed fields exist |
| 60-second IPO brief | ✅ Done | Native Web Speech API play/stop in the IPO detail drawer |
| Mobile push alerts | ✅ Done | Read-only Telegram Channel `@weloveipo_alerts`; no ntfy |
| Diary behavioral patterns | ✅ Done | Only renders factual patterns after enough local entries exist |
| My IPO Diary | ✅ Done | Local-only add/update/remove/export/import, streak and bias summaries |
| Static PWA | ✅ Done | OLED/light themes, offline shell, 390px mobile layout, lazy routes |
| Python CLI | ✅ Done | `status`, `briefing`, `ev`, `compare`, `watch`, `odds --pans`, `export`, and `doctor`; Rich/Textual TUI is optional |
| Historical replay | 🟡 Partial / Beta | Static track-record replay is available; 30-day facts remain unavailable where the feed lacks them |
| QR/copy-paste diary sync | ✅ Done | Versioned sync string, QR export, strict preview, duplicate detection, and safe merge |
| Public API badge/snippet | ✅ Done | Static JSON API docs include a dependency-free live divergence badge snippet |
| Rich/text CLI | 🟡 Partial / Beta | Existing text CLI is complete; optional Rich/Textual TUI remains unimplemented |

## Architecture

- `web/`: Svelte 5 + Vite + TypeScript + Tailwind CSS v4
- `src/`: Python data ingestion, math, AI analysis, alerts, and rollback
- Alerts: Telegram Bot API via repository secrets `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`; `ntfy` removed.
- `scripts/`: Guards, schema validation, badge generation, doctor, and CI checks
- `docs/`: Static JSON feeds, legacy HTML mirror, API docs, and public badge
- `infra/cloudflare-worker-cron/`: Cron dispatch and edge routes
- `.github/workflows/`: CI, web deploy, worker deploy, live sync, and weekly audit

No login, database, paid API requirement, or server-side user PII is part of the app. Diary and preference state stay in browser storage.

## Local Development

```powershell
cd web
npm.cmd install
npm.cmd run dev
npm.cmd run build
npm.cmd run check
```

## Python and Verification

```powershell
python -m pytest -v
python scripts/guard_checks.py --all
python scripts/desk_ops.py --validate-schemas
python -m src.cli doctor
python scripts/check_ci.py
```

Before a commit or push, also inspect:

```powershell
git diff --stat
git diff --check
```

Never use `--no-verify` or `[skip ci]` to hide a failing check.

## Documentation Map

- [AGENTS.md](AGENTS.md) — universal AI and engineering rules
- [docs/HANDOVER.md](docs/HANDOVER.md) — current state and next AI quick-start
- [docs/FEATURES.md](docs/FEATURES.md) — route and feature inventory
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — architecture and file map
- [docs/API.md](docs/API.md) — static JSON endpoints
- [docs/CLOUD_RUNBOOK.md](docs/CLOUD_RUNBOOK.md) — deployment operations
- [docs/SCHEDULER_SETUP.md](docs/SCHEDULER_SETUP.md) — external scheduler setup
- [CHANGELOG.md](CHANGELOG.md) — release history

## Disclaimer

WeLoveIPO is for education and awareness only. It is not SEBI-registered investment advice. GMP is unofficial, indicative, and unregulated.
