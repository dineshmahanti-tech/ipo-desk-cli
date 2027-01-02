# External Scheduler Setup

GitHub Actions also has a built-in hourly backup schedule in `.github/workflows/update-ipo.yml`. An external dispatcher can trigger `workflow_dispatch` for lower or market-aware latency.

## Cloudflare Worker

The implementation is in `infra/cloudflare-worker-cron/`:

- `worker.js`
- `wrangler.toml`

Configure a fine-grained GitHub PAT with Actions write access only as a Worker secret. Never commit or expose the PAT in browser UI or source.

```bash
cd infra/cloudflare-worker-cron
npx wrangler login
npx wrangler secret put GH_PAT
npx wrangler deploy
```

The repository workflow gate remains authoritative. External scheduling does not bypass IST/feed validity or JSON rollback guards.

## GitHub Actions Dispatch

Use the REST workflow dispatch endpoint only with a PAT stored outside source control:

```json
{"ref":"main","inputs":{"force_run":false}}
```

Use a schedule appropriate to IST market and allotment activity, avoiding unnecessary daytime runs.

## Privacy

No browser screen should ask for or store a personal phone number, email, PAN, or GitHub PAT unless that value is explicitly local-only and masked. GitHub PAT setup belongs in the scheduler/Worker environment, not the public app.
