import logging
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))


def detect_alert_events(
    ipos: List[Dict[str, Any]],
    sent_alerts: List[str],
    now_ist: Optional[datetime] = None,
) -> List[Dict[str, str]]:
    """
    Detect high-signal, deduplicated alert events across active IPOs:
      - QIB crosses 10x
      - Closing in <= 90 minutes (4:15 PM apply cutoff reminder)
      - GMP drop >= 20%
      - Allotment goes Live
    """
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    today_tag = now.strftime("%Y-%m-%d")
    seen = set(sent_alerts or [])
    events: List[Dict[str, str]] = []

    for ipo in ipos:
        name = str(ipo.get("name") or "").strip()
        if not name:
            continue
        slug = name.lower().replace(" ", "-")

        # 1. QIB crossed 10x
        qib = float(ipo.get("sub_qib") or 0.0)
        key_qib = f"{today_tag}:qib10:{slug}"
        if qib >= 10.0 and key_qib not in seen:
            events.append({
                "key": key_qib,
                "title": f"QIB Surge: {name} ({qib:.2f}x)",
                "message": f"Institutional QIB crossed 10x ({qib:.2f}x). GMP: {ipo.get('gmp_text', 'N/A')} | Verdict: {ipo.get('verdict', '')}",
            })

        # 2. Closing in <= 90 minutes
        cd_iso = ipo.get("countdown_target")
        if cd_iso:
            try:
                close_dt = datetime.fromisoformat(str(cd_iso))
                if close_dt.tzinfo is None:
                    close_dt = close_dt.replace(tzinfo=IST)
                mins_left = (close_dt - now).total_seconds() / 60.0
                key_close = f"{today_tag}:closing:{slug}"
                if 0 < mins_left <= 90 and key_close not in seen:
                    msg = (
                        "New apply cutoff (~4:15 PM) passed — approve UPI mandate before 5:00 PM IST!"
                        if mins_left <= 45
                        else f"Closes in ~{int(mins_left)} min. Apply before ~4:15 PM IST; approve UPI mandate by 5:00 PM."
                    )
                    events.append({
                        "key": key_close,
                        "title": f"Closing Soon: {name}",
                        "message": msg,
                    })
            except ValueError:
                pass

        # 3. Sharp GMP drop (<= -20%)
        delta_gmp = ipo.get("delta_gmp_pct")
        key_gmp = f"{today_tag}:gmpdrop:{slug}"
        if delta_gmp is not None and float(delta_gmp) <= -20.0 and key_gmp not in seen:
            events.append({
                "key": key_gmp,
                "title": f"GMP Drop Alert: {name} ({delta_gmp:+.1f}%)",
                "message": f"GMP dropped sharply. Current: {ipo.get('gmp_text', 'N/A')} | Score: {ipo.get('score_out_of_5', '')}",
            })

        # 4. Allotment Live
        key_allot = f"{today_tag}:allot:{slug}"
        if ipo.get("allotment_status") == "Live" and key_allot not in seen:
            events.append({
                "key": key_allot,
                "title": f"Allotment Live: {name}",
                "message": f"Check registrar ({ipo.get('registrar') or 'TBD'}): {ipo.get('allotment_url') or 'See AllotHub'}",
            })

    return events


def send_ntfy_alert(topic: str, title: str, message: str, timeout: int = 6) -> bool:
    """Send a free push notification via ntfy.sh."""
    clean_topic = (topic or "").strip()
    if not clean_topic:
        return False
    url = f"https://ntfy.sh/{clean_topic}"
    req = urllib.request.Request(
        url,
        data=message.encode("utf-8"),
        headers={"Title": title, "Priority": "default"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception as exc:
        logger.warning("ntfy alert failed for %s: %s", title, exc)
        return False


def dispatch_alerts(
    ipos: List[Dict[str, Any]],
    meta: Dict[str, Any],
    now_ist: Optional[datetime] = None,
) -> List[str]:
    """Detect and send pending alerts if NTFY_TOPIC env var is set. Updates meta['sent_alerts']."""
    topic = os.getenv("NTFY_TOPIC", "").strip()
    if not topic:
        return []

    sent = list(meta.get("sent_alerts") or [])
    events = detect_alert_events(ipos, sent, now_ist=now_ist)
    dispatched_keys: List[str] = []

    for ev in events:
        if send_ntfy_alert(topic, ev["title"], ev["message"]):
            sent.append(ev["key"])
            dispatched_keys.append(ev["key"])

    meta["sent_alerts"] = sent[-200:]
    return dispatched_keys
