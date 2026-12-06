"""Email summarizer using the Gemini API.

Usage:
    python summarize.py email.txt
    echo "text" | python summarize.py
"""
import json
import os
import sys
import time

import requests

MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"

PROMPT = (
    "Summarize the email below. Reply in JSON with keys: "
    '"summary" (1-2 sentences), "action_items" (list of strings), '
    '"priority" ("low"|"medium"|"high").\n\nEmail:\n'
)


def summarize(text: str, api_key: str) -> dict:
    body = {
        "contents": [{"parts": [{"text": PROMPT + text}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    for attempt in range(5):
        r = requests.post(URL, headers={"x-goog-api-key": api_key}, json=body, timeout=60)
        if r.status_code not in (429, 500, 503):
            break
        time.sleep(2**attempt)  # server busy: wait 1, 2, 4, 8, 16 s and retry
    r.raise_for_status()
    raw = r.json()["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(raw)


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        sys.exit("Set the GEMINI_API_KEY environment variable first.")
    text = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 else sys.stdin.read()
    print(json.dumps(summarize(text, api_key), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
