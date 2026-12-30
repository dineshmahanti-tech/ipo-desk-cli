import json
from typing import Any, Dict, List, Optional

from src.sources.common import fetch_url_text


def compute_market_regime(
    nifty_5d_pct: Optional[float],
    track_records: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, str]:
    """
    Compute objective market mood from Nifty 50 5-day change and recent IPO listing hit rate.
    Falls back cleanly to listing performance when Nifty data is unavailable.
    """
    hit_rate = None
    if track_records:
        hits = sum(1 for r in track_records if r.get("hit"))
        hit_rate = (hits / len(track_records)) * 100.0

    if nifty_5d_pct is None:
        if hit_rate is not None and hit_rate >= 70.0:
            return {
                "market_mood": "MIXED / SELECTIVE",
                "market_mood_plain": "Recent quality listings are holding gains; Nifty benchmark offline right now.",
            }
        return {
            "market_mood": "MIXED / CAREFUL",
            "market_mood_plain": "Good companies are going up on listing day, while weak or overpriced ones open flat.",
        }

    if nifty_5d_pct >= 1.5 and (hit_rate is None or hit_rate >= 60.0):
        return {
            "market_mood": "BULLISH",
            "market_mood_plain": f"Nifty 50 is up {nifty_5d_pct:+.1f}% (5D) with supportive listing momentum.",
        }
    if nifty_5d_pct <= -1.5:
        return {
            "market_mood": "CAUTIOUS / WEAK",
            "market_mood_plain": f"Nifty 50 is down {nifty_5d_pct:+.1f}% (5D) — demand strong QIB + GMP buffer before applying.",
        }
    return {
        "market_mood": "MIXED / CAREFUL",
        "market_mood_plain": f"Nifty 50 is choppy ({nifty_5d_pct:+.1f}% 5D). Stick to quality demand and avoid hype.",
    }


def fetch_nifty_5d_change_pct(timeout: int = 6) -> Optional[float]:
    """Fetch Nifty 50 (^NSEI) 5-day percentage change from Yahoo Finance public chart JSON."""
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%5ENSEI?range=5d&interval=1d"
    body, _ = fetch_url_text(url, timeout=timeout, retries=0)
    if not body:
        return None
    try:
        data = json.loads(body)
        closes = data["chart"]["result"][0]["indicators"]["quote"][0]["close"]
        valid = [float(c) for c in closes if c is not None and float(c) > 0]
        if len(valid) < 2:
            return None
        return round(((valid[-1] - valid[0]) / valid[0]) * 100.0, 2)
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
        return None
