from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_v5_superpowers_present():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert 'id="cmd-palette"' in html
    assert "downloadShareCardPng" in html
    assert "verticalCrosshair" in html
    assert "modal-share-png" in html

    worker = (ROOT / "infra" / "cloudflare-worker-cron" / "worker.js").read_text(encoding="utf-8")
    assert 'url.pathname === "/ask"' in worker
    assert "handleAskCopilot" in worker
