import json
from typing import Any, Dict, List, Optional

from src.sources.common import fetch_url_text
from src.utils import parse_cr_number


def fetch_symbol_cmp(symbol: str, timeout: int = 6) -> Optional[float]:
    """
    Fetch latest NSE/BSE market price from Yahoo Finance public chart endpoint
    (e.g., symbol='ANJALILAB.NS'). Returns None on any error.
    """
    sym = (symbol or "").strip().upper()
    if not sym:
        return None
    if not (sym.endswith(".NS") or sym.endswith(".BO")):
        sym = f"{sym}.NS"

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=5d&interval=1d"
    body, _ = fetch_url_text(url, timeout=timeout, retries=0)
    if not body:
        return None
    try:
        data = json.loads(body)
        price = data["chart"]["result"][0]["meta"].get("regularMarketPrice")
        return round(float(price), 2) if price is not None and float(price) > 0 else None
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError):
        return None


def refresh_recent_listings_cmp(recent_listings: List[Dict[str, Any]]) -> int:
    """
    Update `current_price` and `current_gain` for recent_listings items that
    define a ticker `symbol`. Returns number of entries refreshed.
    """
    updated = 0
    for item in recent_listings:
        symbol = item.get("symbol")
        if not symbol:
            continue
        cmp_val = fetch_symbol_cmp(symbol)
        if cmp_val is None:
            continue
        issue_p = parse_cr_number(str(item.get("issue_price") or ""))
        item["current_price"] = f"₹{cmp_val:.2f}"
        if issue_p > 0:
            gain_pct = round(((cmp_val - issue_p) / issue_p) * 100.0, 1)
            item["current_gain"] = f"{gain_pct:+.1f}%"
        updated += 1
    return updated
