# Named live arm: C6 with 1.2M token watchdog

Not a `default.yaml` change. Third C6 live cap, after 300k and 600k.

```
ASCC_MODEL=deepseek-v4-flash
ASCC_WATCHDOG_TOKENS=1200000
ASCC_WATCHDOG_SEC=3600
```

Why: 600k cut T20 C6 at p10/12 with authentic seals on disk
(`matrix_llm_20260821T055441Z.json`). This arm asks whether C6 can write
`ticket.json` if allowed ~2× that budget. Tokens still counted. Not an
ACON comparison. If it still cannot finish, that is a cost result: last-k
of bulky packets does not scale on this task.
