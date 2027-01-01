---
name: ipo-audit
description: Verify web/ production build, live docs/data.json schema parity, mobile 390px layout safety, and zero dev-jargon leaks in user-facing UI.
---

# IPO Audit Checklist (`WeLoveIPO`)

1. Run `python scripts/guard_checks.py --all` — confirm zero secrets, valid `schema_version: "2.0"`, and zero stale intraday copy on closed/allotment/listed IPOs.
2. Run `cd web && npm run build` — confirm exit code `0` with zero TypeScript or Svelte warnings.
3. Verify `web/src/lib/api.ts` skips `text/html` SPA fallbacks and reads `raw.githubusercontent.com` first with GitHub Pages fallback (`cache: "no-store"` + `?v=<timestamp>`).
4. Spot-check user-facing UI (`web/` and `docs/index.html`) for:
   - Zero GitHub Secret names or developer setup dumps inside modals.
   - Brand `We❤️IPO` and tagline `Bid smarter. Skip the hype.`
   - Tooltip viewport clamping safe at `390px` mobile width.
5. Run `python -m pytest -v` and confirm all tests pass.
