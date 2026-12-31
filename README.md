# IPO Desk CLI & Live Mainboard + SME Terminal

![Live Dashboard](https://img.shields.io/badge/Dashboard-Live-10b981?style=flat-square&logo=githubpages&logoColor=white)
![Market Scope](https://img.shields.io/badge/Scope-Indian%20Mainboard%20%26%20SME%20IPOs-0ea5e9?style=flat-square)
![Automation](https://img.shields.io/badge/Sync-Auto%20(IST%20Market%20%2B%20Allotment)-6366f1?style=flat-square&logo=githubactions&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-115%20Passing-10b981?style=flat-square)
![IPO Hit Rate](docs/accuracy-badge.svg)

Automated, zero-cost research engine, terminal CLI, and mobile-first PWA for **Indian Mainboard & SME IPOs** — parallel multi-source ingestion, financial invariants, self-healing multi-provider AI agents, Expected Value (EV) & Multi-PAN math, and deduplicated push alerts.

**Live:** [dineshmahanti-tech.github.io/ipo-desk-cli](https://dineshmahanti-tech.github.io/ipo-desk-cli/) · **API:** [docs/API.md](docs/API.md) · **Scheduler:** [docs/SCHEDULER_SETUP.md](docs/SCHEDULER_SETUP.md) · **Changelog:** [CHANGELOG.md](CHANGELOG.md)

---

## Architecture

```mermaid
flowchart LR
    T["Triggers (IST Cron / Worker / Dispatch)"] --> S["Parallel Scrapers (Subs · GMP · Calendar)"]
    S --> L["Lifecycle & Quarantine (IST · No 2050/Withdrawn)"]
    L --> AI["AI Router & Agent (Gemini → Groq → OpenRouter → Rules)"]
    AI --> J["Atomic JSON (data · history · track_record · analytics)"]
    J --> UI["PWA (docs/index.html + sw.js v6) & web/ Svelte 5"]
    J --> A["Deduplicated Alerts (ntfy · Telegram · Discord · Slack)"]
```

---

## Quick Start

```bash
# CLI & Ops
python -m src.cli status
python -m src.cli ev --budget 50000 --pans 2
python -m src.cli doctor
python scripts/desk_ops.py --check-health --validate-schemas

# Verify locally
python scripts/guard_checks.py --all
python -m pytest -v

# Optional: activate Windows Git guardrail hooks
powershell -ExecutionPolicy Bypass -File scripts/setup_hooks.ps1

# Optional: preview standalone Svelte 5 V5 app
cd web && npm install && npm run dev
```

---

## Optional GitHub Secrets *(Zero Secrets in Repo)*

Set under **Repo → Settings → Secrets and variables → Actions** *(pipeline runs safely with none set)*:

- **AI:** `GEMINI_API_KEY` (primary), `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CF_ACCOUNT_ID` + `CF_API_TOKEN`
- **Alerts:** `NTFY_TOPIC`, `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`, `DISCORD_WEBHOOK_URL` / `SLACK_WEBHOOK_URL`, `ALERT_QUIET_HOURS_IST`
- **Edge Cron:** `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID`

---

## Key Docs & Playbooks

- [CHANGELOG.md](CHANGELOG.md) — release history & session milestones
- [docs/API.md](docs/API.md) — public read-only JSON contracts (`schema_version: "2.0"`)
- [docs/SCHEDULER_SETUP.md](docs/SCHEDULER_SETUP.md) — Cloudflare Worker & `cron-job.org` setup
- [AGENTS.md](AGENTS.md) / [GEMINI.md](GEMINI.md) — guardrails, polyglot principles & 6 `.agent/skills/` playbooks

*Disclaimer: Educational & research tool only — not SEBI-registered investment advice. GMP is unofficial and indicative.*
