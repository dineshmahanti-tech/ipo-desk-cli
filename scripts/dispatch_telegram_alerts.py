#!/usr/bin/env python3
"""Deduplicated, snapshot-driven Telegram IPO alert engine for WeLoveIPO."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from copy import deepcopy
from datetime import datetime, timedelta
from html import escape as html_escape
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

try:
    from send_telegram_alert import safe_https_url, send_message
except ImportError:
    from scripts.send_telegram_alert import safe_https_url, send_message

IST = timezone(timedelta(hours=5, minutes=30), "IST")
STATE_VERSION = 1
DEFAULT_DATA = Path("docs/data.json")
DEFAULT_META = Path("docs/meta.json")
DEFAULT_STATE = Path("state/telegram_alerts_state.json")
CONFIRMED_ALLOTMENT = {"live", "allocated", "partially allocated", "selected"}
STALE_HOURS = 6
MAX_STATE_AGE_DAYS = 60
SPIKE_QIB = 10.0
SPIKE_TOTAL = 50.0
SPIKE_GMP_PCT = 15.0
SPIKE_GMP_JUMP = 0.20


class StateError(RuntimeError):
    """Raised when the alert state file cannot be read safely."""


def _now() -> datetime:
    return datetime.now(IST)


def _slug(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value or "").lower()).strip("-")


def _num(value: object) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if number == number and number not in (float("inf"), float("-inf")) else None
    text = str(value).strip().lower()
    if text in {"", "tba", "unavailable", "none", "n/a", "pending", "tbd", "-"}:
        return None
    text = text.replace(",", "").replace("₹", "").replace("%", "").replace("x", "")
    text = re.sub(r"[^0-9.\-+]", "", text)
    if not text or text in {"-", "+", ".", "-.", "+."}:
        return None
    try:
        number = float(text)
    except ValueError:
        return None
    return number if number == number and number not in (float("inf"), float("-inf")) else None


def _esc(value: object) -> str:
    return html_escape(str(value if value is not None else "TBA"), quote=False)


def _link(text: str, url: object) -> str:
    safe_url = safe_https_url(url)
    if not safe_url:
        return _esc(text)
    return f'<a href="{safe_https_url(url)}">{_esc(text)}</a>'


def _parse_moment(value: object, reference: Optional[datetime] = None) -> Optional[datetime]:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"tba", "unavailable", "none", "pending", "tbd", "-"}:
        return None

    ref = reference or _now()
    text = text.replace(" IST", "")
    text = re.sub(r"(?<=\d)-(?=[A-Za-z])", " ", text)

    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=IST)
        return parsed.astimezone(IST)
    except ValueError:
        pass

    for fmt in ("%d %b %Y, %I:%M %p", "%d %b %Y, %H:%M", "%d %b %Y", "%d %b, %Y"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.replace(tzinfo=IST)
        except ValueError:
            pass

    match = re.match(r"^(\d{1,2}\s+[A-Za-z]{3})(?:,?\s+(\d{1,2}:\d{2}\s*[AP]M))?$", text, re.I)
    if match:
        date_part = match.group(1)
        time_part = match.group(2)
        base_date = _parse_date(date_part, ref)
        if base_date is None:
            return None
        if time_part:
            for fmt in ("%I:%M %p", "%H:%M"):
                try:
                    parsed_time = datetime.strptime(time_part.strip(), fmt).time()
                    return datetime.combine(base_date, parsed_time, tzinfo=IST)
                except ValueError:
                    pass
        return datetime.combine(base_date, datetime.min.time(), tzinfo=IST)

    return None


def _parse_date(value: object, reference: Optional[datetime] = None) -> Optional[datetime.date]:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"tba", "unavailable", "none", "pending", "tbd", "-"}:
        return None

    ref = reference or _now()
    text = text.replace(" IST", "")
    text = re.sub(r"(?<=\d)-(?=[A-Za-z])", " ", text)

    try:
        parsed_iso = datetime.fromisoformat(text)
        if parsed_iso.tzinfo is not None:
            return parsed_iso.astimezone(IST).date()
        return parsed_iso.date()
    except ValueError:
        pass

    for fmt in ("%d %b %Y", "%d %b, %Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            pass

    for fmt in ("%d %b",):
        try:
            parsed = datetime.strptime(text, fmt)
        except ValueError:
            continue
        base = ref.date()
        candidates = []
        for year in range(base.year - 2, base.year + 3):
            try:
                candidates.append(datetime(year, parsed.month, parsed.day, tzinfo=IST).date())
            except ValueError:
                pass
        if candidates:
            return min(candidates, key=lambda item: abs((item - base).days))

    return None


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise StateError(f"Missing file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise StateError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise StateError(f"Expected a JSON object in {path}.")
    return data


def _load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"version": STATE_VERSION, "alerts": {}, "ipo_previous": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StateError(f"Invalid alert state JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise StateError(f"Alert state must be a JSON object: {path}")
    alerts = data.get("alerts")
    previous = data.get("ipo_previous")
    if not isinstance(alerts, dict):
        alerts = {}
    if not isinstance(previous, dict):
        previous = {}
    return {
        "version": int(data.get("version") or STATE_VERSION),
        "alerts": alerts,
        "ipo_previous": previous,
    }


def _save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(state, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def _prune_state(state: dict[str, Any], now: datetime) -> None:
    cutoff = now - timedelta(days=MAX_STATE_AGE_DAYS)
    alerts = state.get("alerts") or {}
    for key in list(alerts):
        entry = alerts.get(key)
        if not isinstance(entry, dict):
            del alerts[key]
            continue
        timestamp = _parse_moment(entry.get("sent_at_ist"), now)
        if timestamp is None:
            match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", key)
            if match:
                timestamp = _parse_moment(match.group(1) + " 00:00", now)
        if timestamp is not None and timestamp < cutoff:
            del alerts[key]

    previous = state.get("ipo_previous") or {}
    for slug in list(previous):
        entry = previous.get(slug)
        if not isinstance(entry, dict):
            del previous[slug]
            continue
        timestamp = _parse_moment(entry.get("last_seen_ist"), now)
        if timestamp is not None and timestamp < cutoff:
            del previous[slug]


def _legacy_seen(meta_path: Path) -> set[str]:
    try:
        meta = _load_json(meta_path)
    except StateError:
        return set()
    sent = meta.get("sent_alerts")
    if not isinstance(sent, list):
        return set()
    return {str(item) for item in sent if item}


def _parse_legacy_key(key: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    parts = key.split(":")
    if len(parts) != 3:
        return None, None, None
    date_part = None
    type_part = None
    slug_part = None
    for part in parts:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", part):
            date_part = part
        elif part and not type_part and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", part):
            # The first non-date part is treated as the type.
            if type_part is None:
                type_part = part
            else:
                slug_part = part
        else:
            slug_part = part
    if date_part and type_part and slug_part:
        return date_part, type_part, slug_part
    return None, None, None


LEGACY_TYPE_ALIASES = {
    "ipo_opening_today": {"opened", "new_open"},
    "closing_reminder": {"closing", "closing_cutoff"},
    "day3_spike": {"gmpspike", "gmpdrop", "qib10", "day3_preclose", "gmp_spike"},
    "allotment_out": {"allot", "allotment_live", "allotment"},
    "listing_today": {"listing", "listing_exit", "listing_day"},
}


def _is_seen(state: dict[str, Any], legacy: set[str], key: str, alert_type: str, slug: str, date_ist: str) -> bool:
    if key in state.get("alerts", {}):
        entry = state["alerts"].get(key)
        if isinstance(entry, dict) and entry.get("status") in {"sent", "sending"}:
            return True
    if key in legacy:
        return True
    for legacy_key in legacy:
        legacy_date, legacy_type, legacy_slug = _parse_legacy_key(legacy_key)
        if legacy_slug == slug and legacy_date == date_ist and legacy_type in LEGACY_TYPE_ALIASES.get(alert_type, set()):
            return True
    return False


def _reserve_key(state: dict[str, Any], key: str, alert_type: str, title: str, now: datetime) -> None:
    state.setdefault("alerts", {})[key] = {
        "status": "sending",
        "sent_at_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
        "type": alert_type,
        "title": title,
    }


def _mark_sent(state: dict[str, Any], key: str, now: datetime) -> None:
    entry = state.get("alerts", {}).get(key)
    if isinstance(entry, dict):
        entry["status"] = "sent"
        entry["sent_at_ist"] = now.strftime("%d %b %Y, %I:%M %p IST")


def _remove_key(state: dict[str, Any], key: str) -> None:
    state.get("alerts", {}).pop(key, None)


def _is_fresh(data: dict[str, Any], meta: dict[str, Any], now: datetime) -> bool:
    candidates = []
    for value in (data.get("last_updated_ist"), data.get("generated_at_ist")):
        parsed = _parse_moment(value, now)
        if parsed is not None:
            candidates.append(parsed)
    meta_run = _parse_moment(meta.get("last_run_ist"), now)
    if meta_run is not None:
        candidates.append(meta_run)
    for ipo in data.get("ipos") or []:
        parsed = _parse_moment(ipo.get("fetched_at_ist"), now)
        if parsed is not None:
            candidates.append(parsed)
    if not candidates:
        return False
    freshest = max(candidates)
    return (now - freshest) <= timedelta(hours=STALE_HOURS)


def _previous_value(previous: dict[str, Any], key: str) -> Optional[float]:
    return _num(previous.get(key))


def _previous_flag(previous: dict[str, Any], key: str) -> bool:
    return bool(previous.get(key))


def _should_spike(ipo: dict[str, Any], previous: dict[str, Any]) -> tuple[bool, str]:
    if not previous:
        return False, "no previous snapshot"

    qib = _num(ipo.get("sub_qib"))
    total = _num(ipo.get("sub_total"))
    gmp = _num(ipo.get("gmp_amount"))
    delta = _num(ipo.get("delta_gmp_pct"))
    late = bool(ipo.get("is_late_surge"))

    prev_qib = _previous_value(previous, "sub_qib")
    prev_total = _previous_value(previous, "sub_total")
    prev_gmp = _previous_value(previous, "gmp_amount")
    prev_delta = _previous_value(previous, "delta_gmp_pct")
    prev_late = _previous_flag(previous, "is_late_surge")

    if qib is not None and qib >= SPIKE_QIB and (prev_qib is None or prev_qib < SPIKE_QIB):
        return True, f"QIB crossed {SPIKE_QIB:.0f}x ({qib:.2f}x)"
    if total is not None and total >= SPIKE_TOTAL and (prev_total is None or prev_total < SPIKE_TOTAL):
        return True, f"Total subscription crossed {SPIKE_TOTAL:.0f}x ({total:.2f}x)"
    if delta is not None and delta >= SPIKE_GMP_PCT and (prev_delta is None or prev_delta < SPIKE_GMP_PCT):
        return True, f"GMP momentum crossed +{SPIKE_GMP_PCT:.0f}% ({delta:+.1f}%)"
    if gmp is not None and prev_gmp is not None and prev_gmp > 0 and gmp > prev_gmp * (1 + SPIKE_GMP_JUMP):
        return True, f"GMP jumped {((gmp / prev_gmp) - 1) * 100:+.1f}%"
    if late and not prev_late:
        return True, "late surge flagged"
    return False, ""


def _current_previous(ipo: dict[str, Any], now: datetime) -> dict[str, Any]:
    listing_date = _parse_date(ipo.get("listing_date"), now)
    return {
        "sub_qib": _num(ipo.get("sub_qib")),
        "sub_total": _num(ipo.get("sub_total")),
        "gmp_amount": _num(ipo.get("gmp_amount")),
        "delta_gmp_pct": _num(ipo.get("delta_gmp_pct")),
        "is_late_surge": bool(ipo.get("is_late_surge")),
        "allotment_status": str(ipo.get("allotment_status") or "").strip(),
        "listing_date": listing_date.isoformat() if listing_date else "",
        "last_seen_ist": now.strftime("%d %b %Y, %I:%M %p IST"),
    }


def _alert_message(alert_type: str, ipo: dict[str, Any], now: datetime, reason: str = "") -> str:
    name = str(ipo.get("name") or "").strip()
    board = "SME" if ipo.get("is_sme") else "Mainboard"
    shares = ipo.get("shares")
    lot_cost = ipo.get("lot_cost")
    lot = f"{_esc(shares)} shares ({_esc(lot_cost)})" if shares not in (None, "") else _esc(lot_cost)
    gmp = str(ipo.get("gmp_text") or "").strip() or "TBA"
    link = _link("WeLoveIPO", "https://weloveipo.pages.dev")

    if alert_type == "ipo_opening_today":
        return (
            f"<b>IPO Open Today: {_esc(name)}</b>\n"
            f"{board} IPO - Issue size {_esc(ipo.get('issue_size_cr') or 'TBA')} Cr\n"
            f"Band: {_esc(ipo.get('price_band') or 'TBA')} - Lot: {lot}\n"
            f"Close: {_esc(ipo.get('close_date') or 'TBA')}\n"
            f"GMP: {_esc(gmp)} <i>(unofficial)</i>\n"
            f"{link}"
        )
    if alert_type == "closing_reminder":
        close_time = str(ipo.get("close_date") or "").strip() or "TBA"
        return (
            f"<b>Closes Today: {_esc(name)}</b>\n"
            f"Close: {_esc(close_time)} IST\n"
            f"Subscription: {_esc(ipo.get('sub_total') or 'TBA')} (QIB {_esc(ipo.get('sub_qib') or 'TBA')}x)\n"
            f"Lot: {lot} - GMP: {_esc(gmp)}\n"
            "Approve UPI mandate before close; check your broker cutoff.\n"
            f"{link}"
        )
    if alert_type == "day3_spike":
        prev = ipo.get("_previous") or {}
        prev_qib = _num(prev.get("sub_qib"))
        prev_total = _num(prev.get("sub_total"))
        delta = _num(ipo.get("delta_gmp_pct")) or 0.0
        lines = [
            f"<b>Day-3 Momentum: {_esc(name)}</b>",
            "QIB: "
            + _esc(ipo.get("sub_qib") or "TBA")
            + "x"
            + (f" (was {prev_qib:.2f}x)" if prev_qib is not None else ""),
            "Total: "
            + _esc(ipo.get("sub_total") or "TBA")
            + "x"
            + (f" (was {prev_total:.2f}x)" if prev_total is not None else ""),
            f"GMP: {_esc(gmp)} ({delta:+.1f}%)",
            f"Trigger: {_esc(reason)}",
            link,
        ]
        return "\n".join(lines)
    if alert_type == "allotment_out":
        status = str(ipo.get("allotment_status") or "TBA")
        registrar = str(ipo.get("registrar") or "TBA")
        url = safe_https_url(ipo.get("allotment_url"))
        registrar_link = _link(registrar, url) if url else _esc(registrar)
        return (
            f"<b>Allotment Update: {_esc(name)}</b>\n"
            f"Status: {_esc(status)} - Date: {_esc(ipo.get('allotment_date') or 'TBA')}\n"
            f"Registrar: {registrar_link}\n"
            f"Refund: {_esc(ipo.get('refund_date') or 'TBD')}\n"
            f"{link}"
        )
    if alert_type == "listing_today":
        issue_price = str(ipo.get("cutoff_price") or ipo.get("price_band") or "TBA")
        return (
            f"<b>Listing Today: {_esc(name)}</b>\n"
            f"Issue/cut-off price: {_esc(issue_price)} - Lot: {lot}\n"
            f"Indicative GMP: {_esc(gmp)} <i>(unofficial, indicative)</i>\n"
            f"{link}"
        )
    if alert_type == "welcome_test":
        return (
            "<b>WeLoveIPO - Read-only IPO alerts</b>\n"
            "Concise, educational IPO updates: openings, closing reminders, Day-3 momentum, allotment, and listing day.\n"
            "No spam, no login, no investment advice. GMP is unofficial and indicative.\n"
            "Missing fields are shown as TBA/Unavailable.\n"
            f"Issues and corrections: {_link('GitHub tracker', 'https://github.com/dineshmahanti-tech/ipo-desk-cli/issues')}"
        )
    raise ValueError(f"Unknown alert type: {alert_type}")


def _build_alerts(
    data: dict[str, Any],
    state: dict[str, Any],
    legacy: set[str],
    now: datetime,
) -> list[dict[str, Any]]:
    ipos = data.get("ipos")
    if not isinstance(ipos, list):
        return []

    previous = state.get("ipo_previous") or {}
    alerts: list[dict[str, Any]] = []
    date_ist = now.strftime("%Y-%m-%d")

    for raw_ipo in ipos:
        if not isinstance(raw_ipo, dict):
            continue
        ipo = dict(raw_ipo)
        name = str(ipo.get("name") or "").strip()
        if not name:
            continue
        slug = _slug(name)
        stage = str(ipo.get("lifecycle_stage") or "").strip().lower()
        prev = previous.get(slug) if isinstance(previous.get(slug), dict) else {}
        ipo["_previous"] = prev or {}

        # 1. IPO opening today.
        open_date = _parse_date(ipo.get("open_date"), now)
        if stage == "open" and open_date == now.date():
            key = f"ipo_opening_today:{slug}:{date_ist}"
            if not _is_seen(state, legacy, key, "ipo_opening_today", slug, date_ist):
                alerts.append({"key": key, "type": "ipo_opening_today", "slug": slug, "ipo": ipo})

        # 2. Closing reminder.
        close_dt = _parse_moment(ipo.get("countdown_target") or ipo.get("close_date"), now)
        if close_dt is not None and close_dt.date() == now.date():
            minutes_left = (close_dt - now).total_seconds() / 60.0
            if 0 <= minutes_left <= 120:
                key = f"closing_reminder:{slug}:{date_ist}"
                if not _is_seen(state, legacy, key, "closing_reminder", slug, date_ist):
                    alerts.append({"key": key, "type": "closing_reminder", "slug": slug, "ipo": ipo})

        # 3. Day-3 or high-momentum spike.
        if stage in {"open", "closing_today"}:
            spike, reason = _should_spike(ipo, prev or {})
            if spike:
                key = f"day3_spike:{slug}:{date_ist}"
                if not _is_seen(state, legacy, key, "day3_spike", slug, date_ist):
                    alerts.append({"key": key, "type": "day3_spike", "slug": slug, "ipo": ipo, "reason": reason})

        # 4. Allotment available/confirmed.
        status = str(ipo.get("allotment_status") or "").strip().lower()
        previous_status = str((prev or {}).get("allotment_status") or "").strip().lower()
        if status in CONFIRMED_ALLOTMENT and previous_status not in CONFIRMED_ALLOTMENT:
            key = f"allotment_out:{slug}:{date_ist}"
            if not _is_seen(state, legacy, key, "allotment_out", slug, date_ist):
                alerts.append({"key": key, "type": "allotment_out", "slug": slug, "ipo": ipo})

        # 5. Listing today.
        listing_date = _parse_date(ipo.get("listing_date"), now)
        if listing_date == now.date():
            key = f"listing_today:{slug}:{date_ist}"
            if not _is_seen(state, legacy, key, "listing_today", slug, date_ist):
                alerts.append({"key": key, "type": "listing_today", "slug": slug, "ipo": ipo})

    return alerts


def _alert_title(alert_type: str, ipo: dict[str, Any]) -> str:
    name = str(ipo.get("name") or "").strip()
    if alert_type == "ipo_opening_today":
        return f"IPO Open Today: {name}"
    if alert_type == "closing_reminder":
        return f"Closes Today: {name}"
    if alert_type == "day3_spike":
        return f"Day-3 Momentum: {name}"
    if alert_type == "allotment_out":
        return f"Allotment Update: {name}"
    if alert_type == "listing_today":
        return f"Listing Today: {name}"
    if alert_type == "welcome_test":
        return "WeLoveIPO - Read-only IPO alerts"
    return name


def _dry_run_print(alerts: list[dict[str, Any]], now: datetime, welcome: bool) -> None:
    print(f"WeLoveIPO Telegram alert dry run - {now.strftime('%d %b %Y, %I:%M %p IST')}")
    if welcome:
        print("\n--- welcome_test (would be sent and pinned) ---")
        print(_alert_message("welcome_test", {}, now))
    if not alerts:
        print("\nNo high-signal alerts would fire today.")
        return
    print(f"\n{len(alerts)} alert(s) would fire today:")
    for index, alert in enumerate(alerts, 1):
        ipo = alert["ipo"]
        name = str(ipo.get("name") or "").strip()
        print(f"\n--- {index}. {alert['type']} - {name} - key={alert['key']} ---")
        print(_alert_message(alert["type"], ipo, now, alert.get("reason", "")))


def main() -> int:
    parser = argparse.ArgumentParser(description="Dispatch WeLoveIPO Telegram alerts from docs snapshots.")
    parser.add_argument("--data", default=str(DEFAULT_DATA), help="Path to docs/data.json.")
    parser.add_argument("--meta", default=str(DEFAULT_META), help="Path to docs/meta.json.")
    parser.add_argument("--state", default=str(DEFAULT_STATE), help="Path to the deduplication state file.")
    parser.add_argument("--dry-run", action="store_true", help="Preview alerts without sending or mutating state.")
    parser.add_argument("--send-welcome", action="store_true", help="Send or preview the pinned welcome message.")
    parser.add_argument("--allow-stale", action="store_true", help="Send even when the snapshot is older than 6 hours.")
    args = parser.parse_args()

    now = _now()
    data_path = Path(args.data)
    meta_path = Path(args.meta)
    state_path = Path(args.state)

    try:
        data = _load_json(data_path)
    except StateError as exc:
        print(f"Alert dispatch aborted: {exc}", file=sys.stderr)
        return 2

    try:
        meta = _load_json(meta_path) if meta_path.exists() else {}
    except StateError as exc:
        print(f"Alert dispatch aborted: {exc}", file=sys.stderr)
        return 2

    try:
        state = _load_state(state_path)
    except StateError as exc:
        print(f"Alert dispatch aborted: {exc}", file=sys.stderr)
        return 2

    _prune_state(state, now)
    legacy = _legacy_seen(meta_path)
    alerts = _build_alerts(data, state, legacy, now)

    if args.dry_run:
        _dry_run_print(alerts, now, args.send_welcome)
        return 0

    if not (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip() or not (os.environ.get("TELEGRAM_CHAT_ID") or "").strip():
        print("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are not set; skipping alert dispatch (no network call).", file=sys.stderr)
        return 0

    if not args.allow_stale and not _is_fresh(data, meta, now):
        print("Snapshot is older than 6 hours; skipping alert dispatch to avoid stale alerts.", file=sys.stderr)
        return 0

    if not alerts and not args.send_welcome:
        print("No high-signal alerts to send today.")
        # Still persist refreshed previous metrics without changing alert keys.
        previous = state.setdefault("ipo_previous", {})
        for raw_ipo in data.get("ipos") or []:
            if isinstance(raw_ipo, dict) and str(raw_ipo.get("name") or "").strip():
                previous[_slug(raw_ipo["name"])] = _current_previous(raw_ipo, now)
        _save_state(state_path, state)
        return 0

    working_state = deepcopy(state)
    previous = working_state.setdefault("ipo_previous", {})
    failed = False

    if args.send_welcome:
        welcome_key = f"welcome_test:{now.strftime('%Y-%m-%d')}"
        print("Sending welcome message...")
        result = send_message(_alert_message("welcome_test", {}, now), pin=True)
        if not result.ok and not result.skipped:
            failed = True
            print(f"Welcome message failed: {result.error}", file=sys.stderr)
        else:
            print("Welcome message sent and pinned." if result.ok else "Welcome skipped.")

    for alert in alerts:
        ipo = alert["ipo"]
        slug = alert["slug"]
        key = alert["key"]
        alert_type = alert["type"]
        _reserve_key(working_state, key, alert_type, _alert_title(alert_type, ipo), now)
        _save_state(state_path, working_state)

        html = _alert_message(alert_type, ipo, now, alert.get("reason", ""))
        print(f"Sending {alert_type} for {ipo.get('name')}...")
        result = send_message(html)
        if result.ok:
            _mark_sent(working_state, key, now)
            previous[slug] = _current_previous(ipo, now)
            _save_state(state_path, working_state)
            print(f"Sent: {key}")
        else:
            _remove_key(working_state, key)
            _save_state(state_path, working_state)
            failed = True
            print(f"Failed to send {key}: {result.error}", file=sys.stderr)

    # Update previous metrics for IPOs that did not have a failed alert.
    for raw_ipo in data.get("ipos") or []:
        if not isinstance(raw_ipo, dict):
            continue
        name = str(raw_ipo.get("name") or "").strip()
        if not name:
            continue
        slug = _slug(name)
        if slug not in previous:
            previous[slug] = _current_previous(raw_ipo, now)

    _save_state(state_path, working_state)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
