from typing import Any, Dict, List

from bs4 import BeautifulSoup

from src.sources.browser import fetch_rendered_html
from src.sources.common import fetch_url_text
from src.utils import parse_cr_number, parse_multiplier

SUBSCRIPTION_SOURCES = [
    "https://www.chittorgarh.com/report/ipo-subscription-status-live-bidding-data-bse-nse/21/",
    "https://www.chittorgarh.com/report/ipo-subscription-status-live/21/",
    "https://www.investorgain.com/report/ipo-subscription-live/333/",
    "https://ipoji.com/ipo-subscription-status",
    "https://www.ipocentral.in/ipo-subscription-status/",
]


def parse_subscription_html(html: str, source_url: str = "") -> List[Dict[str, Any]]:
    """
    Parse live IPO subscription table rows including optional bNII/sNII/Employee sub-buckets.
    """
    if not html or "<table" not in html.lower():
        return []

    soup = BeautifulSoup(html, "html.parser")
    parsed: List[Dict[str, Any]] = []

    for table in soup.find_all("table"):
        headers = [th.get_text(" ", strip=True).lower() for th in table.find_all("th")]
        if not headers:
            first_tr = table.find("tr")
            if first_tr:
                headers = [c.get_text(" ", strip=True).lower() for c in first_tr.find_all(["th", "td"])]
        header_blob = " ".join(headers)
        if not ("qib" in header_blob and ("nii" in header_blob or "hni" in header_blob) and "retail" in header_blob):
            continue

        def _find_col(keywords: List[str], exclude: List[str] | None = None) -> int:
            ex = exclude or []
            for idx, h in enumerate(headers):
                if any(kw in h for kw in keywords) and not any(e in h for e in ex):
                    return idx
            return -1

        col_name = _find_col(["company", "ipo name", "name"])
        col_qib = _find_col(["qib"])
        col_bnii = _find_col(["bnii", "bhni"])
        col_snii = _find_col(["snii", "shni"])
        col_nii = _find_col(["nii", "hni"], exclude=["bnii", "snii", "bhni", "shni"])
        col_emp = _find_col(["emp"])
        col_retail = _find_col(["retail", "rii"])
        col_retail_apps = _find_col(["application", "apps"])
        col_total = _find_col(["total"])
        col_size = _find_col(["size", "cr"])
        col_close = _find_col(["close"])
        if col_name < 0:
            col_name = 0

        for tr in table.find_all("tr")[1:]:
            cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(cells) <= max(col_name, col_qib, col_nii, col_retail):
                continue
            raw_name = cells[col_name].strip()
            if not raw_name or raw_name.lower() in ("company", "total", "ipo"):
                continue

            row_blob = " ".join(cells).lower()
            is_sme = any(tok in row_blob for tok in ("bse sme", "nse sme", "emerge", "sme"))
            sub_qib = parse_multiplier(cells[col_qib]) if col_qib >= 0 else 0.0
            sub_nii = parse_multiplier(cells[col_nii]) if col_nii >= 0 else 0.0
            sub_bnii = parse_multiplier(cells[col_bnii]) if 0 <= col_bnii < len(cells) else 0.0
            sub_snii = parse_multiplier(cells[col_snii]) if 0 <= col_snii < len(cells) else 0.0
            sub_emp = parse_multiplier(cells[col_emp]) if 0 <= col_emp < len(cells) else 0.0
            sub_retail = parse_multiplier(cells[col_retail]) if col_retail >= 0 else 0.0
            sub_total_num = parse_multiplier(cells[col_total]) if 0 <= col_total < len(cells) else 0.0
            size_cr = parse_cr_number(cells[col_size]) if 0 <= col_size < len(cells) else 0.0
            close_date = cells[col_close] if 0 <= col_close < len(cells) else ""

            row: Dict[str, Any] = {
                "name": raw_name,
                "is_sme": is_sme,
                "sub_qib": round(sub_qib, 2),
                "sub_nii": round(sub_nii, 2),
                "sub_retail": round(sub_retail, 2),
                "sub_total": f"{sub_total_num:.2f}x" if sub_total_num > 0 else "0.00x",
                "issue_size_cr": size_cr,
                "close_date": close_date,
                "source_url": source_url,
            }
            if sub_bnii > 0:
                row["sub_bnii"] = round(sub_bnii, 2)
            if sub_snii > 0:
                row["sub_snii"] = round(sub_snii, 2)
            if sub_emp > 0:
                row["sub_employee"] = round(sub_emp, 2)
            if 0 <= col_retail_apps < len(cells):
                apps_raw = "".join(ch for ch in cells[col_retail_apps] if ch.isdigit())
                if apps_raw and int(apps_raw) > 0:
                    row["retail_applications"] = int(apps_raw)
            parsed.append(row)

        if parsed:
            break

    return parsed


def fetch_live_subscriptions(timeout: int = 8, retries: int = 1, use_browser_fallback: bool = True) -> Dict[str, Any]:
    """
    Fetch subscription tables from primary/fallback sources with per-source status.
    Falls back to headless Playwright rendering if plain HTTP returns 0 parseable rows.
    """
    source_results: List[Dict[str, Any]] = []
    for idx, src in enumerate(SUBSCRIPTION_SOURCES):
        html, err = fetch_url_text(src, timeout=timeout, retries=retries)
        parsed = parse_subscription_html(html, source_url=src) if html else []
        if not parsed and use_browser_fallback and idx < 2:
            rendered, b_err = fetch_rendered_html(src)
            if rendered:
                parsed = parse_subscription_html(rendered, source_url=src)
            elif b_err and b_err != "playwright_not_installed":
                err = f"{err or 'no table'} | playwright: {b_err}"
        if parsed:
            source_results.append({"url": src, "status": "ok", "count": len(parsed), "error": None})
            return {"status": "ok", "source_url": src, "ipos": parsed, "sources": source_results}
        status = "partial" if html is not None else "failed"
        source_results.append({"url": src, "status": status, "count": 0, "error": err or "No parseable subscription table"})

    overall = "partial" if any(s["status"] == "partial" for s in source_results) else "failed"
    return {"status": overall, "source_url": SUBSCRIPTION_SOURCES[0], "ipos": [], "sources": source_results}
