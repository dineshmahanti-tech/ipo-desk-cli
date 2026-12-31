# IPO Desk CLI & Live Mainboard + SME Terminal

![Live Dashboard](https://img.shields.io/badge/Dashboard-Live-10b981?style=flat-square&logo=githubpages&logoColor=white)
![Market Scope](https://img.shields.io/badge/Scope-Indian%20Mainboard%20%26%20SME%20IPOs-0ea5e9?style=flat-square)
![Automation](https://img.shields.io/badge/Sync-GitHub%20Actions%20(15%20min%2024%2F7)-6366f1?style=flat-square&logo=githubactions&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-60%20Passing-10b981?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-slate?style=flat-square)

Automated, zero-cost research engine, terminal CLI, and live PWA dashboard for evaluating **Indian Mainboard & SME IPOs** with multi-source verification, financial invariant guardrails, atomic rollbacks, Expected Value (EV) math, optional 30-minute free AI commentary, and free mobile push alerts.

**Live Dashboard:** [dineshmahanti-tech.github.io/ipo-desk-cli](https://dineshmahanti-tech.github.io/ipo-desk-cli/)

---

## Core Capabilities

- **Zero-Touch Multi-Source Engine (`src/sources/`)** — Pulls live subscriptions (`QIB`, `NII`, `bNII`, `sNII`, `Employee`, `Retail`), multi-source reconciled GMP (`min / median / max`), upcoming/open IPO calendar, post-listing CMP, and Nifty 50 5-day market regime — with **Playwright headless Chromium fallback** for JS-rendered tables.
- **Cross-Source Truth & Financial Invariants (`src/validators.py`, `src/reconcile.py`)** — Enforces `lot_cost_num == round(shares * cutoff_price)`, `fresh_pct + ofs_pct == 100`, Mainboard `< ₹250 Cr` `5% Circuit` rules, and flags cross-source mismatches (`Verify Source`) with per-IPO `data_confidence` (`high / medium / low`).
- **Atomic Writes & Automatic Rollbacks (`src/rollback.py`)** — Writes JSON via `*.tmp` → validation → `os.replace()`, saves `.bak` backups, and rejects accidental wipes (zero-IPO drop without graduation).
- **Dynamic Lifecycle & EV Engine (`src/lifecycle.py`, `src/ev.py`)** — Auto-transitions `upcoming → open → closing_today → allotment_pending → allotment_out → listed`, freezes pre-listing verdicts for honest `track_record.json` hit rates, and computes retail allotment odds, net gain/lot, `EV / PAN`, intraday `Δ QIB` / `Δ GMP`, and red-flag badges.
- **Optional Free 30-Min AI Analyst (`src/ai_analyst.py`)** — Uses **Gemini API free tier** (`GEMINI_API_KEY`, header auth) or **Groq free tier** (`GROQ_API_KEY`) on a 30-minute cooldown. AI *never* modifies numbers — only adds crisp summaries, risk flags, and listing-day exit plans.
- **Free Mobile Push Alerts (`src/alerts.py`)** — Optional `ntfy.sh` notifications (`NTFY_TOPIC` secret) for `QIB >= 10x`, `Closing in <= 90 min` (`4:15 PM cutoff / 5:00 PM mandate`), `GMP drop >= 20%`, and `Allotment Live`.
- **Unified 6-Tab PWA Terminal (`docs/index.html`)** — `Live / Open`, `Upcoming`, `AllotHub`, `Track Record`, `Compare (2–3)`, and `My Apps` (local P&L & UPI mandate tracker), plus dynamic **4:15 PM apply cutoff / mandate-only** alerts and a **Pipeline & AI Health** modal.

---

## Terminal CLI Usage

```bash
python -m src.cli status
python -m src.cli ev --budget 50000 --pans 2
python -m src.cli compare "Oswal Cables" "Transline Technologies"
python -m src.cli doctor
```

---

## Optional GitHub Actions Secrets

Add any of these under **Repo → Settings → Secrets and variables → Actions** (pipeline works safely even with none set):

| Secret | Purpose |
|---|---|
| `GEMINI_API_KEY` | Free 30-min AI Analyst (`gemini-2.5-flash`) |
| `GROQ_API_KEY` | Optional fallback AI Analyst (`llama-3.3-70b-versatile`) |
| `NTFY_TOPIC` | Free mobile push alerts via `https://ntfy.sh/<topic>` |

---

## Local Verification & Git Hook

Enable the bundled pre-commit hook (runs `python -m src.cli doctor` before every commit):

```bash
git config core.hooksPath .githooks
```

Run checks anytime:

```bash
python -m src.cli doctor
python -m pytest -v
```

---

## Architecture

```text
ipo-desk-cli/
├── docs/                     # GitHub Pages PWA + JSON artifacts (data, history, track_record, meta)
├── src/
│   ├── sources/              # Subscriptions, GMP, calendar, CMP, Nifty regime, Playwright fallback
│   ├── analyzer.py           # Continuous 0.0–5.0 multi-factor scoring & exit guidance
│   ├── validators.py         # Financial & math invariants
│   ├── reconcile.py          # Cross-source conflict detection & confidence
│   ├── lifecycle.py          # IST lifecycle transitions & Dec↔Jan rollover
│   ├── ev.py                 # Allotment odds, EV/PAN, velocity deltas & red flags
│   ├── rollback.py           # Atomic writes, .bak backups & wipe guard
│   ├── ai_analyst.py         # Optional 30-min free Gemini/Groq qualitative analyst
│   ├── alerts.py             # Optional deduplicated ntfy.sh mobile push alerts
│   └── cli.py                # Terminal CLI (status, ev, compare, doctor)
├── tests/                    # 45 offline-safe unit & regression tests
├── .githooks/pre-commit      # Auto-runs `python -m src.cli doctor`
├── .agent/skills/ipo-desk-qa/# Project maintenance & QA skill
├── .github/workflows/        # Scheduled 10-min market-hours sync & CI
├── rules.yaml                # Single source of truth for Mainboard & SME thresholds
└── update_data.py            # End-to-end orchestration pipeline
```
