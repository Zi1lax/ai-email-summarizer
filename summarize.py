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

# GEMINI_MODEL may be a comma-separated list; models are tried in order.
MODELS = [
    m.strip()
    for m in os.environ.get(
        "GEMINI_MODEL", "gemini-flash-latest,gemini-3.1-flash-lite,gemini-3.6-flash"
    ).split(",")
    if m.strip()
]
BASE = "https://generativelanguage.googleapis.com/v1beta/models"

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
    last = "no attempt made"
    for model in MODELS:
        for attempt in range(3):
            try:
                r = requests.post(
                    f"{BASE}/{model}:generateContent",
                    headers={"x-goog-api-key": api_key},
                    json=body,
                    timeout=(10, 120),
                )
            except requests.exceptions.Timeout:
                last = f"{model}: timeout"
            else:
                if r.status_code in (429, 500, 503):
                    last = f"{model}: HTTP {r.status_code}"
                elif r.ok:
                    raw = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(raw)
                else:
                    last = f"{model}: HTTP {r.status_code}"
                    break  # not transient (e.g. 404): go to next model
            print(f"{last} (attempt {attempt + 1}/3), retrying...", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
        print(f"Switching model after: {last}", file=sys.stderr)
    raise RuntimeError(f"All models failed. Last error: {last}")


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        sys.exit("Set the GEMINI_API_KEY environment variable first.")
    text = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 else sys.stdin.read()
    print(json.dumps(summarize(text, api_key), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
