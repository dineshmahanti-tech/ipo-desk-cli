import re


def parse_inr_number(text: str) -> int:
    """Extract digits from a string (e.g., '₹14,946' -> 14946)."""
    digits = re.sub(r"[^\d]", "", str(text or ""))
    return int(digits) if digits else 0


def parse_cr_number(text: str) -> float:
    """Extract float from '₹435 Cr' or '150.5'."""
    match = re.search(r"(\d+(?:\.\d+)?)", str(text or "").replace(",", ""))
    return float(match.group(1)) if match else 0.0


def parse_gmp_pct(gmp_text: str) -> float:
    """Extract percentage from '₹2 (+1.9%)' -> 1.9."""
    match = re.search(r"\(([+-]?\d+(?:\.\d+)?)%\)", str(gmp_text or ""))
    return float(match.group(1)) if match else 0.0


def parse_gmp_amount(gmp_text: str) -> float:
    """Extract rupee GMP amount from '₹45 (+28.1%)' or '₹-10 (-5.0%)' -> 45.0 / -10.0."""
    match = re.search(r"₹\s*([+-]?\d+(?:,\d+)*(?:\.\d+)?)", str(gmp_text or ""))
    if not match:
        return 0.0
    return float(match.group(1).replace(",", ""))


def parse_multiplier(text: str) -> float:
    """Extract subscription multiplier from '28.5x' or '1,234.5' -> 28.5 / 1234.5."""
    cleaned = str(text or "").replace(",", "").strip()
    if cleaned in ("", "-", "--", "N/A", "NA"):
        return 0.0
    match = re.search(r"(\d+(?:\.\d+)?)", cleaned)
    return float(match.group(1)) if match else 0.0


def clean_ipo_display_name(name: str) -> str:
    """Strip exchange/scraper artifacts like '[email protected]', 'NSE BSE', 'CT', 'IPO'."""
    s = str(name or "")
    s = re.sub(r"\[email[^\]]*\]", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\(\s*[+-]?\d+(?:\.\d+)?%\s*\)", " ", s)
    s = re.sub(r"\b(IPO|NSE|BSE|SME|CT|MAINBOARD)\b", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"\s+", " ", s).strip(" -–|,.")
    return s


def normalize_ipo_name(name: str) -> str:
    """Normalize an IPO name for fuzzy deduplication/matching across feeds."""
    s = clean_ipo_display_name(name).lower()
    s = re.sub(r"\b(ltd|limited|india|pvt|private|ncd|reit|invit)\b", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())
