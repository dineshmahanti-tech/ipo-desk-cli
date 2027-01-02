"""Zero-dependency CI-gate checker for the latest non-bot commit on `main`.

Usage:
    python scripts/check_ci.py            # check latest non-[skip ci] commit on main
    python scripts/check_ci.py --sha SHA  # check a specific commit SHA

Prefers `gh` CLI when installed and authenticated, and falls back to the public
GitHub REST API so it works reliably on Windows and CI environments alike.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import urllib.request
from urllib.error import HTTPError, URLError
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
try:
    from .step_log import finish_step, log_step, start_step
except ImportError:
    from step_log import finish_step, log_step, start_step

PUBLIC_URLS = json.loads((ROOT / "config" / "public_urls.json").read_text(encoding="utf-8"))
REPO = f"{PUBLIC_URLS['github_owner']}/{PUBLIC_URLS['github_repo']}"
API_BASE = f"https://api.github.com/repos/{REPO}"
FAIL_STATES = {"failure", "timed_out", "action_required", "startup_failure"}


def _fetch_json_gh(endpoint: str) -> Optional[Dict]:
    """Fetch a GitHub API response through authenticated gh when available."""
    if not shutil.which("gh"):
        log_step("SKIP", "ci.gh_api", reason="cli_missing")
        return None
    try:
        out = subprocess.check_output(
            ["gh", "api", f"repos/{REPO}/{endpoint}"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=15,
        )
        return json.loads(out)
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        log_step("SKIP", "ci.gh_api", reason=type(exc).__name__)
        return None


def _fetch_json_http(endpoint: str) -> Optional[Dict]:
    """Fetch public GitHub API JSON without exposing response bodies in diagnostics."""
    url = f"{API_BASE}/{endpoint}"
    req = urllib.request.Request(url, headers={"User-Agent": "weloveipo-ci-gate"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        log_step("FAIL", "ci.http_api", reason=type(exc).__name__)
        return None


def fetch_json(endpoint: str) -> Tuple[Optional[Dict], str]:
    """Prefer the authenticated CLI and transparently fall back to the public REST API."""
    data = _fetch_json_gh(endpoint)
    if data is not None:
        return data, "gh"
    data = _fetch_json_http(endpoint)
    if data is not None:
        return data, "api"
    return None, "none"


def find_latest_code_commit() -> Tuple[Optional[str], str, str]:
    """Find the latest main commit that is not marked to skip CI."""
    commits, mode = fetch_json("commits?sha=main&per_page=10")
    if not isinstance(commits, list):
        return None, "", mode
    for c in commits:
        msg = str(c.get("commit", {}).get("message", "")).splitlines()[0]
        if "[skip ci]" in msg.lower():
            continue
        return str(c.get("sha", "")), msg, mode
    return None, "", mode


def main() -> int:
    """Report workflow outcomes for the newest code commit or an explicitly supplied SHA."""
    started_at = start_step("ci.check")
    parser = argparse.ArgumentParser(description="Check GitHub Actions status for main.")
    parser.add_argument("--sha", default="", help="Specific commit SHA to inspect.")
    args = parser.parse_args()

    sha = args.sha.strip()
    msg = ""
    source = "api"
    if not sha:
        found_sha, found_msg, source = find_latest_code_commit()
        if not found_sha:
            print("CI CHECK UNAVAILABLE: unable to reach GitHub API (install/auth `gh` or check network).")
            finish_step("ci.check", "FAIL", started_at, reason="commit_lookup_unavailable")
            return 2
        sha, msg = found_sha, found_msg

    runs_data, src2 = fetch_json(f"actions/runs?head_sha={sha}&per_page=20")
    if runs_data is None:
        print(f"CI CHECK UNAVAILABLE for {sha[:7]} (source={source}/{src2}).")
        finish_step("ci.check", "FAIL", started_at, commit=sha[:7], reason="workflow_lookup_unavailable")
        return 2

    runs: List[Dict] = runs_data.get("workflow_runs", []) if isinstance(runs_data, dict) else []
    print(f"Commit : {sha[:7]} {msg}".strip())
    print(f"Source : {src2} ({REPO})")

    if not runs:
        print("Status : PENDING (no workflow runs registered yet)")
        finish_step("ci.check", "SKIP", started_at, commit=sha[:7], workflow_count=0)
        return 0

    failed = 0
    pending = 0
    passed = 0
    for r in runs:
        status = str(r.get("status", ""))
        conclusion = str(r.get("conclusion") or "").lower()
        name = str(r.get("name", "workflow"))
        if status != "completed":
            pending += 1
            tag = "PEND"
        elif conclusion == "success":
            passed += 1
            tag = "PASS"
        elif conclusion in FAIL_STATES:
            failed += 1
            tag = "FAIL"
        else:
            tag = f"SKIP({conclusion})"
        print(f"  [{tag:14s}] {name} ({status}{f'/{conclusion}' if conclusion else ''})")

    print(f"Summary: {passed} passed, {failed} failed, {pending} pending")
    if failed > 0:
        print("GATE   : RED — STOP pushing new feature commits until fixed!")
        finish_step("ci.check", "FAIL", started_at, commit=sha[:7], passed=passed, failed=failed, pending=pending)
        return 1
    if pending > 0:
        print("GATE   : PENDING — wait for remaining checks before next push.")
        finish_step("ci.check", "SKIP", started_at, commit=sha[:7], passed=passed, pending=pending)
        return 0
    print("GATE   : GREEN — all completed checks passed.")
    finish_step("ci.check", "OK", started_at, commit=sha[:7], passed=passed, failed=failed, pending=pending)
    return 0


if __name__ == "__main__":
    sys.exit(main())
