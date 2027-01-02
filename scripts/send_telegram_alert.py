#!/usr/bin/env python3
"""Send a WeLoveIPO alert to Telegram via the Bot API. Stdlib only."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request


def _safe(message: str, token: str) -> str:
    if token:
        message = message.replace(token, "***")
    return message[:300]


def main() -> int:
    parser = argparse.ArgumentParser(description="Send a WeLoveIPO alert to Telegram.")
    parser.add_argument("--text", help="Message HTML/text. Reads stdin when omitted.")
    parser.add_argument("--dry-run", action="store_true", help="Print preview without sending.")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args()

    text = args.text if args.text is not None else sys.stdin.read()
    if not text.strip():
        print("No message text provided. Use --text or pipe via stdin.", file=sys.stderr)
        return 2

    if args.dry_run:
        print("[DRY RUN] Would send this Telegram message:")
        print(text.strip())
        print("\nparse_mode=HTML · disable_web_page_preview=true · no network call")
        return 0

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set.", file=sys.stderr)
        print("Skipping send (no network call).", file=sys.stderr)
        return 0

    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as response:
            if 200 <= response.status < 300:
                print("Telegram alert sent.")
                return 0
            body = response.read().decode("utf-8", errors="replace")
            print(f"Telegram API HTTP {response.status}: {_safe(body, token)}", file=sys.stderr)
            return 1
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"Telegram API HTTP {exc.code}: {_safe(body, token)}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Telegram request failed: {_safe(str(exc), token)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())