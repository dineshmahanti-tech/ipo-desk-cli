from typing import Any, Dict, List, Tuple

from src.utils import normalize_ipo_name, parse_cr_number, parse_multiplier


def compute_gmp_spread_rs(gmp_min: float, gmp_max: float) -> float:
    """Return absolute rupee spread between lowest and highest GMP quotes."""
    return round(max(0.0, float(gmp_max or 0.0) - float(gmp_min or 0.0)), 2)


def reconcile_ipo_fields(
    base_ipo: Dict[str, Any],
    source_rows: List[Dict[str, Any]],
    data_warnings: List[str] | None = None,
) -> Tuple[str, List[str]]:
    """
    Cross-check critical IPO fields across multiple source observations for the
    same normalized IPO name. Returns (data_confidence, source_conflicts).

    Confidence levels:
      - 'high'      : >= 2 agreeing observations and zero conflicts/warnings
      - 'medium'    : 1 observation (or base only) and zero conflicts/warnings
      - 'divergent' : >25% cross-source divergence on QIB, Total Sub, or GMP
      - 'low'       : structural conflict (board/lot/price/size) or invariant warning
    """
    target_key = normalize_ipo_name(base_ipo.get("name", ""))
    matches = [
        r for r in source_rows
        if normalize_ipo_name(r.get("name", "")) == target_key and target_key
    ]

    conflicts: List[str] = []

    divergent = False

    if matches:
        # 1. Board disagreement (Mainboard vs SME)
        sme_values = {bool(r["is_sme"]) for r in matches if "is_sme" in r}
        if len(sme_values) > 1 or (
            base_ipo.get("is_sme") is not None
            and sme_values
            and any(v != bool(base_ipo.get("is_sme")) for v in sme_values)
        ):
            conflicts.append("Board mismatch (Mainboard vs SME) across sources — verify RHP/exchange")

        # 2. Lot size / shares disagreement
        share_vals = [int(r["shares"]) for r in matches if int(r.get("shares") or 0) > 1]
        base_shares = int(base_ipo.get("shares") or 0)
        if share_vals and base_shares > 1 and any(s != base_shares for s in share_vals):
            conflicts.append(f"Lot size mismatch: persisted {base_shares} vs sources {sorted(set(share_vals))}")

        # 3. Cutoff price disagreement (> 2% tolerance)
        price_vals = [parse_cr_number(str(r.get("cutoff_price") or "")) for r in matches if r.get("cutoff_price")]
        base_price = parse_cr_number(str(base_ipo.get("cutoff_price") or ""))
        if base_price > 0:
            outliers = [p for p in price_vals if p > 0 and abs(p - base_price) / base_price > 0.02]
            if outliers:
                conflicts.append(f"Cutoff price mismatch: ₹{base_price:g} vs ₹{outliers[0]:g}")

        # 4. Issue size disagreement (> 15% tolerance)
        size_vals = [float(r.get("issue_size_cr") or 0.0) for r in matches if float(r.get("issue_size_cr") or 0.0) > 0]
        base_size = float(base_ipo.get("issue_size_cr") or 0.0)
        if base_size > 0:
            size_outliers = [s for s in size_vals if abs(s - base_size) / base_size > 0.15]
            if size_outliers:
                conflicts.append(f"Issue size mismatch: ₹{base_size:g} Cr vs ₹{size_outliers[0]:g} Cr")

        # 5. Subscription divergence (> 25% on QIB or Total Sub)
        base_qib = float(base_ipo.get("sub_qib") or 0.0)
        if base_qib > 0:
            for r in matches:
                rq = float(r.get("sub_qib") or 0.0)
                if rq > 0 and abs(rq - base_qib) / base_qib > 0.25:
                    conflicts.append(f"QIB divergence (>25%): {base_qib:.2f}x vs {rq:.2f}x")
                    divergent = True
                    break

        base_total = parse_multiplier(str(base_ipo.get("sub_total") or ""))
        if base_total > 0:
            for r in matches:
                rt = parse_multiplier(str(r.get("sub_total") or ""))
                if rt > 0 and abs(rt - base_total) / base_total > 0.25:
                    conflicts.append(f"Total sub divergence (>25%): {base_total:.2f}x vs {rt:.2f}x")
                    divergent = True
                    break

    # Surface GMP multi-source spread conflict (>25% relative spread marks divergent)
    if base_ipo.get("gmp_spread_warning"):
        conflicts.append(str(base_ipo["gmp_spread_warning"]))
        g_min = float(base_ipo.get("gmp_min") or 0.0)
        g_max = float(base_ipo.get("gmp_max") or 0.0)
        g_med = abs(float(base_ipo.get("gmp_amount") or 0.0)) or max(abs(g_min), abs(g_max), 1.0)
        if g_max > g_min and (g_max - g_min) / g_med > 0.25:
            divergent = True

    has_warnings = bool(data_warnings)
    if divergent and not has_warnings:
        return "divergent", conflicts
    if conflicts or has_warnings:
        return "low", conflicts

    distinct_sources = {r.get("source_url") for r in matches if r.get("source_url")}
    if len(distinct_sources) >= 2 or int(base_ipo.get("gmp_source_count") or 0) >= 2:
        return "high", []
    return "medium", []
