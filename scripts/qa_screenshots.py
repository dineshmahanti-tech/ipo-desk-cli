"""
Reusable headless Microsoft Edge visual QA screenshot helper.
Usage:
    python scripts/qa_screenshots.py
    python scripts/qa_screenshots.py [url]
"""
import shutil
import json
import subprocess
import sys
import tempfile
from pathlib import Path

EDGE_PATHS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    shutil.which("msedge") or "",
    shutil.which("google-chrome") or "",
]
ROOT = Path(__file__).resolve().parent.parent
PUBLIC_URLS = json.loads((ROOT / "config" / "public_urls.json").read_text(encoding="utf-8"))


def find_browser() -> str:
    for p in EDGE_PATHS:
        if p and Path(p).exists():
            return p
    raise SystemExit("No Microsoft Edge or Chrome executable found.")


def capture(url: str, out_file: Path, width: int, height: int) -> None:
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
    print(f"Saved {out_file} ({width}x{height})")


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else f"{PUBLIC_URLS['app_origin']}/"
    out_dir = Path("qa_screenshots")
    out_dir.mkdir(exist_ok=True)
    capture(url, out_dir / "desktop.png", 1440, 2100)
    capture(url, out_dir / "mobile.png", 390, 1400)


if __name__ == "__main__":
    main()
