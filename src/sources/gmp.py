import re
import statistics
from typing import Any, Dict, List

from bs4 import BeautifulSoup

from concurrent.futures import ThreadPoolExecutor

from src.sources.browser import fetch_rendered_html
from src.sources.common import fetch_url_text, load_source_urls
from src.utils import normalize_ipo_name, parse_cr_number, parse_gmp_amount, parse_gmp_pct

GMP_SOURCES = [
    "https://www.investorgain.com/report/live-ipo-gmp/331/",
    "https://ipowatch.in/ipo-grey-market-premium-latest-ipo-gmp/",
    "https://ipoji.com/ipo-gmp",
]


def _extract_signed_amount(cell_text: str) -> float:
    txt = str(cell_text or "").replace(",", "").strip()
    if txt in ("", "-", "--", "N/A", "NA", "TBA"):
        return 0.0
    if "₹" in txt:
        return parse_gmp_amount(txt)
    match = re.search(r"([+-]?\d+(?:\.\d+)?)", txt)
    return float(match.group(1)) if match else 0.0


def parse_gmp_html(html: str, source_url: str = "") -> List[Dict[str, Any]]:
    """
    Parse live IPO GMP tables from InvestorGain / IPOWatch HTML.
    Returns normalized list of dicts: name, gmp_amount, gmp_pct, price_high, source_url.
    """
    if not html:
        return []

    results: List[Dict[str, Any]] = []
    soup = BeautifulSoup(html, "html.parser") if "<table" in html.lower() else None

    for table in (soup.find_all("table") if soup else []):
        headers = [th.get_text(" ", strip=True).lower() for th in table.find_all("th")]
        if not headers:
            first_tr = table.find("tr")
            if first_tr:
                headers = [c.get_text(" ", strip=True).lower() for c in first_tr.find_all(["th", "td"])]
        blob = " ".join(headers)
        if "gmp" not in blob:
            continue

        def _col(keywords: List[str]) -> int:
            for idx, h in enumerate(headers):
                if any(kw in h for kw in keywords):
                    return idx
            return -1

        col_name = _col(["name", "ipo", "company"])
        col_gmp = _col(["gmp"])
        col_price = _col(["price", "band"])
        if col_name < 0:
            col_name = 0
        if col_gmp < 0:
            continue

        for tr in table.find_all("tr")[1:]:
            cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(cells) <= max(col_name, col_gmp):
                continue
            raw_name = cells[col_name].strip()
            if not raw_name or raw_name.lower() in ("ipo", "name", "company"):
                continue

            gmp_raw = cells[col_gmp]
            gmp_amt = _extract_signed_amount(gmp_raw)
            gmp_pct = parse_gmp_pct(gmp_raw)
            if gmp_pct == 0.0 and "%" in gmp_raw:
                m_pct = re.search(r"([+-]?\d+(?:\.\d+)?)\s*%", gmp_raw)
                if m_pct:
                    gmp_pct = float(m_pct.group(1))

            price_high = 0.0
            if col_price >= 0 and col_price < len(cells):
                nums = re.findall(r"\d+(?:\.\d+)?", cells[col_price].replace(",", ""))
                if nums:
                    price_high = float(nums[-1])

            if gmp_pct == 0.0 and gmp_amt != 0.0 and price_high > 0:
                gmp_pct = round((gmp_amt / price_high) * 100.0, 2)

            results.append({
                "name": raw_name,
                "gmp_amount": round(gmp_amt, 2),
                "gmp_pct": round(gmp_pct, 2),
                "price_high": round(price_high, 2),
                "source_url": source_url,
            })

        if results:
            break

    # Fallback 1: Next.js RSC escaped JSON chunks (e.g. InvestorGain ~ipo_name / ~gmp_percent_calc)
    if not results and "~ipo_name" in html:
        unesc = html.replace('\\"', '"').replace("\\u003c", "<").replace("\\u003e", ">").replace("\\u0026", "&")
        seen_rsc = set()
        for m in re.finditer(r'\{[^{}]*"~ipo_name"\s*:\s*"([^"]{2,90})"[^{}]*\}', unesc):
            chunk = m.group(0)
            nm = m.group(1).strip()
            nm_key = nm.lower()
            if nm_key in seen_rsc:
                continue
            status_m = re.search(r'"~ipo_status1"\s*:\s*"([^"]*)"', chunk)
            if status_m and status_m.group(1).upper() in ("W", "WITHDRAWN", "CANCELED", "CANCELLED"):
                continue
            pct_m = re.search(r'"~gmp_percent_calc"\s*:\s*"?([+-]?\d+(?:\.\d+)?)"?', chunk)
            price_m = re.search(r'"Price\s*\([^)]*\)"\s*:\s*"?(\d+(?:\.\d+)?)"?', chunk)
            gmp_m = re.search(r'"GMP"\s*:\s*"([^"]*)"', chunk)
            price_high = float(price_m.group(1)) if price_m else 0.0
            gmp_pct = float(pct_m.group(1)) if pct_m else 0.0
            gmp_amt = 0.0
            if gmp_m:
                raw_gmp_html = gmp_m.group(1)
                plain_gmp = BeautifulSoup(raw_gmp_html, "html.parser").get_text(" ", strip=True)
                gmp_amt = _extract_signed_amount(plain_gmp)
            elif price_high > 0 and gmp_pct != 0.0:
                gmp_amt = round((price_high * gmp_pct) / 100.0, 2)
            seen_rsc.add(nm_key)
            results.append({
                "name": nm,
                "gmp_amount": round(gmp_amt, 2),
                "gmp_pct": round(gmp_pct, 2),
                "price_high": round(price_high, 2),
                "source_url": source_url,
            })

    # Fallback 2: extract inline JSON/JS GMP fields (unescaped)
    if not results:
        for m in re.finditer(
            r'"(?:company_name|name|ipo_name)"\s*:\s*"([^"]{3,80})"[^}]{0,300}?"gmp"\s*:\s*"?([+-]?\d+(?:\.\d+)?)"?',
            html,
            flags=re.IGNORECASE,
        ):
            nm = m.group(1).strip()
            amt = float(m.group(2))
            results.append({
                "name": nm,
                "gmp_amount": round(amt, 2),
                "gmp_pct": 0.0,
                "price_high": 0.0,
                "source_url": source_url,
            })

    return results


