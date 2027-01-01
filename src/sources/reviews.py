"""Multi-source public Community & Reviews collector (zero paid API keys).

Aggregates three pillars in parallel per active/closed IPO:
1. Brokerages & Analysts (Google News RSS / public Indian brokerage review notes)
2. YouTube IPO Reviewers (free YouTube/News video search RSS)
3. Reddit Retail Chatter (public `.json` search across IndianStreetBets, IndianStockMarket, IPO)

Gracefully degrades on HTTP 403/429/timeouts without failing the pipeline.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))

EMPTY_REVIEWS_MESSAGE = "Brokerage reviews & Reddit chatter typically pick up 1–2 days before bidding opens."

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
_REDDIT_UA = "weloveipo-desk/2.0 (public IPO sentiment aggregator; non-commercial)"

_BULL_KW = ("subscribe", "apply", "strong", "bullish", "good", "must apply", "listing gain", "buy", "positive", "oversubscribed", "surge")
_BEAR_KW = ("avoid", "skip", "bearish", "weak", "overpriced", "risk", "loss", "ofs", "flat", "negative", "cautious", "discount")


def _classify_text(text: str) -> str:
    low = (text or "").lower()
    bull = sum(1 for k in _BULL_KW if k in low)
    bear = sum(1 for k in _BEAR_KW if k in low)
    if bull > bear:
        return "Bullish"
    if bear > bull:
        return "Bearish"
    return "Neutral"


def _distinct_tokens(name: str) -> List[str]:
    skip = {"ipo", "ltd", "limited", "india", "indian", "pvt", "private", "technologies", "industries", "corp"}
    toks = [t for t in re.findall(r"[a-z0-9]+", (name or "").lower()) if len(t) >= 3 and t not in skip]
    return toks or [t for t in re.findall(r"[a-z0-9]+", (name or "").lower()) if len(t) >= 3]


def _matches_ipo(title: str, name: str) -> bool:
    toks = _distinct_tokens(name)
    if not toks:
        return True
    low = (title or "").lower()
    return toks[0] in low or sum(1 for t in toks if t in low) >= 2


def _fetch_google_rss(query: str, timeout: int = 5) -> List[Dict[str, str]]:
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return []
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        items: List[Dict[str, str]] = []
        for el in root.findall(".//item")[:10]:
            title = (el.findtext("title") or "").strip()
            link = (el.findtext("link") or "").strip()
            source = (el.findtext("source") or "").strip()
            if title and link:
                items.append({"title": title, "url": link, "source": source})
        return items
    except Exception as exc:
        logger.debug("Google RSS failed for %r: %s", query, exc)
        return []


def fetch_brokerage_reviews(ipo_name: str, timeout: int = 5) -> List[Dict[str, Any]]:
    """Fetch public brokerage / analyst IPO review notes via Google News RSS."""
    raw = _fetch_google_rss(f'"{ipo_name}" IPO review subscribe avoid brokerage', timeout=timeout)
    out: List[Dict[str, Any]] = []
    for item in raw:
        if not _matches_ipo(item["title"], ipo_name):
            continue
        out.append({
            "title": item["title"][:120],
            "url": item["url"],
            "source": item["source"] or "Analyst Note",
            "sentiment": _classify_text(item["title"]),
            "pillar": "brokerage",
        })
        if len(out) >= 4:
            break
    return out


def fetch_youtube_reviews(ipo_name: str, timeout: int = 5) -> List[Dict[str, Any]]:
    """Fetch public YouTube IPO review mentions via RSS search (no API key needed)."""
    raw = _fetch_google_rss(f'"{ipo_name}" IPO review site:youtube.com', timeout=timeout)
    out: List[Dict[str, Any]] = []
    for item in raw:
        if not _matches_ipo(item["title"], ipo_name):
            continue
        out.append({
            "title": item["title"][:120],
            "url": item["url"],
            "source": item["source"] or "YouTube",
            "sentiment": _classify_text(item["title"]),
            "pillar": "youtube",
        })
        if len(out) >= 4:
            break
    return out


def fetch_reddit_chatter(ipo_name: str, timeout: int = 5) -> List[Dict[str, Any]]:
    """Fetch public Reddit retail discussions across Indian IPO subreddits."""
    q = urllib.parse.quote(f'"{ipo_name}" IPO')
    subs = "IndianStreetBets+IndianStockMarket+IPO"
    url = f"https://www.reddit.com/r/{subs}/search.json?q={q}&restrict_sr=1&sort=relevance&t=month&limit=6"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _REDDIT_UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return []
            payload = json.loads(resp.read().decode("utf-8", errors="ignore"))
        children = ((payload or {}).get("data") or {}).get("children") or []
        out: List[Dict[str, Any]] = []
        for ch in children:
            d = ch.get("data") or {}
            title = str(d.get("title") or "").strip()
            permalink = str(d.get("permalink") or "").strip()
            if not title or not permalink or not _matches_ipo(title, ipo_name):
                continue
            out.append({
                "title": title[:120],
                "url": f"https://www.reddit.com{permalink}",
                "source": f"r/{d.get('subreddit', 'IPO')}",
                "score": int(d.get("score") or 0),
                "sentiment": _classify_text(title),
                "pillar": "reddit",
            })
            if len(out) >= 4:
                break
        return out
    except Exception as exc:
        logger.debug("Reddit chatter lookup skipped for %r: %s", ipo_name, exc)
        return []


def synthesize_consensus(
    brokerage: List[Dict[str, Any]],
    youtube: List[Dict[str, Any]],
    reddit: List[Dict[str, Any]],
) -> Tuple[Dict[str, Any], List[str], List[str], List[Dict[str, str]], str]:
    """Compute weighted Bullish/Neutral/Bearish split and combined consensus summary."""
    weighted: List[Tuple[str, float]] = []
    for item in brokerage:
        weighted.append((item["sentiment"], 2.0))  # Higher weight to analyst notes
    for item in youtube:
        weighted.append((item["sentiment"], 1.5))
    for item in reddit:
        upvotes = max(1, int(item.get("score") or 1))
        weighted.append((item["sentiment"], 1.0 + min(1.5, upvotes / 50.0)))

    all_items = brokerage + youtube + reddit
    if not all_items:
        return (
            {
                "bullish_pct": 0,
                "neutral_pct": 0,
                "bearish_pct": 0,
                "verdict": "Pending",
                "summary": EMPTY_REVIEWS_MESSAGE,
                "total_mentions": 0,
            },
            [],
            [],
            [],
            EMPTY_REVIEWS_MESSAGE,
        )

    totals = {"Bullish": 0.0, "Neutral": 0.0, "Bearish": 0.0}
    for sent, w in weighted:
        totals[sent] = totals.get(sent, 0.0) + w
    grand = sum(totals.values()) or 1.0
    bull_pct = round((totals["Bullish"] / grand) * 100)
    bear_pct = round((totals["Bearish"] / grand) * 100)
    neut_pct = max(0, 100 - bull_pct - bear_pct)

    if bull_pct >= 55:
        verdict = "Bullish"
    elif bear_pct >= 45:
        verdict = "Cautious"
    else:
        verdict = "Mixed"

    parts = []
    if brokerage:
        parts.append(f"{len(brokerage)} brokerage note(s)")
    if youtube:
        parts.append(f"{len(youtube)} YouTube review(s)")
    if reddit:
        parts.append(f"{len(reddit)} Reddit thread(s)")
    summary = f"{verdict} consensus ({bull_pct}% bullish / {bear_pct}% cautious) across {', '.join(parts)}."

    bullish_pts = [f"[{i['source']}] {i['title']}" for i in all_items if i["sentiment"] == "Bullish"][:3]
    red_flags = [f"[{i['source']}] {i['title']}" for i in all_items if i["sentiment"] == "Bearish"][:3]
    sources = [{"title": f"{i['source']}: {i['title'][:45]}", "url": i["url"], "pillar": i["pillar"]} for i in all_items[:6]]

    return (
        {
            "bullish_pct": bull_pct,
            "neutral_pct": neut_pct,
            "bearish_pct": bear_pct,
            "verdict": verdict,
            "summary": summary,
            "total_mentions": len(all_items),
        },
        bullish_pts,
        red_flags,
        sources,
        summary,
    )


def fetch_multi_source_reviews(ipo_name: str, now_ist: datetime | None = None, timeout: int = 5) -> Dict[str, Any]:
    """Fetch and merge Brokerage + YouTube + Reddit reviews in parallel for one IPO."""
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    with ThreadPoolExecutor(max_workers=3) as pool:
        f_brok = pool.submit(fetch_brokerage_reviews, ipo_name, timeout)
        f_yt = pool.submit(fetch_youtube_reviews, ipo_name, timeout)
        f_rd = pool.submit(fetch_reddit_chatter, ipo_name, timeout)
        brok = f_brok.result()
        yt = f_yt.result()
        rd = f_rd.result()

    consensus, bull_pts, red_flags, sources, summary = synthesize_consensus(brok, yt, rd)
    return {
        "bullish": bull_pts,
        "red_flags": red_flags,
        "sources": sources,
        "summary": summary,
        "consensus": consensus,
        "brokerage_reviews": brok,
        "youtube_reviews": yt,
        "reddit_chatter": rd,
        "fetched_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
        "fetched_at_iso": now.isoformat(),
    }
