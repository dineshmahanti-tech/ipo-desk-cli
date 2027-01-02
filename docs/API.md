# Public Read-Only Static JSON API

Base URL:

```text
https://dineshmahanti-tech.github.io/ipo-desk-cli/
```

The endpoints are static and read-only. Use HTTPS and append a cache-busting query only for forced refreshes.

| File | Schema / purpose |
|---|---|
| `data.json` | Active/closed IPO objects, lifecycle, verdict, issue metrics, subscriptions, GMP, dates, registrar, and summaries |
| `meta.json` | Pipeline and AI telemetry |
| `history.json` | Timestamped intraday Day-3 subscription and GMP snapshots |
| `track_record.json` | Historical verdict and listing-outcome records |
| `briefing.json` | IST market briefing sections |
| `health.json` | Source health and fetch degradation |
| `analytics.json` | Aggregate hit-rate and calibration metrics |
| `accuracy-badge.svg` | Generated historical accuracy badge |

## Example

```bash
curl --no-store "https://dineshmahanti-tech.github.io/ipo-desk-cli/data.json"
```

```javascript
const url = 'https://dineshmahanti-tech.github.io/ipo-desk-cli/data.json';
const response = await fetch(url, { cache: 'no-store' });
if (!response.ok) throw new Error(`HTTP ${response.status}`);
const contentType = response.headers.get('content-type') || '';
if (contentType.includes('text/html')) throw new Error('JSON endpoint returned HTML');
const payload = await response.json();
console.log(payload.ipos);
```

## Core `data.json` fields

Common IPO object fields include:

- `name`, `sector`, `is_sme`, `lifecycle_stage`, `verdict`
- `issue_size`, `fresh_pct`, `ofs_pct`, `price_band`, `lot_cost_num`, `shares`
- `open_date`, `close_date`, `allotment_date`, `listing_date`, `refund_date`
- `sub_qib`, `sub_nii`, `sub_retail`, `sub_total`
- `gmp_amount`, `gmp_pct`, `gmp_text`
- `pe_ratio`, `pe`, and any available debt/profit/margin fields
- `registrar`, `allotment_url`, `rhp_url`
- `summary_en`, `summary_te`, `summary_hi`
- `source_url`, `fetched_at_ist`, `fetch_status` where exposed

Consumers must treat missing, null, `TBA`, `TBD`, and unknown values as unavailable. Never turn missing values into zero or fabricate dates.

## Caching

- Send `cache: "no-store"` from browser fetches.
- GitHub Pages/CDN freshness depends on the deployed static file.
- Append `?v=<timestamp>` only for diagnostic cache bypasses.
- PWA/service-worker JSON rules must remain network-first.

## Embeddable Badge Status

The existing `accuracy-badge.svg` is a static historical accuracy badge. An embeddable live QIB/GMP divergence badge is planned but is not yet implemented. Do not mark a placeholder as live.

## Disclaimer

For educational use only. This API is not SEBI-registered investment advice and GMP fields are unofficial and indicative.
