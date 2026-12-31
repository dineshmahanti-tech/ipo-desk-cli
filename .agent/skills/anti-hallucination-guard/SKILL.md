---
name: anti-hallucination-guard
description: Enforce immutable Python math, Fact-Packet grounding, contradiction detection, and strict deterministic fallback when verifying LLM outputs.
---

# Anti-Hallucination Guard

1. **Never let an LLM mutate numeric IPO fields** (`lot_cost_num`, `sub_qib`, `sub_total`, `gmp_pct`, `gmp_amount`, `ev_per_pan`, `retail_odds_prob`).
2. Build an immutable Fact Packet via `src/cognitive_guard.py:build_fact_packet(ipo)` before any Bull/Bear/Judge prompt.
3. Surface contradictions (`detect_contradictions()`) such as high GMP vs. low QIB or bullish YouTube vs. cautious brokerages/Reddit.
4. Always run `verify_numbers_against_fact_packet()` on LLM output before persisting to `docs/data.json`. If any numeric claim is unverified or times out, fall back to deterministic `build_deterministic_cognitive_analysis()` and log the reason.
5. Keep summary caching gated by `(lifecycle_stage, qib_bucket, total_sub_bucket, gmp_bucket, consensus_bucket)` for 0-token efficiency.
