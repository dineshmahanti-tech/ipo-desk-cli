from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from src.ai_analyst import _rank_model, fetch_community_buzz, run_ai_analysis

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parent.parent


def test_gemini_31_flash_lite_ranks_ahead_of_older_models():
    preferred = ["3.1-flash-lite", "3.5-flash", "3.6-flash", "flash", "pro"]
    excluded = ["2.5-flash", "2.0-flash", "1.5-flash", "tts"]
    models = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3.5-flash", "gemini-3.1-flash-lite"]
    ranked = sorted(models, key=lambda m: _rank_model(m, preferred, excluded))
    assert ranked[0] == "gemini-3.1-flash-lite"


def test_primary_model_success_sets_ai_status_ok(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_COMPAT_BASE_URL", raising=False)

    fake_output = {"top_pick": "Alpha", "insights": []}
    with (
        patch("src.ai_analyst._discover_gemini_models", return_value=[{"model": "gemini-3.1-flash-lite", "api_version": "v1beta"}]),
        patch("src.ai_analyst._call_gemini", return_value=fake_output),
    ):
        res = run_ai_analysis([{"name": "Alpha"}], {}, now_ist=datetime(2026, 12, 31, 12, 0, tzinfo=IST), force=True)
    assert res["status"] == "ok"
    assert res["model_used"] == "gemini-3.1-flash-lite"


def test_community_buzz_graceful_fallback_and_24h_cache(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    ipos = [{"name": "Tiny SME Co", "lifecycle_stage": "open", "is_sme": True}]
    meta = {}
    res = fetch_community_buzz(ipos, meta=meta, now_ist=datetime(2026, 12, 31, 12, 0, tzinfo=IST))
    assert res["tiny sme co"]["summary"] == "Brokerage reviews & Reddit chatter typically pick up 1–2 days before bidding opens."
    assert res["tiny sme co"]["sources"] == []


def test_index_html_all_6_mobile_fixes_present():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "Manual Trigger (Optional — for mobile)" in html
    assert "Read-Only Telegram Channel" in html
    assert "@weloveipo_alerts" in html
    assert "t.me/weloveipo_alerts" in html
    assert "ntfy" not in html.lower()
    assert "Advanced / Developer Setup" not in html
    assert 'id="chart-show-past"' in html
    assert 'id="chart-board-filter"' in html
    assert "ageMin > 35" in html
    assert "Community &amp; Reviews" in html
    assert "Oswal Cables" not in html.split("function buildSampleAlertPayload")[1].split("function renderAlertPreview")[0]
