from dataclasses import dataclass, field
from typing import Dict, Any, List


@dataclass
class IPOMetrics:
    name: str
    board: str = "mainboard"  # "mainboard" or "sme"
    issue_price: float = 0.0
    gmp: float = 0.0
    gmp_pct: float = 0.0
    qib_subscription: float = 0.0
    nii_subscription: float = 0.0
    retail_subscription: float = 0.0
    lot_size: int = 1
    ofs_pct: int = 0
    issue_size_cr: float = 100.0
    sentiment_mood: str = "Neutral"


def evaluate_ipo(ipo: IPOMetrics, min_expected_gain_pct: float = 10.0) -> dict:
    """Calculate multi-factor score out of 5, listing price, expected gain, and detailed breakdown."""
    if ipo.issue_price <= 0 and ipo.gmp <= 0:
        # Default or fallback evaluation
        return {
            "name": ipo.name,
            "board": ipo.board.upper(),
            "lot_cost": 0.0,
            "estimated_listing_price": 0.0,
            "expected_gain_pct": ipo.gmp_pct,
            "score": "3/5",
            "score_num": 3,
            "verdict": "WATCH TILL 4 PM",
            "reasons": ["Awaiting live GMP & subscription feed"],
            "breakdown": {"gmp": 1, "qib": 1, "nii": 1, "retail": 1, "sentiment": 1}
        }

    issue_price = ipo.issue_price if ipo.issue_price > 0 else 100.0
    gmp_pct = ipo.gmp_pct if ipo.gmp_pct != 0.0 else ((ipo.gmp / issue_price) * 100 if issue_price > 0 else 0.0)
    estimated_listing_price = issue_price + (ipo.gmp if ipo.gmp > 0 else (issue_price * gmp_pct / 100))
    lot_cost = issue_price * ipo.lot_size

    # Multi-factor scoring breakdown (0 to 1 each, total max 5)
    gmp_score = 1 if gmp_pct >= 25 else (0.5 if gmp_pct >= 10 else 0)
    qib_score = 1 if ipo.qib_subscription >= 10 else (0.5 if ipo.qib_subscription >= 2 else 0)
    nii_score = 1 if ipo.nii_subscription >= 10 else (0.5 if ipo.nii_subscription >= 3 else 0)
    retail_score = 1 if (0.5 <= ipo.retail_subscription <= 10) else (0.5 if ipo.retail_subscription > 0 else 0)
    
    # Sentiment & OFS quality score
    sentiment_score = 1 if ipo.sentiment_mood in ["Bullish", "Positive"] else (0.5 if ipo.sentiment_mood == "Mixed" else 0)
    if ipo.ofs_pct >= 80 and gmp_pct < 15:
        sentiment_score = max(0, sentiment_score - 0.5)

    total_score_raw = gmp_score + qib_score + nii_score + retail_score + sentiment_score
    score_num = max(1, min(5, round(total_score_raw)))

    reasons = []
    if gmp_pct >= 15:
        reasons.append(f"Healthy GMP implies +{gmp_pct:.1f}% gain")
    else:
        reasons.append(f"Low GMP (+{gmp_pct:.1f}%) warrants caution")

    if ipo.qib_subscription >= 5:
        reasons.append(f"Strong institutional QIB demand ({ipo.qib_subscription:.1f}x)")
    else:
        reasons.append(f"Quiet QIB bidding ({ipo.qib_subscription:.1f}x)")

    if ipo.ofs_pct >= 80:
        reasons.append(f"High Offer For Sale ({ipo.ofs_pct}% OFS)")

    if score_num >= 4:
        verdict = "STRONG APPLY"
    elif score_num == 3:
        verdict = "WATCH TILL 4 PM"
    else:
        verdict = "WAIT / SKIP"

    return {
        "name": ipo.name,
        "board": ipo.board.upper(),
        "lot_cost": round(lot_cost, 2),
        "estimated_listing_price": round(estimated_listing_price, 2),
        "expected_gain_pct": round(gmp_pct, 2),
        "score": f"{score_num}/5",
        "score_num": score_num,
        "verdict": verdict,
        "reasons": reasons,
        "breakdown": {
            "gmp": gmp_score,
            "qib": qib_score,
            "nii": nii_score,
            "retail": retail_score,
            "sentiment": sentiment_score
        }
    }


if __name__ == "__main__":
    sample = IPOMetrics(
        name="Example Mainboard IPO",
        board="mainboard",
        issue_price=250.0,
        gmp=45.0,
        gmp_pct=18.0,
        qib_subscription=18.5,
        nii_subscription=24.2,
        retail_subscription=9.4,
        lot_size=60,
    )
    result = evaluate_ipo(sample)
    for k, v in result.items():
        print(f"{k}: {v}")
