# AI Email Summarizer

Summarizes an email into a short summary, action items and priority using the Gemini API.

Example output:
```json
{
  "summary": "Team members must submit Q4 numbers by Friday noon ...",
  "action_items": ["Send Q4 numbers by Friday noon", "Book the meeting room for Thursday's review"],
  "priority": "high"
}
```

## Setup
```powershell
pip install -r requirements.txt
$env:GEMINI_API_KEY="your_key"          # get one at https://aistudio.google.com/apikey
python summarize.py sample_email.txt    # or: Get-Content email.txt | python summarize.py
```

## Summarize your real Gmail (read-only)
```powershell
$env:GMAIL_ADDRESS="you@gmail.com"
$env:GMAIL_APP_PASSWORD="xxxx xxxx xxxx xxxx"   # https://myaccount.google.com/apppasswords (needs 2-Step Verification)
python gmail_summarizer.py 5                     # latest 5 unread emails
```
Emails are only read (IMAP read-only), never modified or deleted.

## Send the digest to Discord (optional)
Create a webhook: Discord channel → Edit Channel → Integrations → Webhooks → New Webhook → Copy URL.
```powershell
$env:DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/..."
python gmail_summarizer.py 5
```
Treat the webhook URL like a password (anyone with it can post to your channel).

## Run automatically every day (Windows)
1. Copy `.env.example` to `.env` and fill in your values (`.env` is git-ignored).
2. Test: `python gmail_summarizer.py 3` (reads `.env` automatically).
3. Schedule `run_daily.bat` (edit the Python path inside if needed), e.g. daily at 19:00:
   ```powershell
   schtasks /Create /TN "EmailSummarizerDaily" /TR "C:\full\path\to\run_daily.bat" /SC DAILY /ST 19:00
   ```
Output is appended to `run.log`. The PC must be on at that time.

## Options
- `GEMINI_MODEL` (default `gemini-flash-latest,gemini-3.1-flash-lite,gemini-3.6-flash`): one model or a comma-separated list. If a model is overloaded (503) or unavailable, the next one is tried.
  Run `python list_models.py` to see which models your key can use.
- The script retries automatically on timeouts and HTTP 429/500/503.
  Newer models can take a minute or more to respond.

## Notes
- The API key is sent in the `x-goog-api-key` header (required for AI Studio `AQ.` keys).
- Never commit your API key. If it leaks, delete it in AI Studio and create a new one.

## No duplicates
Summarized emails are remembered in `processed.json` (git-ignored) by Message-ID, so each email is summarized only once. Delete that file to re-summarize everything.
