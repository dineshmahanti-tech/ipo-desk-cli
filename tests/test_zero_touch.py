import io
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import yaml

from src.ai_analyst import _discover_gemini_models, _get_active_quarantine, run_ai_analysis

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parent.parent


def test_404_model_is_quarantined_for_7_days_and_auto_expires(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_COMPAT_BASE_URL", raising=False)

    t0 = datetime(2026, 12, 31, 12, 0, tzinfo=IST)
    meta = {
        "ai_model_cache": {
            "fetched_at_iso": t0.isoformat(),
            "models": [
                {"model": "dead-model", "api_version": "v1beta"},
                {"model": "live-model", "api_version": "v1beta"},
            ],
        }
    }

    def fake_gemini(prompt, api_key, timeout=15, model="", api_version="v1beta"):
        if model == "dead-model":
            raise urllib.error.HTTPError("https://x", 404, "Not Found", None, io.BytesIO(b""))
        return {"top_pick": "Alpha", "insights": []}

    with patch("src.ai_analyst._call_gemini", side_effect=fake_gemini):
        res = run_ai_analysis([{"name": "Alpha"}], meta, now_ist=t0, force=True)

    assert res["model_used"] == "live-model"
    assert "dead-model" in _get_active_quarantine(meta, t0)

    # Next discovery inside 7 days skips dead-model automatically
    remaining = _discover_gemini_models("test-key", meta=meta, now_ist=t0 + timedelta(hours=2))
    assert [m["model"] for m in remaining] == ["live-model"]

    # After 8 days quarantine auto-expires
    assert _get_active_quarantine(meta, t0 + timedelta(days=8)) == {}


def test_weekly_audit_workflow_and_retry_loops_valid():
    weekly = yaml.safe_load((ROOT / ".github" / "workflows" / "weekly-audit.yml").read_text(encoding="utf-8"))
    triggers = weekly.get("on") or weekly.get(True)
    assert "schedule" in triggers
    assert "workflow_dispatch" in triggers

    upd_text = (ROOT / ".github" / "workflows" / "update-ipo.yml").read_text(encoding="utf-8")
    assert "for attempt in 1 2" in upd_text
    assert "for i in 1 2 3" in upd_text
