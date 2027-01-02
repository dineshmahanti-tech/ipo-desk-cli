# WeLoveIPO — Zero-Cost Architecture Notes

## Data Flow

1. GitHub Actions or an external Cloudflare cron dispatches `update-ipo.yml`.
2. Python ingestion and reconciliation run in `src/`.
3. AI and alert logic remain change-gated and may fall back deterministically.
4. Validated payloads are written atomically under `docs/`.
5. Cloudflare Pages serves `web/dist/`; GitHub Pages mirrors `docs/`.

## Cache and Fallback

- Static shell assets may use normal browser caching.
- JSON feeds use `cache: "no-store"` and network-first behavior.
- The service worker must not present stale JSON as fresh.
- `web/src/lib/api.ts` rejects `text/html` JSON fallbacks.
- Browser last-good snapshots are explicitly labeled as cached/offline.

## Resilience

- Scrapers use bounded retries and source health tracking.
- Missing numeric fields remain unavailable instead of becoming zero.
- Atomic rollback helpers protect valid JSON snapshots.
- AI output never mutates live numeric fields.
- Alerts and refresh dispatches should remain deduplicated and bounded.

## Free-Tier Budget

- Cloudflare Pages: static build and asset hosting.
- GitHub Actions: CI, live sync, and weekly audit.
- Cloudflare Workers: optional cron dispatch and edge routes.
- No database or paid API is required for normal browser use.
- Optional AI providers use their own availability/cost constraints; deterministic fallbacks remain operational.
