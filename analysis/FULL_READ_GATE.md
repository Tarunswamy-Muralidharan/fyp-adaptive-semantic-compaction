# Full-read coverage gate (`code_harvest_full_read`) — oracle results, 2026-09-10

Opt-in knob, default off; `configs/default.yaml` untouched. Arm `C3_consts_fullread` = `C2_consts_only` + `code_harvest_full_read: true`. Paired oracle variant `ASCC_ORACLE_PAGES=1` follows every scripted `read_file` with continuation pages until EOF (the tool caps `limit` at 400; T22 refs are 922 lines, so 3 pages per ref, 24 read steps instead of 8).

**Rule.** A `read_file` page whose header says `lines a-b of N` with a>1 or b<N binds nothing. Its constants are parked per path. When the union of pages read for that path covers 1..N, everything parked binds at once (facts flow into slots; older pages are then certified by the existing retroactive cover through `dump_supports_fact`). v1 of this gate judged each page alone and never certified a paged file (`knob_sweep_20260910T122627Z.json`: C3 paged FAIL, peak 24,548) — superseded by the union rule. v2 (union rule alone) passed paged at 30,065 (`…122950Z`) but certified the LAST page for constants that live on page 1, freeing the wrong dump. v3 adds (a) `const:` support in `dump_supports_fact` (a dump supports `const:<file>:<NAME>:<v>` only if it is a dump of that file containing the `NAME = v` line) so the retroactive cover certifies the right page, and (b) strict attribution under the flag: the newest dump keeps only const facts its own text supports. v3 is what ships; tables below are v3.

## T22 ref_chain, default oracle script (one 400-line page per ref, RATE at line 177)
| task | arm | peak | total | verify | artifact |
|---|---|---:|---:|:--:|---|
| T22 | A0_baseline | 29,019 | 136,011 | pass | `20260910T123737Z` |
| T22 | C2_consts_only | 4,959 | 39,981 | pass | `20260910T123737Z` |
| T22 | C3_consts_fullread | 29,042 | 136,238 | pass | `20260910T123737Z` |

## T22 ref_chain, `ASCC_ORACLE_PAGES=1` (every ref read to EOF in 3 pages)
| task | arm | peak | total | verify | artifact |
|---|---|---:|---:|:--:|---|
| T22 | A0_baseline | 24,525 | 479,711 | FAIL | `20260910T123756Z` |
| T22 | C2_consts_only | 20,446 | 390,983 | pass | `20260910T123756Z` |
| T22 | C3_consts_fullread | 22,789 | 413,526 | pass | `20260910T123756Z` |

## Regression, default oracle (flag must be inert where no partial code read occurs)
| task | arm | peak | total | verify | artifact |
|---|---|---:|---:|:--:|---|
| T20 | A0_baseline | 13,668 | 181,951 | pass | `20260910T123832Z` |
| T20 | C2_consts_only | 13,668 | 181,951 | pass | `20260910T123832Z` |
| T20 | C3_consts_fullread | 13,668 | 181,951 | pass | `20260910T123832Z` |
| T21 | A0_baseline | 7,347 | 33,759 | pass | `20260910T123832Z` |
| T21 | C2_consts_only | 7,553 | 35,216 | pass | `20260910T123832Z` |
| T21 | C3_consts_fullread | 7,553 | 35,216 | pass | `20260910T123832Z` |
| T30 | A0_baseline | 10,292 | 77,873 | pass | `20260910T123832Z` |
| T30 | C2_consts_only | 10,292 | 77,873 | pass | `20260910T123832Z` |
| T30 | C3_consts_fullread | 10,292 | 77,873 | pass | `20260910T123832Z` |
| T31 | A0_baseline | 10,125 | 162,881 | pass | `20260910T123832Z` |
| T31 | C2_consts_only | 10,125 | 162,881 | pass | `20260910T123832Z` |
| T31 | C3_consts_fullread | 10,125 | 162,881 | pass | `20260910T123832Z` |

## Reading
- **Shipped C4 (A0) FAILS under paged reads.** Finalizer wrote `RATES = [0, 0, 0, 0, 0, 0, 797, 911]` (`trajectories/T22_C4_oracle_s0_20260910T122936Z/workspace/target.py`): only the last two refs survive. With 24 read steps the recency window (k=8) holds r06 p2-3, r07 x3, r08 x3; every earlier page is extractively clipped to 1,600 chars and, with no bound fact to anchor on, the `RATE_Rnn = v` line at ~line 177 is cut. INFORMATION failure of the window without a recogniser. `compact_events` is empty: the loss is the clip, not the gate.
- **consts-only (C2) passes both ways** but its paged peak is 20,446 vs 4,959 unpaged: pages 2-3 of each ref contain no constant, so they are never covered and ride raw in the window. The recogniser only certifies what it can name.
- **Full-read gate (C3): safe, slightly dearer.** Unpaged it refuses every 400-of-922 page, frees nothing, and sits at the shipped peak (29,042). Paged it passes at 22,789 — below the failing shipped C4 (24,525), above consts-only (20,446). The gap is the deferral: page 1 rides raw for two extra steps until page 3 completes the file and the const-aware retroactive cover certifies it. It closes the premature-free hole (the DeepSeek 15-line-page mechanism) at the price of freeing nothing until the agent has actually read the file to the end.
- **Regression:** T20/T21/T30/T31 identical across A0/C2/C3 except T21 +2.8% for both C2 and C3 (the code-harvest cost already recorded for C2; the flag adds nothing on top).

## Not claimable
- No live run of C3 exists. Live compute was unavailable (InferX tenant quota; OpenRouter free cap).
- The paged oracle is a scripted reader, not model behaviour; it shows the mechanism, not a rate.
- These are single deterministic oracle runs; no variance to report.
