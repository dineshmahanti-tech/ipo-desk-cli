import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

def fetch_ipo_sentiment(ipo_name: str) -> Dict[str, Any]:
    """
    Fetch recent news headlines and public discussion snippets via Google News RSS
    for the given IPO name, perform lightweight keyword sentiment scoring, and return
    mood, mention count, and top source links.
    """
    default_result = {
        "mood": "Neutral",
        "mentions": 0,
        "sources": [],
        "summary": "No recent chatter found — awaiting broader market discussion."
    }

    try:
        query = urllib.parse.quote(f"{ipo_name} IPO review analysis GMP")
        url = f"https://news.google.com/rss/search?q={query}&hl=en-IN&gl=IN&ceid=IN:en"
        
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        )
        
        with urllib.request.urlopen(req, timeout=5) as response:
            xml_data = response.read()

        root = ET.fromstring(xml_data)
        items = root.findall(".//item")
        
        sources = []
        bullish_score = 0
        cautious_score = 0
        
        bullish_keywords = ["strong", "surge", "boom", "apply", "massive", "heavy", "gmp high", "oversubscribed", "record", "profit"]
        cautious_keywords = ["weak", "loss", "drop", "flat", "skip", "cautious", "sluggish", "risk", "overpriced", "down"]

        for item in items[:5]: # examine top 5 articles
            title_elem = item.find("title")
            link_elem = item.find("link")
            
            if title_elem is not None and link_elem is not None:
                title = title_elem.text or ""
                link = link_elem.text or ""
                sources.append({"title": title, "url": link})
                
                title_lower = title.lower()
                for kw in bullish_keywords:
                    if kw in title_lower:
                        bullish_score += 1
                for kw in cautious_keywords:
                    if kw in title_lower:
                        cautious_score += 1

        mentions = len(sources)
        if mentions == 0:
            return default_result

        if bullish_score > cautious_score + 1:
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
            "sources": sources[:3],
            "summary": summary
        }

    except Exception as exc:
        logger.debug(f"Sentiment fetch failed for {ipo_name}: {exc}")
        return default_result
