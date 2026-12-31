# Changelog

Notable milestones for `ipo-desk-cli` (latest commits on `main`):

## [V5.0] — 2026-12-31
### Performance & Lighthouse
- `5fbb096` — Pre-reserved CLS skeletons (`#summary-strip`, `#briefing-card`), async Google Fonts, lazy-loaded `Chart.js`, `<main>` landmark, `aria-label` attributes, and WCAG AA dark-mode muted text contrast.
- `9ff93ba` — Fixed `390px` mobile horizontal overflow, added chart `Log` scale toggle, compact inline empty state, and crisp `LIVE` status label.

### Frontend & Standalone Svelte 5 App
- `fa78b82` / `d91acc3` — Added standalone `web/` Svelte 5 + TypeScript + Vite + Tailwind v4 + Apache ECharts app (and tracked `web/src/lib/`).
- `7c64505` — Added Raycast-style `⌘K` Command Palette, `1080×1080` Canvas PNG share cards, vertical crosshair gradient Velocity Chart, and Cloudflare Worker `POST /ask` Ask-AI copilot endpoint.
- `3893b14` — Linear/Robinhood UI redesign (`Plus Jakarta Sans` + `JetBrains Mono`, SVG radial score rings, mobile bottom-sheet drawer, What-If Listing Profit Slider, `EN | తెలుగు | हिन्दी` switcher).
- `abc2c2a` — Kite/Linear progressive-disclosure cards (`tabular-nums`, skeletons, `₹30k` chip, Break-Even listing price).

### AI, Automation & Quant Intelligence
- `02e088e` — Added QIB late-surge velocity detector (`src/velocity.py`), Track-Record calibration analytics (`src/calibration.py`, `docs/analytics.json`), and Track Record edge strip.
- `f5a22b2` — Added 7-day `404` Gemini model quarantine, workflow retry loops, and Sunday self-audit (`.github/workflows/weekly-audit.yml`).
- `d5ac023` — Added free multi-provider AI router (`src/ai_router.py`) and change-gated 4-workflow autonomous agent (`src/ipo_agent.py`).
- `c5d0dbf` — Prioritized `gemini-3.1-flash-lite`, collapsed optional PAT/dev UI, filtered chart to `OPEN` + `AWAITING_LISTING`, and added Google Search-grounded `Community & Reviews`.
- `73bc888` — Full hands-free schedule (IST market + allotment windows), auto-badge commit, and optional Cloudflare Worker auto-deploy.

### Performance, Data Integrity & Tooling
- `5f7ac03` — Parallelized ingest, GMP, allotment, and alerts via `ThreadPoolExecutor`; moved source URLs to `rules.yaml`.
- `97adf33` — Added 6h HTTP circuit breaker, Telegram `/live`/`/gmp`/`/allot` webhook, `docs/accuracy-badge.svg`, and `docs/API.md`.
- `8ac7df8` — Added Multi-PAN win odds, greedy EV/₹ solver, trailing SL/STCG exit math (`src/allocation.py`), Battle Mode `★ Best`, and My Apps JSON Export/Import.
- `a413857` — Added `schema_version: "2.0"`, `--compact-history`, Skyline & Maashitla registrars, OG meta tags, SEBI footer, `?` shortcuts, and InvestorGain golden fixture.
- `18d47c2` — Recovered live GMP parsing via InvestorGain Next.js RSC escaped JSON (`0 → 40 rows`).
- `9054ab4` — Rejected `2050`/`2099` sentinel dates and withdrawn/stale IPOs, fixed full-row SME detection, deduped badges, removed `Lot: TBD (3x)`, and guarded `Strong QIB`/`Odds`.
- `e836a44` / `47f200b` / `8ed1cce` — Added `AGENTS.md`, `GEMINI.md` (with polyglot rule), 6 skills, `.githooks/`, `scripts/guard_checks.py`, `scripts/desk_ops.py`, and CI parity.
- `5bddf5d` — Added external scheduler blueprint (`docs/SCHEDULER_SETUP.md`, `infra/cloudflare-worker-cron/`), IST window gate, `sw.js` `ipo-desk-v6`, and Live Data Age pill.
- `219ed6e` — Added dynamic 24h Gemini model discovery/failover, telemetry health modal, and deduplicated multi-channel alerts.
