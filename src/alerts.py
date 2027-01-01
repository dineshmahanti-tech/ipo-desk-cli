import hashlib
import json
import logging
import os
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)
IST = timezone(timedelta(hours=5, minutes=30))
RULES_PATH = Path(__file__).resolve().parent.parent / "rules.yaml"
# Serialize check-and-record of dedup keys so concurrent alert dispatches cannot double-send.
_ALERT_DEDUP_LOCK = threading.Lock()


def _load_alert_rules() -> Dict[str, Any]:
    defaults: Dict[str, Any] = {
        "qib_spike_threshold": 10.0,
        "gmp_spike_pct_threshold": 15.0,
        "gmp_drop_pct_threshold": -20.0,
        "closing_reminder_minutes": 90,
        "closing_cutoff_ist": "15:30",
        "default_quiet_hours_ist": "23:00-07:00",
        "alert_on_pipeline_failure": True,
        "alert_on_zero_gmp": True,
    }
    try:
        import yaml  # type: ignore

        if RULES_PATH.exists():
            raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8")) or {}
            cfg = raw.get("alerts")
            if isinstance(cfg, dict):
                defaults.update({k: v for k, v in cfg.items() if v is not None})
    except Exception as exc:
        logger.debug("Could not load alerts config from rules.yaml: %s", exc)
    return defaults


def _parse_hhmm_to_minutes(hhmm: str) -> Optional[int]:
    try:
        parts = str(hhmm).strip().split(":")
        h, m = int(parts[0]), int(parts[1])
        if 0 <= h <= 23 and 0 <= m <= 59:
            return h * 60 + m
    except (ValueError, IndexError):
        return None
    return None


def is_quiet_hours_ist(now_ist: Optional[datetime] = None, quiet_range: str = "") -> bool:
    """
    Return True if `now_ist` falls inside an IST quiet range like '23:00-07:00'.
    Properly handles windows that cross midnight.
    """
    rng = (quiet_range or "").strip()
    if not rng or "-" not in rng:
        return False
    start_s, end_s = rng.split("-", 1)
    start_m = _parse_hhmm_to_minutes(start_s)
    end_m = _parse_hhmm_to_minutes(end_s)
    if start_m is None or end_m is None or start_m == end_m:
        return False
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    cur_m = now.hour * 60 + now.minute
    if start_m < end_m:
        return start_m <= cur_m < end_m
    # Window crosses midnight (e.g. 23:00-07:00)
    return cur_m >= start_m or cur_m < end_m


