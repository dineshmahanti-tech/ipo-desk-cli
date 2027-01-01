# WeLoveIPO Cloud Runbook (Zero Local Dependencies)

WeLoveIPO runs 100% autonomously on **GitHub Actions + Cloudflare Workers + Cloudflare Pages** (`https://weloveipo.pages.dev`). No personal PC or local disk is required.

## 1. Cloud Components
| Layer | Provider | Entry Point / Config | Schedule / Trigger |
|---|---|---|---|
| **Live Frontend & PWA** | Cloudflare Pages | `web/` → `web/dist/` (`web/public/sw.js`, `_headers`) | Auto-deploys on push to `main` |
| **Cron & Edge Copilot** | Cloudflare Workers | `infra/cloudflare-worker-cron/worker.js` (`wrangler.toml`) | `*/10 3-12 * * 1-5` (08:30–17:50 IST) + `12,42 13-16 * * 1-5` (18:12–22:12 IST) |
| **Data Pipeline & AI** | GitHub Actions | `.github/workflows/update-ipo.yml` | `workflow_dispatch` from Worker + hourly backup `7 3-11 * * 1-5` |
| **Worker Auto-Deploy** | GitHub Actions | `.github/workflows/deploy-worker.yml` | Push to `main` touching `infra/cloudflare-worker-cron/**` |
| **Public Read Feed** | GitHub Raw + Pages | `docs/*.json` (`schema_version: "2.0"`) | Committed atomically (`concurrency: update-ipo-data`) |
| **Internal Status Site** | Cloudflare Pages | `status-site/` (static, zero build step, `noindex`) | Deploy as a separate project with build output directory `status-site` |

## 2. Honest Status Distinction (`meta.json` & `health.json`)
- **No open IPOs (healthy quiet market):** `fetch_status: "ok"`, `degraded_count: 0`, `summary.open_count: 0`. UI shows awaiting-allotment cards below — **not** an error banner.
- **Scraper / provider degradation:** `health.json` sets `fallback_used: true`, `stale_source: true`, and `auto_degraded: true` after 3 consecutive failures while preserving last-known-good snapshots.
- **Stale timestamp:** Outside active IST windows (`22:30–08:30 IST` and weekends), the timestamp naturally reflects the last evening run. During active IST hours, `> 35m` shows warning (amber) and `> 90m` shows stale (red).

## 3. Low-Activity / Paused Mode
- **Reduce cadence:** Edit `[triggers] crons` in `infra/cloudflare-worker-cron/wrangler.toml` (e.g., `["0 4,10 * * 1-5"]` for twice daily) and push to `main` (`deploy-worker.yml` redeploys automatically).
- **60-day GitHub inactivity rule:** GitHub disables native `schedule` crons on repos with zero commits for 60 days. Keep Cloudflare Worker `workflow_dispatch` active or trigger one manual run from the **Actions** tab to re-enable.
- **Repo visibility:** Keep `ipo-desk-cli` **Public** while `web/` reads `raw.githubusercontent.com`. Before switching to Private, mirror `docs/*.json` into Worker KV (`data:<fileName>`) and point `web/src/lib/config.ts` to the Worker `GET /data/:file` bridge.

## 4. Secrets to Confirm in Dashboards (Never Commit)
- **GitHub Actions Secrets:** `GEMINI_API_KEY`, `GROQ_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` (optional: `OPENROUTER_API_KEY`, `NTFY_TOPIC`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `WHATSAPP_RELAY_URL`, `TRIGGER_SECRET`).
- **Cloudflare Worker Secrets (`npx wrangler secret put <NAME>`):** `GITHUB_TOKEN` (fine-grained PAT: `Actions: Read & write` on `ipo-desk-cli`), plus optional `TRIGGER_SECRET`, `WHATSAPP_CLOUD_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `GEMINI_API_KEY`, `GROQ_API_KEY`.
- **Optional Worker model aliases (deployment variables, not secrets):** `WORKERS_AI_MODEL`, `GEMINI_MODEL`, and `GROQ_MODEL`. Configure an alias only for an enabled provider; unconfigured providers leave the client-side local answer available.
- **Optional Ask proxy URL (Cloudflare Pages build variable, not a secret):** `VITE_ASK_WORKER_URL` (or the existing `VITE_REFRESH_WORKER_URL`). If neither is set, Ask stays client-side and uses the local evidence engine.

## 5. 3-Step Post-Deploy Smoke Check (`https://weloveipo.pages.dev`)
1. **Freshness & Status:** Confirm header timestamp pill updates and `https://ipo-desk-cron-dispatcher.dineshmahantiworks.workers.dev/status` returns `{"ok":true,...}`.
2. **Dark & Light Mode (`390px`):** Toggle the Sun/Moon button on mobile; verify page background, KPI numbers, filter pills, IPO cards, and bottom nav are all crisp and readable.
3. **One Alert / Copilot Check:** Tap `Ask AI` and verify a grounded answer returns (never blank/503); verify `ntfy` (`weloveipo-alerts`) or WhatsApp webhook receipt in `docs/health.json`.

## 6. Mandatory CI Gate Check
Before starting new feature work or right after pushing to `main`, run:
```bash
python scripts/check_ci.py
```
If the gate reports `RED`, stop pushing feature commits, inspect the failing workflow logs, fix cleanly, re-verify locally (`npm run build` in `web/` + `python scripts/guard_checks.py --all`), and push until `main` is green.
