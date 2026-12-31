# Reliable Zero-Cost External Scheduler Setup (`ipo-desk-cli`)

GitHub Actions' built-in `schedule:` cron frequently delays runs by 30–90+ minutes under load.
Use either **Cloudflare Workers Cron** (recommended) or **cron-job.org** to fire `workflow_dispatch` on time.

---

## Step 1 — Create a Fine-Grained GitHub PAT (`actions: write` only)

1. Go to **GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
2. Name: `ipo-desk-actions-dispatch`.
3. Repository access: **Only select repositories** → `dineshmahanti-tech/ipo-desk-cli`.
4. Permissions → Repository permissions:
   - **Actions**: `Read and write`
   - Leave everything else **No access**.
5. Click **Generate token** and copy it (never commit it to git).

---

## Option A — Cloudflare Worker Cron Trigger (Recommended, Free Tier)

Files are ready in `infra/cloudflare-worker-cron/`:
- `worker.js`
- `wrangler.toml`

```bash
cd infra/cloudflare-worker-cron
npx wrangler login
npx wrangler secret put GH_PAT   # paste your fine-grained PAT
npx wrangler deploy
```

Schedule included in `wrangler.toml` (odd minutes avoid congestion):
- **Market / Bidding / Cutoff (Mon–Fri, 08:45–17:45 IST):** `3,18,33,48 3-12 * * 1-5` (UTC)
- **Allotment Window (Mon–Fri, 19:00–22:00 IST):** `12,42 13-16 * * 1-5` (UTC)

---

## Option B — 2-Minute `cron-job.org` Fallback (No CLI Required)

1. Create a free account at [cron-job.org](https://cron-job.org).
2. Click **Create Cronjob**:
   - **Title:** `IPO Desk Live Dispatch`
   - **URL:** `https://api.github.com/repos/dineshmahanti-tech/ipo-desk-cli/actions/workflows/update-ipo.yml/dispatches`
   - **Request Method:** `POST`
   - **Headers:**
     - `Accept`: `application/vnd.github+json`
     - `Authorization`: `Bearer <YOUR_FINE_GRAINED_PAT>`
     - `Content-Type`: `application/json`
     - `X-GitHub-Api-Version`: `2022-11-28`
   - **Request Body:**
     ```json
     {"ref":"main","inputs":{"force_run":false}}
     ```
3. **Recommended IST-to-UTC Schedule (Mon–Fri):**
   - `09:00–17:30 IST` → `03:30–12:00 UTC` (every 15 min, e.g. `:03, :18, :33, :48`)
   - `19:00–22:00 IST` → `13:30–16:30 UTC` (every 30 min, e.g. `:12, :42`)

---

## Mobile Instant Trigger (Before 3:45 PM / 4:30 PM Cutoffs)

Open the dashboard → tap **Last Sync (IST)** (Health Modal) → paste your fine-grained PAT under **Trigger Live Sync (GitHub API)**.
The token is stored **only in your browser's `localStorage`** and never leaves your device except to call `api.github.com`.

---

## Optional Fast-Path Note (`docs/` vs `data` branch)

Live JSON stays under `docs/` on `main` so existing GitHub Pages URLs never break. If you ever need sub-second CDN bypass before Pages finishes rebuilding, you can point a client directly at:
`https://raw.githubusercontent.com/dineshmahanti-tech/ipo-desk-cli/main/docs/data.json`
