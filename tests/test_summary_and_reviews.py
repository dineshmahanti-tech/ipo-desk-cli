from pathlib import Path

from src.sources.reviews import EMPTY_REVIEWS_MESSAGE, synthesize_consensus
from src.summary_gen import (
    compute_summary_fingerprint,
    is_stale_intraday_copy,
    refresh_ipo_summaries,
)


def test_summary_fingerprint_invalidates_on_stage_and_metric_shifts():
    base = {"lifecycle_stage": "open", "sub_qib": 1.0, "sub_total": "2.0x", "gmp_pct": 10.0}
    fp0 = compute_summary_fingerprint(base)

    assert compute_summary_fingerprint(dict(base, lifecycle_stage="allotment_pending")) != fp0
    assert compute_summary_fingerprint(dict(base, sub_qib=1.3)) != fp0
    assert compute_summary_fingerprint(dict(base, sub_total="2.6x")) != fp0
    assert compute_summary_fingerprint(dict(base, gmp_pct=12.5)) != fp0
    # Tiny noise stays cached (0-token discipline)
    assert compute_summary_fingerprint(dict(base, sub_qib=1.05, gmp_pct=10.2)) == fp0


def test_refresh_ipo_summaries_replaces_stale_intraday_copy_on_closed_ipo():
    ipo = {
        "name": "Example Cables",
        "lifecycle_stage": "allotment_pending",
        "sub_qib": 1.46,
        "sub_nii": 2.1,
        "sub_retail": 3.4,
        "sub_total": "2.35x",
        "gmp_pct": 0.0,
        "gmp_text": "₹0 (0%)",
        "allotment_date": "02 Jan",
        "listing_date": "05 Jan",
        "plain_reason": "Big banks are quiet (only 0.46x). Watch if big money jumps in before 4:15 PM today.",
    }
    assert is_stale_intraday_copy(ipo["plain_reason"], "allotment_pending") is True
    changed = refresh_ipo_summaries(ipo)
    assert changed is True
    assert "4:15 PM" not in ipo["plain_reason"]
    assert "1.46x" in ipo["summary_en"]
    assert "Bidding closed" in ipo["summary_en"]
    assert ipo["summary_te"]
    assert ipo["summary_hi"]
    # Second pass is a cache hit
    assert refresh_ipo_summaries(ipo) is False


def test_synthesize_consensus_handles_empty_and_mixed_pillars():
    cons_empty, b_e, r_e, s_e, msg_e = synthesize_consensus([], [], [])
    assert cons_empty["total_mentions"] == 0
    assert msg_e == EMPTY_REVIEWS_MESSAGE
    assert b_e == [] and r_e == [] and s_e == []

    cons, bulls, reds, srcs, msg = synthesize_consensus(
        brokerage=[{"title": "Apply for strong listing gain", "url": "https://a.test", "source": "BrokerA", "sentiment": "Bullish", "pillar": "brokerage"}],
        youtube=[{"title": "Good growth story subscribe", "url": "https://y.test", "source": "YTChannel", "sentiment": "Bullish", "pillar": "youtube"}],
        reddit=[{"title": "Avoid overpriced OFS risk", "url": "https://r.test", "source": "r/IndianStreetBets", "sentiment": "Bearish", "score": 40, "pillar": "reddit"}],
    )
    assert cons["total_mentions"] == 3
    assert cons["bullish_pct"] + cons["neutral_pct"] + cons["bearish_pct"] == 100
    assert len(bulls) == 2 and len(reds) == 1 and len(srcs) == 3
    assert "brokerage note" in msg and "YouTube review" in msg and "Reddit thread" in msg


def test_worker_has_trigger_refresh_cooldown_and_weloveipo_cors():
    worker = Path("infra/cloudflare-worker-cron/worker.js").read_text(encoding="utf-8")
    assert "/trigger-refresh" in worker
    assert "REFRESH_COOLDOWN_MS" in worker
    assert 'import publicUrls from "../../config/public_urls.json"' in worker
    assert "publicUrls.app_origin" in worker
    assert "GITHUB_TOKEN" in worker
