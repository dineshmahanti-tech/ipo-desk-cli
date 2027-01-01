from pathlib import Path
from unittest.mock import patch

from scripts.guard_checks import _get_all_repo_files
from src.alerts import send_webhook_alert, send_whatsapp_relay_alert
from src.rollback import atomic_write_json


def test_guard_checks_scans_web_sources_and_skips_dist():
    files = _get_all_repo_files()
    assert any(f.startswith("web/src/") and f.endswith(".svelte") for f in files)
    assert any(f.startswith("web/src/") and f.endswith(".ts") for f in files)
    assert not any("node_modules" in f or f.startswith("web/dist/") for f in files)


def test_atomic_write_json_leaves_no_temp_file_and_preserves_data(tmp_path: Path):
    target = tmp_path / "data.json"
    atomic_write_json(target, {"ok": True, "count": 42})
    assert target.exists()
    assert list(tmp_path.glob("*.tmp")) == []
    assert '"count": 42' in target.read_text(encoding="utf-8")


def test_outbound_alerts_refuse_non_https_urls():
    with patch("src.alerts.urllib.request.urlopen") as mock_open:
        assert send_whatsapp_relay_alert("http://insecure.example/hook", "T", "M", bearer_token="tok") is False
        assert send_webhook_alert("http://insecure.example/discord", "T", "M", kind="discord") is False
        assert mock_open.call_count == 0
