# WeLoveIPO — Cloud Runbook

## Components

| Component | Provider | Entry |
|---|---|---|
| Web app/PWA | Cloudflare Pages | `web/` to `web/dist/` |
| Live JSON mirror | GitHub Pages | `docs/*.json` |
| Live sync | GitHub Actions | `.github/workflows/update-ipo.yml` |
| CI/build | GitHub Actions | `.github/workflows/ci.yml` |
| Worker deploy | GitHub Actions | `.github/workflows/deploy-worker.yml` |
| Cron dispatch | Cloudflare Worker | `infra/cloudflare-worker-cron/` |
| Weekly audit | GitHub Actions | `.github/workflows/weekly-audit.yml` |

## Smoke Check

1. Open `https://weloveipo.pages.dev`.
2. Confirm feed freshness and explicit live/cached/offline labeling.
3. Open `/tools`, `/learn`, and `/play` and verify lazy loading.
4. Toggle dark/light and check pure OLED dark mode at `390px`.
5. Confirm JSON endpoints contain valid JSON and do not serve HTML fallback.

## Deploy

Pushing to `main` runs web build and relevant deployment workflows. Worker deployment runs only when `infra/cloudflare-worker-cron/**` changes.

## Secrets

Never commit secrets. Configure provider keys only in GitHub Actions secrets or Cloudflare Worker secret bindings. Secret names and setup belong in operational configuration, not user-facing UI or source logs.

## CI Gate

Before pushing:

```powershell
python scripts/check_ci.py
Set-Location web
npm.cmd run build
Set-Location ..
python scripts/guard_checks.py --all
python scripts/desk_ops.py --validate-schemas
```
