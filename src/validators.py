from datetime import datetime
from typing import Any, Dict, List

from src.utils import parse_cr_number, parse_inr_number


def _parse_price(value: Any) -> float:
    """Parse rupee price preserving decimals (e.g., '₹106.50' -> 106.5)."""
    return parse_cr_number(str(value or ""))


def recompute_lot_cost(ipo: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ensure lot_cost_num and lot_cost mathematically match round(shares * cutoff_price)
    when both values are positive. Mutates and returns the ipo dict.
    """
    shares = int(ipo.get("shares") or 0)
    cutoff = _parse_price(ipo.get("cutoff_price"))
    if shares > 0 and cutoff > 0:
        expected = int(round(shares * cutoff))
        current = int(ipo.get("lot_cost_num") or 0)
        if current != expected:
            ipo["lot_cost_num"] = expected
            ipo["lot_cost"] = f"₹{expected:,}"
    elif not ipo.get("lot_cost_num"):
        ipo["lot_cost_num"] = parse_inr_number(str(ipo.get("lot_cost") or ""))
    return ipo


def validate_ipo_invariants(ipo: Dict[str, Any]) -> List[str]:
    """
    Validate strict financial & schema invariants for a single IPO entry.
    Returns a list of human-readable warning strings (empty if clean).
    """
    warnings: List[str] = []
    name = ipo.get("name", "Unknown IPO")
    is_sme = bool(ipo.get("is_sme", False))
    shares = int(ipo.get("shares") or 0)
    cutoff = _parse_price(ipo.get("cutoff_price"))
    lot_cost = int(ipo.get("lot_cost_num") or 0)
    fresh_pct = int(ipo.get("fresh_pct") or 0)
    ofs_pct = int(ipo.get("ofs_pct") or 0)
    size_cr = float(ipo.get("issue_size_cr") or 0.0)
    max_move = str(ipo.get("max_day1_move") or "")

    # 1. Exact multiplication invariant (allowing ₹1 rounding tolerance)
    if shares > 0 and cutoff > 0 and abs(lot_cost - round(shares * cutoff)) > 1:
        warnings.append(
            f"{name}: lot_cost_num ({lot_cost}) != shares ({shares}) * cutoff ({cutoff})"
        )

    # 2. Board vs. lot ticket sanity check (SEBI norms)
    if not is_sme and lot_cost > 25000:
        warnings.append(
            f"{name}: Mainboard lot cost ₹{lot_cost:,} exceeds typical retail cap (verify board/lot size)"
        )
    if is_sme and 0 < lot_cost < 90000:
        warnings.append(
            f"{name}: SME lot cost ₹{lot_cost:,} is below typical ₹1L+ SME ticket (verify board)"
        )

    # 3. Capital mix invariant
    if (fresh_pct + ofs_pct) != 100:
        warnings.append(f"{name}: fresh_pct ({fresh_pct}) + ofs_pct ({ofs_pct}) != 100")

    # 4. Circuit cap hint on Mainboard small-cap issues (< ₹250 Cr)
    if not is_sme and 0 < size_cr < 250.0 and "5%" not in max_move:
        warnings.append(
            f"{name}: Mainboard issue ₹{size_cr:.2f} Cr (< ₹250 Cr) typically carries a 5% Day-1 circuit"
        )

    # 5. ISO-8601 countdown_target check
    cd_target = ipo.get("countdown_target")
    if cd_target:
        try:
            datetime.fromisoformat(str(cd_target))
        except ValueError:
            warnings.append(f"{name}: invalid countdown_target '{cd_target}'")

    return warnings


def check_subscription_monotonicity(
    prev_sub: float,
    new_sub: float,
    max_drop_pct: float = 15.0,
    is_correction: bool = False,
) -> bool:
    """
    Monotonicity guard: during active bidding, return True (valid) unless
    cumulative subscription drops backward by more than `max_drop_pct` without
    an explicit correction flag.
    """
    if is_correction:
        return True
    prev_val = float(prev_sub or 0.0)
    new_val = float(new_sub or 0.0)
    if prev_val <= 0.0 or new_val <= 0.0:
        return True
    drop_pct = ((prev_val - new_val) / prev_val) * 100.0
    return drop_pct <= max_drop_pct


def detect_row_count_anomaly(
    feed_name: str,
    current_count: int,
    baseline_count: int,
    min_ratio: float = 0.25,
) -> str:
    """
    Return a warning string if `current_count` collapses below `min_ratio`
    of `baseline_count` (rolling anomaly guard), else empty string.
    """
    base = int(baseline_count or 0)
    cur = int(current_count or 0)
    if base <= 0:
        return ""
    if cur < (base * min_ratio):
        pct = round((cur / base) * 100.0, 1)
        return f"{feed_name} anomaly: {cur} rows vs baseline {base} ({pct}%)"
    return ""


_COGNITIVE_VERDICTS = {"STRONG_APPLY", "SPECULATIVE_APPLY", "WAIT_FOR_DATA", "SKIP"}
_COGNITIVE_PROVIDERS = {"gemini", "groq", "openrouter", "cloudflare_ai", "deterministic"}


def validate_cognitive_analysis(obj: Any) -> List[str]:
    """
    Validate a `cognitive_analysis` dict against schemas/cognitive_analysis.schema.json.
    Returns list of error strings (empty if valid).
    """
    errors: List[str] = []
    if not isinstance(obj, dict):
        return ["cognitive_analysis must be an object"]

    allowed_keys = {"bull_thesis", "bear_thesis", "decision_judge", "lessons_applied", "provider_used", "generated_at_ist"}
    extra = set(obj.keys()) - allowed_keys
    if extra:
        errors.append(f"unexpected keys in cognitive_analysis: {sorted(extra)}")

    for arr_key in ("bull_thesis", "bear_thesis"):
        val = obj.get(arr_key)
        if not isinstance(val, list) or not (1 <= len(val) <= 3) or not all(isinstance(x, str) for x in val):
            errors.append(f"{arr_key} must be a list of 1-3 strings")

    judge = obj.get("decision_judge")
    if not isinstance(judge, dict):
        errors.append("decision_judge must be an object")
    else:
        allowed_judge_keys = {
            "verdict",
            "conviction_pct",
            "reasoning_narrative",
            "what_would_change_my_mind",
            "missing_evidence",
        }
        extra_judge = set(judge.keys()) - allowed_judge_keys
        if extra_judge:
            errors.append(f"unexpected keys in decision_judge: {sorted(extra_judge)}")
        if judge.get("verdict") not in _COGNITIVE_VERDICTS:
            errors.append(f"invalid decision_judge.verdict: {judge.get('verdict')}")
        conv = judge.get("conviction_pct")
        if not isinstance(conv, int) or isinstance(conv, bool) or not (0 <= conv <= 100):
            errors.append(f"conviction_pct must be integer 0..100, got {conv!r}")
        for sk in ("reasoning_narrative", "what_would_change_my_mind"):
            if not isinstance(judge.get(sk), str):
                errors.append(f"decision_judge.{sk} must be a string")
        me = judge.get("missing_evidence")
        if not isinstance(me, list) or not all(isinstance(x, str) for x in me):
            errors.append("decision_judge.missing_evidence must be a list of strings")

    if obj.get("provider_used") not in _COGNITIVE_PROVIDERS:
        errors.append(f"invalid provider_used: {obj.get('provider_used')}")
    if not isinstance(obj.get("lessons_applied"), str):
        errors.append("lessons_applied must be a string")
    if not isinstance(obj.get("generated_at_ist"), str):
        errors.append("generated_at_ist must be a string")
    return errors
