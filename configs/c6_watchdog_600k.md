# Named live arm: C6 with 600k token watchdog

Not a `default.yaml` knob change. Episode kill via env:

```
ASCC_MODEL=deepseek-v4-flash
ASCC_WATCHDOG_TOKENS=600000
ASCC_WATCHDOG_SEC=3600
```

Why: overnight 300k cut T20 C6 at p06 (`matrix_llm_20260816T172608Z.json`) and T31 C6 before `answers.json` (`matrix_llm_20260816T172217Z.json`). Those are watchdog labels, not policy fails.

This arm asks whether live C6 can finish T31/T20 when allowed ~2× the overnight cap. Still count all tokens. Still not an ACON comparison.
