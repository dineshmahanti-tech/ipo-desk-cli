"""Generate docs/accuracy-badge.svg from docs/track_record.json (zero dependencies)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
TRACK_PATH = ROOT / "docs" / "track_record.json"
BADGE_PATH = ROOT / "docs" / "accuracy-badge.svg"


def render_accuracy_badge_svg(records: List[Dict[str, Any]]) -> str:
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
    records = json.loads(TRACK_PATH.read_text(encoding="utf-8")) if TRACK_PATH.exists() else []
    svg = render_accuracy_badge_svg(records if isinstance(records, list) else [])
    BADGE_PATH.write_text(svg, encoding="utf-8")
    print(f"Wrote {BADGE_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
