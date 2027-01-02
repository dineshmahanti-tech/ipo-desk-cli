"""Generate a lightweight SVG summary from the verified local track-record feed."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

try:
    from .step_log import finish_step, log_step, start_step
except ImportError:
    from step_log import finish_step, log_step, start_step

ROOT = Path(__file__).resolve().parent.parent
TRACK_PATH = ROOT / "docs" / "track_record.json"
BADGE_PATH = ROOT / "docs" / "accuracy-badge.svg"


def render_accuracy_badge_svg(records: List[Dict[str, Any]]) -> str:
    """Render an SVG from evaluated records, showing N/A when no outcomes exist."""
    evaluated = [r for r in records if isinstance(r.get("hit"), bool)]
    if not evaluated:
        value = "N/A"
        color = "#64748b"
    else:
        hits = sum(1 for r in evaluated if r["hit"])
        pct = round((hits / len(evaluated)) * 100)
        value = f"{pct}% ({hits}/{len(evaluated)})"
        color = "#10b981" if pct >= 65 else ("#f59e0b" if pct >= 45 else "#ef4444")

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="188" height="20" role="img" aria-label="IPO Hit Rate: {value}">'
        f'<rect width="94" height="20" rx="3" fill="#0f172a"/>'
        f'<rect x="94" width="94" height="20" rx="3" fill="{color}"/>'
        f'<text x="47" y="14" fill="#fff" font-family="Verdana,sans-serif" font-size="11" text-anchor="middle">IPO Hit Rate</text>'
        f'<text x="141" y="14" fill="#fff" font-family="Verdana,sans-serif" font-size="11" font-weight="bold" text-anchor="middle">{value}</text>'
        f'</svg>\n'
    )


def main() -> int:
    """Read track-record data and write the derived badge, failing explicitly on invalid input."""
    started_at = start_step("badge.generate")
    try:
        if TRACK_PATH.exists():
            records = json.loads(TRACK_PATH.read_text(encoding="utf-8"))
        else:
            records = []
            log_step("SKIP", "badge.track_record_read", reason="file_missing")
        if not isinstance(records, list) or any(not isinstance(record, dict) for record in records):
            raise ValueError("Track record must be an array of objects")
        svg = render_accuracy_badge_svg(records)
        BADGE_PATH.write_text(svg, encoding="utf-8")
    except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
        finish_step("badge.generate", "FAIL", started_at, error_type=type(exc).__name__)
        return 1
    finish_step("badge.generate", "OK", started_at, record_count=len(records), output=BADGE_PATH.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
