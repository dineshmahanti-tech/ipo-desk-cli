#!/usr/bin/env python3
"""Send WeLoveIPO Telegram messages with HTML safety, chunking, retries, and 429 handling."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from html import escape as html_escape
from typing import Optional
from urllib.parse import urlparse

API_BASE = "https://api.telegram.org"
MAX_TEXT_LENGTH = 4096
MIN_MESSAGE_GAP_SECONDS = 1.1
MAX_LOG_CHARS = 500


class TelegramError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status: Optional[int] = None,
        retry_after: Optional[float] = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


@dataclass
class SendResult:
    ok: bool
    message_id: Optional[int] = None
    error: str = ""
    skipped: bool = False
    chunks: int = 1


def esc(value: object) -> str:
    """Escape dynamic text for Telegram HTML while preserving intentional tags."""
    return html_escape(str(value), quote=False)


def esc_attr(value: object) -> str:
    """Escape a dynamic value used inside an HTML attribute or URL."""
    return html_escape(str(value), quote=True)


def safe_https_url(value: object) -> str:
    """Return an HTTPS URL for links, or an empty string when invalid or non-HTTPS."""
    text = str(value or "").strip()
    if not text.lower().startswith("https://"):
        return ""
    parsed = urlparse(text)
    return text if parsed.netloc else ""


def split_telegram_text(text: str, limit: int = MAX_TEXT_LENGTH) -> list[str]:
    """Split HTML into Telegram-sized chunks without splitting inside a tag when possible."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    remaining = text
    while len(remaining) > limit:
        window = remaining[:limit]
        cut = _safe_cut(window)
        chunk = remaining[:cut].rstrip()
        if not chunk:
            chunk = remaining[:limit]
            cut = limit
        chunks.append(chunk)
        remaining = remaining[cut:].lstrip()
    if remaining:
        chunks.append(remaining)
    return chunks


def _safe_cut(window: str) -> int:
    in_tag = False
    last_safe = 0
    for idx, char in enumerate(window):
        if char == "<":
            in_tag = True
        elif char == ">":
            in_tag = False
        elif not in_tag and char in "\n ":
            last_safe = idx + 1
    if last_safe >= max(1, len(window) // 2):
        return last_safe

    idx = len(window) - 1
    while idx > 0:
        if window[idx] == "<":
            return idx
        idx -= 1
    return len(window)


def _safe(message: str, token: str) -> str:
    if token:
        message = message.replace(token, "***")
    return message[:MAX_LOG_CHARS]


def _error_from_body(body: str, status: int, token: str) -> TelegramError:
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        data = {}
    description = str(data.get("description") or body[:300])
    code = int(data.get("error_code") or status)
    retry_after = data.get("parameters", {}).get("retry_after")
    if retry_after is None and status == 429:
        retry_after = 2
    safe_message = _safe(f"HTTP {code}: {description}", token)
    return TelegramError(
        safe_message,
        status=code,
        retry_after=float(retry_after) if retry_after is not None else None,
    )


def _api_request(
    token: str,
    method: str,
    payload: dict[str, object],
    timeout: float,
) -> tuple[bool, Optional[int], str]:
    url = f"{API_BASE}/bot{token}/{method}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
            if 200 <= response.status < 300:
                try:
                    data = json.loads(body)
                except json.JSONDecodeError:
                    data = {}
                message_id = None
                if method == "sendMessage":
                    message_id = (data.get("result") or {}).get("message_id")
                return True, message_id, ""
            raise _error_from_body(body, response.status, token)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise _error_from_body(body, exc.code, token) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise TelegramError(f"network error: {exc}") from exc


def _send_with_retry(
    token: str,
    chat_id: str,
    text: str,
    timeout: float,
) -> SendResult:
    for attempt in range(1, 4):
        try:
            ok, message_id, _ = _api_request(
                token,
                "sendMessage",
                {
                    "chat_id": chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
                timeout,
            )
            if ok:
                return SendResult(True, message_id=message_id)
            return SendResult(False, error="Telegram send failed without a status.")
        except TelegramError as exc:
            if exc.status == 429:
                if attempt == 3:
                    return SendResult(False, error=str(exc))
                time.sleep(min(float(exc.retry_after or 2), 30.0))
                continue
            if exc.status is not None and not (500 <= exc.status < 600):
                return SendResult(False, error=str(exc))
            if attempt == 3:
                return SendResult(False, error=str(exc))
            time.sleep(1.5 ** (attempt - 1))
    return SendResult(False, error="Telegram send failed after retries.")


def _pin_message(
    token: str,
    chat_id: str,
    message_id: int,
    timeout: float,
) -> SendResult:
    for attempt in range(1, 3):
        try:
            ok, _, _ = _api_request(
                token,
                "pinChatMessage",
                {"chat_id": chat_id, "message_id": message_id, "disable_notification": True},
                timeout,
            )
            if ok:
                return SendResult(True, message_id=message_id)
        except TelegramError as exc:
            if attempt == 2:
                return SendResult(False, error=str(exc))
            time.sleep(1.0)
    return SendResult(False, error="Telegram pin failed after retries.")


def send_message(
    text: str,
    *,
    bot_token: Optional[str] = None,
    chat_id: Optional[str] = None,
    timeout: float = 10.0,
    dry_run: bool = False,
    pin: bool = False,
    gap: float = MIN_MESSAGE_GAP_SECONDS,
) -> SendResult:
    """Send one Telegram message, splitting chunks and honoring Telegram limits."""
    if dry_run:
        chunks = split_telegram_text(text)
        print("[DRY RUN] Would send this Telegram message:")
        print(text.strip())
        print(
            "\nparse_mode=HTML - disable_web_page_preview=true - "
            f"chunks={len(chunks)} - no network call"
        )
        return SendResult(True, chunks=len(chunks))

    token = (bot_token or os.environ.get("TELEGRAM_BOT_TOKEN", "")).strip()
    chat = (chat_id or os.environ.get("TELEGRAM_CHAT_ID", "")).strip()
    if not token or not chat:
        print(
            "TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are not set; skipping send (no network call).",
            file=sys.stderr,
        )
        return SendResult(False, skipped=True, error="missing_secrets")

    chunks = split_telegram_text(text)
    last = SendResult(False, error="empty")
    for index, chunk in enumerate(chunks):
        if index:
            time.sleep(gap)
        result = _send_with_retry(token, chat, chunk, timeout)
        if not result.ok:
            result.chunks = index + 1
            return result
        last = result

    if pin and last.ok and last.message_id is not None:
        pin_result = _pin_message(token, chat, last.message_id, timeout)
        if not pin_result.ok:
            print(f"Warning: message sent but pinning failed: {pin_result.error}", file=sys.stderr)
    return last


def main() -> int:
    parser = argparse.ArgumentParser(description="Send a WeLoveIPO alert to Telegram.")
    parser.add_argument("--text", help="Message HTML/text. Reads stdin when omitted.")
    parser.add_argument("--dry-run", action="store_true", help="Print preview without sending.")
    parser.add_argument("--pin", action="store_true", help="Pin the sent message when possible.")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args()

    text = args.text if args.text is not None else sys.stdin.read()
    if not text.strip():
        print("No message text provided. Use --text or pipe via stdin.", file=sys.stderr)
        return 2

    result = send_message(text, timeout=args.timeout, dry_run=args.dry_run, pin=args.pin)
    if args.dry_run:
        print("Dry run complete; no message sent.")
        return 0
    if result.skipped:
        return 0
    if result.ok:
        print("Telegram message sent." if not args.pin else "Telegram welcome sent and pinned.")
        return 0
    print(f"Telegram send failed: {result.error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
