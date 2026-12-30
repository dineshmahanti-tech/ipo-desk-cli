from unittest.mock import patch

from src.sentiment import fetch_ipo_sentiment, score_sentiment_headlines


def test_sentiment_filters_irrelevant_headlines():
    items = [
        {"title": "Manipal Payment IPO review: strong surge", "url": "https://a.test/1"},
        {"title": "Dove Soft IPO GMP high today", "url": "https://a.test/2"},
        {"title": "Oswal Cables IPO review: weak GMP, cautious view", "url": "https://a.test/3"},
    ]
    result = score_sentiment_headlines("Oswal Cables", items)
    assert result["mentions"] == 1
    assert result["mood"] == "Cautious"
    assert "Oswal Cables" in result["sources"][0]["title"]


def test_sentiment_fallback_on_offline():
    with patch("src.sentiment.urllib.request.urlopen", side_effect=OSError("offline")):
        result = fetch_ipo_sentiment("NonExistentIpoXYZ123999")
    assert result["mood"] == "Neutral"
    assert result["mentions"] == 0
    assert result["sources"] == []