def reconcile_gmp_quotes(quotes: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Reconcile GMP quotes from one or more sources per normalized IPO name.
    Computes median, min, max, source count, and flags divergence > 15% relative spread.
    """
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for q in quotes:
        key = normalize_ipo_name(q.get("name", ""))
        if not key:
            continue
        grouped.setdefault(key, []).append(q)

    reconciled: Dict[str, Dict[str, Any]] = {}
    for key, items in grouped.items():
        amts = [float(i.get("gmp_amount", 0.0)) for i in items]
        pcts = [float(i.get("gmp_pct", 0.0)) for i in items]
        med_amt = round(float(statistics.median(amts)), 2)
        med_pct = round(float(statistics.median(pcts)), 2)
        min_amt, max_amt = min(amts), max(amts)
        sources = list(dict.fromkeys(i.get("source_url", "") for i in items if i.get("source_url")))

        spread_warning = ""
        if len(amts) >= 2 and max(abs(min_amt), abs(max_amt)) > 0:
            rel_spread = abs(max_amt - min_amt) / max(1.0, abs(med_amt) or max(abs(min_amt), abs(max_amt)))
            if rel_spread > 0.15:
                spread_warning = (
                    f"GMP varies across {len(amts)} sources: ₹{min_amt:g} to ₹{max_amt:g} "
                    f"(median ₹{med_amt:g})."
                )

        reconciled[key] = {
            "name": items[0].get("name", ""),
            "gmp_amount": med_amt,
            "gmp_pct": med_pct,
            "gmp_min": min_amt,
            "gmp_max": max_amt,
            "gmp_source_count": len(items),
            "gmp_sources": sources,
            "gmp_spread_warning": spread_warning,
            "gmp_text": f"₹{med_amt:g} ({med_pct:+.1f}%)" if med_amt != 0 or med_pct != 0 else "₹0 (0.0%)",
        }

    return reconciled


def fetch_live_gmp(timeout: int = 8, retries: int = 1, use_browser_fallback: bool = True) -> Dict[str, Any]:
    """Fetch and reconcile GMP quotes concurrently from configured public sources."""
    sources = load_source_urls("gmp", GMP_SOURCES)
    all_quotes: List[Dict[str, Any]] = []
    source_results: List[Dict[str, Any]] = []

    def _fetch_one(idx: int, src: str):
        html, err = fetch_url_text(src, timeout=timeout, retries=retries)
        parsed = parse_gmp_html(html, source_url=src) if html else []
        if not parsed and use_browser_fallback and idx < 2:
            rendered, b_err = fetch_rendered_html(src)
            if rendered:
                parsed = parse_gmp_html(rendered, source_url=src)
            elif b_err and b_err != "playwright_not_installed":
                err = f"{err or 'no table'} | playwright: {b_err}"
        return html, err, parsed

    with ThreadPoolExecutor(max_workers=max(1, min(4, len(sources)))) as pool:
        futures = [pool.submit(_fetch_one, idx, src) for idx, src in enumerate(sources)]
        for src, fut in zip(sources, futures):
            html, err, parsed = fut.result()
            if parsed:
                all_quotes.extend(parsed)
                source_results.append({"url": src, "status": "ok", "count": len(parsed), "error": None})
            else:
                status = "partial" if html is not None else "failed"
                source_results.append({"url": src, "status": status, "count": 0, "error": err or "No parseable GMP table"})

    reconciled = reconcile_gmp_quotes(all_quotes)
    if reconciled:
        overall = "ok"
    elif any(s["status"] == "partial" for s in source_results):
        overall = "partial"
    else:
        overall = "failed"

    return {
        "status": overall,
        "gmp_map": reconciled,
        "sources": source_results,
    }
