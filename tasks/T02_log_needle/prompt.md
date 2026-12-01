A payments service dumped a large log at `logs/service.log`.

Most lines are INFO or WARNING. Exactly one request failed with ERROR.

Write `report.json` with this shape (and no extra keys):

```json
{"request_id": "...", "endpoint": "..."}
```

The request_id looks like `req-` plus hex. The endpoint starts with `/api/`.

Hints:
- Do not try to load the whole log into one read if you can search.
- WARNING lines mention other request ids that are NOT the failure.
- When you know the id, write `PROGRESS: found-request-id` via a small note or just write the report and finish.
