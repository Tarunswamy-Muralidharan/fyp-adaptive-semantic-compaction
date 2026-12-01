# Curated live C0 / C4 / C6 (do not mix snapshots)

Full dump of every matching `matrix_llm_*.json` row:
`analysis/live_scoreboard_20260825T085225Z.json`.

Transport / watchdog / early probes stay in that dump and are **out** of the method table below.

## DeepSeek-V4-Flash (second column)

| Task | C | ok | Peak | Total | Steps | Reason | Artifact |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| T30 | C0 | yes | 49241 | 231830 | 16 | verified | matrix_llm_20260816T142646Z.json |
| T30 | C4 | yes | 7488 | 32218 | 28 | verified | matrix_llm_20260816T141411Z.json |
| T30 | C6 | yes | 48738 | 314875 | 19 | verified_on_write | matrix_llm_20260816T171914Z.json |
| T31 | C0 | yes | 88753 | 532508 | 18 | verified_on_write | matrix_llm_20260816T152631Z.json |
| T31 | C4 | yes | 6618 | 43021 | 28 | verified_on_write | matrix_llm_20260816T152350Z.json |
| T31 | C6 600k arm | yes | 46313 | 362164 | 18 | verified_on_write | matrix_llm_20260821T054826Z.json |

T20 C6 on this snapshot: watchdog at p06 (300k) and p10 (600k). **Not in the method table.**

## Qwen no-thinking (locked column) — T20 C4 headline

| Task | C | ok | Peak | Total | Steps | Artifact |
| --- | --- | --- | ---: | ---: | ---: | --- |
| T20 | C0 | yes | 121995 | 1127759 | 18 | matrix_llm_20260814T065620Z.json |
| T20 | C4 sketch-pack | yes | 11937 | 95389 | 18 | matrix_llm_20260814T152638Z.json |

## Oracle C6 (finalizer cannot re-read)

T20/T30/T31 C6 fail: `matrix_oracle_20260816T161323Z.json`.  
T21 C6 fail leftovers BATCH_LIMIT/VAT_BPS/summary.json: `matrix_oracle_20260823T151728Z.json`.

## InferX 2026-08-25

Tenant quota still exceeded on all catalog ids, including `deepseek-v4-flash-0731`. Free `deepseek-v4-flash` still not in catalog. No new live episode today.
