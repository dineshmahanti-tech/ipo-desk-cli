---
name: consensus-check
description: Blend Brokerage notes, YouTube RSS/search reviews, and Reddit public JSON chatter gracefully without brittle single-source dependence.
---

# Multi-Source Consensus Check

1. Collect all 3 pillars in parallel via `src/sources/reviews.py:fetch_multi_source_reviews()`:
   - **Brokerages & Analysts** (higher weight `2.0`)
   - **YouTube IPO Reviewers** (weight `1.5`)
   - **Reddit Retail Chatter** (`r/IndianStreetBets`, `r/IndianStockMarket`, `r/IPO`, upvote-weighted)
2. Never fail the pipeline on HTTP `403`/`429` or timeouts from any single pillar; degrade cleanly to remaining pillars.
3. Preserve backward-compatible `community_buzz` keys (`bullish`, `red_flags`, `sources`, `summary`) alongside `consensus`, `brokerage_reviews`, `youtube_reviews`, and `reddit_chatter`.
4. Only display `"Brokerage reviews & Reddit chatter typically pick up 1–2 days before bidding opens."` when all 3 pillars return 0 items.
