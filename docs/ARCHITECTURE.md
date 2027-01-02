# WeLoveIPO — Architecture

## Repository Layout

```text
ipo-desk-cli/
├── web/                          # Svelte 5 + Vite + TypeScript PWA
│   ├── public/                   # PWA shell, redirects, headers, theme init
│   └── src/
│       ├── lib/components/       # App routes and UI components
│       ├── intelligence/         # Deterministic and local intelligence modules
│       ├── game/                 # IPO runner
│       ├── data/                 # Static learning content
│       └── utils/                # Storage, diary, speech, analytics, date and math helpers
├── src/                          # Python ingestion, scoring, AI, alerts, rollback
├── scripts/                      # Guards, schemas, CI, badges, doctor and QA
├── docs/                         # Static JSON feeds, legacy mirror and documentation
├── infra/cloudflare-worker-cron/ # Cloudflare Worker cron and edge endpoints
├── config/                       # Public URLs and heuristic configuration
├── status-site/                  # Static noindex status page
└── .github/workflows/            # CI and deployment workflows
```

## Frontend

- Primary routes are `/`, `/play`, `/learn`, and `/tools`.
- `/play`, `/learn`, and `/tools` use dynamic imports to keep initial `/` output smaller.
- `web/src/lib/api.ts` rejects HTML fallbacks, uses bounded retries, and can fall back to guarded local snapshots.
- `web/src/utils/debugLog.ts` is the structured browser observability boundary.
- Dark mode uses pure OLED `#000000` for the page. Light mode uses its existing crisp neutral palette.

## Data Pipeline

1. GitHub Actions or Cloudflare Worker triggers `update-ipo.yml`.
2. Python ingestion validates and reconciles sources.
3. Numeric and AI fields are guarded and change-gated.
4. Writes use rollback/atomic helpers and update `docs/*.json`.
5. The web app fetches static JSON first, with last-known-good browser snapshots as fallback.

## JSON and Cache Rules

- Static feeds remain network-first with `cache: "no-store"`.
- Service workers must not cache JSON as a stale long-lived authority.
- HTML SPA responses returned for missing JSON paths must be rejected.
- Missing fields remain `Unavailable` or `TBA`.
- Critical payloads must never be replaced with empty lists or broken JSON.

## Deployment

- Cloudflare Pages builds `web/` and serves `web/dist/`.
- GitHub Pages mirrors `docs/`.
- GitHub Actions runs CI and live sync.
- Cloudflare Workers dispatch live refresh and optional edge routes.
