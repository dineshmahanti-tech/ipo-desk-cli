# WeLoveIPO Zero-Cost Redesign — Architecture Note

## 1. End-to-End Data Flow
```
Cloudflare Worker Cron (08:30–17:50 IST every 10m + 18:00–22:30 IST every 30m)
  └─> GitHub Actions `update-ipo.yml` (concurrency: `update-ipo-data`, cancel-in-progress: false)
        ├─> Parallel scrapers (`src/sources/*`) with 6h circuit breaker & LKG self-healing (`src/self_heal.py`)
        ├─> Velocity, GMP-vs-QIB Divergence & Late-Surge Signals (`src/velocity.py`)
        ├─> Historical Case-Match Retrieval (`src/case_match.py` over `docs/track_record.json`)
        ├─> Grounded AI Router + Bounded Reflection + Fact-Packet Verifier (`src/ai_router.py`, `src/reflection.py`, `src/cognitive_guard.py`)
        ├─> Alert Engine (`src/alerts.py`: ntfy, Telegram, Discord/Slack, WhatsApp retry/dedup/quiet-hours)
        └─> Atomic writes via `src/rollback.py` → `docs/*.json` + `docs/health.json`
              └─> Cloudflare Pages (`web/` Svelte 5 + Tailwind v4 + `/sw.js` PWA)
```

## 2. Cache & Fallback Rules
- **Static shell/assets (`/sw.js`):** Stale-while-revalidate for fast mobile load on `390px` viewports.
- **Live JSON feeds (`*.json`):** Strictly **network-first (`cache: "no-store"`)**. The service worker caches parseable JSON with a cache timestamp and tags offline responses; versioned per-feed `localStorage` snapshots retain source, schema version, and fetch time. The UI distinguishes live, cached, and offline snapshots; snapshots older than 45 minutes are never presented as fresh.
- **AI answers (`POST /ask` & batch summaries):** Failover chain **Workers AI → Gemini → Groq → deterministic grounded fallback**. Every numeric claim is verified against the immutable Fact Packet before returning.
- **Scraper failures:** `evaluate_source_drift()` tracks consecutive failure streaks in `docs/health.json` and marks noisy sources `auto_degraded: true` while preserving last-known-good values. `last_updated_ist` advances only on successful subscription telemetry; `generated_at_ist` records each pipeline run separately. Invalid/empty telemetry cannot seed a new dashboard, and track-record snapshots use atomic writes.

## 3. Free-Tier Budget Checks
- **Cloudflare Workers:** ~60 cron triggers/weekday (well under 100,000 req/day free limit). Handlers use bounded timeouts (`AbortSignal.timeout`) with no heavy CPU loops.
- **GitHub Actions:** Coalesced via `concurrency.group: update-ipo-data`; hourly backup cron (`7 3-11 * * 1-5`) only acts as a safety net.
- **Cloudflare Pages:** Static `web/dist/` build (`~53 kB` gzip main JS; ECharts lazy-loaded) — unlimited bandwidth on free tier.
- **LLMs:** Change-gated by deterministic fingerprint (`0 tokens` when unchanged) and capped at `max_calls=4` per run.
