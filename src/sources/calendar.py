import re
from typing import Any, Dict, List

from bs4 import BeautifulSoup

from src.sources.common import fetch_url_text
from src.utils import clean_ipo_display_name, parse_cr_number, parse_inr_number

CALENDAR_SOURCES = [
    "https://www.chittorgarh.com/report/ipo-in-india-list-main-board-sme/82/",
    "https://www.investorgain.com/report/live-ipo-gmp/331/",
    "https://ipowatch.in/upcoming-ipo-list/",
    "https://www.ipocentral.in/upcoming-ipos/",
]


def parse_calendar_html(html: str, source_url: str = "") -> List[Dict[str, Any]]:
    """
    Parse current/upcoming IPO calendar table rows for automatic discovery.
    Extracts name, is_sme, open_date, close_date, listing_date, price_band,
    cutoff_price, shares, issue_size_cr, and registrar when present.
    """
    if not html or "<table" not in html.lower():
        return []

    soup = BeautifulSoup(html, "html.parser")
    rows: List[Dict[str, Any]] = []

    for table in soup.find_all("table"):
        headers = [th.get_text(" ", strip=True).lower() for th in table.find_all("th")]
        if not headers:
            first_tr = table.find("tr")
            if first_tr:
                headers = [c.get_text(" ", strip=True).lower() for c in first_tr.find_all(["th", "td"])]
        blob = " ".join(headers)
        if not ("open" in blob and "close" in blob):
            continue

        def _col(keywords: List[str]) -> int:
            for idx, h in enumerate(headers):
                if any(kw in h for kw in keywords):
                    return idx
            return -1

        col_name = _col(["issuer", "company", "ipo name", "name"])
        col_open = _col(["open"])
        col_close = _col(["close"])
        col_allot = _col(["boa", "allot"])
        col_list = _col(["listing"])
        col_price = _col(["price", "band"])
        col_lot = _col(["lot"])
        col_size = _col(["issue size", "size", "cr"])
        col_exchange = _col(["exchange", "type", "board"])
        col_reg = _col(["registrar"])
        col_sub = _col(["sub"])
        if col_name < 0:
            col_name = 0

        for tr in table.find_all("tr")[1:]:
            cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(cells) <= max(col_name, col_open, col_close):
                continue
            raw_name = cells[col_name].strip()
            if not raw_name or raw_name.lower() in ("company", "ipo", "issuer company"):
                continue

            cleaned_name = clean_ipo_display_name(raw_name)
            if not cleaned_name:
                continue

            exchange_txt = cells[col_exchange].lower() if 0 <= col_exchange < len(cells) else ""
            raw_lower = raw_name.lower()
            is_sme = ("sme" in raw_lower) or ("sme" in exchange_txt)

            price_band = cells[col_price].strip() if 0 <= col_price < len(cells) else ""
            cutoff_price = ""
            if price_band:
                nums = re.findall(r"\d+(?:\.\d+)?", price_band.replace(",", ""))
                if nums:
                    cutoff_price = f"₹{nums[-1]}"

            shares = parse_inr_number(cells[col_lot]) if 0 <= col_lot < len(cells) else 0
            size_cr = parse_cr_number(cells[col_size]) if 0 <= col_size < len(cells) else 0.0
            close_date = cells[col_close].strip() if 0 <= col_close < len(cells) else ""
            open_date = cells[col_open].strip() if 0 <= col_open < len(cells) else ""
            allotment_date = cells[col_allot].strip() if 0 <= col_allot < len(cells) else ""
            listing_date = cells[col_list].strip() if 0 <= col_list < len(cells) else ""
            registrar = cells[col_reg].strip() if 0 <= col_reg < len(cells) else ""
            sub_total = cells[col_sub].strip() if 0 <= col_sub < len(cells) else ""

            rows.append({
                "name": cleaned_name,
                "is_sme": is_sme,
                "open_date": open_date,
                "close_date": close_date,
                "allotment_date": allotment_date,
                "listing_date": listing_date,
                "price_band": price_band,
                "cutoff_price": cutoff_price,
                "shares": shares,
                "issue_size_cr": size_cr,
                "registrar": registrar,
                "sub_total": sub_total,
                "source_url": source_url,
            })

        if rows:
            break

    return rows


def fetch_upcoming_calendar(timeout: int = 8, retries: int = 1) -> Dict[str, Any]:
    """Fetch upcoming/current IPO calendar rows with per-source health tracking."""
    source_results: List[Dict[str, Any]] = []
    for src in CALENDAR_SOURCES:
        html, err = fetch_url_text(src, timeout=timeout, retries=retries)
        if html is None:
            source_results.append({"url": src, "status": "failed", "count": 0, "error": err})
            continue
        parsed = parse_calendar_html(html, source_url=src)
        if parsed:
            source_results.append({"url": src, "status": "ok", "count": len(parsed), "error": None})
            return {"status": "ok", "source_url": src, "ipos": parsed, "sources": source_results}
        source_results.append({"url": src, "status": "partial", "count": 0, "error": "No parseable calendar table"})

    overall = "partial" if any(s["status"] == "partial" for s in source_results) else "failed"
    return {"status": overall, "source_url": CALENDAR_SOURCES[0], "ipos": [], "sources": source_results}
