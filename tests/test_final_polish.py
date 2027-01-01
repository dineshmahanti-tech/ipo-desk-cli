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
