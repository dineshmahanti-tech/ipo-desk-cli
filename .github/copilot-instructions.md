# WeLoveIPO (`ipo-desk-cli`) - Strict Copilot Rules

## 1. Plan Before Editing

- Always inspect relevant existing files first with `git status`, targeted component views, types, and utilities.
- For multi-file or risky edits, give a brief plan first: files to touch, exact changes, edge cases, and verification commands.
- Wait for confirmation before multi-file or risky edits.
- Never rewrite working files unnecessarily, remove existing features, or rename finalized components or routes without asking.

## 2. Strict CI and Push Gate

- Never push new feature commits on top of a failing `main` build.
- Before starting new work or pushing, check CI with `python scripts/check_ci.py` or `gh run list --branch main --limit 3`.
- If any check fails, stop new work, inspect the failed job logs, fix the root cause, re-run local checks, and verify all checks are green.
- Never use `--no-verify`, `[skip ci]`, or any other mechanism to hide a failure.
- After every push, verify CI for that exact commit until it is 100% green.

## 3. Architecture and UI Guardrails

- Brand: **WeLoveIPO** (`We ♥ IPO`, `https://weloveipo.pages.dev`). Never reintroduce `ILoveIPO`, `I Love IPO`, `iloveipo.pages.dev`, or `iloveipo` strings.
- Stack: Svelte 5 + Vite + TypeScript in `web/`, Python for data and scripts, Tailwind CSS, and no database or login wall.
- Keep all persistence client-side in `localStorage`; use no backend database for UI state.
- Keep `/play`, `/learn`, and `/tools` lazy-loaded so the initial `/` route stays fast.
- Preserve pure OLED dark mode (`#000000`) and crisp light mode, with a mobile-first target of `390px`.
- Respect `prefers-reduced-motion`.
- Keep the domain strictly focused on Indian Mainboard and SME IPO education and tracking; do not drift into intraday or F&O content.
- Include educational-only framing and do not present recommendations as SEBI advice.

## 4. Security and Code Quality

- Commit no secrets, API keys, tokens, `.env` values, emails, PANs, phone numbers, or developer setup dumps.
- Never expose GitHub secret names or machine-specific paths in user-facing UI.
- Validate and sanitize `localStorage` data and JSON imports with `try/catch`.
- Prevent `NaN`, `Infinity`, and `Invalid Date` in UI calculators and render paths.
- Use safe `https://` external URLs and add `rel="noopener noreferrer"` to external links.
- Follow existing `safeGetStorage`, `safeSetStorage`, and atomic rollback patterns.
- Keep strict IST provenance for timestamps using `Asia/Kolkata`, with source URL, fetched time, and fetch status where applicable.
- Keep production data dynamic and never add IPO names, fixed dates, GMP values, subscriptions, or fixtures to production code.

## 5. Verification Before Finishing

Run all relevant checks:

```powershell
cd web
npm.cmd run build
npm.cmd run check
cd ..
python scripts/guard_checks.py --all
python scripts/desk_ops.py --validate-schemas
python -m pytest -v
python scripts/check_ci.py
```

Report:

- Exact files changed
- Verification commands and exact outcomes
- Any remaining warnings or deferred issues
