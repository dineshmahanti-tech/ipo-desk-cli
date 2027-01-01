# WeLoveIPO (`ipo-desk-cli`) — Global Copilot Rules

## Token-Saving Mode (ALWAYS)
- Be brief and direct; skip fluff, repetition, and broad repo scans.
- Read only files named or strictly needed for the task.
- Make the smallest correct edit; avoid unrelated refactors.
- Run focused checks only (for example, web build or guard checks).
- Reply in 3 lines max with changes and check results.
- If unclear, ask one short question instead of guessing.

## Non-Negotiables
- Plan before multi-file or risky edits; never rewrite working features.
- Check CI before work/push; never push on red CI or bypass checks.
- Never hardcode live IPO data or commit secrets or personal data.
- Use Svelte 5/Vite/TypeScript; keep `/play`, `/learn`, `/tools` lazy-loaded.
- Use WeLoveIPO branding; preserve OLED `#000000`, light mode, and mobile `390px`.
