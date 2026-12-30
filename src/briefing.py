from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

IST = timezone(timedelta(hours=5, minutes=30))


def classify_briefing_phase(now_ist: Optional[datetime] = None) -> str:
    """Return 'morning' | 'midday' | 'closing_call' | 'post_market' in IST."""
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    minutes = now.hour * 60 + now.minute
    if minutes < 11 * 60:
        return "morning"
    if minutes < 15 * 60 + 30:
        return "midday"
    if minutes < 17 * 60:
        return "closing_call"
    return "post_market"


def generate_briefing(data: Dict[str, Any], now_ist: Optional[datetime] = None) -> Dict[str, Any]:
    """Build a crisp daily IPO briefing payload from verified dashboard data."""
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    phase = classify_briefing_phase(now)
    ipos = data.get("ipos") or []
    summary = data.get("summary") or {}
    closing = [i["name"] for i in ipos if i.get("lifecycle_stage") == "closing_today"]
    open_names = [i["name"] for i in ipos if i.get("lifecycle_stage") in ("open", "closing_today")]
    top_ev_name = summary.get("top_ev_name") or ""
    top_ev_val = float(summary.get("top_ev_value") or 0.0)
    mood = data.get("market_mood") or "MIXED"

    phase_titles = {
        "morning": "Morning IPO Briefing",
        "midday": "Midday IPO Check",
        "closing_call": "Final Closing Call (4:15 PM Cutoff)",
        "post_market": "Post-Market IPO Wrap",
    }
    headline = phase_titles[phase]

    bullets: List[str] = [f"Market mood: {mood}."]
    if open_names:
        bullets.append(f"{len(open_names)} active IPO(s): {', '.join(open_names[:4])}.")
    else:
        bullets.append("No active Mainboard/SME IPOs currently open for bidding.")
    if closing:
        if phase == "closing_call":
            bullets.append(f"Closing today ({', '.join(closing)}): broker apply cutoff ~4:15 PM IST; approve UPI mandate by 5:00 PM.")
        else:
            bullets.append(f"Closing today: {', '.join(closing)}.")
    if top_ev_name and top_ev_val > 0:
        bullets.append(f"Top EV pick: {top_ev_name} (~₹{top_ev_val:,.0f} EV/PAN).")
    elif open_names:
        bullets.append("No active IPO currently offers a positive EV buffer — be selective.")
    if summary.get("ai_top_pick"):
        bullets.append(f"AI Desk top pick: {summary['ai_top_pick']}.")

    return {
        "date_ist": now.strftime("%Y-%m-%d"),
        "phase": phase,
        "headline": headline,
        "market_mood": mood,
        "open_count": len(open_names),
        "closing_today": closing,
        "top_ev_name": top_ev_name,
        "bullets": bullets,
        "generated_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
    }
