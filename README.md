# We ♥ IPO (`ipo-desk-cli`)

**Choose smarter. Invest better.**

[![Live App](https://img.shields.io/badge/WeLoveIPO-Live%20App-10b981?style=flat-square)](https://weloveipo.pages.dev)
[![CI Tests](https://img.shields.io/github/actions/workflow/status/dineshmahanti-tech/ipo-desk-cli/ci.yml?branch=main&label=CI%20Tests&style=flat-square)](https://github.com/dineshmahanti-tech/ipo-desk-cli/actions/workflows/ci.yml)
[![Live Sync](https://img.shields.io/github/actions/workflow/status/dineshmahanti-tech/ipo-desk-cli/update-ipo.yml?branch=main&label=Live%20Sync&style=flat-square)](https://github.com/dineshmahanti-tech/ipo-desk-cli/actions/workflows/update-ipo.yml)
[![Last Commit](https://img.shields.io/github/last-commit/dineshmahanti-tech/ipo-desk-cli?style=flat-square)](https://github.com/dineshmahanti-tech/ipo-desk-cli/commits/main)

Lightweight, zero-login, pure **OLED `#000000`** Indian Mainboard & SME IPO awareness and intelligence web app — built with **Svelte 5 + TypeScript + Tailwind v4**, backed by a **Python** data pipeline and **Cloudflare Workers** cron scheduler.

- **Live App:** https://weloveipo.pages.dev
- **Internal Status Page:** `status-site/` (also mirrored at `docs/status.html`, `noindex`)

---

## Core Features

### 1. Main Terminal (`/`)
- Live & recently closed IPO cards with **Day-3 QIB vs. Retail Race Bar**, **Slot Fit** (`1-Lot Fit` / `SME Heavy`), and **QIB/GMP Divergence** pills (`Hype Risk` / `Smart Money`).
- **DRHP Bouncer (`30s X-Ray`)** summarizing **The Good**, **The Catch**, and buyer badge inline on each card.
- **Quick Check** 3-tap decision engine (`Goal`, `Risk`, `Capital`), **10s FOMO Cooling-Off Timer** on hyped IPOs, and **3×3 Red-Flag Bingo**.
- **Anchor Lock-In Alarm** (`30d` / `90d` post-listing countdown chip), **1-tap PNG Report Card**, and **Smart Reminder `.ics`** calendar export.

### 2. IPO Runner Game (`/play`)
- Full-viewport responsive 3-lane **HTML5 Canvas** endless runner (`Level 1–4` progressive pacing, `0.92s` buffered jump, `Beginner` / `Intermediate` / `Pro` modes).
- Custom vector icons, Bull/Chop/Bear neon lighting, Dalal Street skyline, **Fever Mode**, zero-asset **Web Audio SFX**, mobile swipe + optional thumb controls, and **Reality Check** summary modal linking straight to `/learn`.

### 3. Interactive Learn Hub (`/learn`)
- **10 animated inline SVG guides** (`QIB Day 3`, `Retail vs NII`, `Fresh vs OFS`, `GMP Scale`, `5-Point Fundamentals`, `P/E Valuation`, `Anchor Lock-In`, `Allotment Odds`, `Listing Day Split`, `DRHP Red Flags`).
- **30-second Good IPO Quick Check** conviction meter + interactive **Pre-Open Auction Simulator (`9:45–10:00 AM IST`)**.

### 4. Retail Tools & Private Diary (`/tools`)
- **Family PAN Allotment Odds & Capital-Block Calculator** (`1–6` PANs, `1x–150x` sub).
- **GMP vs. Actual Listing Reality Check** with **Post-Listing Rewind Slider**, **IPO vs. Benchmark Opportunity-Cost Check**, and clickable **Sector Heat Mini-Map**.
- **Allotment Day Pulse (Calm Waiting Room)** with official registrar links + `Play While You Wait` button.
- **My IPO Diary** (`localStorage`-only): log PANs, blocked cash, status, P&L, **Allotment Streak & Luck Meter**, Export/Import JSON backup, and **IPO Wrapped** PNG card generator.

---

## Architecture Highlights
```mermaid
flowchart LR
  CF["Cloudflare Worker Cron<br/>(5m / 15m / 45m)"] --> GH["GitHub Actions<br/>(update-ipo.yml)"]
  GH --> PY["Python Pipeline & AI<br/>(src/ + rollback.py)"]
  PY --> JSON["docs/*.json<br/>(schema v2.0)"]
  JSON --> WEB["WeLoveIPO Svelte 5 PWA<br/>(weloveipo.pages.dev)"]
  JSON --> STATUS["Status Site<br/>(noindex)"]
```
- **Static & Zero-Login:** Hosted on Cloudflare Pages (`web/` → `web/dist/`), all user state stays exclusively in browser `localStorage`.
- **Lazy Code-Splitting:** `/play`, `/learn`, and `/tools` load on demand so initial `/` stays fast and lean.
- **24/7 Cloud Autopilot:** Cloudflare Workers Cron triggers GitHub Actions `update-ipo.yml` (**5 min** daytime, **15 min** evening, **45 min** overnight / Sundays / fixed national holidays) writing validated `docs/*.json` (`schema_version: "2.0"`).
- **Safe AI & Alerts:** Python owns all math (`src/`); LLMs only explain verified Fact Packets with failover & deterministic fallback.

---

## Quick Start & Commands
```bash
# Local frontend dev
cd web && npm install && npm run dev

# Production frontend build
cd web && npm run build

# Guardrails (secrets, local paths, schemas, anti-hardcoding)
python scripts/guard_checks.py --all

# Full Python test suite
python -m pytest -v
```

---

## Docs Map
- [docs/FEATURES.md](docs/FEATURES.md) — Complete feature, file path, and `localStorage` inventory
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Folder layout, lazy chunks, data flow, and OLED theming
- [docs/CLOUD_RUNBOOK.md](docs/CLOUD_RUNBOOK.md) — Cloudflare Pages/Workers setup, secrets, and status page
- [docs/ARCHITECTURE_NOTE.md](docs/ARCHITECTURE_NOTE.md) — Zero-cost budget checks & cache/fallback rules
- [CHANGELOG.md](CHANGELOG.md) — Release history

---

## Disclaimer
For educational and awareness purposes only — **not SEBI-registered investment advice**. GMP quotes are unofficial and indicative.
