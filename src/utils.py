import re

def parse_inr_number(text: str) -> int:
    """Extract digits from a string (e.g., '₹14,946' -> 14946)."""
    digits = re.sub(r"[^\d]", "", text or "")
    return int(digits) if digits else 0

def parse_cr_number(text: str) -> float:
    """Extract float from '₹435 Cr' or '150.5'."""
    match = re.search(r"(\d+(?:\.\d+)?)", text or "")
    return float(match.group(1)) if match else 0.0

def parse_gmp_pct(gmp_text: str) -> float:
    """Extract percentage from '₹2 (+1.9%)' -> 1.9."""
    match = re.search(r"\(([+-]?\d+(?:\.\d+)?)%\)", gmp_text or "")
    return float(match.group(1)) if match else 0.0
