# How large a verbatim window has to be (20260920T143704Z, oracle backend, $0)

**What this is.** `C1_k<n>_obs` keeps the last *n* tool observations verbatim and runs no
compressor: the zero-compressor eviction baseline that recent work reports as competitive with
summarisation. Here *n* is swept on four tasks whose working set is known by construction.

**What it is not.** Every row is an ORACLE run: a fixed local script, no model, no re-reading,
no change of plan. It measures what survives compaction, not how an agent behaves. No sentence
from this file may be written as a policy result about a model. The live cells that would test
the same thing on Codestral are registered in `analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`
(P13, P14) and have not run.

## Pass / fail and peak prompt tokens by window size

| task | working set (pages) | k=4 | k=6 | k=8 | k=10 | k=12 | k=16 | k=24 | k=32 | full history |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T22 | 8 | fail 14,382 | fail 21,508 | PASS 28,636 | PASS 28,766 | PASS 29,004 | PASS 29,035 | PASS 29,035 | PASS 29,035 | PASS 29,035 |
| T31C | 16 | fail 22,198 | fail 33,217 | fail 44,236 | fail 55,255 | fail 66,274 | PASS 88,312 | PASS 92,218 | PASS 92,218 | PASS 92,218 |
| T32C | 24 | fail 22,204 | fail 33,223 | fail 44,242 | fail 55,261 | fail 66,280 | fail 88,318 | PASS 132,394 | PASS 133,768 | PASS 133,768 |
| T23 | 42 | fail 7,062 | fail 10,301 | fail 13,225 | fail 16,514 | fail 19,438 | fail 25,125 | fail 36,791 | fail 47,733 | PASS 61,375 |

## The smallest window that holds each task equals its working set

| task | working set | smallest passing k | its peak | certified arm | its peak | certified / smallest-passing | full history |
|---|---:|---:|---:|---|---:|---:|---:|
| T22 | 8 | 8 | 28,636 | C4_consts_visited | 5,094 | 18% | 29,035 |
| T31C | 16 | 16 | 88,312 | C7_full | 10,161 | 12% | 92,218 |
| T32C | 24 | 24 | 132,394 | C7_full | 7,764 | 6% | 133,768 |
| T23 | 42 | none at k <= 32 | - | C4_consts_visited | 12,136 | - | 61,375 |

## Reading

On these four corpora the smallest verbatim window that answers the task is exactly the number
of pages the task requires to be simultaneously available: 8 for the eight one-page references,
16 for the eight two-hop questions (a clue page and an evidence page each), 24 for the twelve
two-hop questions, and more than 32 for the sixteen references that span 42 pages. Nothing is
fitted here; the sweep is a grid and the working set is a property of the corpus.

By the time the window is large enough, it has stopped saving anything. On the 12-hop task the
smallest window that answers all twelve peaks at 132,394 against full history's 133,768, a
saving of 1%. The certified policy answers the same task at 7,764, which is 6% of that window's
peak, because it frees each page once a named fact has been extracted from it and traced back.
The failure mode is visible in the artifacts: a window arm writes the answers it can still see
and zeros for the rest.

**Why the correspondence is exact, and where it would break.** The oracle script reads every required
page and only then writes the answer, so at the moment of the write the pages holding the facts are the
last N observations, and a window of N-1 has already dropped the earliest of them. The read order is
what fixes N, and it is visible in the traces: T22 reads its 8 reference files consecutively at the end
(11 distinct pages in the episode, N=8), while T31C interleaves clue and evidence page per question, so
the 8 evidence pages are spread across 16 observations and a 8-page window holds only the last four
questions (18 distinct pages, N=16); T32C is the same shape at 12 questions (26 distinct pages, N=24)
and T23 reads 42 reference pages (45 distinct pages, N=42)
[`analysis/matrix_oracle_20260920T143807Z.json`, `...T052322Z.json`, and the `.trace.jsonl` of each
run]. The equality is therefore a
property of a read-all-then-write procedure, not a law about agents. A model that interleaves writing
with reading needs a smaller window, and one that re-reads needs a larger one; both are live questions
that P13 and P14 would answer and neither has been run. What does not depend on the procedure is the
second column of the table below it: once the window is large enough to hold the working set, its peak
is within 1 to 5 per cent of full history, so the saving is gone.

This is an information-availability statement about these four corpora under a fixed script. It
does not say a model would behave this way, and it does not compare against any published
system's numbers.

Artifacts: knob_sweep_20260920T051110Z.json, knob_sweep_20260920T052435Z.json, knob_sweep_20260920T143358Z.json, knob_sweep_20260920T143533Z.json; full-history rows from matrix_oracle_20260910T091746Z.json, matrix_oracle_20260915T144804Z.json, matrix_oracle_20260920T052322Z.json.
