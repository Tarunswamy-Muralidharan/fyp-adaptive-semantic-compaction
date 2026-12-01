# C4 vs C6 (overnight)

Oracle isolation (finalizer cannot re-read disk): `matrix_oracle_20260816T161323Z.json`

| Task | C4 | C6 |
| --- | --- | --- |
| T20 | pass 13668 | fail 45187 last-six seals |
| T30 | pass 10292 | fail 45960 7/8 |
| T31 | pass 10125 | fail 44222 4/8 |

Live DeepSeek T30: C6 **pass** by re-read. `matrix_llm_20260816T171914Z.json` peak 48738 total 314875 vs C4 `matrix_llm_20260816T141411Z.json` 7488 / 32218 vs C0 `matrix_llm_20260816T142646Z.json` 49241 / 231830.

C6 does not beat C4 on cost. C6 ties C0 success when the agent re-reads, at ~C0 peak and **higher** total.

## 2026-08-21 600k arm

Live T31 C6 **pass** `matrix_llm_20260821T054826Z.json` peak 46313 total 362164 vs C4 6618/43021 vs C0 88753/532508.

Live T20 C6 `watchdog_tokens` `matrix_llm_20260821T055441Z.json` at 10/12 seals — not a policy result.
