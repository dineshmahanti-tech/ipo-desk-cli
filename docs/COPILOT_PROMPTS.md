# Reusable Copilot Prompts

For repo work, consult this file and use the matching one-job prompt. Keep scope to that job; do not edit other files unless requested.

## 1. Pre-Push Safety Check
> Before pushing, report `git status` and `git diff --stat`; run `cd web && npm run build` and `python scripts/guard_checks.py`. Inspect changed files only for legacy brand strings, secrets, and `NaN`; never print secret values. Report findings and stop on failures. Do not push.

## 2. Mobile 390px + OLED Polish Pass
> Inspect one specified route and only its relevant UI/CSS. Evaluate mobile at `390px` and dark mode at pure OLED `#000000`. First list the top 3 concrete issues and a brief plan; make no edits until the plan is approved.

## 3. CI Failure Fixer
> Run `gh run list --branch main --limit 3`; inspect a failing run with `gh run view <id> --log-failed`. Report exactly 2 lines: root cause, then the smallest fix plan. After approval, apply only that fix, run focused checks, and do not push.

## 4. End-of-Session Handover Sync
> Update only the sections of `docs/HANDOVER.md` affected by this session's completed work. Preserve all other content and verify the diff. Never include secrets, credentials, or personal data.
