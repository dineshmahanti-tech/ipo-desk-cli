"""Pure retail capital allocation, multi-PAN probability, and listing-exit calculators."""
from __future__ import annotations

from typing import Any, Dict, List


def multi_pan_win_probability(single_pan_prob: float, pans: int) -> float:
    """Return probability of getting >= 1 allotment across `pans` independent applications."""
    p = max(0.0, min(1.0, float(single_pan_prob or 0.0)))
    n = max(1, int(pans or 1))
    return round(1.0 - ((1.0 - p) ** n), 4)


def solve_capital_split(
    ipos: List[Dict[str, Any]],
    budget_rs: float,
    max_pans: int = 1,
) -> Dict[str, Any]:
    """
    Greedy EV-per-rupee allocator across active IPOs (at most 1 lot per PAN per IPO).
    Skips IPOs with missing lot cost or non-positive EV/PAN.
    """
    remaining = max(0.0, float(budget_rs or 0.0))
    pans_cap = max(1, int(max_pans or 1))
    candidates = []
    for i in ipos:
        lot_cost = float(i.get("lot_cost_num") or 0.0)
        ev = float(i.get("ev_per_pan") or 0.0)
        if lot_cost > 0 and ev > 0:
            candidates.append({
                "name": str(i.get("name") or ""),
                "lot_cost": lot_cost,
                "ev_per_pan": ev,
                "ev_per_rupee": ev / lot_cost,
            })

    candidates.sort(key=lambda x: x["ev_per_rupee"], reverse=True)
    allocations: List[Dict[str, Any]] = []
    total_ev = 0.0
    total_used = 0.0

    for c in candidates:
        affordable_lots = int(remaining // c["lot_cost"])
        lots = min(pans_cap, affordable_lots)
        if lots <= 0:
            continue
        cost = lots * c["lot_cost"]
        est_ev = round(lots * c["ev_per_pan"], 2)
        remaining -= cost
        total_used += cost
        total_ev += est_ev
        allocations.append({
            "name": c["name"],
            "lots": lots,
            "capital_used": round(cost, 2),
            "est_ev": est_ev,
        })

    return {
        "allocations": allocations,
        "total_capital_used": round(total_used, 2),
        "remaining_cash": round(remaining, 2),
        "total_est_ev": round(total_ev, 2),
    }


def compute_listing_exit_math(
    issue_price: float,
    listing_price: float,
    shares: int,
    trailing_sl_pct: float = 5.0,
    dp_and_statutory_rs: float = 40.0,
    apply_stcg_tax: bool = True,
    stcg_rate: float = 0.20,
) -> Dict[str, float]:
    """
    Compute 10:00 AM listing-exit trailing stop-loss price, gross/net gain after
    DP & statutory charges, and post-STCG take-home profit.
    """
    ip = max(0.0, float(issue_price or 0.0))
    lp = max(0.0, float(listing_price or 0.0))
    qty = max(1, int(shares or 1))
    sl_pct = max(0.0, float(trailing_sl_pct or 0.0))

    stop_loss_price = round(lp * (1.0 - sl_pct / 100.0), 2)
    gross_gain = round((lp - ip) * qty, 2)
    net_before_tax = round(gross_gain - float(dp_and_statutory_rs), 2)
    tax = round(max(0.0, net_before_tax) * stcg_rate, 2) if apply_stcg_tax else 0.0
    net_after_tax = round(net_before_tax - tax, 2)

    return {
        "stop_loss_price": stop_loss_price,
        "gross_gain": gross_gain,
        "net_before_tax": net_before_tax,
        "stcg_tax": tax,
        "net_after_tax": net_after_tax,
    }
