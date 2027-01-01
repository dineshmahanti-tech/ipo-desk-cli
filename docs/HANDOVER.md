# WeLoveIPO — Master Technical Handover (`docs/HANDOVER.md`)

> Verified directly from repository state on `2027-01-01` (IST). Zero secrets or credential values are included.

---

## 1. Project Identity & Snapshot
- **Repository:** `dineshmahanti-tech/ipo-desk-cli` (must remain **Public** while `web/` reads `raw.githubusercontent.com`)
- **Branding:** Renamed from `ILoveIPO` / `I Love IPO` → **`WeLoveIPO` / `We ♥ IPO`** — Tagline: **`Choose smarter. Invest better.`** (`0` remaining `iloveipo` strings confirmed via `git grep -i iloveipo`).
- **Live URLs:**
  - Primary Svelte 5 App (Cloudflare Pages): `https://weloveipo.pages.dev`
  - Cloudflare Worker (cron + `/ask` + WhatsApp opt-in + `/data/*` bridge): `https://ipo-desk-cron-dispatcher.dineshmahantiworks.workers.dev`
  - Data Feed & Legacy Mirror (GitHub Pages): `https://dineshmahanti-tech.github.io/ipo-desk-cli/`
  - Standalone `noindex` Status Page: `status-site/index.html` mirrored at `docs/status.html`
- **Purpose:** End-to-end Indian **Mainboard & SME IPO** live tracking, dynamic Apply/Wait/Skip scoring, behavioral guardrails, visual learning hub, endless runner awareness game, and allotment/listing tools.
- **Tech Stack:**
  - `web/`: **Svelte 5** (`^5.20.0`) + **TypeScript** (`^5.7.3`) + **Tailwind v4** (`^4.0.9`) + **Vite** (`^6.1.0`) + `lucide-svelte` (`^0.475.0`) + `echarts` (`^5.6.0`)
  - `src/`: Python 3.12 ingestion, scoring, AI router, numeric verifier, alerts, atomic rollback (`166` offline pytest tests)
  - `infra/cloudflare-worker-cron/`: Cloudflare Worker (`worker.js`, `wrangler.toml`, KV binding `SUBSCRIBERS`, Workers AI binding `AI`)
  - `status-site/`: Static zero-build `noindex` telemetry dashboard
  - `scripts/`: Python operational guards & CI checker
- **Git Snapshot:**
  - Active branch: `main` (tracks `origin/main`)
  - Working tree: **Clean** (`nothing to commit, working tree clean`) before creating this handover file
  - Live CI status (`python scripts/check_ci.py`): **`a8c1893` — GATE: GREEN (`3 passed, 0 failed, 0 pending`: `Update Live IPO Dashboard`, `CI Tests`, `pages build and deployment`)**
- **Last 20 Commits (`git log -n 20 --oneline`):**
  ```text
  a8c1893 chore(ci): enforce STRICT CI & PUSH GATE in AGENTS.md/GEMINI.md and add scripts/check_ci.py
  95392c3 phase-7: update FEATURES.md and ARCHITECTURE.md for all 7 intelligence and resilience phases
  33fa30f phase-6: telemetry-free Investor Readiness Profile and Self-Check Diagnostics
  f157e95 chore: live IPO update and telemetry sync [skip ci]
  a248685 chore: live IPO update and telemetry sync [skip ci]
  03a1e14 chore: live IPO update and telemetry sync [skip ci]
  8dbceec chore: live IPO update and telemetry sync [skip ci]
  a372e21 chore: live IPO update and telemetry sync [skip ci]
  6a68d4f phase-5: provider-agnostic edge llmBridge and enhanced Deep Research Prompt exporter
  5c1d375 chore: live IPO update and telemetry sync [skip ci]
  1df347f phase-4: local zero-hallucination RAG Q&A engine with source badges and follow-up chips
  13bae6e chore: live IPO update and telemetry sync [skip ci]
  be7fd08 phase-3: humanMind cognitive bias detector and Personal Bias Mirror
  3188f0c phase-2: deterministic zero-API ipoBrain scoring and anomaly engine
  21972e1 chore: live IPO update and telemetry sync [skip ci]
  fb69ee7 phase-1: self-healing error boundary, storageGuard auto-repair, retry+snapshot api, and data integrity guard
  b80d206 chore: live IPO update and telemetry sync [skip ci]
  f00b6cd feat(ux): add EN/TE/HI i18n, Cmd+K palette, Voice readout, Copy LLM context, offline AI fallback & PWA v2
  0ebe715 chore: live IPO update and telemetry sync [skip ci]
  b584569 chore: live IPO update and telemetry sync [skip ci]
  ```

