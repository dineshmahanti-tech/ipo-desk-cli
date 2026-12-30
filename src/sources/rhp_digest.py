from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

IST = timezone(timedelta(hours=5, minutes=30))


def needs_rhp_digest(ipo: Dict[str, Any]) -> bool:
    """Return True if this IPO does not yet have a cached one-time RHP/business digest."""
    digest = ipo.get("rhp_digest")
    return not (isinstance(digest, dict) and digest.get("business_summary"))


def build_rhp_digest(ipo: Dict[str, Any], now_ist: datetime | None = None) -> Dict[str, Any]:
    """
    Build a concise, cached one-time business & RHP digest from verified IPO metadata
    and filtered sentiment headlines (zero ongoing API cost once cached).
    """
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    name = str(ipo.get("name") or "IPO")
    sector = str(ipo.get("sector") or ("SME" if ipo.get("is_sme") else "Mainboard"))
    fresh_pct = int(ipo.get("fresh_pct") or 0)
    ofs_pct = int(ipo.get("ofs_pct") or 0)
    size_cr = float(ipo.get("issue_size_cr") or 0.0)
    is_sme = bool(ipo.get("is_sme", False))

    business_summary = f"{name} is a {'SME' if is_sme else 'Mainboard'} issuer operating in {sector}."
    if fresh_pct >= 90:
        proceeds_use = f"Primary fresh issue ({fresh_pct}% fresh): capital goes toward company growth/operations rather than promoter exit."
    elif ofs_pct >= 90:
        proceeds_use = f"Offer for sale ({ofs_pct}% OFS): proceeds go to existing shareholders, not into company balance sheet."
    else:
        proceeds_use = f"Mixed structure: {fresh_pct}% fresh capital for the business and {ofs_pct}% OFS shareholder exit."

    risks: List[str] = []
    if ofs_pct >= 80:
        risks.append(f"High OFS exit ({ofs_pct}%) reduces fresh growth capital.")
    if not is_sme and 0 < size_cr < 250.0:
        risks.append(f"Small Mainboard size (₹{size_cr:.2f} Cr < ₹250 Cr) triggers a 5% Day-1 circuit cap.")
    if is_sme:
        risks.append("SME issue carries thinner liquidity and higher minimum ticket size.")
    for c in (ipo.get("cons") or [])[:2]:
        if c not in risks:
            risks.append(str(c))

    return {
        "business_summary": business_summary,
        "proceeds_use": proceeds_use,
        "key_risks": risks[:3],
        "updated_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
    }
