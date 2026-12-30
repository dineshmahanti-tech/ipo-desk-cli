import logging
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

_GENERIC_NAME_TOKENS = {
    "ipo", "ltd", "limited", "india", "indian", "pvt", "private",
    "corp", "corporation", "company", "group", "holdings", "ventures",
    "enterprises", "industries", "industry", "technologies", "technology",
    "solutions", "services", "infra", "infrastructure", "global",
}


def _extract_distinctive_tokens(ipo_name: str) -> List[str]:
    tokens = re.findall(r"[a-z0-9]+", (ipo_name or "").lower())
    distinct = [t for t in tokens if len(t) >= 3 and t not in _GENERIC_NAME_TOKENS]
    return distinct or [t for t in tokens if len(t) >= 3]


def _is_relevant_headline(title: str, ipo_name: str) -> bool:
    tokens = _extract_distinctive_tokens(ipo_name)
    if not tokens:
        return True
    title_lower = (title or "").lower()
    # Require the primary token (usually brand name) or at least 2 matching tokens
    matches = [t for t in tokens if t in title_lower]
    if len(tokens) == 1:
        return len(matches) == 1
    return (tokens[0] in title_lower) or len(matches) >= 2


def score_sentiment_headlines(ipo_name: str, items: List[Dict[str, str]]) -> Dict[str, Any]:
    """Filter headlines for relevance and score sentiment deterministically."""
    default_result = {
        "mood": "Neutral",
        "mentions": 0,
        "sources": [],
        "summary": "No relevant recent chatter found — awaiting broader market discussion.",
    }

    bullish_keywords = [
        "strong", "surge", "boom", "apply", "massive", "heavy",
        "gmp high", "oversubscribed", "record", "profit", "stellar", "premium",
    ]
    cautious_keywords = [
        "weak", "loss", "drop", "flat", "skip", "cautious",
        "sluggish", "risk", "overpriced", "down", "avoid", "discount",
    ]

    relevant: List[Dict[str, str]] = []
    bullish_score = 0
    cautious_score = 0

    for item in items:
        title = (item.get("title") or "").strip()
        link = (item.get("url") or "").strip()
        if not title or not link:
            continue
        if not _is_relevant_headline(title, ipo_name):
            continue
        relevant.append({"title": title, "url": link})
        title_lower = title.lower()
        for kw in bullish_keywords:
            if kw in title_lower:
                bullish_score += 1
        for kw in cautious_keywords:
            if kw in title_lower:
                cautious_score += 1
        if len(relevant) >= 5:
            break

    mentions = len(relevant)
    if mentions == 0:
        return default_result

    if bullish_score >= cautious_score + 2:
        mood = "Bullish"
        summary = "Market chatter is largely positive with strong interest reported in early reviews."
    elif cautious_score > bullish_score:
        mood = "Cautious"
        summary = "Discussions highlight valuation concerns or sluggish grey market momentum."
    else:
        mood = "Mixed"
        summary = "Opinions are divided; investors are weighing growth potential against pricing risks."

    return {
        "mood": mood,
        "mentions": mentions,
        "sources": relevant[:3],
        "summary": summary,
    }


def fetch_ipo_sentiment(ipo_name: str) -> Dict[str, Any]:
    """
    Fetch recent news headlines via Google News RSS for the given IPO name,
    filter for relevance, and score mood/mentions.
    """
    default_result = {
        "mood": "Neutral",
        "mentions": 0,
        "sources": [],
        "summary": "No recent chatter found — awaiting broader market discussion.",
    }

    if not ipo_name or not ipo_name.strip():
        return default_result

    try:
        query = urllib.parse.quote(f'"{ipo_name}" IPO review GMP')
        url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"

        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )

        with urllib.request.urlopen(req, timeout=5) as response:
            xml_data = response.read()

        root = ET.fromstring(xml_data)
        raw_items: List[Dict[str, str]] = []
        for item in root.findall(".//item")[:12]:
            title_elem = item.find("title")
            link_elem = item.find("link")
            if title_elem is not None and link_elem is not None:
                raw_items.append({
                    "title": title_elem.text or "",
                    "url": link_elem.text or "",
                })

        return score_sentiment_headlines(ipo_name, raw_items)

    except Exception as exc:
        logger.debug(f"Sentiment fetch failed for {ipo_name}: {exc}")
        return default_result
