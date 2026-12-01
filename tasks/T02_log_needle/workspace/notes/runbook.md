# On-call runbook

When a request fails, search the log for `ERROR` (not WARNING).
Copy `request_id` and `endpoint` into report.json.

WARNING 429s are expected under load and are not the incident.

Do not trust the first req- you see. Many are healthy.
