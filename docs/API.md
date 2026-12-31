# Public Read-Only JSON API (`ipo-desk-cli`)

All endpoints are static JSON served via GitHub Pages (network-first, IST timestamps).
Base URL: `https://dineshmahanti-tech.github.io/ipo-desk-cli/`

| File | Description |
|---|---|
| `data.json` | Active & recently closed IPOs (`schema_version: "2.0"`), scoring, GMP, odds, EV/PAN, provenance, and `summary`. |
| `meta.json` | Pipeline & AI telemetry (`last_run_ist`, `fetch_status`, `sources_health`, `ai_status`, `model_used`, `last_ai_attempt_ist`, `last_ai_success_ist`). |
| `history.json` | Compacted intraday snapshots of `qib`, `nii`, `retail`, `gmp_pct`, `score_num`, and `verdict`. |
| `track_record.json` | Frozen pre-listing verdicts vs actual listing gains, CMP, and hit-rate outcomes. |
| `briefing.json` | Phase-aware IST market briefing (`morning`, `midday`, `closing_call`, `post_market`). |
| `accuracy-badge.svg` | Auto-generated SVG hit-rate badge suitable for READMEs/blogs. |

## Freshness Tip
Append `?v=<unix_ms>` and send `cache: "no-store"` to bypass intermediate CDN caches.

## Disclaimer
Research/educational data only — not SEBI-registered investment advice. GMP is unofficial and indicative.
