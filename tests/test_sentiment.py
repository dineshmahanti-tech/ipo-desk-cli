import pytest
from src.sentiment import fetch_ipo_sentiment

def test_sentiment_fallback_on_invalid_or_offline():
    # When offline or testing a non-existent IPO that yields no results or times out
    result = fetch_ipo_sentiment("NonExistentIpoXYZ123999")
    assert isinstance(result, dict)
    assert "mood" in result
    assert "mentions" in result
    assert "sources" in result
    assert result["mood"] in ["Neutral", "Bullish", "Cautious", "Mixed"]
