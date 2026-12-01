# RQ2 codebook

Source: [`analysis/rq2_codebook.json`](rq2_codebook.json)  
Method: manual labels from `result.json` + `verify_stdout` + `tool_trace` + `slots.facts`.  
Scope: failed C1/C2/C3 and failed C4 on T02 / T20 / T30 / T31 (`n_labelled=53`).  
PROTOCOL categories 1–8. Multi-label. Label 8 is excluded from method claims.

## Label counts by condition

| Label | Meaning | C1 | C2 | C3 | C4 |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Lost goal / acceptance constraint | 0 | 0 | 0 | 1 |
| 2 | Lost error / stack / test name | 2 | 2 | 2 | 1 |
| 3 | Lost identifier / path / ID | 15 | 5 | 12 | 5 |
| 4 | Lost plan / progress state | 2 | 0 | 2 | 3 |
| 5 | Repeated already-finished work | 2 | 0 | 0 | 0 |
| 6 | Compressor hallucination / invented state | 0 | 2 | 1 | 1 |
| 7 | Context collapse / over-brief rewrite | 0 | 3 | 3 | 3 |
| 8 | Other (harness or tool bug) | 4 | 0 | 1 | 8 |
| | **rows** | **19** | **5** | **13** | **16** |

Counts are label occurrences, not exclusive partitions.

## Method-claim note

Thirteen rows are label 8 only (Zenmux/NVIDIA 429, InferX connection/timeout, T31 C4 `APIConnectionError`, early oracle notes-padding). They stay in the JSON and are not used as C1–C4 information-loss evidence.

On the remaining 40 rows, identifier loss (3) is the modal C1/C2/C3 failure. C2/C3 live T20 add hallucination (6) + over-brief rewrite (7). C1 live T20 adds repeated packet reads (5) until `cap_exceeded`.

Every cell cites a `trajectories/*/result.json` path in the JSON `rows[].artifact` field.