---

## 2. Everything Completed (Full Feature Inventory)

### Routes & Lazy-Loading Status
| Route | Component | Loading | Purpose |
| :--- | :--- | :--- | :--- |
| `/` | `web/src/App.svelte` | Eager | Mainboard & SME IPO Terminal, KPI strip, tabs (`live`, `upcoming`, `allot`, `track`, `compare`, `apps`), drawers, `AskCopilot`, `CommandPalette` |
| `/play` | `web/src/lib/components/PlayPage.svelte` | **Lazy** (`~57.87 kB` / `18.11 kB` gzip) | `IPO Runner` 3-lane Canvas 2D arcade awareness game |
| `/learn` | `web/src/lib/components/LearnPage.svelte` | **Lazy** (`~23.19 kB` / `7.29 kB` gzip) | 10 animated inline SVG guides, Good IPO Quick Check, Pre-Open Auction Simulator |
| `/tools` | `web/src/lib/components/ToolsPage.svelte` | **Lazy** (`~28.57 kB` / `9.22 kB` gzip) | Allotment Odds, GMP Reality Check, Rewind Slider, Opportunity Cost, Sector Heat Map, Wait-Room, My Diary, Personal Bias Mirror, Readiness Profile, Self-Check Diagnostics |

### Implemented Features
- **Core Terminal (`/`):** Keyed IPO cards (`IpoCard.svelte`), Day-3 QIB vs. Retail Race Bar, `Slot Fit`, `Hype Risk`/`Smart Money` divergence pills, `30s DRHP X-Ray` (`drhpBouncer.ts`), `Own Brain` score/anomalies (`ipoBrain.ts`), 1-tap Voice Readout (`speech.ts`), Copy Deep Research Prompt (`llmContext.ts`), 1-tap PNG Report Card (`reportCardCanvas.ts`), `.ics` Smart Reminders (`icsExport.ts`), Anchor Lock-In chip (30d/90d), Battle Arena Compare, Portfolio Planner (`PortfolioPlanner.svelte`), ECharts Velocity Chart (`VelocityChart.svelte`).
- **Quick Check & Behavioral Guardrails:** 3-tap decision engine (`decisionEngine.ts`), dynamic `FOMO` / `Herd Mentality` / `Overconfidence` / `Loss Aversion` cooling-off timer (`humanMind.ts`), interactive 3×3 Red-Flag Bingo (`ipoAnalytics.ts`).
- **IPO Runner Game (`/play`):** Pure Canvas 2D, `100dvh` responsive layout, 3 modes (`Beginner`, `Intermediate`, `Pro`), Level 1–4 progressive pacing, `0.92s` buffered jump, procedural vector icons (`ipoRunnerIcons.ts`), Web Audio SFX (`ipoRunnerAudio.ts`), Fakeout GMP traps, persistent Glossary.
- **Learn Hub (`/learn`):** 10 animated inline SVG concepts (`LearnVisuals.svelte`, `ipoLearnData.ts`), 30-second Good IPO Quick Check, 20-second `9:45–10:00 AM IST` Pre-Open Auction Simulator (`PreOpenSimulator.svelte`), voice readout per card.
- **Tools & Diary (`/tools`):** Family PAN Allotment Odds calculator, GMP vs. Actual Listing Reality Check, Post-Listing Rewind Slider, Opportunity Cost vs. Nifty/FD, Sector Heat Mini-Map, Allotment Day Pulse Waiting Room (`Play While You Wait`), `localStorage` Diary with sanitized JSON Import/Export (`ipoDiaryStore.ts`), Luck/Streak Meter, `IPO Wrapped` PNG generator (`wrappedCanvas.ts`), Personal Bias Mirror (`humanMind.ts`), Investor Readiness Profile + Self-Check Diagnostics (`readinessProfile.ts`).
- **Global UX & PWA:** Multi-language i18n (`EN` / `తెలుగు` / `हिन्दी`, `i18n.ts`), `Cmd/Ctrl + K` Command Palette (`CommandPalette.svelte`), pure OLED `#000000` dark mode + light mode (`app.css`, `theme-init.js`), View Transitions API progressive enhancement, `manifest.webmanifest` shortcuts, `sw.js` (`weloveipo-shell-v2`) with offline SPA navigation fallback and `cache: "no-store"` JSON network-first rule.
- **AI / Retrieval Stack:** `localAskEngine.ts` (zero-hallucination local Q&A with source badges & follow-up chips), `llmBridge.ts` (provider-agnostic Worker proxy with `7.5s` timeout, `4.5s` cooldown, prompt trimming, silent local fallback).

