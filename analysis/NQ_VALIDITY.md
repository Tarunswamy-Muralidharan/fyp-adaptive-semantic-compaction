# Our official-NQ experiment never actually ran their benchmark (2026-09-09)

## The numbers

`nq_multi_8/test.jsonl`, split with ACON's own `split_qs`, matched against our
`analysis/wiki_cache/`:

| | count | |
|---|---:|---|
| questions in the test set | **800** | |
| questions with **any** cached passage | **40** | **5%** |
| of those, passages containing the gold answer | **14** | 35% |
| **extractive ceiling over all questions** | **14 / 800** | **2%** |

## What this means

We reported "official ACON `nq_multi_8`: C0 mean EM 0.667, C4 0.167, C4N 0.167" and drew
the conclusion *we do not beat ACON*. That conclusion is **not supported**, because the
experiment had essentially no retrieval corpus. For 95% of questions the agent received
**no passage at all**, and for most of the rest the passage did not contain the answer.

So the run did not measure "does compaction preserve retrieved evidence." There was
almost no retrieved evidence. It measured how context manipulation perturbs the model's
**parametric recall** — a different thing.

C0's 0.667 is largely the model answering from its own weights. C4's 0.167 is that same
parametric answering degraded by aggressive context manipulation, not by loss of
evidence, because there was scarcely any evidence to lose.

## Claim changes — BOTH directions

- **Withdraw:** "we lose to ACON on official nq_multi_8." We never ran their benchmark.
- **Do NOT substitute:** "so we might beat them." Equally unsupported. The test was
  invalid in both directions and tells us nothing about relative performance.
- The correct statement is: *official NQ remains unrun; our attempt lacked the retrieval
  corpus their protocol assumes.*

This supersedes the ACON-NQ rows in `analysis/COMPARE_PUBLISHED.md` and the P1 section's
use of NQ as evidence that coverage gating fails on unlabelled prose. **That inference is
also unsafe** — the prose harvest could not fail on passages that were never fetched.
(The C4N decoy-capture result on T20/T30/T31 is unaffected; those corpora are real.)

## Why we could not just fix it with a better recogniser

A prose recogniser was built (`harness/slots.py:_harvest_prose_answer`, opt-in
`prose_harvest`): extractive sentence selection by IDF-weighted lexical overlap, no model
call. Offline sweep on the passages we do have:

| scorer | top-1 | top-3 | top-5 | top-8 |
|---|---:|---:|---:|---:|
| plain overlap | 20% | 20% | 40% | 40% |
| IDF-weighted | 20% | 20% | 40% | 40% |

Two separate bugs were found and fixed while building it: the `QUERY=` header echoes the
question and always won the overlap score; and our question splitter concatenated all
eight questions instead of splitting on `;` (ACON splits on `;`).

But the recogniser is not the binding constraint. **The corpus is.** No extractive method
can exceed a 2% ceiling when the answer is absent from 98% of contexts.

## The actual blocker, and it is fixable

To genuinely attempt their benchmark we need retrieval coverage, not a better shredder:

- fetch Wikipedia extracts for all 800 questions (the fetcher already exists,
  `eval/acon_nq.py:wiki_extract`, and caches). ~800 calls, free, roughly 15-25 minutes.
- then re-measure gold-in-passage. If it lands in a usable range, the extractive
  recogniser and the C0/C3/C4 comparison become meaningful **on their task and their
  scorer**.
- even then it is not their published setup: they use gpt-4.1 and the full wiki-18
  index; we would have a free Qwen and Wikipedia extracts. The defensible claim would be
  *"on ACON's task and scorer, under matched conditions, our policy dominates an
  ACON-style baseline"* — never *"we beat ACON's published number."*

---

## FIXED (2026-09-09): coverage 5% -> 98%

`eval/nq_prefetch.py` fetched Wikipedia extracts for every question in the test split:
785 fetched, 15 no-hit, cache now 1,582 files.

| | before | after |
|---|---:|---:|
| questions with a passage | 40 (5%) | **785 (98%)** |
| gold answer present in its passage | 35% of those | 29% of those |
| **extractive ceiling over all 800** | **2%** | **28%** |

The benchmark is runnable for the first time. Previous NQ numbers in this repo were taken
under 5% coverage and must not be cited.

### The remaining caveat, stated plainly

The gold answer appears in only **29%** of fetched passages. Wikipedia search extracts are
a weaker retriever than the wiki-18 index ACON's protocol assumes, so a large part of any
EM score will still come from the model's parametric knowledge rather than from context.

This means:

- The **comparison** C0 vs C3 vs C4 is now fair: every condition sees the same real
  passages, so a drop in EM under compaction is attributable to compaction.
- The **absolute EM** is not comparable to ACON's published figures, and must never be
  presented as such. Different retriever, different model.
- The honest claim shape remains: *"on ACON's task and scorer, under matched conditions,
  policy X versus policy Y"* — never *"we beat ACON."*
