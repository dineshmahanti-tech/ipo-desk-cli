---
name: release-preflight
description: Run pytest, JSON schema validation, secret/deprecated-model guard scan, and git diff summary to prepare a clean commit and changelog before pushing.
---

# Release Preflight Playbook

## Triggers
- Preparing to commit or push changes to `main`
- Pre-release sanity verification

## Checklist
1. Run `python scripts/guard_checks.py --all` (secrets, JSON syntax, deprecated Gemini model IDs).
2. Run `python scripts/desk_ops.py --validate-schemas`.
3. Run `python -m src.cli doctor`.
4. Run `python -m pytest -v` (100% pass required).
5. Review `git status --short` and `git diff --stat` to ensure no stray temp/screenshot/secret files are staged.
6. Draft a concise commit message and 3–5 bullet changelog before pushing.

## Expected Output
- Pass/fail summary table for all 4 checks, exact file list, and clean commit message.
