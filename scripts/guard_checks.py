"""Validate repository secrets, schemas, stale fixtures, and production invariants."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
try:
    from .step_log import finish_step, start_step
except ImportError:
    from step_log import finish_step, start_step

SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z\-_]{20,}")),
    ("github_pat", re.compile(r"(ghp_[0-9A-Za-z]{20,}|github_pat_[0-9A-Za-z_]{20,})")),
    ("groq_key", re.compile(r"gsk_[0-9A-Za-z\-_]{20,}")),
    ("openai_key", re.compile(r"sk-[0-9A-Za-z]{20,}")),
    ("telegram_bot_token", re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{30,}\b")),
    ("discord_webhook", re.compile(r"https://discord(?:app)?\.com/api/webhooks/\d+/[A-Za-z0-9_-]+")),
    ("slack_webhook", re.compile(r"https://hooks\.slack\.com/services/[A-Za-z0-9/_-]+")),
    ("local_user_path", re.compile(r"(?:[A-Za-z]:[\\/]+Users[\\/]+[A-Za-z0-9._-]+|/Users/[A-Za-z0-9._-]+/)")),
]

DEPRECATED_GEMINI_IDS = (
    "gemini-1.5-flash",
    "gemini-2.0-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
)

SENTINEL_DATE_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("sentinel_2050", re.compile(r"\b(?:2050-01-01|01\s+Jan\s+2050|1\s+Jan\s+2050)\b", re.I)),
    ("sentinel_2099", re.compile(r"\b(?:2099-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3}\s+2099)\b", re.I)),
]

CRITICAL_JSON_FILES = (
    "docs/data.json",
    "docs/history.json",
    "docs/track_record.json",
)


def scan_text_for_secrets(text: str, rel_path: str = "") -> List[str]:
    """Return labels for detected credential patterns without echoing matched values."""
    issues: List[str] = []
    for label, pattern in SECRET_PATTERNS:
        if pattern.search(text):
            issues.append(f"secret_detected[{label}] in {rel_path}")
    return issues


def scan_text_for_deprecated_models(text: str, rel_path: str = "") -> List[str]:
    """Return findings for retired model identifiers in the supplied source text."""
    issues: List[str] = []
    for model_id in DEPRECATED_GEMINI_IDS:
        if model_id in text:
            issues.append(f"deprecated_gemini_model[{model_id}] in {rel_path}")
    return issues


def scan_text_for_sentinel_dates(text: str, rel_path: str = "") -> List[str]:
    """Return findings for prohibited sentinel dates in a data payload."""
    issues: List[str] = []
    for label, pattern in SENTINEL_DATE_PATTERNS:
        if pattern.search(text):
            issues.append(f"sentinel_date[{label}] in {rel_path}")
    return issues


def _collect_names(value: object) -> List[str]:
    """Collect nested name values used to detect hardcoded IPO names in UI source."""
    names: List[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "name" and isinstance(item, str) and item.strip():
                names.append(item.strip())
            names.extend(_collect_names(item))
    elif isinstance(value, list):
        for item in value:
            names.extend(_collect_names(item))
    return names


def check_json_syntax(rel_paths: List[str]) -> List[str]:
    """Validate JSON syntax for existing paths and report read/parse failures."""
    issues: List[str] = []
    for rel in rel_paths:
        p = ROOT / rel
        if not p.exists():
            continue
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            issues.append(f"invalid_json_or_unreadable in {rel}: {type(exc).__name__}")
    return issues


def _get_staged_files() -> List[str]:
    """Return staged add/modify/copy paths or raise when Git cannot enumerate them."""
    try:
        out = subprocess.check_output(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
            cwd=ROOT,
            text=True,
        )
        return [line.strip().replace("\\", "/") for line in out.splitlines() if line.strip()]
    except (OSError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f"Unable to enumerate staged files: {type(exc).__name__}") from exc


def _get_all_repo_files() -> List[str]:
    """Enumerate supported tracked-source candidates while excluding generated folders."""
    files: List[str] = []
    for folder in ("src", "scripts", "docs", "infra", ".github", "web"):
        base = ROOT / folder
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file():
                continue
            rel_parts = set(p.relative_to(ROOT).parts)
            if "node_modules" in rel_parts or "dist" in rel_parts:
                continue
            if p.suffix.lower() not in (".py", ".js", ".ts", ".svelte", ".html", ".yml", ".yaml", ".toml", ".md", ".json"):
                continue
            if p.name.endswith(".bak"):
                continue
            files.append(p.relative_to(ROOT).as_posix())
    for top in ("update_data.py", "rules.yaml", "AGENTS.md", "GEMINI.md"):
        if (ROOT / top).exists():
            files.append(top)
    return files


def check_ipo_data_integrity() -> List[str]:
    """Validate critical feed shape and required IPO fields so broken payloads never ship."""
    p = ROOT / "docs/data.json"
    if not p.exists():
        return []
    issues: List[str] = []
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid_json_or_unreadable in docs/data.json: {type(exc).__name__}"]
    if not isinstance(payload, dict):
        return ["data_integrity: docs/data.json root must be an object"]
    ipos = payload.get("ipos")
    if not isinstance(ipos, list):
        return ["data_integrity: docs/data.json missing 'ipos' list"]
    for idx, ipo in enumerate(ipos):
        if not isinstance(ipo, dict):
            issues.append(f"data_integrity: ipos[{idx}] is not an object")
            continue
        if not str(ipo.get("name", "")).strip():
            issues.append(f"data_integrity: ipos[{idx}] missing name")
        if "verdict" not in ipo:
            issues.append(f"data_integrity: ipos[{idx}] ({ipo.get('name', '?')}) missing verdict")
    return issues


def run_guards(staged_only: bool = False) -> List[str]:
    """Scan staged or tracked repository files for secrets, bad JSON, sentinels, and retired Gemini IDs."""
    started_at = start_step("guard.scan", staged_only=staged_only)
    issues: List[str] = []
    try:
        targets = _get_staged_files() if staged_only else _get_all_repo_files()
    except RuntimeError as exc:
        targets = []
        issues.append(f"staged_file_discovery_failed: {exc}")
    issues.extend(check_ipo_data_integrity())

    for rel in targets:
        if rel == ".env" or rel.endswith("/.env") or rel.endswith(".env.local") or (rel.startswith(".env.") and rel != ".env.example"):
            issues.append(f"forbidden_env_file: {rel}")
            continue
        p = ROOT / rel
        if not p.exists() or not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            issues.append(f"unreadable_file in {rel}: {type(exc).__name__}")
            continue
        if rel not in ("scripts/guard_checks.py", "tests/test_guardrails_ops.py"):
            issues.extend(scan_text_for_secrets(text, rel))
        is_runtime = (rel.startswith("src/") and rel.endswith(".py")) or rel == "update_data.py"
        if is_runtime:
            issues.extend(scan_text_for_deprecated_models(text, rel))
        if rel == "docs/data.json":
            issues.extend(scan_text_for_sentinel_dates(text, rel))

    # Compare frontend literals against names in the live and historical data feeds.
    ipo_names = set()
    for rel in CRITICAL_JSON_FILES:
        path = ROOT / rel
        if path.exists():
            try:
                ipo_names.update(_collect_names(json.loads(path.read_text(encoding="utf-8"))))
            except (OSError, json.JSONDecodeError) as exc:
                issues.append(f"ipo_name_scan_failed in {rel}: {type(exc).__name__}")
                continue
    for rel in targets:
        if rel.startswith("web/src/") and (rel.endswith(".ts") or rel.endswith(".svelte")):
            wp = ROOT / rel
            if wp.exists() and wp.is_file():
                try:
                    wtxt = wp.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError) as exc:
                    issues.append(f"unreadable_ui_file in {rel}: {type(exc).__name__}")
                    continue
                for name in ipo_names:
                    if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", wtxt, re.I):
                        issues.append(f"hardcoded_ipo_name_in_ui: {rel} ({name})")

    json_targets = [f for f in CRITICAL_JSON_FILES if (not staged_only or f in targets)]
    issues.extend(check_json_syntax(json_targets))

    data_path = ROOT / "docs" / "data.json"
    if "docs/data.json" in json_targets and data_path.exists():
        try:
            parsed = json.loads(data_path.read_text(encoding="utf-8"))
            if not isinstance(parsed, dict):
                issues.append("schema_version_invalid: docs/data.json root must be an object")
            elif str(parsed.get("schema_version") or "") != "2.0":
                issues.append("schema_version_invalid: docs/data.json expected '2.0'")
            else:
                for req_key in ("last_updated_ist", "ipos"):
                    if req_key not in parsed:
                        issues.append(f"missing_required_key: docs/data.json missing {req_key}")
                for ipo in parsed.get("ipos") or []:
                    if not isinstance(ipo, dict):
                        continue
                    stage = str(ipo.get("lifecycle_stage") or "").lower()
                    if stage in ("allotment_pending", "allotment_out", "listed"):
                        for txt_key in ("plain_reason", "summary_en"):
                            low = str(ipo.get(txt_key) or "").lower()
                            if any(tok in low for tok in ("before 4:15 pm", "jumps in before", "watch today if big money")):
                                issues.append(f"stale_intraday_copy: {ipo.get('name')} ({stage}) in {txt_key}")
        except (OSError, json.JSONDecodeError) as exc:
            issues.append(f"schema_validation_failed in docs/data.json: {type(exc).__name__}")
    finish_step(
        "guard.scan",
        "FAIL" if issues else "OK",
        started_at,
        scanned_file_count=len(targets),
        issue_count=len(issues),
    )
    return issues


def main() -> int:
    """Run the selected guard scope and return non-zero for every detected failure."""
    parser = argparse.ArgumentParser(description="ipo-desk-cli guardrail checks")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true", help="Scan staged files only")
    mode.add_argument("--all", action="store_true", help="Scan repository files")
    args = parser.parse_args()

    issues = run_guards(staged_only=args.staged)
    if issues:
        print("GUARD CHECK FAILED:")
        for item in issues:
            print(f"  - {item}")
        return 1
    scope = "staged files" if args.staged else "repository"
    print(f"GUARD CHECK PASSED: {scope} clean (no secrets, valid JSON, no retired Gemini IDs).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
