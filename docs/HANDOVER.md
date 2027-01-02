# WeLoveIPO — AI Handover

This handover is the operational summary for the next AI session. Universal rules live in [../AGENTS.md](../AGENTS.md).

## Current State Snapshot

- Repository: `dineshmahanti-tech/ipo-desk-cli`
- Branch: `main`
- Live app: `https://weloveipo.pages.dev`
- Public JSON mirror: `https://dineshmahanti-tech.github.io/ipo-desk-cli/`
- Latest completed implementation commits:
  - `756edbc` — Phase 1 capital rotation and registrar helper
  - `dca3ac5` — Phase 2 momentum, peer valuation, speech, and diary profiler
  - `28e436d` — Phase 3 replay and zero-server diary sync
- Phase 4 CLI/API work is verified locally and ready for this commit.
 - Cumulative audit: category-specific lot capital, official allotment links, and extended peer callouts are preserved.
- Architecture: static Svelte 5/Vite/TypeScript PWA, Python ingestion and CLI, Cloudflare Pages/Workers, GitHub Pages/static JSON.
- The working tree may contain verified local source changes awaiting the repository's next commit sequence. Do not assume every uncommitted file is complete.
- Local web build status: Phase 2 changes were verified by `npm.cmd run build` with exit 0.
- Local guard status: `python scripts/guard_checks.py --all` passed during the latest audit pass.
- Remote CI status: verify with `python scripts/check_ci.py`; this environment may report unavailable if `gh` is missing or authentication is unavailable.

## Feature Status Matrix

### Web UI and routes

| Feature | Status | Evidence |
|---|---|---|
| `/` live IPO terminal | ✅ Done | `web/src/App.svelte`, `IpoCard.svelte`, `IpoDrawer.svelte`, `api.ts` |
| Mobile push alerts (Telegram) | ✅ Done | Read-only Telegram Channel `@weloveipo_alerts`; `web/src/App.svelte` modal and `scripts/send_telegram_alert.py` |
| WhatsApp direct opt-in | 🕒 Planned / Coming Soon | Inline placeholder in `web/src/App.svelte`; no phone input, storage, or submit path |
| `/play` lazy runner | ✅ Done | `web/src/lib/components/PlayPage.svelte`, `web/src/game/**` |
| `/learn` lazy learning hub | ✅ Done | `web/src/lib/components/LearnPage.svelte`, `ipoLearnData.ts` |
| `/tools` lazy tools and diary | ✅ Done | `web/src/lib/components/ToolsPage.svelte` |
| Capital rotation and T+ timeline | ✅ Done | `web/src/utils/capitalRotation.ts`, Capital tab under `/tools` |
| Registrar and local PAN helper | ✅ Done | Waiting Room tab under `/tools`; official registrar config in `public_urls.json` |
| Listing momentum matrix | ✅ Done | `web/src/utils/listingMomentum.ts`, IPO detail drawer |
| RHP/peer valuation callouts | ✅ Done | `web/src/utils/peerValuation.ts`, IPO detail drawer |
| Native 60-second IPO speech brief | ✅ Done | `web/src/utils/speech.ts`, IPO detail drawer |
| Behavioral diary patterns | ✅ Done | `web/src/utils/ipoAnalytics.ts`, `/tools` diary tab |
| OLED/light theme and 390px layout | ✅ Done | `web/src/app.css`, `web/public/theme-init.js` |

### Tools and placeholders

| Feature | Status | Missing or remaining scope |
|---|---|---|
| Allotment odds and waiting room | ✅ Done | Uses live/cached feed fields; no fake probabilities |
| Historical time-machine replay | 🟡 Partial / Beta | Static track-record replay is wired; unavailable 30-day fields stay explicit |
| QR/copy-paste diary sync | ✅ Done | Versioned sync string, QR export, strict preview, duplicate detection, safe merge |
| Embeddable live divergence badge | ✅ Done | Dependency-free snippet documented in `docs/API.md` |

### Python pipelines and CLI

