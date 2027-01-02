from pathlib import Path


def test_worker_has_whatsapp_optin_and_meta_cloud_api_routes():
    worker = Path("infra/cloudflare-worker-cron/worker.js").read_text(encoding="utf-8")
    assert "/subscribe-whatsapp" in worker
    assert "/unsubscribe-whatsapp" in worker
    assert "/notify-whatsapp" in worker
    assert "graph.facebook.com/v21.0" in worker
    assert "WHATSAPP_CLOUD_TOKEN" in worker
    assert "WHATSAPP_PHONE_NUMBER_ID" in worker
    assert "env.SUBSCRIBERS" in worker
    assert "E164_RE" in worker
    assert "WELCOME_MSG" in worker
    assert "GOODBYE_MSG" in worker
    assert "confirmation_sent" in worker
    assert "sendWhatsappText" in worker


def test_web_alerts_modal_uses_telegram_and_whatsapp_placeholder():
    app = Path("web/src/App.svelte").read_text(encoding="utf-8")
    assert "/subscribe-whatsapp" not in app
    assert "/unsubscribe-whatsapp" not in app
    assert "Coming Soon" in app
    assert "Privacy-first · No sign-up required" in app
    assert "https://t.me/weloveipo_alerts" in app
    assert "@weloveipo_alerts" in app
    assert "ntfy" not in app.lower()
    assert "weloveipo-alerts" not in app
    assert "WHATSAPP_CLOUD_TOKEN" not in app
    assert "WHATSAPP_PHONE_NUMBER_ID" not in app
    assert "TRIGGER_SECRET" not in app
