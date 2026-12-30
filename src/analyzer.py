from dataclasses import dataclass


@dataclass
class IPOMetrics:
    name: str
    board: str  # "mainboard" or "sme"
    issue_price: float
    gmp: float
    qib_subscription: float
    nii_subscription: float
    retail_subscription: float
    lot_size: int


def evaluate_ipo(ipo: IPOMetrics, min_expected_gain_pct: float = 10.0) -> dict:
    """Calculate expected listing gain and return a basic apply/skip recommendation."""
    if ipo.issue_price <= 0:
        raise ValueError("Issue price must be greater than zero.")

    estimated_listing_price = ipo.issue_price + ipo.gmp
    expected_gain_pct = (ipo.gmp / ipo.issue_price) * 100
    lot_cost = ipo.issue_price * ipo.lot_size

    score = 0
    reasons = []

    if expected_gain_pct >= min_expected_gain_pct:
        score += 2
        reasons.append(f"GMP implies {expected_gain_pct:.1f}% gain (meets {min_expected_gain_pct:.1f}% target)")
    else:
        reasons.append(f"GMP implies {expected_gain_pct:.1f}% gain (below {min_expected_gain_pct:.1f}% target)")

    if ipo.qib_subscription >= 10:
        score += 2
        reasons.append(f"Strong QIB demand ({ipo.qib_subscription:.1f}x)")
    elif ipo.qib_subscription >= 2:
        score += 1
        reasons.append(f"Moderate QIB demand ({ipo.qib_subscription:.1f}x)")
    else:
        reasons.append(f"Weak QIB demand ({ipo.qib_subscription:.1f}x)")

    if ipo.nii_subscription >= 10:
        score += 1
        reasons.append(f"Healthy NII interest ({ipo.nii_subscription:.1f}x)")

    if score >= 4:
        verdict = "APPLY"
    elif score >= 2:
        verdict = "WATCHLIST"
    else:
        verdict = "SKIP"

    return {
        "name": ipo.name,
        "board": ipo.board.upper(),
        "lot_cost": round(lot_cost, 2),
        "estimated_listing_price": round(estimated_listing_price, 2),
        "expected_gain_pct": round(expected_gain_pct, 2),
        "score": f"{score}/5",
        "verdict": verdict,
        "reasons": reasons,
    }


if __name__ == "__main__":
    sample = IPOMetrics(
        name="Example Mainboard IPO",
        board="mainboard",
        issue_price=250.0,
        gmp=45.0,
        qib_subscription=18.5,
        nii_subscription=24.2,
        retail_subscription=9.4,
        lot_size=60,
    )
    result = evaluate_ipo(sample)
    for k, v in result.items():
        print(f"{k}: {v}")
