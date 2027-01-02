from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_ui_redesign_contract():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "tabular-nums" in html
    assert "skel-card" in html
    assert "setBudget(30000)" in html
    assert "Tap for Deep Dive →" in html
    assert "Break-Even" in html
    assert "Lot/Price: <strong>Unavailable</strong>" in html
    assert "Plus Jakarta Sans" in html
    assert "JetBrains Mono" in html
    assert "score-ring-arc" in html
    assert "profit-sim-slider" in html
    assert "Quick Summary" in html
    assert "modal-sheet" in html
    card_fn = html.split("function buildIpoCardHtml")[1].split("function renderIPOs")[0]
    assert "Oswal Cables" not in card_fn
