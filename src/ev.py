from typing import Any, Dict, List, Optional


def compute_ev_metrics(ipo: Dict[str, Any], charges_rs: float = 40.0) -> Dict[str, Any]:
    """
    Compute realistic retail allotment probability, net gain per lot after DP/statutory
    charges, and Expected Value (EV) per PAN application.
    """
    sub_retail = max(0.0, float(ipo.get("sub_retail") or 0.0))
    shares = max(1, int(ipo.get("shares") or 1))
    gmp_amount = float(ipo.get("gmp_amount") or 0.0)
    stage = str(ipo.get("lifecycle_stage") or "").lower()
    lot_cost_num = float(ipo.get("lot_cost_num") or 0.0)
    close_raw = str(ipo.get("close_date") or "").strip().upper()

    if stage in ("unknown_date", "withdrawn", "stale") or (lot_cost_num <= 0 and close_raw in ("TBD", "N/A")):
        return {
            "retail_odds_prob": 0.0,
            "retail_odds_label": "N/A (data incomplete)",
            "net_gain_per_lot": 0.0,
            "ev_per_pan": 0.0,
        }

    retail_apps = int(ipo.get("retail_applications") or 0)
    retail_lots_offered = int(ipo.get("retail_lots_offered") or 0)

    if retail_apps > 0 and retail_lots_offered > 0:
        odds_prob = min(1.0, retail_lots_offered / retail_apps)
        denom = max(1, round(1.0 / odds_prob))
        pct = round(odds_prob * 100)
        odds_label = f"~1 in {denom} ({pct}%)"
    elif sub_retail <= 0.0:
        odds_prob = 0.0
        odds_label = "Awaiting retail bids"
    elif sub_retail <= 1.0:
        odds_prob = 1.0
        odds_label = "Very high (~100%)"
    else:
        odds_prob = min(1.0, 1.0 / sub_retail)
        denom = max(1, round(sub_retail))
        pct = round(odds_prob * 100)
        odds_label = f"~1 in {denom} ({pct}%)"

    gross_gain = gmp_amount * shares
    net_gain = round(gross_gain - float(charges_rs), 0) if gmp_amount != 0.0 else 0.0
    ev_per_pan = round(odds_prob * net_gain, 0) if odds_prob > 0 else 0.0

    return {
        "retail_odds_prob": round(odds_prob, 4),
        "retail_odds_label": odds_label,
        "net_gain_per_lot": net_gain,
        "ev_per_pan": ev_per_pan,
    }


def compute_velocity_deltas(
    ipo_name: str,
    current_qib: float,
    current_gmp_pct: float,
    history: List[Dict[str, Any]],
) -> Dict[str, Optional[float]]:
    """
    Compute intraday change in QIB multiplier and GMP % versus the earliest
    recorded snapshot in history (up to last 24 snapshots).
    """
    if not history or not ipo_name:
        return {"delta_qib": None, "delta_gmp_pct": None}

    window = history[-24:]
    baseline = None
    for snap in window:
        for entry in snap.get("ipos") or []:
            if (entry.get("name") or "").strip().lower() == ipo_name.strip().lower():
                baseline = entry
                break
        if baseline is not None:
            break

    if baseline is None:
        return {"delta_qib": None, "delta_gmp_pct": None}

    dq = round(float(current_qib) - float(baseline.get("qib") or 0.0), 2)
    dg = round(float(current_gmp_pct) - float(baseline.get("gmp_pct") or 0.0), 2)
    return {"delta_qib": dq, "delta_gmp_pct": dg}


def compute_red_flags(
    ipo: Dict[str, Any],
    rules: Optional[Dict[str, Any]] = None,
    data_warnings: Optional[List[str]] = None,
) -> List[str]:
    """Generate concise, high-signal risk flag badges for an IPO."""
    s = (rules or {}).get("scoring", {})
    flags: List[str] = []
    is_sme = bool(ipo.get("is_sme", False))
    size_cr = float(ipo.get("issue_size_cr") or 0.0)
    ofs_pct = int(ipo.get("ofs_pct") or 0)
    sub_retail = float(ipo.get("sub_retail") or 0.0)
    gmp_pct = float(ipo.get("gmp_pct") or 0.0)
    delta_gmp = ipo.get("delta_gmp_pct")
    small_cap_cr = float(s.get("small_cap_circuit_cr", 250.0))

    if ofs_pct >= 100:
        flags.append("100% OFS")
    elif ofs_pct > float(s.get("max_ofs_pct_for_clean", 50.0)):
        flags.append(f"High OFS ({ofs_pct}%)")

    if not is_sme and 0 < size_cr < small_cap_cr:
        flags.append(f"5% Circuit (<₹{int(small_cap_cr)} Cr)")

    if is_sme:
        flags.append("SME Liquidity Risk")

    if gmp_pct <= 0:
        flags.append("Zero/Flat GMP")

    if delta_gmp is not None and float(delta_gmp) <= -5.0:
        flags.append(f"Fading GMP ({delta_gmp:+.1f}%)")

    if sub_retail >= 30.0:
        flags.append("Crowded Retail (>30x)")

    if data_warnings:
        flags.append("Data Check")

    return flags


def compute_track_record_summary(track_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute honest model performance stats from frozen verdicts vs actual listings."""
    if not track_records:
        return {
            "total": 0,
            "hits": 0,
            "hit_rate_pct": 0.0,
            "avg_apply_gain_pct": 0.0,
            "avg_skip_gain_pct": 0.0,
        }

    total = len(track_records)
    hits = sum(1 for r in track_records if r.get("hit"))
    apply_gains = [
        float(r.get("actual_listing_pct") or 0.0)
        for r in track_records
        if "APPLY" in str(r.get("verdict") or "").upper()
    ]
    skip_gains = [
        float(r.get("actual_listing_pct") or 0.0)
        for r in track_records
        if "SKIP" in str(r.get("verdict") or "").upper()
    ]

    return {
        "total": total,
        "hits": hits,
        "hit_rate_pct": round((hits / total) * 100.0, 1),
        "avg_apply_gain_pct": round(sum(apply_gains) / len(apply_gains), 1) if apply_gains else 0.0,
        "avg_skip_gain_pct": round(sum(skip_gains) / len(skip_gains), 1) if skip_gains else 0.0,
    }