def compute_alert_state_snapshot(
    ipos: List[Dict[str, Any]],
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build a compact deterministic state snapshot for transition-based alert deduplication."""
    m = meta or {}
    sh = m.get("sources_health") or {}
    gmp_count = int((sh.get("gmp") or {}).get("count") or 0) if "gmp" in sh else -1
    snap_ipos: Dict[str, Dict[str, Any]] = {}
    for ipo in ipos:
        name = str(ipo.get("name") or "").strip()
        if not name:
            continue
        snap_ipos[name.lower()] = {
            "stage": str(ipo.get("lifecycle_stage") or ""),
            "allot": str(ipo.get("allotment_status") or ""),
            "qib_ge_10": float(ipo.get("sub_qib") or 0.0) >= 10.0,
            "gmp_pct": round(float(ipo.get("gmp_pct") or 0.0), 1),
        }
    return {
        "ai_status": str(m.get("ai_status") or ""),
        "gmp_zero": gmp_count == 0,
        "ipos": snap_ipos,
    }


def _snapshot_hash(snapshot: Dict[str, Any]) -> str:
    raw = json.dumps(snapshot, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def detect_alert_events(
    ipos: List[Dict[str, Any]],
    sent_alerts: List[str],
    now_ist: Optional[datetime] = None,
    meta: Optional[Dict[str, Any]] = None,
    last_state: Optional[Dict[str, Any]] = None,
    rules: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    """
    Detect high-signal, state-diffed, deduplicated alert events:
      1. New Mainboard/SME IPO opened
      2. Day-3 3:30 PM IST closing / UPI mandate cutoff reminder
      3. QIB or GMP spike (or sharp GMP drop) beyond threshold
      4. Allotment / refund status transition
      5. Pipeline or AI failure (`ai_status == "failed"` or `gmp == 0 rows`)
    """
    cfg = rules or _load_alert_rules()
    now = (now_ist or datetime.now(IST)).astimezone(IST)
    today_tag = now.strftime("%Y-%m-%d")
    seen = set(sent_alerts or [])
    prev_ipos = (last_state or {}).get("ipos") or {}
    events: List[Dict[str, str]] = []

    qib_thr = float(cfg.get("qib_spike_threshold") or 10.0)
    gmp_spike_thr = float(cfg.get("gmp_spike_pct_threshold") or 15.0)
    gmp_drop_thr = float(cfg.get("gmp_drop_pct_threshold") or -20.0)
    closing_mins = int(cfg.get("closing_reminder_minutes") or 90)
    cutoff_mins = _parse_hhmm_to_minutes(str(cfg.get("closing_cutoff_ist") or "15:30"))

    for ipo in ipos:
        name = str(ipo.get("name") or "").strip()
        if not name:
            continue
        slug = name.lower().replace(" ", "-")
        board = "SME" if ipo.get("is_sme") else "Mainboard"
        stage = str(ipo.get("lifecycle_stage") or "")
        prev = prev_ipos.get(name.lower()) or {}

        # 1. New Mainboard/SME IPO opened
        key_open = f"{today_tag}:opened:{slug}"
        if stage in ("open", "closing_today") and prev.get("stage") not in ("open", "closing_today") and key_open not in seen:
            events.append({
                "key": key_open,
                "type": "new_open",
                "title": f"New {board} IPO Open: {name}",
                "message": f"Lot: {ipo.get('lot_cost', 'N/A')} | GMP: {ipo.get('gmp_text', 'N/A')} | Verdict: {ipo.get('verdict', '')}",
            })

        # 2. QIB spike beyond threshold
        qib = float(ipo.get("sub_qib") or 0.0)
        key_qib = f"{today_tag}:qib10:{slug}"
        if qib >= qib_thr and not prev.get("qib_ge_10") and key_qib not in seen:
            events.append({
                "key": key_qib,
                "type": "qib_spike",
                "title": f"QIB Surge: {name} ({qib:.2f}x)",
                "message": f"Institutional QIB crossed {qib_thr:.0f}x ({qib:.2f}x). GMP: {ipo.get('gmp_text', 'N/A')} | Verdict: {ipo.get('verdict', '')}",
            })

        # 3. Day-3 3:30 PM IST closing / UPI mandate cutoff reminder
        cd_iso = ipo.get("countdown_target")
        if cd_iso:
            try:
                close_dt = datetime.fromisoformat(str(cd_iso))
                if close_dt.tzinfo is None:
                    close_dt = close_dt.replace(tzinfo=IST)
                mins_left = (close_dt - now).total_seconds() / 60.0
                now_mins = now.hour * 60 + now.minute
                in_cutoff_window = (0 < mins_left <= closing_mins) or (
                    close_dt.date() == now.date() and cutoff_mins is not None and cutoff_mins <= now_mins < cutoff_mins + 90
                )
                key_close = f"{today_tag}:closing:{slug}"
                if in_cutoff_window and key_close not in seen:
                    msg = (
                        "Day-3 3:30 PM+ IST window — broker apply cutoff (~4:15 PM) approaching/passed; approve UPI mandate before 5:00 PM IST!"
                        if mins_left <= 90
                        else f"Closes today (~{int(max(mins_left, 0))} min left). Apply before ~4:15 PM IST; approve UPI mandate by 5:00 PM."
                    )
                    events.append({
                        "key": key_close,
                        "type": "closing_cutoff",
                        "title": f"Day-3 Cutoff Reminder: {name}",
                        "message": msg,
                    })
            except ValueError:
                pass

        # 3b. Day-3 2:30 PM – 4:00 PM IST actionable pre-cutoff alert (Strong/Conditional Apply or Watchlist)
        if cd_iso:
            try:
                close_dt = datetime.fromisoformat(str(cd_iso))
                if close_dt.tzinfo is None:
                    close_dt = close_dt.replace(tzinfo=IST)
                now_mins = now.hour * 60 + now.minute
                in_preclose_window = close_dt.date() == now.date() and (14 * 60 + 30) <= now_mins <= (16 * 60)
                verdict_low = str(ipo.get("verdict") or "").lower()
                is_strong_or_cond = any(t in verdict_low for t in ("strong apply", "conditional apply", "apply"))
                wl_raw = os.getenv("WATCHLIST_IPOS", "")
                watchlist = {w.strip().lower() for w in wl_raw.split(",") if w.strip()}
                is_watched = slug in watchlist or name.lower() in watchlist
                key_preclose = f"{today_tag}:day3_preclose:{slug}"
                if in_preclose_window and (is_strong_or_cond or is_watched) and key_preclose not in seen:
                    tag_lbl = "Watchlist" if is_watched and not is_strong_or_cond else str(ipo.get("verdict") or "APPLY")
                    events.append({
                        "key": key_preclose,
                        "type": "day3_preclose",
                        "title": f"Day-3 Apply Window: {name} [{tag_lbl}]",
                        "message": (
                            f"QIB: {qib:.2f}x | Total Sub: {ipo.get('sub_total', '0x')} | "
                            f"GMP: {ipo.get('gmp_text', 'N/A')} | 1-Lot: {ipo.get('lot_cost', 'N/A')}. "
                            "Apply before ~4:15–4:30 PM IST broker cutoff."
                        ),
                    })
            except ValueError:
                pass

        # 4. GMP spike or sharp drop
        delta_gmp = ipo.get("delta_gmp_pct")
        if delta_gmp is not None:
            dg = float(delta_gmp)
            key_gmp_spike = f"{today_tag}:gmpspike:{slug}"
            key_gmp_drop = f"{today_tag}:gmpdrop:{slug}"
            if dg >= gmp_spike_thr and key_gmp_spike not in seen:
                events.append({
                    "key": key_gmp_spike,
                    "type": "gmp_spike",
                    "title": f"GMP Spike: {name} ({dg:+.1f}%)",
                    "message": f"GMP surged. Current: {ipo.get('gmp_text', 'N/A')} | Score: {ipo.get('score_out_of_5', '')}",
                })
            elif dg <= gmp_drop_thr and key_gmp_drop not in seen:
                events.append({
                    "key": key_gmp_drop,
                    "type": "gmp_drop",
                    "title": f"GMP Drop Alert: {name} ({dg:+.1f}%)",
                    "message": f"GMP dropped sharply. Current: {ipo.get('gmp_text', 'N/A')} | Score: {ipo.get('score_out_of_5', '')}",
                })

        # 5. Allotment / refund status transition
        allot_status = str(ipo.get("allotment_status") or "")
        key_allot = f"{today_tag}:allot:{slug}"
        if allot_status == "Live" and prev.get("allot") != "Live" and key_allot not in seen:
            events.append({
                "key": key_allot,
                "type": "allotment_live",
                "title": f"Allotment Live: {name}",
                "message": f"Check registrar ({ipo.get('registrar') or 'TBD'}): {ipo.get('allotment_url') or 'See AllotHub'} | Refund: {ipo.get('refund_date') or 'TBD'}",
            })

        # 5b. Listing-day pre-open & 10:00 AM exit reminder (CDSL TPIN before 9:00 AM IST)
        now_mins_ld = now.hour * 60 + now.minute
        key_list = f"{today_tag}:listing_exit:{slug}"
        if ipo.get("is_listing_today") and (8 * 60 <= now_mins_ld <= 10 * 60 + 15) and key_list not in seen:
            events.append({
                "key": key_list,
                "type": "listing_exit",
                "title": f"Listing Day: {name} ({ipo.get('max_day1_move') or 'Exit Plan'})",
                "message": (
                    f"Authorize CDSL TPIN before 9:00 AM IST. Watch 9:45 AM pre-open discovery & review exit by 10:00 AM IST. "
                    f"GMP: {ipo.get('gmp_text', 'N/A')}."
                ),
            })

    # 6. Pipeline / AI failure alerts
    m = meta or {}
    ai_status = str(m.get("ai_status") or "")
    if cfg.get("alert_on_pipeline_failure", True) and ai_status in ("failed", "error"):
        key_ai = f"{today_tag}:ai_failed"
        if (last_state or {}).get("ai_status") != ai_status and key_ai not in seen:
            events.append({
                "key": key_ai,
                "type": "pipeline_failure",
                "title": "WeLoveIPO AI Status: FAILED",
                "message": f"All AI providers failed; deterministic scoring remains live. Reason: {str(m.get('ai_last_reason') or '')[:140]}",
            })

    sh = m.get("sources_health") or {}
    if cfg.get("alert_on_zero_gmp", True) and "gmp" in sh and int((sh.get("gmp") or {}).get("count") or 0) == 0:
        key_gmp_zero = f"{today_tag}:gmp_zero_rows"
        if not (last_state or {}).get("gmp_zero") and key_gmp_zero not in seen:
            events.append({
                "key": key_gmp_zero,
                "type": "pipeline_failure",
                "title": "WeLoveIPO Feed Warning: gmp = 0 rows",
                "message": "GMP feed returned 0 rows (partial sync). Existing persisted data was kept non-destructively.",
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


def send_telegram_alert(bot_token: str, chat_id: str, title: str, message: str, timeout: int = 6) -> bool:
    """Send a notification via Telegram Bot API."""
    token = (bot_token or "").strip()
    cid = (chat_id or "").strip()
    if not token or not cid:
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": cid, "text": f"{title}\n{message}"}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception as exc:
        logger.warning("Telegram alert failed for %s: %s", title, exc)
        return False


def _is_https_url(url: str) -> bool:
    """Reject non-HTTPS outbound webhook/relay URLs so bearer tokens never leave in cleartext."""
    import urllib.parse

    parsed = urllib.parse.urlparse(str(url or "").strip())
    return parsed.scheme.lower() == "https" and bool(parsed.netloc)


def send_whatsapp_relay_alert(
    relay_url: str,
    title: str,
    message: str,
    timeout: int = 8,
    bearer_token: str = "",
) -> bool:
    """Send a WhatsApp notification via an optional Twilio/Cloudflare Worker relay webhook with 1 retry."""
    url = (relay_url or "").strip()
    if not url:
        return False
    if not _is_https_url(url):
        logger.warning("Refusing non-HTTPS WhatsApp relay URL for %s", title)
        return False
    payload = {"channel": "whatsapp", "title": title, "message": f"*{title}*\n{message}"}
    headers = {"Content-Type": "application/json", "User-Agent": "weloveipo-alerts/1.0"}
    token = (bearer_token or os.getenv("TRIGGER_SECRET", "")).strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    for attempt in range(2):
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if 200 <= resp.status < 300:
                    return True
        except Exception as exc:
            logger.warning("WhatsApp relay alert attempt %d failed for %s: %s", attempt + 1, title, exc)
    return False


def send_whatsapp_callmebot_alert(phone: str, apikey: str, title: str, message: str, timeout: int = 8) -> bool:
    """Send a free personal WhatsApp alert via CallMeBot API with 1 retry (zero frontend exposure)."""
    clean_phone = (phone or "").strip().replace(" ", "")
    clean_key = (apikey or "").strip()
    if not clean_phone or not clean_key:
        return False
    import urllib.parse
    text = urllib.parse.quote(f"*{title}*\n{message}")
    url = f"https://api.callmebot.com/whatsapp.php?phone={urllib.parse.quote(clean_phone)}&text={text}&apikey={urllib.parse.quote(clean_key)}"
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "weloveipo-alerts/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if 200 <= resp.status < 300:
                    return True
        except Exception as exc:
            logger.warning("CallMeBot WhatsApp alert attempt %d failed for %s: %s", attempt + 1, title, exc)
    return False


def send_webhook_alert(webhook_url: str, title: str, message: str, kind: str = "discord", timeout: int = 6) -> bool:
    """Send a notification to a Discord or Slack webhook URL."""
    url = (webhook_url or "").strip()
    if not url:
        return False
    if not _is_https_url(url):
        logger.warning("Refusing non-HTTPS %s webhook URL for %s", kind, title)
        return False
    text = f"**{title}**\n{message}" if kind == "discord" else f"*{title}*\n{message}"
    payload = {"content": text} if kind == "discord" else {"text": text}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception as exc:
        logger.warning("%s webhook alert failed for %s: %s", kind, title, exc)
        return False


def dispatch_alerts(
    ipos: List[Dict[str, Any]],
    meta: Dict[str, Any],
    now_ist: Optional[datetime] = None,
) -> List[str]:
    """
    Detect state-diffed alerts and dispatch to any configured env/secret channels
    (ntfy.sh, Telegram, Discord, Slack). Persists `last_alerted_state` and `sent_alerts`.
    """
    ntfy_topic = os.getenv("NTFY_TOPIC", "").strip()
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    discord_url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    slack_url = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    cb_phone = (os.getenv("WHATSAPP_PHONE", "") or os.getenv("CALLMEBOT_PHONE", "")).strip()
    cb_key = (os.getenv("WHATSAPP_APIKEY", "") or os.getenv("CALLMEBOT_APIKEY", "")).strip()
    wa_relay = os.getenv("WHATSAPP_RELAY_URL", "").strip()
    wa_configured = bool((cb_phone and cb_key) or wa_relay)
    now_str = (now_ist or datetime.now(IST)).astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")

    has_channel = bool(ntfy_topic or (tg_token and tg_chat) or discord_url or slack_url or wa_configured)
    cfg = _load_alert_rules()
    quiet_range = os.getenv("ALERT_QUIET_HOURS_IST", "").strip() or str(cfg.get("default_quiet_hours_ist") or "")
    current_state = compute_alert_state_snapshot(ipos, meta=meta)
    prev_state = meta.get("last_alerted_state") if isinstance(meta.get("last_alerted_state"), dict) else None

    if not has_channel:
        meta["last_alerted_state"] = current_state
        meta["last_alerted_state_hash"] = _snapshot_hash(current_state)
        meta["whatsapp_health"] = {
            "status": "skipped_no_channel",
            "configured": False,
            "sent_count": 0,
            "failed_count": 0,
            "suppressed_duplicates": 0,
            "last_checked_ist": now_str,
            "error": "",
        }
        return []

    if is_quiet_hours_ist(now_ist=now_ist, quiet_range=quiet_range):
        logger.info("Alerts suppressed during IST quiet hours (%s).", quiet_range)
        meta["whatsapp_health"] = {
            "status": "skipped_quiet_hours",
            "configured": wa_configured,
            "sent_count": 0,
            "failed_count": 0,
            "suppressed_duplicates": 0,
            "last_checked_ist": now_str,
            "error": "",
        }
        return []

    with _ALERT_DEDUP_LOCK:
        sent = list(meta.get("sent_alerts") or [])
        events = detect_alert_events(
            ipos,
            sent,
            now_ist=now_ist,
            meta=meta,
            last_state=prev_state,
            rules=cfg,
        )
        # Count how many candidate events would have fired without dedup keys
        all_candidates = detect_alert_events(
            ipos,
            [],
            now_ist=now_ist,
            meta=meta,
            last_state=prev_state,
            rules=cfg,
        )
        suppressed_dups = max(0, len(all_candidates) - len(events))
        # Reserve keys before fan-out so overlapping callers immediately see them as claimed.
        reserved_keys = [ev["key"] for ev in events]
        if reserved_keys:
            meta["sent_alerts"] = (sent + reserved_keys)[-200:]

    dispatched_keys: List[str] = []
    wa_sent = 0
    wa_failed = 0
    confirmed_keys: List[str] = []

    for ev in events:
        tasks: List[Any] = []
        wa_indices: List[int] = []
        if ntfy_topic:
            tasks.append(lambda e=ev: send_ntfy_alert(ntfy_topic, e["title"], e["message"]))
        if tg_token and tg_chat:
            tasks.append(lambda e=ev: send_telegram_alert(tg_token, tg_chat, e["title"], e["message"]))
        if discord_url:
            tasks.append(lambda e=ev: send_webhook_alert(discord_url, e["title"], e["message"], kind="discord"))
        if slack_url:
            tasks.append(lambda e=ev: send_webhook_alert(slack_url, e["title"], e["message"], kind="slack"))
        if cb_phone and cb_key:
            wa_indices.append(len(tasks))
            tasks.append(lambda e=ev: send_whatsapp_callmebot_alert(cb_phone, cb_key, e["title"], e["message"]))
        if wa_relay:
            wa_indices.append(len(tasks))
            tasks.append(lambda e=ev: send_whatsapp_relay_alert(wa_relay, e["title"], e["message"]))
        if not tasks:
            continue
        with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
            results = list(pool.map(lambda fn: fn(), tasks))
        for idx in wa_indices:
            if results[idx]:
                wa_sent += 1
            else:
                wa_failed += 1
        if any(results):
            confirmed_keys.append(ev["key"])
            dispatched_keys.append(ev["key"])

    if not wa_configured:
        wa_status = "skipped_no_channel"
    elif not events:
        wa_status = "ok"
    elif wa_failed == 0 and wa_sent > 0:
        wa_status = "ok"
    elif wa_sent > 0 and wa_failed > 0:
        wa_status = "partial"
    else:
        wa_status = "failed"

    with _ALERT_DEDUP_LOCK:
        # Release only keys where every channel failed so the next run can retry.
        failed_keys = set(reserved_keys) - set(confirmed_keys)
        current_sent = [k for k in (meta.get("sent_alerts") or []) if k not in failed_keys]
        meta["sent_alerts"] = current_sent[-200:]
        meta["whatsapp_health"] = {
            "status": wa_status,
            "configured": wa_configured,
            "sent_count": wa_sent,
            "failed_count": wa_failed,
            "suppressed_duplicates": suppressed_dups,
            "last_checked_ist": now_str,
            "error": f"{wa_failed} WhatsApp send(s) failed" if wa_failed > 0 else "",
        }
        meta["last_alerted_state"] = current_state
        meta["last_alerted_state_hash"] = _snapshot_hash(current_state)
    return dispatched_keys
