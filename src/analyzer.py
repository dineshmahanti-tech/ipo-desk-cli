from dataclasses import dataclass
from typing import Any, Dict, List, Optional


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


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _build_exit_guidance(board: str, gmp_pct: float, ofs_pct: int, issue_size_cr: float, small_cap_cr: float) -> str:
    if board == "sme":
        if gmp_pct >= 40.0:
            return "SME high-beta: book partial/full on listing spike if volume thins; watch 5% circuit lock."
        return "SME liquidity risk: avoid chasing open; strict stop-loss if allotted and flat/negative."
    if gmp_pct >= 25.0 and ofs_pct < 70:
        return "Strong listing buffer: hold trailing stop below open/VWAP; consider booking 50% on Day-1 spike."
    if gmp_pct >= 12.0:
        return "Moderate buffer: lock listing gains near open if QIB follow-through weakens."
    if issue_size_cr < small_cap_cr:
        return f"Small issue (<₹{int(small_cap_cr)} Cr) with 5% circuit cap: monitor order book closely on Day 1."
    return "Thin/flat listing buffer: prioritize capital protection and exit quickly if below issue price."


def evaluate_ipo(
    ipo: IPOMetrics,
    min_expected_gain_pct: Optional[float] = None,
    rules: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Calculate a continuous multi-factor score (0.0–5.0), verdict, badge color,
    trade-off reasons, breakdown, and listing-day exit guidance.
    """
    s = (rules or {}).get("scoring", {})
    board = (ipo.board or "mainboard").lower()
    is_sme = board == "sme"

    min_qib_strong = float(s.get("sme_min_qib_strong_apply" if is_sme else "min_qib_strong_apply", 20.0 if is_sme else 10.0))
    min_qib_watch = float(s.get("min_qib_watch", 3.0))
    min_gmp_apply = float(
        min_expected_gain_pct
        if min_expected_gain_pct is not None
        else s.get("sme_min_gmp_pct_apply" if is_sme else "min_gmp_pct_apply", 40.0 if is_sme else 15.0)
    )
    min_gmp_watch = float(s.get("sme_min_gmp_pct_watch" if is_sme else "min_gmp_pct_watch", 25.0 if is_sme else 5.0))
    small_cap_cr = float(s.get("small_cap_circuit_cr", 250.0))
    tiny_qib_cr = float(s.get("tiny_qib_bucket_cr", 60.0))
    max_ofs_clean = float(s.get("max_ofs_pct_for_clean", 50.0))

    has_any_signal = any([
        ipo.issue_price > 0,
        ipo.gmp != 0,
        ipo.gmp_pct != 0,
        ipo.qib_subscription > 0,
        ipo.nii_subscription > 0,
        ipo.retail_subscription > 0,
    ])
    if not has_any_signal:
        return {
            "name": ipo.name,
            "board": board.upper(),
            "lot_cost": 0.0,
            "estimated_listing_price": 0.0,
            "expected_gain_pct": 0.0,
            "score": "0.0/5",
            "score_num": 0.0,
            "verdict": "WAIT / NO DATA",
            "badge_color": "amber",
            "reasons": ["Awaiting live GMP & subscription feed"],
            "exit_guidance": "Do not apply until live price band, GMP, and subscription telemetry are available.",
            "breakdown": {"gmp": 0.0, "qib": 0.0, "nii": 0.0, "retail": 0.0, "sentiment": 0.0},
        }

    issue_price = max(0.0, float(ipo.issue_price))
    gmp_pct = float(ipo.gmp_pct)
    if gmp_pct == 0.0 and ipo.gmp != 0.0 and issue_price > 0:
        gmp_pct = (float(ipo.gmp) / issue_price) * 100.0
    gmp_amt = float(ipo.gmp) if ipo.gmp != 0.0 else (issue_price * gmp_pct / 100.0 if issue_price > 0 else 0.0)
    estimated_listing_price = (issue_price + gmp_amt) if issue_price > 0 else 0.0
    lot_cost = issue_price * max(1, int(ipo.lot_size))

    # Continuous factor scores (0.0 to 1.0 each; total 0.0 to 5.0)
    gmp_target = max(1.0, min_gmp_apply * (1.2 if is_sme else 1.65))
    gmp_score = _clamp(gmp_pct / gmp_target) if gmp_pct > 0 else 0.0

    qib_score = _clamp(max(0.0, float(ipo.qib_subscription)) / max(1.0, min_qib_strong))
    is_tiny_qib_bucket = 0 < float(ipo.issue_size_cr or 0.0) <= tiny_qib_cr
    if is_tiny_qib_bucket and ipo.qib_subscription > 0:
        # Dampen tiny-float QIB multiplier distortion on small issues (<= ₹60 Cr)
        qib_score = round(qib_score * 0.7, 2)
    nii_target = 25.0 if is_sme else 15.0
    nii_score = _clamp(max(0.0, float(ipo.nii_subscription)) / nii_target)

    # Retail: healthy demand (1x–10x) scores best; extreme crowding reduces allotment odds slightly
    ret = max(0.0, float(ipo.retail_subscription))
    if ret <= 0:
        retail_score = 0.0
    elif ret <= 10.0:
        retail_score = _clamp(0.35 + (min(ret, 5.0) / 5.0) * 0.65)
    else:
        retail_score = _clamp(1.0 - min((ret - 10.0) / 60.0, 0.45))

    # Sentiment + capital quality (OFS & small-cap circuit)
    mood = (ipo.sentiment_mood or "Neutral").strip().title()
    mood_map = {"Bullish": 0.9, "Positive": 0.9, "Mixed": 0.5, "Neutral": 0.45, "Cautious": 0.15}
    sentiment_score = mood_map.get(mood, 0.45)

    if ipo.ofs_pct >= 100:
        sentiment_score = max(0.0, sentiment_score - 0.35)
    elif ipo.ofs_pct > max_ofs_clean:
        sentiment_score = max(0.0, sentiment_score - 0.15)
    if not is_sme and 0 < ipo.issue_size_cr < small_cap_cr and gmp_pct < min_gmp_apply:
        sentiment_score = max(0.0, sentiment_score - 0.2)
    if gmp_pct < 0:
        sentiment_score = max(0.0, sentiment_score - 0.25)

    breakdown = {
        "gmp": round(gmp_score, 2),
        "qib": round(qib_score, 2),
        "nii": round(nii_score, 2),
        "retail": round(retail_score, 2),
        "sentiment": round(sentiment_score, 2),
    }
    score_num = round(max(0.0, min(5.0, sum(breakdown.values()))), 1)

    reasons: List[str] = []
    if gmp_pct >= min_gmp_apply:
        reasons.append(f"Healthy GMP implies +{gmp_pct:.1f}% listing buffer")
    elif gmp_pct >= min_gmp_watch:
        reasons.append(f"Modest GMP (+{gmp_pct:.1f}%) below {min_gmp_apply:.0f}% apply buffer")
    else:
        reasons.append(f"Low GMP ({gmp_pct:+.1f}%) warrants caution")

    if ipo.qib_subscription >= min_qib_strong:
        reasons.append(f"Strong institutional QIB demand ({ipo.qib_subscription:.2f}x)")
    elif ipo.qib_subscription >= min_qib_watch:
        reasons.append(f"Developing QIB interest ({ipo.qib_subscription:.2f}x)")
    else:
        reasons.append(f"Weak/early QIB bidding ({ipo.qib_subscription:.2f}x)")

    if ipo.ofs_pct >= 100:
        reasons.append("100% OFS — proceeds go to selling shareholders, not company growth")
    elif ipo.ofs_pct > max_ofs_clean:
        reasons.append(f"Elevated OFS mix ({ipo.ofs_pct}% OFS)")

    if not is_sme and 0 < ipo.issue_size_cr < small_cap_cr:
        reasons.append(f"Small issue (₹{ipo.issue_size_cr:.0f} Cr < ₹{small_cap_cr:.0f} Cr): 5% Day-1 circuit risk")
    if is_tiny_qib_bucket and ipo.qib_subscription >= 10.0:
        reasons.append(f"Tiny QIB bucket (₹{ipo.issue_size_cr:.0f} Cr): high multiplier reflects small float, not mega-institution size")
    if gmp_pct < 0:
        reasons.append(f"Negative GMP ({gmp_pct:+.1f}%): implies discount listing risk")

    # Unified verdict aligned with rules.yaml
    if is_sme:
        if gmp_pct < min_gmp_watch:
            verdict, badge_color = "SKIP / SME RISK", "red"
        elif ipo.qib_subscription >= min_qib_strong and gmp_pct >= min_gmp_apply:
            verdict, badge_color = "STRONG APPLY (SME)", "green"
        else:
            verdict, badge_color = "WATCH SME", "amber"
    else:
        if 0 < ipo.issue_size_cr < small_cap_cr and gmp_pct < min_gmp_apply:
            verdict, badge_color = "SKIP / SMALL CAP", "amber"
        elif ipo.ofs_pct >= 100 and gmp_pct < min_gmp_apply:
            verdict, badge_color = "SKIP FOR NOW", "red"
        elif ipo.qib_subscription >= min_qib_strong and gmp_pct >= min_gmp_apply:
            verdict, badge_color = "STRONG APPLY", "green"
        elif ipo.qib_subscription >= min_qib_watch or gmp_pct >= min_gmp_watch:
            verdict, badge_color = "WATCH TILL 4 PM", "amber"
        else:
            verdict, badge_color = "WAIT / SKIP", "amber"

    confidence_parts: List[str] = []
    if ipo.qib_subscription >= min_qib_strong:
        confidence_parts.append("Strong QIB")
    else:
        confidence_parts.append("Low QIB")
    if gmp_pct >= min_gmp_apply:
        confidence_parts.append("healthy GMP")
    elif gmp_pct <= 0:
        confidence_parts.append("flat GMP")
    else:
        confidence_parts.append("thin GMP")
    if not is_sme and 0 < ipo.issue_size_cr < small_cap_cr:
        confidence_parts.append("5% circuit")
    if ipo.ofs_pct >= 100:
        confidence_parts.append("100% OFS")

    return {
        "name": ipo.name,
        "board": board.upper(),
        "lot_cost": round(lot_cost, 2),
        "estimated_listing_price": round(estimated_listing_price, 2),
        "expected_gain_pct": round(gmp_pct, 2),
        "score": f"{score_num:.1f}/5",
        "score_num": score_num,
        "verdict": verdict,
        "badge_color": badge_color,
        "confidence_reason": " + ".join(confidence_parts),
        "reasons": reasons,
        "exit_guidance": _build_exit_guidance(board, gmp_pct, ipo.ofs_pct, ipo.issue_size_cr, small_cap_cr),
        "breakdown": breakdown,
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