### 7-Phase Upgrade Protocol Status
| Phase | Status | Commit | Summary |
| :--- | :--- | :--- | :--- |
| **Phase 1 — Self-Healing Core & Resilience** | **DONE** | `fb69ee7` | `storageGuard.ts`, retry + last-good fallback in `api.ts`, global runtime recovery UI in `App.svelte`, `check_ipo_data_integrity()` in `guard_checks.py` |
| **Phase 2 — Own Intelligence Brain** | **DONE** | `3188f0c` | `ipoBrain.ts` deterministic scoring, confidence, divergence/anomaly alerts wired into `IpoCard.svelte` |
| **Phase 3 — Human Mind Bias Engine** | **DONE** | `be7fd08` | `humanMind.ts` bias detector + dynamic cooldown in `QuickCheckModal.svelte` + Personal Bias Mirror in `ToolsPage.svelte` |
| **Phase 4 — Local RAG Q&A Engine** | **DONE** | `1df347f` | `localAskEngine.ts` grounded retrieval with source badges & follow-up chips in `AskCopilot.svelte` |
| **Phase 5 — Edge LLM Bridge & Prompt Exporter** | **DONE** | `6a68d4f` | `llmBridge.ts` edge proxy adapter + enhanced `llmContext.ts` exporter |
| **Phase 6 — Local Feedback Loop & Diagnostics** | **DONE** | `33fa30f` | `readinessProfile.ts` cross-module profile + Self-Check Diagnostics in `ToolsPage.svelte` |
| **Phase 7 — Synthesis, Audit & Docs** | **DONE** | `95392c3` | Zero `iloveipo` sweep, updated `docs/FEATURES.md` & `docs/ARCHITECTURE.md`, green CI |

### Recent Bugs Fixed (Do Not Reintroduce)
1. **Desktop Nav `/tools` Bug (`App.svelte`):** Tab clicks omitted `closeTools()` and `!showTools` active checks — fixed.
2. **Cloudflare Cron Day-of-Week Quirk (`wrangler.toml`):** Cloudflare uses `1=SUN..7=SAT`, not POSIX `0=SUN..6=SAT`. Fixed using `*` wildcards + exact `istMins % 45 === 0` gate inside `worker.js`.
3. **PWA Offline JSON Key Bug (`web/public/sw.js`):** Cache key must strip `?v=<timestamp>` while network fetch keeps `cache: "no-store"`.
4. **Partial HTML Escaping (`status-site/index.html`, `docs/status.html`):** Upgraded `.replace(/</g, "&lt;")` to full `esc()` (`&`, `<`, `>`, `"`, `'`).
5. **Unvalidated Diary JSON Import (`ipoDiaryStore.ts`):** Added `sanitizeDiaryEntry()` to clamp `pans`, `amountBlocked`, `realizedPnl`, and allowlist `status`.
6. **Missing SPA `_redirects` (`web/public/_redirects`):** Added `/*  /index.html  200` for Cloudflare Pages deep links.
7. **Svelte 5 `CommandPalette.svelte` a11y Warning:** Added `tabindex="-1"` alongside `role="dialog"`.

---

## 3. Pending, Half-Finished & Broken Items (HIGHEST PRIORITY)
- **CI Failures on `main`:** **NONE** (`a8c1893` is `GREEN`: 3/3 passed). Earlier red commits (`d33b495`, `6d9dc87`) were fixed by `750fd4d`.
- **Verified Code Bug Found During Handover Inspection:**
  - `web/src/intelligence/readinessProfile.ts` reads `weloveipo_runner_v1` / `ipo_runner_save`, whereas `web/src/game/ipoRunnerConfig.ts:120` actually writes `export const STORAGE_KEY = 'weloveipo_runner_v2'`. As a result, `/play` glossary unlocks are not currently credited toward the Investor Readiness score. *(See Step 1 in Section 8.)*
