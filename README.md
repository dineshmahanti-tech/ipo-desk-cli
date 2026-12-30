# IPO Desk CLI & Live Mainboard + SME Dashboard

![Live Dashboard](https://img.shields.io/badge/Dashboard-Live-10b981?style=flat-square&logo=githubpages&logoColor=white)
![Market Scope](https://img.shields.io/badge/Scope-Indian%20Mainboard%20%26%20SME%20IPOs-0ea5e9?style=flat-square)
![Automation](https://img.shields.io/badge/Sync-GitHub%20Actions%20(10%20min)-6366f1?style=flat-square&logo=githubactions&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-slate?style=flat-square)

Automated research engine and live web dashboard for evaluating **Indian Mainboard & SME Initial Public Offerings (IPOs)** for disciplined listing-day execution. Combines live subscription telemetry, Grey Market Premium (GMP) tracking, Red Herring Prospectus (RHP) forensic checks, and institutional participation analysis into a single shareable interface.

**Live Dashboard:** [dineshmahanti-tech.github.io/ipo-desk-cli](https://dineshmahanti-tech.github.io/ipo-desk-cli/)

---

## Key Capabilities

- **Conviction Verdicts & Scorecard** — Evaluates active issues against institutional demand (QIB ex-anchor), anchor book quality, GMP buffer, valuation vs. listed peers, and cash-flow integrity to output clear action states (`STRONG APPLY`, `WATCH`, `SKIP`).
- **Live Subscription & Capital Breakdown** — Visualizes real-time category demand across QIB, NII (bNII/sNII), and Retail quotas alongside Fresh Issue vs. Offer for Sale (OFS) composition.
- **Forensic RHP Signals** — Flags high-risk structures including 100% OFS exits, negative operating cash flow vs. reported PAT, stub-quarter earnings deterioration, contingent liabilities, and Day-1 price-band caps (`5%` circuit limit on issues under ₹250 Cr vs. `20%`).
- **Market Regime Calibration** — Contextualizes every active IPO against recent Mainboard & SME listing performance and broader market sentiment.
- **Automated Pipeline** — A scheduled GitHub Actions workflow polls and refreshes `docs/data.json`, `docs/history.json`, and `docs/track_record.json` every 10 minutes during NSE/BSE market hours (Mon–Fri, ~8:30 AM–6:29 PM IST), while the frontend client auto-reloads every 5 minutes.

---

## Architecture

```text
ipo-desk-cli/
├── docs/
│   ├── index.html          # Static dashboard UI (GitHub Pages)
│   └── data.json           # Auto-updated market & verdict payload
├── .github/
│   └── workflows/
│       └── update-ipo.yml  # Scheduled 5-minute market-hours runner
└── README.md
