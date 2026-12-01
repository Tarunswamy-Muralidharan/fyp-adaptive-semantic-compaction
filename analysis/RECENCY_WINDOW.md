# The raw recency window is load-bearing and cannot be replaced by facts

Four configurations, two tasks, one model (`Qwen3.6-35B-A3B-FP8`, thinking suppressed).
All measured live. **All four fail the same way.**

## Why we tried

C4's peak cost decomposes as:

| component | cost |
|---|---|
| protected slots | ~200-500 tokens |
| sketches of old dumps | ~324 tokens for 12 files |
| **raw recency window (`k_raw=2`)** | **~8k tokens per dump — effectively the whole bill** |

Every optimisation before this touched the negligible terms. The window was never
compressed — it is kept fully raw, inherited from last-k thinking.

## What we tried, in order

| # | configuration | steps | outcome |
|---|---|---:|---|
| 0 | `k_raw=2` raw window (**shipped**) | **25** | **pass**, peak 7,895, total 34,394 |
| 1 | `k_raw=0` (delete window) | 237 | pass but total **+262%** |
| 2 | + visited-set (procedural memory) | 497 (T31) | fail, 0 evidence reads |
| 3 | + 400-char extract of newest step | 633 (T31) | fail, 0 evidence reads |
| 4 | + graded window, **fact-anchored** | 227+ (T30) | fail, never writes answers |

Configuration 4 is the strongest version: newest observation rendered at 1000 chars,
previous at 400, grading done at render time from `raw_backup`, and every line that
produced a harvested fact force-included so it can never be truncated away
(`compactor/extractive.py`, `anchors=`). Verified before running: 4,368 rendered chars
with the `ANSWER=` lines visible.

Anchoring measurably helped — coverage went from "loops on q01-q04" to "reads all eight
files" — and it still did not finish. It gathered every answer and then re-read all eight
files 28 times instead of writing them out.

## The finding

**Preserving the facts is not sufficient. The verbatim recent transcript does a
different job, and nothing we substituted for it worked.**

In configuration 4 the agent had, simultaneously: every answer in `FACTS`, an
`ALREADY_DONE` list naming the files it kept re-reading, a `LAST_ACTION` receipt, and the
answer-bearing source lines rendered in the extract. It still could not transition from
gathering to writing.

This contradicts the assumption underlying slot-based compaction generally — ours
included, and arguably Constraint Pinning ([2606.22528](https://arxiv.org/abs/2606.22528))
— that if you retain the important content you can discard the transcript. On this
evidence you cannot: the transcript carries *procedural* information (what phase am I in,
what kind of move comes next) that a fact store does not encode.

## Bugs found and fixed while establishing this

1. **Compaction-time grading degenerates.** A step is sketched once and never revisited,
   so grading by recency must happen at render time from `raw_backup`, not at compaction.
2. **`extractive_keep` silently dropped the answer.** The `ANSWER=` line matched none of
   its signal patterns and was absent from every extract under a 4000-char budget. The
   agent's re-reading was rational — the answer genuinely was not in its context. Fixed
   by fact-anchoring.

Bug 2 is worth its own note: an extractor that drops the line its own fact came from will
produce exactly this failure, and the symptom (agent loops) looks nothing like the cause
(extract is lossy at the anchor).

## Status

Nothing promoted. `configs/default.yaml` keeps `k_raw: 2`. `recency_extract`,
`visited_set`, `last_extract_chars` and `pointer_hint` are all opt-in, default off.

**The honest cost conclusion: the raw recency window is the price of a working agent, and
on this evidence it is not compressible by fact preservation.** Any further attempt should
attack a different term, or accept the window and compress *within* it losslessly
(untested, and the codec work showed the model cannot read encoded text).

Single model, two tasks. A stronger model may tolerate a compressed window; that is the
obvious next test when compute allows.

---

## The window knob was `window.k`, not `k_raw` (2026-09-09)

I swept `k_raw` and `ingest_chars`, concluded the recency window was the cost, and never
touched the parameter that sets its size. `k_raw` governs only *compaction eligibility*
(`steps[:-k_raw]`); the rendered window is `tail = rest[-self.k:]` at
`compactor/policies.py:691`, and `window.k` defaults to **8**.

### Oracle: large gains

| task | `k=8` (shipped) | `k=1` | peak cut |
|---|---:|---:|---:|
| T20 | 13,668 | 6,689 | **−51.1%** |
| T30 | 10,292 | 6,490 | **−36.9%** |
| T31 | 10,125 | 6,270 | **−38.1%** |

All pass. `k=4` and `k=2` are nearly free (−2 to −3%); the gain is concentrated at `k=1`.
Artifact `knob_sweep_20260909T084837Z.json`.

### Live: the gain does not transfer

| T30 live | success | peak | total | steps |
|---|---|---:|---:|---:|
| `k=8` shipped | yes | 7,895 | 34,394 | **25** |
| `k=1` | yes | **7,685 (−2.7%)** | 40,550 (**+18%**) | 32 (+28%) |
| `k_raw=0` (no window at all) | yes | 2,849 | 124,475 | 237 |

Live, `k=1` is roughly **neutral to slightly worse**: peak barely moves, total rises 18%,
steps rise 28%. The oracle's −37% did not materialise, because under the live run
compaction already keeps the uncompacted set small, so `k=8` rarely binds.

### What this DOES establish: the threshold is exactly one

`k=1` **passes** (32 steps) where `k_raw=0` **catastrophically fails** (237 steps, and on
T31 never finishes at all across four configurations).

> **One raw observation is necessary and sufficient for the action-feedback channel.
> Beyond one is mostly waste; below one is catastrophic.**

That is a sharper statement than "the window is load-bearing", and it is the useful form:
it says exactly where the cliff is, and it is consistent with all five configurations
tested (k=8, k=4, k=2, k=1, k_raw=0).

### Third consecutive oracle-to-live transfer failure — a methodological finding

| oracle claim | live outcome |
|---|---|
| `k_raw=0`: −44 to −58% peak | peak −64% but total **+262%** |
| graded window: −55 to −58% peak | fails outright, 227+ steps |
| `window k=1`: −37 to −51% peak | −2.7% peak, total **+18%** |

**Oracle gains systematically overstate live gains in this harness**, because the fixed
tool script produces different compaction patterns from a model choosing its own actions.
Every oracle-only saving in this repo should be labelled as such, and no oracle number
should be reported as a cost result without a live confirmation. This applies to our own
headline numbers.
