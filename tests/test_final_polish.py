import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_docs_and_changelog_polish():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "```mermaid" in readme
    assert "actions/workflow/status" in readme or re.search(r"\d+%20Passing", readme)
    assert "weloveipo.pages.dev" in readme
    assert "CHANGELOG.md" in readme
    assert (ROOT / "CHANGELOG.md").exists()
    assert (ROOT / "docs" / "robots.txt").exists()
    assert (ROOT / "web" / "public" / "robots.txt").exists()
    assert (ROOT / "web" / "public" / "_headers").exists()
    assert (ROOT / "web" / "public" / "manifest.webmanifest").exists()


def test_frontend_schema_guard_copy5_and_evening_highlight():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "schema_version" in html
    assert "modal-copy-5line" in html
    assert "isEveningAllotmentIst" in html

    api_ts = (ROOT / "web" / "src" / "lib" / "api.ts").read_text(encoding="utf-8")
    assert "validateSchemaVersion" in api_ts
    assert "isEveningAllotmentIst" in api_ts

    drawer = (ROOT / "web" / "src" / "lib" / "components" / "IpoDrawer.svelte").read_text(encoding="utf-8")
    assert "Copy 5-Line Summary" in drawer
    assert "eveningHighlight" in drawer


def test_phase_1_to_4_wiring_is_preserved():
    capital = (ROOT / "web" / "src" / "utils" / "capitalRotation.ts").read_text(encoding="utf-8")
    assert "category_strategy" in capital
    assert "snii_capital" in capital
    assert "bnii_capital" in capital

    tools = (ROOT / "web" / "src" / "lib" / "components" / "ToolsPage.svelte").read_text(encoding="utf-8")
    assert "Official Status" in tools
    assert "Zero-Server Diary Sync" in tools
    assert "WLIPO1" in (ROOT / "web" / "src" / "utils" / "diarySync.ts").read_text(encoding="utf-8")

    learn = (ROOT / "web" / "src" / "lib" / "components" / "LearnPage.svelte").read_text(encoding="utf-8")
    assert "HistoricalReplay" in learn
    replay = (ROOT / "web" / "src" / "lib" / "components" / "HistoricalReplay.svelte").read_text(encoding="utf-8")
    assert "Reveal outcome" in replay

    cli = (ROOT / "src" / "cli.py").read_text(encoding="utf-8")
    assert "cmd_watch" in cli
    assert "cmd_odds" in cli
