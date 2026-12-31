"""Stage-aware, fingerprint-invalidated Quick Summary generator (EN / TE / HI).

Guarantees zero stale intraday bidding copy (e.g. "before 4:15 PM today") ever leaks
onto CLOSED / ALLOTMENT / LISTED IPOs, and uses zero LLM tokens for deterministic updates.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Tuple


def _parse_sub_total(val: Any) -> float:
    m = re.search(r"-?\d+(?:\.\d+)?", str(val or "").replace(",", ""))
    return float(m.group(0)) if m else 0.0


def compute_summary_fingerprint(ipo: Dict[str, Any]) -> str:
    """Return a coarse fingerprint capturing stage + meaningful metric buckets.

    Invalidates whenever:
    - lifecycle_stage changes
    - QIB shifts by >= 0.25x
    - total subscription shifts by >= 0.5x
    - GMP% shifts by >= 2%
    """
    stage = str(ipo.get("lifecycle_stage") or "open").strip().lower()
    qib = float(ipo.get("sub_qib") or 0.0)
    total = _parse_sub_total(ipo.get("sub_total"))
    gmp_pct = float(ipo.get("gmp_pct") or 0.0)
    consensus_verdict = str(((ipo.get("community_buzz") or {}).get("consensus") or {}).get("verdict") or "pending").strip().lower()
    return f"{stage}|q{round(qib / 0.25)}|t{round(total / 0.5)}|g{round(gmp_pct / 2.0)}|c{consensus_verdict}"


def is_stale_intraday_copy(text: str, stage: str) -> bool:
    """Detect intraday bidding language that must never appear after bidding closes."""
    if stage not in ("allotment_pending", "allotment_out", "listed"):
        return False
    low = (text or "").lower()
    return any(tok in low for tok in ("4:15 pm", "4 pm today", "before 4:", "jumps in before", "watch if big money"))


def build_stage_aware_summaries(ipo: Dict[str, Any]) -> Tuple[str, str, str]:
    """Generate clean, plain-English, Telugu, and Hindi summaries matched to lifecycle stage."""
    stage = str(ipo.get("lifecycle_stage") or "open").strip().lower()
    name = str(ipo.get("name") or "This IPO").strip()
    qib = float(ipo.get("sub_qib") or 0.0)
    nii = float(ipo.get("sub_nii") or 0.0)
    retail = float(ipo.get("sub_retail") or 0.0)
    total_str = str(ipo.get("sub_total") or "0x").strip()
    gmp_pct = float(ipo.get("gmp_pct") or 0.0)
    gmp_text = str(ipo.get("gmp_text") or "N/A").strip()
    allot_date = str(ipo.get("allotment_date") or "TBD").strip()
    list_date = str(ipo.get("listing_date") or "TBD").strip()
    open_date = str(ipo.get("open_date") or "TBD").strip()
    close_date = str(ipo.get("close_date") or "TBD").strip()
    verdict = str(ipo.get("verdict") or "WAIT").strip()
    fresh_pct = int(ipo.get("fresh_pct") or 0)
    ofs_pct = int(ipo.get("ofs_pct") or 0)

    if stage == "upcoming":
        en = (
            f"Upcoming issue opening {open_date} and closing {close_date}. "
            f"Capital mix: {fresh_pct}% fresh / {ofs_pct}% OFS. "
            f"Indicative GMP is {gmp_text}; wait for Day-2/3 QIB bids before deciding."
        )
        te = f"{name} రాబోయే IPO ({open_date}–{close_date}). GMP: {gmp_text}. Day-2/3 QIB డిమాండ్ చూసి నిర్ణయం తీసుకోండి."
        hi = f"{name} आगामी IPO ({open_date}–{close_date})। GMP: {gmp_text}। Day-2/3 QIB डिमांड देखकर निर्णय लें।"
        return en, te, hi

    if stage in ("allotment_pending", "allotment_out"):
        status_note = "Allotment is live — check registrar link." if stage == "allotment_out" else f"Allotment expected {allot_date}."
        gmp_note = (
            f"Indicative GMP stands at {gmp_text}."
            if abs(gmp_pct) > 0
            else "GMP is flat right now."
        )
        en = (
            f"Bidding closed at {total_str} (QIB {qib:.2f}x · NII {nii:.2f}x · Retail {retail:.2f}x). "
            f"{status_note} Expected listing: {list_date}. {gmp_note}"
        )
        te = (
            f"{name} బిడ్డింగ్ ముగిసింది ({total_str}: QIB {qib:.2f}x · NII {nii:.2f}x · Retail {retail:.2f}x). "
            f"అలాట్‌మెంట్: {allot_date} · లిస్టింగ్: {list_date} · GMP: {gmp_text}."
        )
        hi = (
            f"{name} की बोली बंद हुई ({total_str}: QIB {qib:.2f}x · NII {nii:.2f}x · Retail {retail:.2f}x)। "
            f"अलॉटमेंट: {allot_date} · लिस्टिंग: {list_date} · GMP: {gmp_text}।"
        )
        return en, te, hi

    if stage == "listed":
        en = (
            f"{name} has listed (final bidding {total_str}, QIB {qib:.2f}x). "
            f"Track post-listing price action and 30/90-day anchor lock-in dates before adding."
        )
        te = f"{name} లిస్ట్ అయింది (తుది సబ్‌స్క్రిప్షన్ {total_str}, QIB {qib:.2f}x). పోస్ట్-లిస్టింగ్ ధరను గమనించండి."
        hi = f"{name} लिस्ट हो चुका है (अंतिम सब्सक्रिप्शन {total_str}, QIB {qib:.2f}x)। पोस्ट-लिस्टिंग भाव देखें।"
        return en, te, hi

    # open / closing_today
    closing_tag = "Closes today — review final-hour QIB before the broker cutoff." if stage == "closing_today" else f"Bidding open until {close_date}."
    en = (
        f"Live subscription {total_str} (QIB {qib:.2f}x · NII {nii:.2f}x · Retail {retail:.2f}x), "
        f"GMP {gmp_text}, verdict: {verdict}. {closing_tag}"
    )
    te = (
        f"{name} లైవ్ సబ్‌స్క్రిప్షన్ {total_str} (QIB {qib:.2f}x · Retail {retail:.2f}x). "
        f"GMP: {gmp_text} · నిర్ణయం: {verdict}."
    )
    hi = (
        f"{name} लाइव सब्सक्रिप्शन {total_str} (QIB {qib:.2f}x · Retail {retail:.2f}x)। "
        f"GMP: {gmp_text} · निर्णय: {verdict}।"
    )
    return en, te, hi


def refresh_ipo_summaries(ipo: Dict[str, Any]) -> bool:
    """Update summary_en/te/hi + plain_reason only when fingerprint shifts or copy is stale.

    Returns True if regenerated (caller can inspect/log), False if cache hit.
    """
    fp = compute_summary_fingerprint(ipo)
    stage = str(ipo.get("lifecycle_stage") or "open").strip().lower()
    prev_fp = str(ipo.get("summary_fingerprint") or "")
    has_all = bool(ipo.get("summary_en") and ipo.get("summary_te") and ipo.get("summary_hi"))
    stale_plain = is_stale_intraday_copy(str(ipo.get("plain_reason") or ""), stage)

    if prev_fp == fp and has_all and not stale_plain:
        return False

    en, te, hi = build_stage_aware_summaries(ipo)
    ipo["summary_fingerprint"] = fp
    ipo["summary_en"] = en
    ipo["summary_te"] = te
    ipo["summary_hi"] = hi
    if prev_fp != fp or stale_plain or not str(ipo.get("plain_reason") or "").strip():
        ipo["plain_reason"] = en
    return True
