"""Summarize your latest unread Gmail messages (read-only, via IMAP).

Setup:
  1. Enable 2-Step Verification on your Google account.
  2. Create an App Password: https://myaccount.google.com/apppasswords
  3. Set env vars:
       $env:GMAIL_ADDRESS="you@gmail.com"
       $env:GMAIL_APP_PASSWORD="xxxx xxxx xxxx xxxx"
       $env:GEMINI_API_KEY="..."
Usage:
  python gmail_summarizer.py          # latest 5 unread
  python gmail_summarizer.py 10       # latest 10 unread
Emails are only read, never modified or deleted.
"""
import email
import imaplib
import json
import os
import sys
from email.header import decode_header, make_header

import requests

from summarize import summarize

MAX_CHARS = 6000


def get_body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and not part.get_filename():
                return decode_part(part)
        return ""
    return decode_part(msg)


def decode_part(part: email.message.Message) -> str:
    payload = part.get_payload(decode=True) or b""
    return payload.decode(part.get_content_charset() or "utf-8", errors="replace")


def send_discord(items: list[str]) -> None:
    """Post the digest to Discord if DISCORD_WEBHOOK_URL is set."""
    url = os.environ.get("DISCORD_WEBHOOK_URL")
    if not url or not items:
        return
    text = "📬 **Email digest**\n\n" + "\n\n".join(items)
    for i in range(0, len(text), 1900):  # Discord limit is 2000 chars/message
        r = requests.post(url, json={"content": text[i : i + 1900]}, timeout=30)
        r.raise_for_status()
    print("\nSent digest to Discord.")


def load_env() -> None:
    """Load KEY=VALUE lines from .env next to this file (real env vars win)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


SEEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "processed.json")


def load_seen() -> set:
    try:
        with open(SEEN_FILE, encoding="utf-8") as f:
            return set(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def save_seen(ids: set) -> None:
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(ids)[-2000:], f)  # keep the file small


def main() -> None:
    load_env()
    address = os.environ.get("GMAIL_ADDRESS")
    password = os.environ.get("GMAIL_APP_PASSWORD")
    api_key = os.environ.get("GEMINI_API_KEY")
    if not (address and password and api_key):
        sys.exit("Set GMAIL_ADDRESS, GMAIL_APP_PASSWORD and GEMINI_API_KEY first.")
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    digest: list[str] = []
    seen = load_seen()
    new_ids: list[str] = []

    with imaplib.IMAP4_SSL("imap.gmail.com") as imap:
        imap.login(address, password.replace(" ", ""))
        imap.select("INBOX", readonly=True)  # readonly: does not mark mail as read
        _, data = imap.search(None, "UNSEEN")
        ids = data[0].split()
        if not ids:
            print("No unread emails.")
            return
        for num in reversed(ids):  # newest first
            if len(new_ids) >= limit:
                break
            _, msg_data = imap.fetch(num, "(BODY.PEEK[])")
            msg = email.message_from_bytes(msg_data[0][1])
            msg_id = (msg.get("Message-ID") or "").strip() or f"imap-{num.decode()}"
            if msg_id in seen:
                continue  # already summarized in an earlier run
            subject = str(make_header(decode_header(msg.get("Subject", ""))))
            sender = str(make_header(decode_header(msg.get("From", ""))))
            body = get_body(msg)[:MAX_CHARS]
            print(f"\n=== {subject}\nFrom: {sender}")
            if not body.strip():
                print("(no plain-text body)")
                new_ids.append(msg_id)
                continue
            try:
                result = summarize(f"Subject: {subject}\n\n{body}", api_key)
            except Exception as e:  # not marked as seen, so it is retried next run
                print(f"(could not summarize: {e})")
                continue
            new_ids.append(msg_id)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            icon = {"high": "🔴", "medium": "🟡"}.get(result.get("priority"), "🟢")
            lines = [f"{icon} **{subject}**", f"From: {sender}", result.get("summary", "")]
            lines += [f"• {a}" for a in result.get("action_items", [])]
            digest.append("\n".join(lines))
    if not new_ids:
        print("\nNo new emails to summarize.")
        return
    send_discord(digest)
    save_seen(seen | set(new_ids))  # only after a successful send


if __name__ == "__main__":
    main()
