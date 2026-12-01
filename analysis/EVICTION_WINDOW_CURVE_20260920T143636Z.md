# How large a verbatim window has to be (20260920T143636Z, oracle backend, $0)

**What this is.** `C1_k<n>_obs` keeps the last *n* tool observations verbatim and runs no
compressor: the zero-compressor eviction baseline that recent work reports as competitive with
summarisation. Here *n* is swept on four tasks whose working set is known by construction.

**What it is not.** Every row is an ORACLE run: a fixed local script, no model, no re-reading,
no change of plan. It measures what survives compaction, not how an agent behaves. No sentence
from this file may be written as a policy result about a model. The live cells that would test
the same thing on Codestral are registered in `analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`
(P13, P14) and have not run.

## Pass / fail and peak prompt tokens by window size

| task | required pages | k=4 | k=6 | k=8 | k=10 | k=12 | k=16 | k=24 | k=32 | full history |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T22 | 8 | fail 14,382 | fail 21,508 | PASS 28,636 | PASS 28,766 | PASS 29,004 | PASS 29,035 | PASS 29,035 | PASS 29,035 | PASS 29,035 |
| T31C | 8 | fail 22,198 | fail 33,217 | fail 44,236 | fail 55,255 | fail 66,274 | PASS 88,312 | PASS 92,218 | PASS 92,218 | PASS 92,218 |
| T32C | 12 | fail 22,204 | fail 33,223 | fail 44,242 | fail 55,261 | fail 66,280 | fail 88,318 | PASS 132,394 | PASS 133,768 | PASS 133,768 |
| T23 | 16 | fail 7,062 | fail 10,301 | fail 13,225 | fail 16,514 | fail 19,438 | fail 25,125 | fail 36,791 | fail 47,733 | PASS 61,375 |

## The smallest window that holds each task, against a certified policy

| task | smallest passing k | its peak | certified arm | its peak | certified / smallest-passing | full history |
|---|---:|---:|---|---:|---:|---:|
| T22 | 8 | 28,636 | C4_consts_visited | 5,094 | 18% | 29,035 |
| T31C | 16 | 88,312 | C7_full | 10,161 | 12% | 92,218 |
| T32C | 24 | 132,394 | C7_full | 7,764 | 6% | 133,768 |
| T23 | none at k <= 32 | - | C4_consts_visited | 12,136 | - | 61,375 |

## Reading

The verbatim window has to grow with the working set, and once it does its peak converges on
full history: on the 12-hop task the smallest window that answers all twelve peaks at 132,394
against full history's 133,768, a saving of 1%. The certified policy answers the same task at
7,764. On the 16-reference task, where the 16 files span 42 pages, no window up to 32
observations answers it at all, while the two constant-harvesting arms do, at about a fifth of
full history's peak. The mechanism is visible in the failures: a window arm writes the answers
it can still see and zeros for the rest.

This is an information-availability statement about these four corpora under a fixed script. It
does not say a model would behave this way, and it does not compare against any published
system's numbers.

Artifacts: knob_sweep_20260920T051110Z.json, knob_sweep_20260920T052435Z.json, knob_sweep_20260920T143358Z.json, knob_sweep_20260920T143533Z.json; full-history rows from matrix_oracle_20260910T091746Z.json, matrix_oracle_20260915T144804Z.json, matrix_oracle_20260920T052322Z.json.
