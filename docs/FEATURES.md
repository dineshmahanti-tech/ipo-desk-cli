# WeLoveIPO — Feature Inventory

Status labels: `✅ Done`, `🟡 Partial / Beta`, `🕒 Planned / Coming Soon`, `⚪ Skipped / Out of Scope`.

## Routes

| Route | Status | Component | Purpose |
|---|---|---|---|
| `/` | ✅ Done | `web/src/App.svelte` | Live and closed IPO terminal |
| `/play` | ✅ Done | `web/src/lib/components/PlayPage.svelte` | Lazy-loaded IPO awareness runner |
| `/learn` | ✅ Done | `web/src/lib/components/LearnPage.svelte` | Visual guides and learning simulators |
| `/tools` | ✅ Done | `web/src/lib/components/ToolsPage.svelte` | Odds, capital, diary, and waiting-room tools |

## Web Features

| Feature | Status | Key files |
|---|---|---|
| Live/cached feed fallback | ✅ Done | `web/src/lib/api.ts`, `storageGuard.ts` |
| IPO detail drawer | ✅ Done | `web/src/lib/components/IpoDrawer.svelte` |
| Capital rotation | ✅ Done | `web/src/utils/capitalRotation.ts`, `ToolsPage.svelte`; category strategy uses Retail/sNII/bNII feed capital |
| Registrar 1-tap helper | ✅ Done | `ToolsPage.svelte`, `config/public_urls.json`; allotment cards use each IPO's official `allotment_url` |
| T+0 to T+3 mandate card | ✅ Done | `capitalRotation.ts`, `ToolsPage.svelte` |
| Listing momentum matrix | ✅ Done | `listingMomentum.ts`, `IpoDrawer.svelte` |
| RHP/peer valuation callouts | ✅ Done | `peerValuation.ts`, `IpoDrawer.svelte` |
| 60-second Web Speech brief | ✅ Done | `speech.ts`, `IpoDrawer.svelte` |
| Behavioral diary patterns | ✅ Done | `ipoAnalytics.ts`, `ToolsPage.svelte` |
| Local IPO diary JSON backup | ✅ Done | `ipoDiaryStore.ts`, `ToolsPage.svelte` |
| Historical replay | 🟡 Partial / Beta | Static `track_record.json` replay exists; 30-day outcome uses available/latest tracked fields or `Unavailable` |
| QR/copy-paste diary sync | ✅ Done | Versioned sync string, QR generation, strict schema preview, duplicate detection, and safe merge |
| Live embeddable divergence badge | ✅ Done | `docs/API.md` contains a dependency-free self-contained HTML/JS badge snippet |
| Push login/account system | ⚪ Skipped / Out of Scope | Static app has no login or database |

## Browser Storage

Known local-only keys include:

- `weloveipo_theme`
- `weloveipo_lang`
- `weloveipo_diary_v1`
- `weloveipo_readiness_v1`
- `weloveipo_runner_v2`
- `weloveipo_last_good_data`
- `tracked_ipos`
- `compare_ipos`
- `weloveipo_pan_masked_v1` when the optional PAN helper is used

PAN values, if entered, remain browser-local and must be masked in UI. No PAN is transmitted by the app.

## Python and CLI

| Feature | Status | Key files |
|---|---|---|
| Live pipeline | ✅ Done | `update_data.py`, `src/ingest.py`, `src/rollback.py` |
| Scoring and alerts | ✅ Done | `src/analyzer.py`, `src/ipo_agent.py`, `src/alerts.py` |
| CLI status/briefing/ev/compare/watch/odds/export/doctor | ✅ Done | `src/cli.py` |
| Rich/text TUI | 🕒 Planned / Coming Soon | Optional future command in `src/cli.py` |

## Data and CI

| Feature | Status | Key files |
|---|---|---|
| Static JSON feeds | ✅ Done | `docs/*.json` |
| Public API docs | 🟡 Partial / Beta | `docs/API.md` |
| PWA network-first JSON | ✅ Done | `docs/sw.js`, `web/public/sw.js`, `web/src/lib/api.ts` |
| CI/build guards | ✅ Done | `.github/workflows/ci.yml`, `scripts/guard_checks.py`, `scripts/desk_ops.py` |
