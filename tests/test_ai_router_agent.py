import io
import urllib.error
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from src.ai_router import route_llm_json, scrub_pii
from src.ipo_agent import (
    compute_agent_state_snapshot,
    detect_meaningful_change,
    run_ipo_agent,
)

IST = timezone(timedelta(hours=5, minutes=30))


def test_scrub_pii_redacts_pan_phone_email():
    raw = "PAN ABCDE1234F phone 9876543210 email user@example.com"
    cleaned = scrub_pii(raw)
    assert "ABCDE1234F" not in cleaned
    assert "9876543210" not in cleaned
    assert "user@example.com" not in cleaned


def test_router_failover_gemini_to_groq_to_openrouter_to_cf_to_deterministic(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("GROQ_API_KEY", "q-key")
    monkeypatch.setenv("OPENROUTER_API_KEY", "o-key")
    monkeypatch.setenv("CF_ACCOUNT_ID", "cf-acc")
    monkeypatch.setenv("CF_API_TOKEN", "cf-tok")

    def raise_404(*args, **kwargs):
        raise urllib.error.HTTPError("https://x", 404, "Not Found", None, io.BytesIO(b""))

    # All fail -> deterministic fallback
    with (
        patch("src.ai_router._discover_gemini_models", return_value=[{"model": "gemini-3.1-flash-lite", "api_version": "v1beta"}]),
        patch("src.ai_router._call_gemini", side_effect=raise_404),
        patch("src.ai_router._call_openai_compat", side_effect=raise_404),
        patch("src.ai_router._call_cloudflare_ai", side_effect=raise_404),
    ):
        res = route_llm_json("ping", {}, deterministic_fallback={"ok": True}, max_retries=0)
    assert res["ai_status"] == "fallback_deterministic"
    assert res["provider_used"] == "deterministic"
    assert res["data"] == {"ok": True}

    # Gemini 404 -> Groq succeeds -> degraded
    with (
        patch("src.ai_router._discover_gemini_models", return_value=[{"model": "gemini-3.1-flash-lite", "api_version": "v1beta"}]),
        patch("src.ai_router._call_gemini", side_effect=raise_404),
        patch("src.ai_router._call_openai_compat", return_value={"lines": ["Go"]}),
    ):
        res2 = route_llm_json("ping", {}, deterministic_fallback={}, max_retries=0)
    assert res2["ai_status"] == "degraded"
    assert res2["provider_used"] == "groq"


def test_agent_change_detection_zero_token_gate():
    ipos = [{"name": "Alpha", "lifecycle_stage": "open", "sub_qib": 2.0, "gmp_pct": 10.0, "verdict": "WAIT"}]
    sh = {"gmp": {"status": "ok", "count": 40}}
    snap = compute_agent_state_snapshot(ipos, sources_health=sh)
    changed, reasons = detect_meaningful_change(snap, snap)
    assert changed is False
    assert reasons == []

    meta = {"sources_health": sh}
    now_wed = datetime(2026, 12, 30, 12, 0, tzinfo=IST)
    with patch("src.ipo_agent.route_llm_json") as mock_llm:
        agent_meta, _ = run_ipo_agent(ipos, meta=meta, prev_state=snap, now_ist=now_wed)
    mock_llm.assert_not_called()
    assert agent_meta["calls_used"] == 0
    assert agent_meta["tokens_saved_runs"] == 1
    assert agent_meta["ai_status"] == "skipped_unchanged"


def test_agent_runs_cutoff_brief_doctor_and_respects_budget_cap():
    ipos = [{"name": "Beta", "lifecycle_stage": "closing_today", "sub_qib": 12.0, "fresh_pct": 100, "ofs_pct": 0, "verdict": "APPLY", "max_day1_move": "5% Circuit"}]
    meta = {"sources_health": {"gmp": {"status": "partial", "count": 0}}}
    now_sun_cutoff = datetime(2026, 12, 27, 15, 30, tzinfo=IST)  # Sunday 3:30 PM IST
    track = [{"hit": True}, {"hit": False}]

    with patch("src.ipo_agent.route_llm_json", return_value={"ai_status": "ok", "provider_used": "gemini", "model_used": "gemini-3.1-flash-lite", "data": {"lines": ["L1"], "diagnosis": "Layout drift", "retro": "Keep QIB weight"}}) as mock_llm:
        agent_meta, _ = run_ipo_agent(ipos, meta=meta, track_records=track, prev_state=None, now_ist=now_sun_cutoff, max_calls=2)

    assert mock_llm.call_count == 2
    assert agent_meta["calls_used"] == 2
    assert agent_meta["cutoff_brief"] == ["L1"]
    assert agent_meta["health_diagnosis"] == "Layout drift"
