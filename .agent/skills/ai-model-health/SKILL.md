---
name: ai-model-health
description: Audit dynamic Gemini model discovery, 24h TTL cache, multi-provider failover chains, retired model 404 skips, deterministic fallback, and sanitized error telemetry.
---

# AI Model Health Playbook

## Triggers
- `ai_status` is `failed`, `error`, or `degraded`
- `HTTP 404` / retired Gemini model errors
- `last_ai_attempt_ist` missing or misleading `"Never"`

## Checklist
1. Run `python scripts/desk_ops.py --check-health` to inspect `ai_status`, `model_used`, `last_ai_attempt_ist`, and `last_ai_success_ist`.
2. Check `rules.yaml` (`ai:` block) and `src/ai_analyst.py` — confirm **zero hardcoded deprecated Gemini model IDs**.
3. Verify `ListModels` discovery caches in `meta["ai_model_cache"]` for 24h across `v1beta`/`v1`.
4. Confirm `404`/retired skips immediately (no retry), while `429`/`5xx` retry with backoff + jitter before failing over to OpenRouter/Groq/Ollama.
5. Confirm `_sanitize_error()` strips all key/token values before logging or writing `docs/meta.json`.
6. Run `python -m pytest tests/test_ai_failover_alerts.py tests/test_ai_upgrades.py -v`.

## Expected Output
- Active provider/model, failover chain health, and confirmation that deterministic scoring publishes even when AI fails.
