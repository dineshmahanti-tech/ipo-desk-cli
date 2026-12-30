from typing import Any, Dict, List


def build_deterministic_lesson(record: Dict[str, Any]) -> str:
    """
    Generate an honest, data-grounded 1-sentence post-mortem lesson comparing
    our frozen pre-listing verdict and Day-3 GMP against actual listing performance.
    """
    verdict = str(record.get("verdict") or "WATCH").upper()
    gmp = float(record.get("gmp_day3_pct") or 0.0)
    actual = float(record.get("actual_listing_pct") or 0.0)
    curr = float(record.get("current_gain_pct") or actual)
    hit = bool(record.get("hit"))

    if "APPLY" in verdict and hit:
        drift = "and held gains post-listing." if curr >= actual else "before cooling slightly post-listing."
        return f"Verdict validated: Day-3 GMP ({gmp:+.1f}%) predicted listing pop ({actual:+.1f}%) {drift}"
    if "APPLY" in verdict and not hit:
        return f"Miss to review: applied on {gmp:+.1f}% GMP but listed at {actual:+.1f}% — tighten QIB/OFS filter."
    if "SKIP" in verdict and hit:
        return f"Discipline paid off: skipped muted GMP ({gmp:+.1f}%), avoiding a flat/weak listing ({actual:+.1f}%)."
    if "SKIP" in verdict and not hit:
        return f"Missed upside: skipped at {gmp:+.1f}% GMP but listed {actual:+.1f}% — check late institutional surge."
    return f"Watched carefully: GMP {gmp:+.1f}% → listed {actual:+.1f}% → CMP {curr:+.1f}%."


def enrich_track_record_postmortems(records: List[Dict[str, Any]]) -> int:
    """Populate `lesson` on any track_record entry missing one. Returns count updated."""
    updated = 0
    for rec in records:
        if not rec.get("lesson"):
            rec["lesson"] = build_deterministic_lesson(rec)
            updated += 1
    return updated
