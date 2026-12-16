# Alert Runbook – what to do when an alert arrives

Alerts appear as a red banner for any logged-in admin and are written to the server log. Each message has the metric, the value and the threshold.
The same alert is not repeated for 5 minutes (cooldown). Whoever sees it first tells the team they are on it.

| Metric | Type | Threshold | Why this threshold |
| --- | --- | --- | --- |
| API average response time | system | > 2000 ms over 5 min | Users start leaving when a page takes more than about 2 seconds. |
| Server errors (HTTP 5xx) | system | > 10 in 5 min | A few can be random; more than 10 means a real bug or outage. |
| Database up | system | < 1 (down) | Without the database nothing works. |
| Failed logins | business | > 5 in 10 min | Looks like password guessing, not typos. |
| Recipe suggestions served | business | < 1 in 24 h | Core feature unused or broken for a whole day. |
| AI fallback rate (suggestions + photo scans) | AI | > 30% over 10 min (min 3 calls) | Most users would be getting the basic fallback instead of AI. |
| AI average response time | AI | > 8 s over 10 min | Gemini Flash normally answers in 1–3 s. |

## AI fallback rate (the one shown live)
1. Open Admin tab: is "Simulate AI outage" on? If yes, turn it off – done.
2. Check backend logs for `AI fallback used: <reason>`.
   - `no API key configured` / `HTTPStatusError` 400/403 → key missing or revoked: set a new `GEMINI_API_KEY`, restart backend.
   - 429 → free-tier quota hit: wait, or switch `GEMINI_MODEL` to another Flash model.
   - `bad format` / `does not use pantry ingredients` → model output changed: run `python -m eval.run_eval`, adjust the prompt in `app/ai.py`.
3. Users are not blocked meanwhile – they get recipe-book results.
4. When the rate drops under 30% the status on the Admin tab turns OK. Tell the team it is resolved and what caused it.

## AI average response time
1. Check https://status.cloud.google.com for Gemini issues.
2. If slow for > 30 min, lower `AI_TIMEOUT_SECONDS` so users fall back faster.

## API response time / server errors
1. Check backend logs for stack traces (`Unhandled error on ...`).
2. Check the database is up (`GET /health`).
3. If a new change caused it, go back to the previous commit (`git revert`) and restart.

## Database up
1. `GET /health` → `db_down` confirms it. 2. Check that `backend/fridgechef.db` exists and the disk is not full. 3. Restart the backend.

## Failed logins
1. Look at the logs for the email being attacked. 2. If it is one account, an admin blocks it from the Admin tab and contacts the owner. 3. If many accounts, consider rate limiting by IP.

## Recipe suggestions served
1. Try "Suggest recipes" yourself. 2. If it fails, follow the AI and server-error steps above.
