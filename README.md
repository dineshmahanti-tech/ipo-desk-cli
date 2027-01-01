# We❤️IPO (`ipo-desk-cli`)

**Choose smarter. Invest better.**

[![Live App](https://img.shields.io/badge/WeLoveIPO-Live%20on%20Cloudflare%20Pages-10b981?style=flat-square&logo=cloudflarepages&logoColor=white)](https://weloveipo.pages.dev)
[![CI Tests](https://img.shields.io/github/actions/workflow/status/dineshmahanti-tech/ipo-desk-cli/ci.yml?branch=main&label=CI%20Tests&style=flat-square&logo=githubactions&logoColor=white)](https://github.com/dineshmahanti-tech/ipo-desk-cli/actions/workflows/ci.yml)
[![Live Sync](https://img.shields.io/github/actions/workflow/status/dineshmahanti-tech/ipo-desk-cli/update-ipo.yml?branch=main&label=Live%20Sync&style=flat-square&logo=githubactions&logoColor=white)](https://github.com/dineshmahanti-tech/ipo-desk-cli/actions/workflows/update-ipo.yml)
[![Last Commit](https://img.shields.io/github/last-commit/dineshmahanti-tech/ipo-desk-cli?style=flat-square&color=0ea5e9)](https://github.com/dineshmahanti-tech/ipo-desk-cli/commits/main)
[![IPO Hit Rate](docs/accuracy-badge.svg)](https://weloveipo.pages.dev)

Automated, zero-cost **Indian Mainboard & SME IPO** research platform, CLI, and mobile-first web app — featuring parallel multi-source ingestion, deterministic EV/PAN & allotment math, lifecycle-aware `EN`/`TE`/`HI` summaries, 3-pillar crowd consensus (Brokerages + YouTube + Reddit), bounded 2-pass Bull/Bear/Judge AI reflection with anti-hallucination verification, and private WhatsApp/ntfy alerts.

- **Live App (Svelte 5 on Cloudflare Pages):** [weloveipo.pages.dev](https://weloveipo.pages.dev)
- **Public Read-Only JSON Feed (`schema_version: "2.0"`):** [data.json](https://raw.githubusercontent.com/dineshmahanti-tech/ipo-desk-cli/main/docs/data.json) · [track_record.json](https://raw.githubusercontent.com/dineshmahanti-tech/ipo-desk-cli/main/docs/track_record.json) · [analytics.json](https://raw.githubusercontent.com/dineshmahanti-tech/ipo-desk-cli/main/docs/analytics.json) · [health.json](https://raw.githubusercontent.com/dineshmahanti-tech/ipo-desk-cli/main/docs/health.json)
- **Legacy Mirror:** [dineshmahanti-tech.github.io/ipo-desk-cli](https://dineshmahanti-tech.github.io/ipo-desk-cli/)
- **Docs:** [docs/API.md](docs/API.md) · [docs/SCHEDULER_SETUP.md](docs/SCHEDULER_SETUP.md) · [CHANGELOG.md](CHANGELOG.md)

---

## Polyglot Architecture

```mermaid
flowchart LR
    C["Cloudflare Worker Cron (10m Market / 30m Allotment)"] --> A["GitHub Actions (update-ipo.yml)"]
    A --> S["Python Parallel Scrapers (Subs · GMP · Calendar · Reviews)"]
    S --> L["Lifecycle Quarantine & Self-Healing LKG"]
    L --> AI["AI Router & 2-Pass Reflection (Gemini → Groq → OpenRouter → Rules)"]
    AI --> J["Atomic JSON (docs/*.json, schema_version 2.0)"]
    J --> W["Svelte 5 + Tailwind v4 (web/ → weloveipo.pages.dev)"]
    J --> M["Legacy PWA Mirror (docs/index.html + sw.js v7)"]
    A --> N["Alerts (ntfy · Telegram · Discord · WhatsApp Cloud API)"]
    W --> KV["Cloudflare Worker + KV (Private WhatsApp Opt-In)"]
```

| Layer | Technology | Role |
| :--- | :--- | :--- |
| **Ingestion & Math** | Python (`src/`, `update_data.py`) | Parallel scraping, invariants, EV/PAN & allotment odds, `summary_gen.py` (`EN`/`TE`/`HI`), 3-pillar `reviews.py`, `self_heal.py` (`health.json`), atomic rollback writes |
| **AI Reasoning** | Python (`ai_router.py`, `cognitive_guard.py`, `reflection.py`) | Immutable Fact Packet, contradiction detection, anti-hallucination verifier, bounded 2-pass `Generate → Critique → Revise`, PII scrubbing, multi-provider failover |
| **Edge Orchestration** | Cloudflare Worker (`infra/cloudflare-worker-cron/`) | 10-min Mon–Fri IST cron dispatcher, `/trigger-refresh` (2-min cooldown), `/subscribe-whatsapp` + KV storage, Meta WhatsApp Cloud API relay (`WELCOME_MSG` / `GOODBYE_MSG`), `/ask` & `/why` |
| **Frontend & PWA** | Svelte 5 + TypeScript + Tailwind v4 + ECharts (`web/`) | 60fps mobile UI, built-in `Methodology` & `Privacy` modals, KPI tooltips, `IpoDrawer` checklist, `canonical`/OG/JSON-LD, HSTS + CSP headers |
| **Guardrails & CI** | `.github/workflows/`, `scripts/guard_checks.py`, `.agent/skills/` | Secret scan, `schema_version` & stale-copy checks, anti-hardcoding guard, automated `web/` build & `pytest` |

---

## Live Automation Schedule (IST)

| Window | Days | Cadence | Trigger |
| :--- | :--- | :--- | :--- |
| **Market & Bidding** (`08:30–17:50 IST`) | Mon–Fri | Every **10 min** | Cloudflare Worker Cron (`*/10 3-12 * * 1-5`) |
| **Evening Allotment** (`18:42–22:12 IST`) | Mon–Fri | Every **30 min** | Cloudflare Worker Cron (`12,42 13-16 * * 1-5`) |
| **Backup Safety Net** (`09:37–16:37 IST`) | Mon–Fri | Hourly | GitHub Actions `schedule` (`7 4-11 * * 1-5`) |
| **Weekly Self-Audit** | Sunday | Weekly | `weekly-audit.yml` |

---

## Local Development & Verification

```bash
# CLI & health checks
python -m src.cli status
python -m src.cli ev --budget 50000 --pans 2
python -m src.cli doctor
python scripts/desk_ops.py --check-health --validate-schemas

# Verify locally
python scripts/guard_checks.py --all
python -m pytest -v

# Preview standalone Svelte 5 app
cd web && npm install && npm run dev

# Optional: activate Windows Git guardrail hooks
powershell -ExecutionPolicy Bypass -File scripts/setup_hooks.ps1
```

---

## Self-Hosting & Secrets *(Zero Secrets in Repo)*

All user-facing UI screens stay free of developer jargon. Configure secrets strictly outside git:

### GitHub Actions Secrets (`Repo → Settings → Secrets and variables → Actions`)
- **AI Providers (deterministic rules run with none set):** `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CF_ACCOUNT_ID` + `CF_API_TOKEN`
- **Alerts:** `NTFY_TOPIC`, `WHATSAPP_PHONE` + `WHATSAPP_APIKEY` (or `CALLMEBOT_*`), `WHATSAPP_RELAY_URL`, `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`, `DISCORD_WEBHOOK_URL` / `SLACK_WEBHOOK_URL`, `ALERT_QUIET_HOURS_IST`
- **Watchlist Variable (`Variables` tab):** `WATCHLIST_IPOS` (comma-separated IPO names for Day-3 `2:30–4:00 PM IST` pre-cutoff alerts)
- **Worker Auto-Deploy:** `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`

### Cloudflare Worker Secrets & KV (`infra/cloudflare-worker-cron/`)
```bash
npx wrangler secret put GITHUB_TOKEN              # Fine-grained PAT: Actions Read & Write
npx wrangler secret put TRIGGER_SECRET            # Guards POST /trigger & /notify-whatsapp
npx wrangler secret put WHATSAPP_CLOUD_TOKEN      # Optional: Meta WhatsApp Cloud API
npx wrangler secret put WHATSAPP_PHONE_NUMBER_ID  # Optional: Meta WhatsApp Business Phone ID
npx wrangler kv namespace create SUBSCRIBERS      # Optional: private opt-in phone storage
npx wrangler deploy
```

### Cloudflare Pages Env Vars (`web/` build — optional)
- `VITE_DATA_BASE_URL` — override live JSON feed base URL
- `VITE_REFRESH_WORKER_URL` — override default Worker URL

---

## Data Freshness & Limitations

- **GMP is unofficial & indicative:** Quotes come from public trackers and carry no regulatory guarantee.
- **Public feeds may rate-limit or lag:** Brokerage notes, YouTube searches, and Reddit public `.json` endpoints can return HTTP `403`/`429`; the pipeline degrades gracefully and preserves last-known-good snapshots (`docs/health.json`).
- **Privacy:** No account, no ads, no PAN/Demat credentials. Website WhatsApp opt-ins are stored privately in Cloudflare KV (never in GitHub). Public unsubscribing is disabled on the web UI to prevent abuse — subscribers reply `STOP` on WhatsApp.
- **Not investment advice:** Educational and research tool only — **not SEBI-registered investment advice**.

---

## Key Docs & Agent Playbooks

- [CHANGELOG.md](CHANGELOG.md) — release history & milestones
- [docs/API.md](docs/API.md) — public read-only JSON contracts (`schema_version: "2.0"`)
- [docs/SCHEDULER_SETUP.md](docs/SCHEDULER_SETUP.md) — Cloudflare Worker & `cron-job.org` blueprint
- [AGENTS.md](AGENTS.md) / [GEMINI.md](GEMINI.md) — hard guardrails, polyglot principles & `.agent/skills/` playbooks
