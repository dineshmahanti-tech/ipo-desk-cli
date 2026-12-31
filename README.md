# IPO Desk CLI & Live Mainboard + SME Terminal

![Live Dashboard](https://img.shields.io/badge/Dashboard-Live-10b981?style=flat-square&logo=githubpages&logoColor=white)
![Market Scope](https://img.shields.io/badge/Scope-Indian%20Mainboard%20%26%20SME%20IPOs-0ea5e9?style=flat-square)
![Automation](https://img.shields.io/badge/Sync-Auto%20(IST%20Market%20%2B%20Allotment)-6366f1?style=flat-square&logo=githubactions&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-111%20Passing-10b981?style=flat-square)
![IPO Hit Rate](docs/accuracy-badge.svg)

Automated, zero-cost research engine, terminal CLI, and live PWA dashboard for evaluating **Indian Mainboard & SME IPOs** with parallel multi-source ingestion, financial invariant guardrails, atomic rollbacks, Expected Value (EV) & Multi-PAN allocation math, self-healing multi-provider AI agents, and deduplicated mobile push alerts.

**Live Dashboard:** [dineshmahanti-tech.github.io/ipo-desk-cli](https://dineshmahanti-tech.github.io/ipo-desk-cli/) · **JSON API Docs:** [docs/API.md](docs/API.md) · **Scheduler Guide:** [docs/SCHEDULER_SETUP.md](docs/SCHEDULER_SETUP.md)

---

## Core Capabilities

- **Parallel Multi-Source Engine (`src/ingest.py`, `src/sources/`)** — Concurrently fetches live subscriptions (`QIB`, `NII`, `bNII`, `sNII`, `Employee`, `Retail`), reconciled GMP (`InvestorGain` Next.js RSC + backup feeds), upcoming/open IPO calendar, and Nifty 50 5-day regime, backed by a host-level **HTTP circuit breaker** (`403`/`404` cooldown).
- **Zero-Touch Lifecycle & Data Integrity (`src/lifecycle.py`, `src/validators.py`)** — Auto-transitions `upcoming → open → closing_today → allotment_pending → allotment_out → listed`, rejects far-future sentinel dates (`2050`/`2099`), quarantines `withdrawn`/`stale`/`unknown_date` rows, prevents tiny-QIB / `<1x` odds traps, and enforces `lot_cost_num == round(shares * cutoff_price)` and `fresh_pct + ofs_pct == 100`.
- **Self-Healing Multi-Provider AI Agent (`src/ai_analyst.py`, `src/ai_router.py`, `src/ipo_agent.py`)** — Dynamic 24h cached Gemini discovery (`gemini-3.1-flash-lite` preferred) with **7-day 404 model quarantine**, failover across **Gemini → Groq → OpenRouter `:free` → Cloudflare Workers AI → deterministic rules**, Google Search-grounded **Community & Reviews** (zero Reddit scraping), 0-token change-detection gate, Day-3 3:15 PM IST cutoff brief, Scraper Health Doctor, and Sunday retro.
- **Retail Capital & Exit Math (`src/ev.py`, `src/allocation.py`)** — Retail allotment odds, `EV / PAN`, Multi-PAN win probability (`1 - (1 - p)^n`), greedy EV/₹ capital-split solver, 48h UPI slot-collision detection, break-even listing price, and 10:00 AM trailing stop-loss + 20% STCG calculator.
- **Deduplicated Multi-Channel Alerts (`src/alerts.py`)** — State-diffed alerts via **ntfy.sh**, **Telegram**, **Discord**, and **Slack** with IST quiet hours (`23:00-07:00`) and zero secrets in the repo.
- **Clean Mobile-First PWA (`docs/index.html`, `docs/sw.js`)** — `ipo-desk-v6` network-first caching (`no-store`), progressive-disclosure cards (`tabular-nums`, skeletons, `Tap for Deep Dive →`), lifecycle-filtered Velocity Chart, 5 registrars (`KFinTech`, `MUFG/Link Intime`, `Bigshare`, `Skyline`, `Maashitla`), `.ics` calendar export, and local JSON backup/restore.

---

## Terminal CLI & Ops Shortcuts

```bash
python -m src.cli status
python -m src.cli ev --budget 50000 --pans 2
python -m src.cli compare "<IPO A>" "<IPO B>"
python -m src.cli doctor

python scripts/desk_ops.py --check-health
python scripts/desk_ops.py --validate-schemas
python scripts/desk_ops.py --dry-run-sync
python scripts/desk_ops.py --compact-history
python scripts/guard_checks.py --all
```

---

## Optional GitHub Actions Secrets

Configure under **Repo → Settings → Secrets and variables → Actions** *(zero secrets committed; pipeline runs safely with none set)*:

| Secret | Purpose |
|---|---|
| `GEMINI_API_KEY` | Primary AI router & Google Search-grounded reviews (`gemini-3.1-flash-lite` auto-discovered) |
| `GROQ_API_KEY` | Fallback #1 free AI (`llama-3.3-70b-versatile`) |
| `OPENROUTER_API_KEY` | Fallback #2 free AI (`:free` models) |
| `CF_ACCOUNT_ID` + `CF_API_TOKEN` | Fallback #3 Cloudflare Workers AI |
| `NTFY_TOPIC` | Free 1-minute mobile push via `https://ntfy.sh/<topic>` |
| `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` | Optional Telegram Bot alerts |
| `DISCORD_WEBHOOK_URL` / `SLACK_WEBHOOK_URL` | Optional webhook alerts |
| `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` | Optional auto-deploy of external 15-min cron Worker |

---

## Local Verification & Git Hooks

Activate repo guardrails on Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup_hooks.ps1
```

Run checks anytime:

```bash
python scripts/guard_checks.py --all
python scripts/desk_ops.py --validate-schemas
python -m src.cli doctor
python -m pytest -v
```

---

## Repository Structure

```text
ipo-desk-cli/
├── docs/                           # GitHub Pages PWA + JSON artifacts (data, meta, history, track_record, briefing)
│   ├── API.md                      # Public read-only JSON contract docs
│   ├── SCHEDULER_SETUP.md          # External cron / Cloudflare Worker / PAT setup guide
│   └── accuracy-badge.svg          # Auto-generated hit-rate SVG badge
├── infra/cloudflare-worker-cron/   # Optional zero-cost Cron Trigger + Telegram bot webhook
├── src/
│   ├── sources/                    # Parallel subscriptions, GMP (RSC JSON), calendar, allotment, regime
│   ├── ai_analyst.py               # Dynamic Gemini discovery, 7-day 404 quarantine & grounded reviews
│   ├── ai_router.py                # Free multi-provider router + PII scrubber + deterministic fallback
│   ├── ipo_agent.py                # Change-gated 4-workflow autonomous agent loop
│   ├── allocation.py               # Multi-PAN odds, EV/₹ solver & trailing SL/STCG math
│   ├── analyzer.py                 # Continuous 0.0–5.0 scoring & trade-off engine
│   ├── alerts.py                   # Deduplicated ntfy / Telegram / Discord / Slack dispatcher
│   ├── ev.py                       # Odds, EV/PAN, intraday velocity & red flags
│   ├── ingest.py                   # Concurrent ThreadPoolExecutor multi-source bundle
│   ├── lifecycle.py                # IST lifecycle transitions, sentinel-date & withdrawn quarantine
│   ├── reconcile.py                # Cross-source conflict detection & confidence
│   ├── rollback.py                 # Atomic writes, .bak backups & wipe guard
│   ├── sync_utils.py               # IST market window gate & data-age helper
│   ├── validators.py               # Financial & math invariants
│   └── cli.py                      # Terminal CLI (status, ev, compare, briefing, doctor)
├── scripts/
│   ├── desk_ops.py                 # --check-health, --validate-schemas, --dry-run-sync, --compact-history
│   ├── guard_checks.py             # Secret, JSON, sentinel-date & retired-model scanner
│   ├── generate_badge.py           # Generates docs/accuracy-badge.svg
│   └── setup_hooks.ps1             # One-command Windows git hooks activator
├── tests/                          # 111 offline-safe unit & regression tests
├── .githooks/                      # pre-commit (guards + doctor) & pre-push (pytest)
├── .agent/skills/                  # 6 modular AI agent playbooks
├── .github/workflows/              # update-ipo.yml, weekly-audit.yml, ci.yml, deploy-worker.yml
├── AGENTS.md / GEMINI.md           # Project guardrails & polyglot architecture principles
├── rules.yaml                      # Single source of truth for scoring, AI, alerts & source URLs
└── update_data.py                  # End-to-end orchestration pipeline
```

*Disclaimer: Educational & research tool only — not SEBI-registered investment advice. GMP is unofficial and indicative.*