- **Deferred External Dependency Advisory:**
  - `npm audit --omit=dev` in `web/` reports 1 moderate advisory on `echarts <6.1.0` (`GHSA-fgmj-fm8m-jvvx`, XSS advisory). Fix requires breaking major upgrade `echarts@6.1.0`. Deferred because `VelocityChart.svelte` only renders numeric arrays from `docs/history.json`.
- **Manual External Secrets Pending:**
  - Meta WhatsApp Cloud API secrets (`WHATSAPP_CLOUD_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `TRIGGER_SECRET`) still need to be added via `wrangler secret put` once Meta Developer login recovers.
- **Minor UX Gap:**
  - `EN | తె | हि` switcher in `HeaderBar.svelte` is `hidden sm:flex` (not shown on `<640px` mobile screens).
- **Stale `iloveipo` strings:** **`0`** matches across the entire tracked repo (`git grep -i iloveipo` exited `1`).

---

## 4. Strict Non-Negotiable Rules & Constraints
1. **STRICT CI & PUSH GATE (`AGENTS.md`, `GEMINI.md`, `scripts/check_ci.py`):**
   - Run `python scripts/check_ci.py` before starting new work or pushing.
   - If ANY check fails (`failure`, `timed_out`, `action_required`, `startup_failure`), **stop pushing features**, fix root cause, re-verify locally (`web/` build + `guard_checks.py --all` + `pytest`), and verify green CI on that commit.
   - Never use `--no-verify` or `[skip ci]` to hide failures.
2. **UI/UX:** Pure OLED `#000000` dark mode (`--bg-page: #000000`, `--bg-card: #0b0b0b`, `--bg-surface: #121212`, `--border-subtle: #222222`) + crisp light mode, mobile-first `390px`, lazy-loaded `/play`, `/learn`, `/tools`, zero backend/DB bloat, zero login.
3. **Security & Compliance:** Zero hardcoded secrets, API keys, PATs, emails, phone numbers, or local machine paths; never expose secret names in UI modals; educational-only framing (not SEBI advice); `rel="noopener noreferrer"` on external links; never commit deprecated Gemini IDs (`gemini-1.5-flash`, `gemini-2.0-flash`, `gemini-2.5-flash`, `gemini-2.5-flash-lite`).
4. **Domain Scope:** Strictly Indian **Mainboard & SME IPO** investing — no intraday/F&O drift.
5. **Repo Visibility:** Keep `ipo-desk-cli` **Public** while `web/` reads `raw.githubusercontent.com`.

---

## 5. Environment Variables, Secrets & Config Names (NO VALUES!)
From `.env.example` and `infra/cloudflare-worker-cron/wrangler.toml`:
- **AI Providers (GitHub Actions / Worker Secrets):** `GEMINI_API_KEY`, `GEMINI_API_VERSION`, `GEMINI_MODELS_OVERRIDE`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CF_ACCOUNT_ID`, `CF_API_TOKEN`
- **Notifications (GitHub Actions / Worker Secrets):** `NTFY_TOPIC`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `DISCORD_WEBHOOK_URL`, `SLACK_WEBHOOK_URL`, `WHATSAPP_PHONE`, `WHATSAPP_APIKEY`, `WHATSAPP_RELAY_URL`, `ALERT_QUIET_HOURS_IST`, `WATCHLIST_IPOS`
- **Cloudflare Worker Secrets (`wrangler secret put`):** `GITHUB_TOKEN`, `TRIGGER_SECRET`, `TELEGRAM_WEBHOOK_SECRET`, `WHATSAPP_CLOUD_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`
- **Cloudflare Worker Non-Secret Vars (`wrangler.toml` `[vars]`):** `GH_OWNER`, `GH_REPO`, `GH_WORKFLOW`, `GH_REF`
- **Cloudflare Bindings (`wrangler.toml`):** `AI` (Workers AI), `SUBSCRIBERS` (KV namespace)
- **`.gitignore` Hygiene:** Properly ignores `.env`, `.env.*` (except `!.env.example`), `.envrc`, `.wrangler/`, `.venv`, `*.bak`, `*.tmp`, `web/node_modules/`, `web/dist/`.
- **Tracked Secret Scan:** `python scripts/guard_checks.py --all` reports **0 leaks**.

---

## 6. Complete Key File Map, Routes & `localStorage` Keys

### File Map
- **`web/src/` root:** `app.css` (OLED/light tokens, animations), `App.svelte` (shell, routing, error boundary, modals), `main.ts` (mount entry)
- **`web/src/intelligence/`:**
  - `ipoBrain.ts` — deterministic `0–100` scoring, confidence & anomaly engine
  - `humanMind.ts` — cognitive bias detector & Personal Bias Mirror
  - `localAskEngine.ts` — zero-hallucination retrieval Q&A over live IPOs & `/learn`
  - `llmBridge.ts` — provider-agnostic Worker `/ask` bridge with cooldown & local fallback
  - `readinessProfile.ts` — cross-module Investor Readiness Profile (`localStorage`)
- **`web/src/game/`:** `ipoRunnerConfig.ts` (modes/terms/storage key `weloveipo_runner_v2`), `ipoRunnerIcons.ts` (vector Canvas icons), `ipoRunnerAudio.ts` (Web Audio SFX), `ipoRunnerEngine.ts` (60fps Canvas loop)
- **`web/src/data/`:** `ipoLearnData.ts` (10 learn concepts + aliases)
- **`web/src/lib/`:** `api.ts` (resilient fetcher + retry + last-good fallback), `config.ts` (URLs, constants), `i18n.ts` (`EN`/`TE`/`HI`), `ics.ts` (legacy ICS helper), `types.ts` (TS contracts & registrars)
- **`web/src/lib/components/`:** `HeaderBar.svelte`, `IpoCard.svelte`, `IpoDrawer.svelte`, `QuickCheckModal.svelte`, `AskCopilot.svelte`, `CommandPalette.svelte`, `VelocityChart.svelte`, `PortfolioPlanner.svelte`, `PlayPage.svelte` (lazy), `LearnPage.svelte` (lazy), `LearnVisuals.svelte`, `PreOpenSimulator.svelte`, `ToolsPage.svelte` (lazy)
- **`web/src/utils/`:** `storageGuard.ts` (auto-repair + last-good snapshot), `decisionEngine.ts` (3-tap rules & odds math), `drhpBouncer.ts` (30s X-Ray, FOMO check, lock-in dates), `ipoAnalytics.ts` (luck streak, opportunity cost, sector map, 3×3 bingo), `ipoDiaryStore.ts` (Diary CRUD + `sanitizeDiaryEntry`), `reportCardCanvas.ts` (PNG report card), `wrappedCanvas.ts` (PNG Wrapped card), `icsExport.ts` (`.ics` export), `speech.ts` (Web Speech API), `llmContext.ts` (Deep Research Prompt copy)
- **`web/public/`:** `_headers` (CSP/security), `_redirects` (`/* /index.html 200`), `sw.js` (`weloveipo-shell-v2`), `manifest.webmanifest` (OLED `#000000` + shortcuts), `theme-init.js`, `og-card.svg`, `robots.txt`, `sitemap.xml`, `llms.txt`, `llms-full.txt`
- **`scripts/`:** `check_ci.py` (CI gate), `guard_checks.py` (secret/JSON/integrity/model guard), `desk_ops.py` (schema validator), `generate_badge.py`, `qa_screenshots.py`, `setup_hooks.ps1`
- **`infra/cloudflare-worker-cron/`:** `worker.js`, `wrangler.toml`, `tsconfig.json`, `src/cognitive.ts`
- **`.github/workflows/`:** `ci.yml`, `deploy-web.yml`, `deploy-worker.yml`, `update-ipo.yml`, `weekly-audit.yml`
- **`docs/`:** `FEATURES.md`, `ARCHITECTURE.md`, `ARCHITECTURE_NOTE.md`, `CLOUD_RUNBOOK.md`, `API.md`, `SCHEDULER_SETUP.md`, `status.html`, generated `*.json` feeds

### `localStorage` Keys
| Key | Owner File | Shape / Default |
| :--- | :--- | :--- |
| `weloveipo_theme` | `App.svelte`, `theme-init.js` | `'dark' \| 'light'` (default `'dark'`) |
| `weloveipo_lang` | `web/src/lib/i18n.ts` | `'en' \| 'te' \| 'hi'` (default `'en'`) |
| `tracked_ipos` | `App.svelte` | `string[]` (default `[]`, max 40) |
| `compare_ipos` | `App.svelte` | `string[]` (default `[]`, max 3) |
| `weloveipo_last_good_data` | `web/src/utils/storageGuard.ts` | `{ savedAt: number, payload: DashboardPayload }` (≤350 KB) |
| `weloveipo_runner_v2` | `web/src/game/ipoRunnerConfig.ts` | `{ bestByMode, bestRankByMode, unlockedGlossaryIds[], showControls, soundOn }` |
| `weloveipo_diary_v1` | `web/src/utils/ipoDiaryStore.ts` | `DiaryEntry[]` (`id, name, pans, amountBlocked, status, realizedPnl, loggedAt`) |
| `weloveipo_readiness_v1` | `web/src/intelligence/readinessProfile.ts` | `{ learnedIds[], quickChecksRun, lastUpdatedAt }` |
| `weloveipo_budget` | `PortfolioPlanner.svelte` | numeric string (default `'30000'`) |
| `weloveipo_pans` | `PortfolioPlanner.svelte` | numeric string `'1'..'5'` (default `'2'`) |
| `weloveipo_apps` | `PortfolioPlanner.svelte` | `Array<...>` (default `[]`) |

---

## 7. Exact Commands (Dev, Build, Guard, CI, Deploy)
```powershell
# CI gate (before starting work & after pushing)
python scripts/check_ci.py

# Security, JSON syntax, data integrity & deprecated-model scan
python scripts/guard_checks.py --all

# Validate docs/*.json schemas
python scripts/desk_ops.py --validate-schemas

# Offline Python test suite (166 tests)
python -m pytest -v

# Web dev / typecheck / production build (use npm.cmd on Windows PowerShell)
Set-Location web; npm.cmd run dev
Set-Location web; npm.cmd run check
Set-Location web; npm.cmd run build
```
- **Deploy:** Pushing to `main` auto-deploys Cloudflare Pages (`weloveipo.pages.dev`), GitHub Pages (`docs/`), and Cloudflare Worker (`deploy-worker.yml` when `infra/cloudflare-worker-cron/**` changes).
- **Windows Note:** `vite build` and `git` commands may hit sandbox `EPERM` on Windows — run with elevated/non-sandboxed shell if encountered.

---

## 8. Honest Polish Opportunities & Next 3 Executable Steps

### Top Polish Opportunities
1. **Fix `weloveipo_runner_v2` key mismatch** in `readinessProfile.ts` so `/play` unlocks boost Readiness Score.
2. **Mobile Language Switcher (`<640px`):** Expose `EN | తె | हि` inside `CommandPalette.svelte` so mobile users can switch languages without crowding the `390px` header.
3. **Wire `recordQuickCheckOpened()`** from `QuickCheckModal.svelte` into `readinessProfile.ts` so Quick Check activity actually contributes its 15 points.
4. **Vitest Unit Tests for Intelligence Layer:** Add unit tests covering `ipoBrain.ts`, `humanMind.ts`, `localAskEngine.ts`, and `storageGuard.ts` edge cases (`NaN`, missing fields, corrupted JSON).
5. **ECharts Bundle Hygiene:** Verify `VelocityChart.svelte` dynamically imports only needed ECharts modules (tree-shaking) to cut the `1,043.72 kB` (`346.47 kB` gzip) vendor chunk down significantly.
6. **Optional Meta WhatsApp Secrets:** Complete `wrangler secret put` once Meta Developer login works again.

### Next 3 Executable Steps for the Next AI
1. **Fix `readinessProfile.ts` Runner Storage Key Bug:**
   - Open `web/src/intelligence/readinessProfile.ts` and replace `'weloveipo_runner_v1'` / `'ipo_runner_save'` with `'weloveipo_runner_v2'` (matching `STORAGE_KEY` in `web/src/game/ipoRunnerConfig.ts:120`).
   - Verify: `Set-Location web; npm.cmd run build` + confirm zero warnings.
2. **Add Mobile Language Switcher in `CommandPalette.svelte` & Track Quick Checks:**
   - Open `web/src/lib/components/CommandPalette.svelte` and add language-switch items (`English`, `తెలుగు`, `हिन्दी`) calling `onChangeLang`.
   - Open `web/src/lib/components/QuickCheckModal.svelte` and call `recordQuickCheckOpened()` when an IPO is opened.
   - Verify: `Set-Location web; npm.cmd run build` + `python scripts/guard_checks.py --all`.
3. **Add `echarts` Tree-Shaking or Vitest Smoke Suite & Verify CI:**
   - Inspect `web/src/lib/components/VelocityChart.svelte` and import only `echarts/core` + required chart/renderer modules (or add `vitest` tests for `web/src/intelligence/*`).
   - Verify: `Set-Location web; npm.cmd run build`, `python scripts/guard_checks.py --all`, push to `main`, and run `python scripts/check_ci.py` until `GATE: GREEN`.
