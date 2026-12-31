import subprocess
import sys
from pathlib import Path

from scripts.desk_ops import format_health_report, validate_schemas
from scripts.guard_checks import (
    run_guards,
    scan_text_for_deprecated_models,
    scan_text_for_secrets,
)

ROOT = Path(__file__).resolve().parent.parent


def test_secret_and_deprecated_model_scanners():
    assert scan_text_for_secrets("clean text here", "a.py") == []
    fake_tok = "ghp_" + "A" * 24
    assert any("github_pat" in i for i in scan_text_for_secrets(fake_tok, "a.py"))
    assert any("gemini-2.0-flash" in i for i in scan_text_for_deprecated_models('mdl = "gemini-2.0-flash"', "src/x.py"))
    assert scan_text_for_deprecated_models('mdl = "dynamic-model"', "src/x.py") == []


def test_repo_passes_all_guards_and_schemas():
    assert run_guards(staged_only=False) == []
    assert validate_schemas() == []


def test_desk_ops_check_health_output():
    report = format_health_report()
    assert "IPO Desk Health Summary" in report
    assert "fetch_status" in report
    assert "ai_status" in report
    assert "stale_warning" in report

    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "desk_ops.py"), "--check-health"],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert proc.returncode == 0
    assert "IPO Desk Health Summary" in proc.stdout
