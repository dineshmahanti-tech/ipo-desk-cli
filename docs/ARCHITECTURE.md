# WeLoveIPO — Architecture Overview

## Repository Layout
```text
ipo-desk-cli/
├── web/                          # Svelte 5 + TypeScript + Tailwind v4 SPA (Cloudflare Pages)
│   ├── public/                   # _headers, sw.js, theme-init.js, manifest.webmanifest, SEO assets
│   └── src/
│       ├── intelligence/         # Deterministic ipoBrain, humanMind, localAskEngine, llmBridge, readinessProfile
│       ├── game/                 # Pure Canvas 2D IPO Runner (config, icons, audio, engine)
│       ├── data/                 # Visual learning hub content (ipoLearnData.ts)
│       ├── utils/                # storageGuard, decisionEngine, analytics, DRHP X-Ray, Canvas PNGs, .ics, speech, llmContext, Diary
│       └── lib/components/       # UI components, CommandPalette, & lazy-loaded /play, /learn, /tools pages
├── src/                          # Python ingestion, scoring, AI router, verifier, alerts, rollback
├── infra/cloudflare-worker-cron/ # Cloudflare Worker cron dispatcher, /ask, /why, WhatsApp KV routes
├── status-site/                  # Standalone zero-bloat noindex status page (mirrored at docs/status.html)
├── docs/                         # Generated schema v2.0 JSON feeds & project documentation
├── scripts/                      # guard_checks.py, desk_ops.py, badge generator
├── tests/                        # Offline pytest suite (166 tests)
└── .github/workflows/            # update-ipo.yml, ci.yml, deploy-web.yml, deploy-worker.yml
```

## Data Flow
1. **Trigger:** Cloudflare Worker cron (`*/5` daytime, `*/15` evening, `45m` overnight/Sundays/fixed holidays) dispatches `update-ipo.yml`.
2. **Ingestion & Validation:** Parallel Python scrapers with per-host `Semaphore(2)`, jittered backoff, and 6h circuit breakers write validated `docs/*.json` atomically (`src/rollback.py`).
3. **AI & Alerts:** Change-gated LLM summaries (0 tokens when unchanged) with multi-provider failover and Fact-Packet numeric verification. Alerts deduplicate under `_ALERT_DEDUP_LOCK`.
4. **Frontend:** `web/src/lib/api.ts` fetches JSON via `Promise.allSettled` + `AbortController` (`cache: "no-store"`), falling back cleanly across `raw.githubusercontent.com` → GitHub Pages → offline `sw.js` snapshot.

## Lazy-Loading Strategy
- Secondary routes (`/play`, `/learn`, `/tools`) and ECharts (`VelocityChart.svelte`) use dynamic `import()` so initial `/` stays fast and lightweight.

## Theming Rules (`OLED #000000` & Light Mode)
- `web/src/app.css` declares `@custom-variant dark (&:where(.dark, .dark *));` so phone OS dark mode never overrides the user's Light toggle.
- `web/public/theme-init.js` applies `.dark` / `data-theme` synchronously in `<head>` (CSP-safe `script-src 'self'`) to avoid flashing dark on load.
- Dark mode uses pure OLED `#000000` page background, `#0b0b0b` cards, `#121212` surfaces, `#222222` borders, `#f1f5f9` primary text, and `#94a3b8` muted text.