| Feature | Status | Evidence |
|---|---|---|
| Live data ingestion and rollback | ✅ Done | `update_data.py`, `src/ingest.py`, `src/rollback.py` |
| Scoring and alert pipelines | ✅ Done | `src/analyzer.py`, `src/ipo_agent.py`, `src/alerts.py` |
| Guard and schema checks | ✅ Done | `scripts/guard_checks.py`, `scripts/desk_ops.py` |
| CLI status/briefing/ev/compare/export/doctor | ✅ Done | `src/cli.py` |
| Rich/text TUI watch dashboard | 🕒 Planned / Coming Soon | Optional; no `rich`/`textual` dependency is assumed |

### Data and documentation

| Feature | Status | Evidence |
|---|---|---|
| Static JSON feeds | ✅ Done | `docs/data.json`, `history.json`, `track_record.json`, `meta.json`, `briefing.json`, `health.json` |
| Public API documentation | 🟡 Partial / Beta | `docs/API.md` exists; live embed example remains |
| Legacy mirror and PWA | ✅ Done | `docs/index.html`, `docs/sw.js`, `web/public/sw.js` |
| CI and deployment workflows | ✅ Done | `.github/workflows/*.yml` |

## Active Placeholder / Incomplete States

- Historical replay: static track-record replay is available under `/learn`; 30-day outcomes remain `Unavailable` when the feed does not expose them.
- QR/copy-paste sync: payload export/import is wired in `/tools`; the payload uses compact versioned base64 encoding.
- Live divergence badge: the public API snippet fetches `docs/data.json` directly; missing fields stay unavailable.
- Rich TUI: `ipo-desk-cli watch`/`odds --pans` is optional and not yet implemented.
- WhatsApp direct opt-in: 🕒 Planned / Coming Soon UI placeholder inside the IPO Alerts modal in `web/src/App.svelte` (inline, not a separate component). No phone input, storage, or client submit path.

No route should render an empty placeholder. If unfinished UI is temporarily needed, show a deliberate `Coming Soon` state with a one-line description and working navigation.

## Pending and Next Priorities

1. Improve replay coverage by adding explicit static 30-day outcomes where a provenance-backed source exists.
2. Optionally add actual compression-stream encoding to diary sync while retaining base64 compatibility.
3. Optionally add guarded Rich/Textual CLI commands; keep dependencies optional.
4. Add focused frontend tests for capital allocation, IST dates, peer thresholds, diary merge, and speech capability fallback.
5. Fix any remaining storage/readiness mismatches only after direct code verification.

## Hard Invariants

- Static app: no login, database, paid API requirement, or server-side diary.
- `localStorage` only for browser state and PII-free preferences.
- Pure OLED `#000000` dark mode plus light mode; mobile-first at `390px`.
- `/play`, `/learn`, `/tools` stay lazy-loaded.
- Never hardcode live IPO names or values in source.
- Missing fields display `Unavailable`/`TBA`; no guessed dates or percentages.
- Never overwrite valid `docs/*.json` snapshots with empty/broken data.
- Preserve network-first JSON and HTML fallback rejection.
- Use IST provenance for live timestamps.
- Never commit secrets or PII.
- Never mark a mock or partial feature `Done`.

## Quick-Start for the Next AI

```powershell
git status
git log -n 20 --oneline

Set-Location web
npm.cmd run build
npm.cmd run check
Set-Location ..

python scripts/guard_checks.py --all
python scripts/desk_ops.py --validate-schemas
python -m pytest -v
python scripts/check_ci.py
```

Inspect these first:

1. `AGENTS.md`
2. `web/src/App.svelte`
3. `web/src/lib/api.ts`
4. `web/src/lib/components/IpoDrawer.svelte`
5. `web/src/lib/components/ToolsPage.svelte`
6. `web/src/lib/components/LearnPage.svelte`
7. `web/src/utils/ipoDiaryStore.ts`
8. `src/cli.py`
9. `scripts/guard_checks.py`
10. `.github/workflows/ci.yml`
