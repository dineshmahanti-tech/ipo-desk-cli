# Reusable Repository Prompts

Use `AGENTS.md` as the single source of truth. Keep prompts job-specific and do not duplicate repository rules.

## Pre-Push Safety

Run `git status`, `git diff --stat`, `git diff --check`, web build, guard checks, schema checks, and legacy-brand/PII scans. Stop on any failure.

## Mobile 390px Review

Inspect only the requested route. Check pure OLED dark mode, light mode, `390px` width, keyboard/focus behavior, and lazy-loading. Do not edit until issues and a concise plan are confirmed.

## CI Failure Fix

Run `python scripts/check_ci.py`; inspect exact failing workflow/job logs. Fix only the root cause, re-run local build/guards/tests, push only after all checks are green.
