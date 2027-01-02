"""
Reusable headless Microsoft Edge visual QA screenshot helper.
Captures local visual QA screenshots with explicit browser and subprocess outcomes.
Usage:
    python scripts/qa_screenshots.py
    python scripts/qa_screenshots.py [url]
"""
from __future__ import annotations

import shutil
import json
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from .step_log import finish_step, log_step, start_step
except ImportError:
    from step_log import finish_step, log_step, start_step

EDGE_PATHS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    shutil.which("msedge") or "",
    shutil.which("google-chrome") or "",
]
ROOT = Path(__file__).resolve().parent.parent
PUBLIC_URLS = json.loads((ROOT / "config" / "public_urls.json").read_text(encoding="utf-8"))


def find_browser() -> str:
    """Return an installed Edge/Chrome executable or fail with a clear diagnostic."""
    for p in EDGE_PATHS:
        if p and Path(p).exists():
            return p
    log_step("FAIL", "screenshots.browser_lookup", reason="browser_unavailable")
    raise SystemExit("No Microsoft Edge or Chrome executable found.")


def capture(url: str, out_file: Path, width: int, height: int) -> None:
    """Capture one viewport without logging the requested URL or browser profile path."""
    started_at = start_step("screenshots.capture", width=width, height=height)
    try:
        browser = find_browser()
        with tempfile.TemporaryDirectory(prefix="ipo_qa_") as profile_dir:
            cmd = [
                browser,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                f"--user-data-dir={profile_dir}",
                f"--window-size={width},{height}",
                "--virtual-time-budget=10000",
                f"--screenshot={out_file.resolve()}",
                url,
            ]
            subprocess.run(cmd, check=True, timeout=60)
    except SystemExit:
        finish_step("screenshots.capture", "FAIL", started_at, reason="browser_unavailable")
        raise
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        finish_step("screenshots.capture", "FAIL", started_at, error_type=type(exc).__name__)
        raise
    finish_step("screenshots.capture", "OK", started_at, output_name=out_file.name)


def main() -> None:
    """Capture one desktop and one mobile viewport using a configured or supplied URL."""
    started_at = start_step("screenshots.run")
    url = sys.argv[1] if len(sys.argv) > 1 else f"{PUBLIC_URLS['app_origin']}/"
    out_dir = Path("qa_screenshots")
    try:
        out_dir.mkdir(exist_ok=True)
        capture(url, out_dir / "desktop.png", 1440, 2100)
        capture(url, out_dir / "mobile.png", 390, 1400)
    except SystemExit:
        finish_step("screenshots.run", "FAIL", started_at, reason="browser_unavailable")
        raise
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        finish_step("screenshots.run", "FAIL", started_at, error_type=type(exc).__name__)
        raise
    finish_step("screenshots.run", "OK", started_at, capture_count=2)


if __name__ == "__main__":
    main()
