# I❤️IPO (`ipo-desk-cli`)

**Bid smarter. Skip the hype.**

![Live App](https://img.shields.io/badge/ILoveIPO-Live-10b981?style=flat-square&logo=cloudflarepages&logoColor=white)
![Market Scope](https://img.shields.io/badge/Scope-Indian%20Mainboard%20%26%20SME%20IPOs-0ea5e9?style=flat-square)
![Automation](https://img.shields.io/badge/Sync-IST%20Market%20%2B%20Allotment-6366f1?style=flat-square&logo=githubactions&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-134%20Passing-10b981?style=flat-square)
![IPO Hit Rate](docs/accuracy-badge.svg)

Automated, zero-cost **Indian Mainboard & SME IPO** research platform, CLI, and mobile-first web app — featuring parallel multi-source ingestion, financial invariants, lifecycle-aware `EN`/`TE`/`HI` summaries, 3-pillar crowd consensus (Brokerages + YouTube + Reddit), Expected Value (EV) & Multi-PAN math, Hybrid Bull/Bear/Judge AI debate memos, and push alerts.

- **Live App (Svelte 5 on Cloudflare Pages):** [iloveipo.pages.dev](https://iloveipo.pages.dev)
- **Legacy Mirror & Public JSON Feed:** [dineshmahanti-tech.github.io/ipo-desk-cli](https://dineshmahanti-tech.github.io/ipo-desk-cli/)
- **Source Repo:** `dineshmahanti-tech/ipo-desk-cli`
- **Docs:** [docs/API.md](docs/API.md) · [docs/SCHEDULER_SETUP.md](docs/SCHEDULER_SETUP.md) · [CHANGELOG.md](CHANGELOG.md)

---

## Polyglot Architecture

```mermaid
flowchart LR
    T["Triggers (Cloudflare Cron / /trigger-refresh / Dispatch)"] --> S["Python Parallel Scrapers (Subs · GMP · Calendar · Reviews)"]
    S --> L["Lifecycle Quarantine & Invariants (IST · Zero 2050/Withdrawn)"]
    L --> AI["AI Router & Summary Gen (Gemini → Groq → OpenRouter → Rules)"]
    AI --> J["Atomic JSON (docs/*.json, schema_version 2.0)"]
    J --> W["Svelte 5 + Tailwind v4 (web/ → iloveipo.pages.dev)"]
    J --> M["Legacy PWA Mirror (docs/index.html + sw.js v7)"]
    J --> A["Deduplicated Alerts (ntfy · Telegram · Discord · Slack)"]
```

- **Python (`src/`, `update_data.py`):** Parallel multi-source ingestion, financial/EV math, lifecycle-aware `summary_gen.py` (fingerprint-invalidated `EN`/`TE`/`HI`), 3-pillar public review consensus (`src/sources/reviews.py`), Hybrid Cognitive Analyst validation (`schemas/cognitive_analysis.schema.json`), and atomic non-destructive writes (`src/rollback.py`).
- **Cloudflare Worker (`infra/cloudflare-worker-cron/`):** Cron-based GitHub `workflow_dispatch` triggers, rate-limited **`POST /trigger-refresh`** proxy (2-min cooldown + strict Origin CORS), authenticated **`POST /trigger`**, Telegram bot webhook, and `/ask` + `/why` edge routes.
- **Frontend (`web/`):** Standalone **Svelte 5 + TypeScript + Tailwind v4 + Apache ECharts** app deployed to **Cloudflare Pages** (`iloveipo.pages.dev`), loading live `schema_version: "2.0"` JSON directly from GitHub Raw (`raw.githubusercontent.com`) with GitHub Pages fallback and `cache: "no-store"`.

---

## Quick Start (Local Development)

```bash
# Python CLI & health checks
python -m src.cli status
python -m src.cli ev --budget 50000 --pans 2
python -m src.cli doctor
python scripts/desk_ops.py --check-health --validate-schemas

# Verify locally
python scripts/guard_checks.py --all
python -m pytest -v

# Preview standalone Svelte 5 app (web/)
cd web && npm install && npm run dev

# Optional: activate Windows Git guardrail hooks
powershell -ExecutionPolicy Bypass -File scripts/setup_hooks.ps1
```

---

## Self-Hosting & Secrets *(Zero Secrets in Repo)*

All end-user UI screens stay free of developer jargon. For self-hosting or running your own fork, configure these secrets outside git:

### GitHub Actions Secrets (`Repo → Settings → Secrets and variables → Actions`)
- **AI Analyst (optional; deterministic fallback works with none set):**
  `GEMINI_API_KEY` (primary), `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CF_ACCOUNT_ID` + `CF_API_TOKEN`
- **Push Alerts (optional):**
  `NTFY_TOPIC` (e.g., `iloveipo-alerts`), `CALLMEBOT_PHONE` + `CALLMEBOT_APIKEY` (free personal WhatsApp via CallMeBot), `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`, `DISCORD_WEBHOOK_URL` / `SLACK_WEBHOOK_URL`, `ALERT_QUIET_HOURS_IST`
- **Watchlist Variable (optional GitHub Actions Variable):**
  `WATCHLIST_IPOS` — comma-separated IPO names to force Day-3 2:30–4:00 PM IST pre-cutoff alerts alongside `Strong Apply` / `Conditional Apply` picks
- **Edge Cron Deployment (optional):**
  `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`

### 3-Step 10-Minute Cloudflare Cron Setup (`infra/cloudflare-worker-cron/`)
GitHub's native `schedule` cron can lag 30–60 min. Deploy the zero-cost Cloudflare Worker cron for reliable 10-minute Mon–Fri IST updates:
```bash
cd infra/cloudflare-worker-cron
npx wrangler secret put GITHUB_TOKEN   # Fine-grained PAT: Actions Read & Write on ipo-desk-cli only
npx wrangler deploy                    # Activates */10 IST market-hours cron trigger
```

### Cloudflare Worker Secrets (`wrangler secret put <NAME>`)
- `GITHUB_TOKEN` (or `GH_PAT`) — fine-grained PAT with **Actions: Read & Write** only (powers scheduled dispatch & `POST /trigger-refresh`)
- `TRIGGER_SECRET` — guards `POST /trigger`
- `TELEGRAM_BOT_TOKEN` & `TELEGRAM_WEBHOOK_SECRET` *(optional)*

### Cloudflare Pages Env Vars (`web/` build)
- `VITE_DATA_BASE_URL` *(optional)* — override live JSON base URL
- `VITE_REFRESH_WORKER_URL` *(optional)* — Worker URL enabling the live scraper trigger on the header Refresh button

---

## Data Freshness & Limitations

- **GMP is unofficial & indicative:** Grey Market Premium quotes are sourced from public trackers and carry no regulatory guarantee.
- **Public feeds may rate-limit or lag:** Brokerage RSS notes, YouTube review searches, and Reddit public `.json` endpoints can return HTTP `403`/`429` or empty results during quiet windows; the pipeline degrades gracefully without failing updates.
- **Not investment advice:** Educational and research tool only — **not SEBI-registered investment advice**.

---

## Key Docs & Playbooks

- [CHANGELOG.md](CHANGELOG.md) — release history & milestones
- [docs/API.md](docs/API.md) — public read-only JSON contracts (`schema_version: "2.0"`)
- [docs/SCHEDULER_SETUP.md](docs/SCHEDULER_SETUP.md) — Cloudflare Worker & `cron-job.org` setup
- [AGENTS.md](AGENTS.md) / [GEMINI.md](GEMINI.md) — hard guardrails, polyglot principles & 6 `.agent/skills/` playbooks
