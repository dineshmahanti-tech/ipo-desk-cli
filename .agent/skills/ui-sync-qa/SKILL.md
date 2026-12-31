---
name: ui-sync-qa
description: Verify docs/index.html and docs/sw.js network-first cache-busting, Live Data Age badge, IST countdowns, Listing Gain Tracker, AllotHub fallbacks, and mobile responsiveness.
---

# UI & Sync QA Playbook

## Triggers
- Dashboard showing stale data after a successful Actions run
- Mobile layout overflow (`390px`), dead links, or broken modals/tooltips
- Changes to `docs/index.html`, `docs/sw.js`, or `docs/manifest.json`

## Checklist
1. Confirm `docs/sw.js` uses `cache: "no-store"` network-first for `data.json`, `history.json`, `track_record.json`, `meta.json`, and `briefing.json`, with a bumped `CACHE_NAME`.
2. Confirm `docs/index.html` loads JSON via `fetchFreshJson()` (`?v=<timestamp>`) and updates the Live Data Age badge (`Updated Xm ago IST`).
3. Verify IST countdowns, closed-IPO graduation into **Recently Closed**, Listing Gain Tracker deltas, and AllotHub registrar fallbacks.
4. Check mobile responsiveness (`390px` width, no horizontal overflow) using `scripts/qa_screenshots.py` if Edge is available.
5. Confirm optional GitHub PAT trigger stores the token strictly in `localStorage` with a Clear button.

## Expected Output
- Cache version, verified UI flows, zero console errors, and screenshot/check summary.
