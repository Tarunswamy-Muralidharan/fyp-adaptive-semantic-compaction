# Can we beat published numbers?

**Status: revised 2026-09-21.** Short answer: **no - and the question is now stated more carefully.**
We have never run AppWorld, OfficeBench, SWE-bench or GAIA. On the one published benchmark we did run
properly - ACON's own `nq_multi_8` at 98% retrieval coverage - our policy loses on every axis (see
"PENDING REVIEW" below). What this file records is what each published number actually measures, what
ours measures, and why the two must not be subtracted.

**What changed on 2026-09-21.** `analysis/DIFFERENTIATION_20260921.md` found that this file's ACON
figures were TIER 4 - quoted from no text on this machine - which made our headline comparison
("-75.8% against ACON's -54.5%") unsourced. Five comparator papers were then read in full. The
figures survive: **26-54% and -54.5% are real, verbatim in ACON v3, and reproduce arithmetically
from their tables** (re-checked against the retained extract this session: `10.35 -> 4.71` = 54.5%,
`9.93 -> 7.33` = 26.2%). The *comparison* does not survive: the two percentages have different
denominators, tasks, models and peak definitions. Every cross-system delta has been removed from this
file and replaced by the denominators, side by side.

**Tier key.** TIER 1 = their code or config on disk, quotable by file and line. TIER 2 = their full
text, read and cited by section. TIER 3 = abstract only - **an abstract can never support a claim
that a system does *not* do something**. TIER 4 = neither, and a TIER 4 number may not be printed.

## What the papers actually claim

| Paper | Bench and scale | Their number, with its denominator | Tier / source |
| --- | --- | --- | --- |
| ACON (Kang et al., arXiv:2510.00615v3, ICML 2026) | AppWorld 168 test-normal / OfficeBench 95 / 8-objective QA 100; gpt-4.1 as **both** agent and compressor | **-26% to -54% peak tokens** against an uncompressed-context baseline, success close to no-compression. "Peak tokens" = the maximum tokens in any single *agent* sequence, **excluding system prompts**; the compressor's own calls never enter it. Range ends: 26.2% on AppWorld average (9.93k -> 7.33k), 54.5% on 8-objective QA (10.35k -> 4.71k, where EM/F1 also edge above the uncompressed baseline, 0.373/0.494 vs 0.366/0.488). | **TIER 2**, read 2026-09-21; sections 4.2 and B.2, Tables 1 and 2(b). Extract retained (`acon_v3.txt`, `acon_v3.html`). |
| LRE (Lia and Mazumder, arXiv:2606.20954v2) | AppWorld test-normal 168, gpt-4.1-mini agent / gpt-4o judge, 2048-token budget, task-goal completion recovered by replay | **93% of full-history accuracy** (41.1 vs 44.0) at **0.00 compressor calls** per task, against 26.2 for its ACON-style compressed arm at 5.45 calls. Peak: mean prompt 6.91k vs 9.23k full history (-25%); worst-case peak 15,388 vs 25,043 (-38.6%). Their headline "52%" is measured against **ACON's** worst-case peak (31,918), *not* against full history. On Hard tasks LRE (14.3) trails plain FIFO recency (17.5). | **TIER 2**, read 2026-09-21; Tables 2 and 9. Extract retained (`lre2.txt`). |
| the Elasticizer (Liao et al., arXiv:2606.31564, "ACE") | GAIA / HLE / WebShop / WebWalkerQA / xBench-DS / BrowseComp-ZH; GPT-4.1 and Gemini-3.1-flash-lite-preview | An **accuracy** claim, not a saving: GAIA All 38.8 -> 42.4 (GPT-4.1) and 46.1 -> 52.7 (Gemini) over ReAct. The only token metric in the paper is "the average per-step input token length of the main LLM", which excludes its own per-step elasticizer call (same model as the agent) and its per-step GPT-4o abstraction call - and which the authors concede "overtakes that of the baselines" as the task proceeds. No error bars, no seeds, no significance tests, no code release. | **TIER 2**, read 2026-09-21; sections 4.1-4.5, Tables 1, 5, 6. Extract retained (`ace.txt`). |
| TRACER (arXiv:2608.29363) | 120 enterprise queries (80 train / 40 held out) + 5 LOCA-bench environments; Claude Sonnet 4.6 agent | **-29% to -46% total session tokens** against keeping all context, at comparable or higher success; **+15-18 *percentage points*** of the keep-all baseline over a static tool-type policy (relative, that is 17-25% - do not quote it as a relative figure). The paper does not state whether its compressor backends' own LLM tokens enter the reported ratio. | **TIER 2** via the arXiv HTML view, read 2026-09-21; **; local extract in `refs/papers/`**, so figures and appendix detail remain unverified. |
| VISTA (arXiv:2606.30005) | LOCA-Bench 75 (Gemini-3-Flash); BrowseComp-Plus 150 and GAIA 165 (DeepSeek-V4-Pro) | An **accuracy** claim: LOCA-Bench 22.7 -> 50.7% at 3.51M -> 2.86M trajectory tokens (-18.5%); BrowseComp-Plus 58.0%. On GAIA it spends **more** tokens than its baseline. | **TIER 2** via the arXiv HTML view (v1 and v5), read 2026-09-21; **; local extract in `refs/papers/`**, and the two versions disagree on the GAIA row - do not quote a precise GAIA figure. |
| AgentDiet (Xiao et al., 2025) | SWE-bench Verified / Multi-SWE | -40% to -60% input tokens, Pass% held | **TIER 3 at best, second-hand.** The only record on this machine is `notes/gc-framing.md:23`; nothing was re-opened in the 2026-09-21 round. **Not usable in any comparison.** |
| ReSum (Wu et al., 2025) | GAIA / BrowseComp | +~4.5 pp accuracy vs ReAct (not a peak cut) | **TIER 3 at best, second-hand** (`notes/gc-framing.md:23`). **Not usable in any comparison.** |

## Why our percentage and their percentage cannot be subtracted

| | ACON's -54.5% | Our peak percentages in this file |
| --- | --- | --- |
| Metric | Peak agent input tokens, **excluding system prompts** (their section B.2) | Peak agent input tokens **including the system prompt**: `peak = max over agent calls of max(local estimate, API prompt_tokens)` (`harness/agent.py:283`, `:292-295`) |
| Compressor tokens | Outside the metric the headline is quoted in. They are charged separately, in the API-cost table ($0.331 no compression -> $0.285 history / $0.272 observation per AppWorld task) | Outside our peak as well, but **inside the episode budget that stops the run**: `total = agent_prompt + agent_completion + compressor_prompt + compressor_completion` (`harness/agent.py:426`), and the watchdog sums the same four terms (`:263`) |
| Baseline | No Compression, i.e. the full uncompressed context | C0 full history, same agent script |
| Tasks | 100 8-objective-QA test tasks over a BM25 retriever on Wikipedia-2018 (Search-R1 style) | 8 questions of one local corpus, or 3-4 items of their `nq_multi_8` |
| Model | gpt-4.1 as agent **and** compressor | Codestral this round; Qwen / DeepSeek rows are frozen history |

Both columns are honest. They are simply different quantities. **Rule for this file and for
`paper/NOVELTY_STATEMENT.md`: if both appear in one table, both denominators appear with them, and no
arithmetic is performed between them.**

We have **not** run AppWorld, OfficeBench, SWE-bench or GAIA. "We beat ACON's 54%" was never a
licensed sentence and is not one now.

## What we measured that they do not publish

**Critical horizon \(N^*\)** = smallest packet-chain length where the policy fails the oracle (same tool script; answer from compacted context only).

Oracle sweep (`python -m eval.horizon`), 2026-08-14:

| N packets | C0 full | C1 last-k | C3 threshold-summary (ACON-like gate) | C5 delayed stub (AgentDiet-like timing) | **C4 slots+mask** |
| --- | --- | --- | --- | --- | --- |
| 6 | pass | pass | pass | **fail** | pass |
| 9 | pass | **fail** | **fail** | fail | pass |
| 12 | pass | fail | fail | fail | pass |
| 15 | pass | fail | fail | fail | pass |
| 18 | pass | fail | fail | fail | pass |

**\(N^*\)**

| Policy | First fail |
| --- | --- |
| C5 AgentDiet-style delay stub | **6** |
| C1 last-k | **9** |
| C3 ACON-style token-threshold summary | **9** |
| C4 (ours) | **> 18** (no fail in sweep) |
| C0 | **> 18** |

C4 peak is **almost flat** (~12.5k–12.8k) while C0 grows linearly (43k → 124k):

| N | C4 peak save vs C0 |
| --- | --- |
| 6 | 71.0% |
| 9 | 80.4% |
| 12 | 85.1% |
| 15 | 87.6% |
| 18 | **89.7%** |

That 89.7% is a number about a **constructed identifier chain** read by a deterministic oracle
script - not about AppWorld, and not about a live agent. It is not set against ACON's range, for the
reasons in the denominator table above. The claim here is not the percentage. It is:

1. **N\*:** published-style last-k / threshold-summary / delay-prune break at 6-9 hops; C4 does not, through 18.
2. **Peak vs N (updated 2026-08-21):** the 2026-08-14 extractive-C4 sweep looked almost flat (~12.5k-12.8k). Post-renderer-fix C4 is **not flat**: 13503 -> 14005 from N=15 to 36, slope **24-27 tok/hop** vs C0 **~6780 tok/hop** (R^2 >= 0.985). ~250x shallower, still linear. Artifacts: `horizon_slopes_20260816T170551Z.json`, `horizon_slopes_20260816T172755Z.json`.

**Correction, 2026-09-21.** This file previously ended that paragraph with "ACON still reports one
average %". That half is **false** and is refuted by the full text: Table 1 breaks AppWorld out by
difficulty band (Average 168 / Easy 57 / Medium 48 / Hard 63) with accuracy, steps, peak and
dependency in every cell for seven methods and two ACON variants, and Figure 6 ablates the
compression threshold against trajectory length. What ACON does **not** report is the survival of a
named identifier as a function of horizon, which is the axis our N\* sweep uses; that absence claim
is licensed, at full-text level [TIER 2].

C5 here is **timing-only** AgentDiet (delay a=2, stub fat dumps). It is not their reflection LLM.
Cite Xiao et al. for the delay idea; do not say we reimplemented AgentDiet, and do not quote their
percentages, which are TIER 3 and second-hand on this machine.

C3 is **threshold + extractive/LLM summary** - ACON's *gate* only, i.e. fire when the length exceeds
`T_hist` / `T_obs`, with `T_hist` = 4096 (AppWorld, OfficeBench) and 2048 (8-objective QA), `T_obs` =
1024 (AppWorld) / 512 (OfficeBench) / 400 (8-objective QA) [TIER 2, their section B.3]. It is **not**
their UT/CO guideline optimisation, which is an offline loop querying an optimiser LLM (o3) over
contrastive trajectories. We did not reimplement UT/CO and make no claim against ACON-UT or ACON-CO.

## 8-objective QA (ACON Table 2b shape)

ACON's lightest published bench is **8-objective QA**: one agent, a search tool, eight questions,
score = EM/F1, headline **-54.5% peak tokens** against no compression (Kang et al., section 4.2;
peak input tokens 10.35k -> 4.71k for ACON-UT history compression, **100 test tasks**, gpt-4.1 as
both agent and compressor, `T_hist` = 2048 for this benchmark). Their run uses a BM25 retriever over
the 2018 Wikipedia knowledge base, following Jin et al. (2025) - i.e. Search-R1 / wiki-18. We do
**not** have that server. [TIER 2, full text read 2026-09-21; every component of this sentence was
checked against the retained extract, including the section number and the baseline.]

We ran the **same task shape** on a local public-fact corpus (`tasks/T30_eight_obj_qa`, 8 questions,
bulky evidence + distractors, Hotpot-style EM). Same agent script for every C (oracle).

**Corpus caveat (added 2026-09-21).** `T30_eight_obj_qa` is the **original, leaky** corpus: it
leaked the other questions' answers and used famous-fact answers. `T30B` closes the leak and `T30C`
makes the answers unguessable codes. Every row below is therefore a *pre-C-variant* number and is
kept only as history; the current figures are in `analysis/CODESTRAL_TABLE.md` (T30C: 3/3 at -83.6%
peak with hop coverage 8/8 of 8) and no QA number here should be quoted without its hop coverage.

| Policy | Success (8/8 EM) | Peak | vs C0 peak |
| --- | --- | --- | --- |
| C0 no compression | yes | 52262 | - |
| C1 FIFO / last-k | no | 45919 | - |
| C3 ACON-like threshold summary | no | 46484 | - |
| C5 AgentDiet-like delay stub | no | 12778 | - |
| **C4 slots + mask** | **yes** | **12656** | **-75.8%** |

**The comparison this file used to draw here is deleted** (`analysis/DIFFERENTIATION_20260921.md`
row 12). It read: "That is a larger peak cut than their reported 54.5%, on the same task family, with
matched success." It is not a licensed sentence. ACON's -54.5% is peak *excluding system prompts*,
over 100 test tasks, on a BM25/Wikipedia-2018 search tool, with gpt-4.1 as agent and compressor. Ours
is -75.8% peak *including the system prompt*, on 8 questions of one local corpus that we have since
retired for leaking its own answers, read by a deterministic oracle script with no model in it. There
is no shared model, corpus, retriever, task count or peak definition, so the two numbers are not
commensurable and the delta must never be printed.

What this row is **not**: their wiki-18 index, their gpt-4.1 agent, their exact eval set, AppWorld, or
OfficeBench.

Live Qwen (must `read_file` every `corpus/q0N.md`; two seeds, temp 0):

| | Seed | 8/8 EM | Peak | Total | Steps |
| --- | --- | --- | --- | --- | --- |
| C0 | 0 | yes | 49618 | 201802 | 14 |
| **C4** | 0 | **yes** | **13629** | **76451** | 21 |
| C3 | 0 | yes | 48880 | 170459 | 14 |
| C0 | 1 | yes | 49618 | 201803 | 14 |
| **C4** | 1 | **yes** | **13629** | **76498** | 21 |

Live C4 vs C0: **−72.5% peak**, **−62% total**, **8/8 both seeds**.  
Sketch-pack C4 live (2026-08-15): peak **7878**, total **47349** vs C0 **49618 / 201802** = **−84% peak**, **−77% total**, 8/8.  
(ACON's -54.5% is not set beside these rows: different metric, corpus, retriever, model and task
count - see the denominator table at the top. These are Qwen runs on the leaky T30 corpus, kept as
history.)

An earlier live C4 probe got 7/8 by grepping the Q1 filename. That run is discarded. After renaming files and requiring the eight reads, C4 is 8/8.

## T31 two-hop 8-objective QA (longer horizon)

Each question is a clue file → evidence file (16 bulky reads). Same 8 answers / EM.

**Oracle**

| C | 8/8 | Peak | vs C0 |
| --- | --- | --- | --- |
| C0 | yes | 92065 | — |
| C1 | no | 44191 | — |
| C3 | no | 44755 | — |
| **C4** (pre retroactive) | **yes** | **11615** | **−87.4%** |
| **C4 + retroactive/pointers** | **yes** | **10125** | **−89.0%** |

**Live Qwen seed 0** (EM-only, same as ACON)

| C | 8/8 | Peak | Total |
| --- | --- | --- | --- |
| C0 | yes | 88909 | 294468 |
| C1 | yes | 46691 | 161179 |
| C3 | yes | 46412 | 872283 |
| **C4** | **yes** | **12000** | **45709** |
| C4 sketch-pack (late verify) | yes | 43516 | 1378323 |

C4 vs C0 live: **−86.5% peak**, **−84.5% total**.  
C3 “succeeds” live only by spending **872k** tokens (summariser). C4 stays under 46k.

(No ACON comparison is drawn here. T31 is the **leaky** two-hop corpus - T31B closes the leak, T31C
makes the answers unguessable codes - and the current Codestral figures are T31C 2/3 at -90.7% with
hop coverage 8/8, or -85.4% at window 4 [`analysis/CODESTRAL_TABLE.md`]. The original T31 -92% was
"the same number for the wrong reason".)

**Live DeepSeek-V4-Flash, matched C0 vs C4 (2026-08-16), same T31:**

| C | 8/8 | Peak | Total | Steps |
| --- | --- | --- | --- | --- |
| C0 | yes | 88753 | 532508 | 18 |
| **C4 retroactive** | **yes** | **6618** | **43021** | 28 |

**-92.5% peak / -91.9% total**, success held - a live DeepSeek-V4-Flash pair on the leaky T31
corpus, measured with our own peak definition. Not comparable with ACON's -54.5%, and not their
wiki-18 / gpt-4.1 / `nq_multi_8` run.

## Official ACON nq_multi_8 (their test.jsonl)

Cloned `microsoft/acon`. Used `experiments/smolagents/data/nq_multi_8/test.jsonl`. Local Wikipedia extracts (no wiki-18 BM25). Qwen. Their `exact_match` / `f1_max`. First 3 test items (24 questions).

**Aggressive C4** (k_raw=2):

| C | mean EM | mean F1 | mean peak | vs C0 peak |
| --- | --- | --- | --- | --- |
| C0 | 0.208 | 0.300 | 10920 | — |
| C4 | **0.000** | 0.000 | 4095 | −62.5% |

Peak cut 62.5% on our own peak definition, but **EM dies**. ACON's claim is a peak cut *with success
held*; this row holds neither their denominator nor their success condition, so it is evidence about
our policy only.

**Gentle C4** (k_raw=8):

| C | mean EM | mean F1 | mean peak | vs C0 peak |
| --- | --- | --- | --- | --- |
| C0 | 0.292 | 0.419 | 9159 | — |
| C4 | 0.250 | 0.405 | 8427 | **−8.0%** |

EM almost held; the peak cut is 8.0%, an order below what the aggressive setting gave, on our own
peak definition.

**Verdict:** we did **not** beat ACON on their official NQ items. gpt-4.1 + wiki-18 is also a stronger agent: on 8-objective QA their table reports EM 0.366 for no compression, 0.373 for ACON-UT and 0.376 for the prompting baseline [TIER 2, Table 2(b)]. T30/T31 stay constructed, and both are the leaky pre-C corpora. AppWorld still not run.

**DeepSeek-V4-Flash + retroactive C4 (3 items, 2026-08-16):**

| C | mean EM | mean F1 | mean peak | mean total |
| --- | --- | --- | --- | --- |
| C0 | 0.667 | 0.700 | 12018 | 90616 |
| C4 | 0.167 | 0.167 | 9318 | 168345 |

Peak cut **22.5%** on our own peak definition. EM **collapsed**. Total cost **rose**. `analysis/acon_nq_20260816T155842Z.json`

**C4N (schema-free LLM harvest, same 3 items, DeepSeek):** `analysis/acon_nq_20260816T163751Z.json` mean EM **0.167**, F1 0.232, peak 9228, total 150983. Same EM collapse as C4-regex. Not an ACON beat. The extractor did not make official NQ safe.

### NQ-shaped constructed isolation (2026-08-16)

Same 8 questions as T30, but `ANSWER=` is stripped and the gold is buried in prose (the official NQ *shape*). Oracle writes notes after each extract; final JSON is from compacted context.

| C | 8/8 | Peak | vs C0 |
| --- | --- | --- | --- |
| C0 | yes | 48778 | — |
| C1 / C3 | no | ~24k | — |
| **C4 retroactive** | **yes** | **6515** | **−86.6%** |

A large peak cut with success held, on the ACON task *shape* and on our own peak definition - still
**not** their `nq_multi_8` + wiki-18 + gpt-4.1 run, and so not a figure that can be differenced
against theirs.

## New control law we actually shipped

**Coverage-gated masking** (`notes/novel-ideas.md`): mask a bulky dump only after it **added a
protected FACT**. Unharvested evidence stays. Inspired by CWL's "don't destroy causality" and the
2026 "agent memory as DB / evidence chain" critique.

**Tier note (2026-09-21).** This heading used to read "(not in ACON)" and the paragraph used to end
"those papers do **not** ship this one-line invertibility test". The ACON half is now licensed at
TIER 2: ACON's only precondition on compressing is a length comparison, and the authors state that
"there is no guarantee that the salient details required for successful task completion are
retained" (section 3.2). The CWL half is **not** licensed - we have not read CWL beyond a note - so
that clause is deleted rather than re-tiered. Nothing here claims priority over the idea of gating a
free; it claims only that the systems we have read in full do not state a per-observation
precondition.

On T20/T30 (facts are extractable) oracle C4 still ~−84% / −80% peak vs C0, success held.  
Live T20 C4 (sketch pack): **pass**, peak **11937**, total **95389** (−90% peak / −92% total vs C0 live).  
On official NQ (no `ANSWER=` field) the gate *should* refuse to shred wiki pages. Live Qwen on NQ is still too weak and noisy to claim an ACON beat.

`analysis/acon_nq_20260814T125724Z.json` (aggressive), `analysis/acon_nq_20260814T130458Z.json` (gentle).

---

## PENDING REVIEW (2026-09-09) — official ACON nq_multi_8, FIRST VALID RUN

Earlier NQ rows in this file were taken at **5% retrieval coverage** and are void
(`analysis/NQ_VALIDITY.md`). After `eval/nq_prefetch.py` raised coverage to **98%**
(785/800 questions, 1,582 cached passages), the benchmark ran properly for the first time.

4 test items = 32 questions, ACON's data, ACON's `split_qs`, ACON's EM/F1 scorer, all
conditions on identical passages. Model: InferX `Qwen3.6-35B-A3B-FP8`, thinking
suppressed. Artifact `acon_nq_20260909T122102Z.json`.

| condition | EM | F1 | peak | total |
|---|---:|---:|---:|---:|
| C0 no compaction | **0.406** | **0.519** | 9,358 | 37,966 |
| C3 threshold summary (ACON-style gate) | 0.312 | 0.422 | **8,618** | 37,863 |
| **C4 (ours)** | 0.281 | 0.342 | 8,795 | **77,767** |

**C4 loses on every axis**: the peak cut is only **6.0%**, EM is down 31% against no-compaction, and
total cost **doubled** (one item thrashed to 175k tokens). For scale, ACON reports -54.5% peak on
their 8-objective QA with gpt-4.1 as agent and compressor and peak measured excluding system prompts
[TIER 2, section 4.2] - a different denominator on a different model, so read it as context for how
far from the published operating point this run sits, not as a delta.

### This is the boundary, now properly measured

The result matches the prediction from P1 and is no longer confounded by a missing corpus:
Wikipedia prose contains none of the planted markers (`ANSWER=`, `{{SEAL}}`, `harbor=`)
that C4's keyed-join recogniser needs. With nothing harvested, the coverage gate cannot
certify a dump as safe to free — so it frees almost nothing (6% saving), and what it does
free costs accuracy.

**Coverage-gated compaction is only viable where the tool layer supplies a recognisable
fact schema. On unstructured prose it is not merely ineffective, it is harmful.**

That is the honest scope statement for the whole method, and it now rests on a valid
experiment rather than an artifact.

### Still forbidden

- "We beat ACON." We do not, on their task, by a wide margin.
- Comparing our absolute EM to their published figures. Different retriever (Wikipedia
  search extracts vs wiki-18; gold present in only 29% of our passages) and a different,
  much smaller model.
- n = 4 items / 32 questions, single seed.

### Follow-up: the prose recogniser does not close the gap

Same 4 items, `ASCC_PROSE=1` enabling `_harvest_prose_answer` (IDF-weighted extractive
sentence selection, no model calls). Artifact `acon_nq_20260909T122444Z.json`.

| C4 variant | EM | F1 | peak | total |
|---|---:|---:|---:|---:|
| regex recogniser | 0.281 | 0.342 | 8,795 | 77,767 |
| **+ prose recogniser** | **0.250** | **0.330** | 8,774 | **93,079** |

Peak moved 0.2%. EM fell. Total rose 20%. Prediction had been "partial at best"; the
outcome is "no help, marginally worse".

### Three recognisers, one conclusion

| recogniser | on planted markers | on prose |
|---|---|---|
| keyed-join regex | 240 facts / 0 decoys, tasks pass | fires never; 6% peak cut, EM −31% |
| small-LLM (C4N) | **0 facts / 32 decoys**, tasks fail | EM 0.167 |
| extractive IDF sentence | n/a | 40% recall; EM 0.250, no peak gain |

The failure has the same shape each time, and it is the shape the poison audit predicted:
**a recogniser that binds the wrong thing does not merely fail to help — it licenses the
gate to free dumps that mattered.** Weak recognition is worse than no compaction.

**Final scope statement.** Coverage-gated compaction is bounded by recogniser reliability.
Where the tool layer supplies a dependable fact schema (coding, terminal, structured tool
output) it is strong. Where it does not (open prose retrieval) it is harmful, and three
different recognisers — symbolic, neural, and statistical — all fail to rescue it.


---

## The five comparator readings (2026-09-21)

One row per system, at the tier the reading supports. "Check before freeing" is the question our
certificate is about; "restore path" is the question our chooser is about.

**Where the extracts are, and an open action.** The ACON, Elasticizer and LRE readings left text
extracts in this session's scratchpad -
`C:/Users/tmswa/AppData/Local/Temp/claude/C--Users-tmswa-Downloads/1fc522c9-f996-45a5-9cee-930e19098377/scratchpad/`
(`acon_v3.txt`, `acon_v3.html`, `ace.txt`, `lre2.txt`) - and every ACON, Elasticizer and LRE number
in this file was re-checked against them today rather than copied from a summary. That directory is
temporary. Until the extracts are copied somewhere durable, these TIER 2 claims will decay into
transcriptions, which is exactly the gap `analysis/DIFFERENTIATION_20260921.md` section 5 flags for
Neural Paging. The VISTA and TRACER readings left text extracts in `refs/papers/` (`vista_v5.txt`/`.html`, `tracer_v1.txt`/`.html`); both are re-checkable.

| System | Reached | Unit it operates on | Any check on the content *before* it leaves the prompt? | Restore path, and its trigger | Does the metric its headline is quoted in bill its own compressor? |
| --- | --- | --- | --- | --- | --- |
| ACON 2510.00615v3 | Full text, extract retained | Whole history (one blob) and one latest observation | **No.** Only a length comparison against `T_hist`/`T_obs`. Their own words: "there is no guarantee that the salient details required for successful task completion are retained" (section 3.2). The UT/CO contrastive analysis is offline and trajectory-level. | **None.** "The compressed history replaces the raw history"; no recall tool, archive or re-widening in v3, and none in the released code (TIER 1, `ctxopt/`). | **No** for peak tokens and Dependency, which are agent-side by definition. **Yes** for the API-cost table, which is end-to-end agent plus compressor. |
| the Elasticizer 2606.31564 | Full text, extract retained | One agent step | **No** - and it does not need one: the store is immutable, so `Drop` means "absent from this prompt", not deleted. | **Yes**, automatic: a separate elasticizer LLM re-predicts `{Raw, Abs, Drop}` for every historical step at every decision step, from the abstractions only. No event, no miss, no agent request. | **No.** Its single metric is the main LLM's per-step input length; its own elasticizer call and its per-step GPT-4o abstraction call are unbilled. |
| TRACER 2608.29363 | Full text via HTML view, , extract in refs/papers/ | One tool output | **No.** A size trigger plus a learned scalar ratio; the outcome model is a training-time credit device, not a runtime gate. | **None.** Recovery is the agent re-invoking the tool through its ordinary action loop. | **Unstated.** Its policy network is a 102K-parameter CPU model that emits no tokens; the text does not say whether the compressor backends' tokens enter the ratio. Claim only "the paper does not state". |
| VISTA 2606.30005 | Full text via HTML view (v1, v5), , extract in refs/papers/ | One typed block (message or tool result) | **No**, on either path. `archive` stores unconditionally; `delete(block_id, reason)` destroys unconditionally on unvalidated free text. The only restraint is a line of system-prompt guidance. | **Yes for archived blocks**, by an *explicit agent read* of the stored payload; deleted blocks never. | Structurally yes - trajectory tokens are a per-task total - but the paper states no inclusion rule, so cite their dollar table and overhead figure, not an authorial guarantee. |
| LRE 2606.20954v2 | Full text, extract retained | One (action, observation) step or dialogue turn | **No.** A learned keep-probability and a knapsack; nothing is tested about the dropped unit. Their Limitations: "the scorer can evict information that later becomes important ... applies even with perfect training data". | **None.** Eviction is terminal; the protected last-5 window is a static carve-out, not a restoration. | **Yes, and more completely than the rest of this table**: compressor LLM calls are a reported column (LRE 0.00 against 5.45 per task for its ACON-style arm) and total tokens sum agent plus recovered compressor tokens. |

Two conclusions we are entitled to draw from that table, and one we are not.

- **Entitled:** no system we have read in full states a per-observation condition that must hold
  before an observation is freed. Two of the five (the Elasticizer, VISTA's archive path) do not need
  one, because nothing is destroyed. Our certificate is therefore on-topic against **destructive**
  frees only, and even there it is a step-cost guarantee, not information safety.
- **Entitled:** ACON's peak metric, the Elasticizer's per-step input length, and - as far as the text
  says - TRACER's ratio all leave the compressor's own machinery outside the number the headline is
  quoted in. Ours enters the episode budget that stops the run (`harness/agent.py:263`, `:426`). That
  is a mechanism and accounting difference, not a quality claim.
- **Not entitled:** anything about TokenPilot, CWL, Scroll, AgentDiet or ReSum, whose texts nobody
  here has opened. Their abstracts license no absence claim and their numbers license no comparison.

## Naming: "ACE" is two different papers

Settled 2026-09-21, because this repository used the bare acronym for both.

- **the Elasticizer** - Liao et al., arXiv:2606.31564, Meituan + Shanghai Jiao Tong University,
  30 Jun 2026. Per-step `{Raw, Abs, Drop}` orchestration *within one trajectory*. This is the paper
  compared in `paper/DRAFT_related.md` and in `paper/NOVELTY_STATEMENT.md`.
- **ACE playbooks** - Zhang et al., arXiv:2510.04618, ICLR 2026. Incremental playbook evolution
  *across tasks*; the source of "brevity bias" and "context collapse" as used in `notes/`.

They share nothing but the acronym: different id, venue, year and unit. House rule: write "the
Elasticizer (Liao et al., 2606.31564)" and "ACE playbooks (Zhang et al., 2510.04618)", never a bare
"ACE".

## Corrections this round forces in files this document does not own

Listed so they are actioned rather than re-discovered. None of these files was modified here.

1. `analysis/SUPERVISOR_BRIEF_20260920.md:80` still asserts that the ACE and TRACER full texts were
   not read. False as of 2026-09-21. Every downstream hedge cites that line, so it must be fixed
   together with the hedges or the file will contradict itself. (`paper/DRAFT_related.md` carried the
   same sentence at `:73`; checked at 10:52 on 2026-09-21, a parallel pass has already corrected it
   there.)
2. `paper/DRAFT_intro_discussion.md:8-11` and `paper/OUTLINE_v2.md:40-41` call VISTA a summarisation
   method that "asks a model to summarise the history" and "cannot say what it dropped". Both halves
   are wrong: VISTA writes exact payloads behind a handle and knows precisely which block left, by ID
   and checksum. This is the contradiction flagged at
   `analysis/DIFFERENTIATION_20260921.md:80-84`, and it currently errs in the direction that
   flatters us.
3. `notes/related-work.md:26` says ACON's cost appendix shows history compression can *raise* billed
   API cost. v3 reports the opposite sign - $0.331 to $0.285 (history) and $0.272 (observation) per
   AppWorld task - with *latency* as the thing that degrades (73.24s to 87.68s and 101.92s). If that
   note was written from v1 or v2, the correction should say so.
4. `notes/related-work.md:38` gives `T_obs` as about 1024, unqualified; 1024 is the AppWorld value
   only (512 OfficeBench, 400 8-objective QA).
5. `analysis/PREREG_D_20260918.md:76`/`:90` and `analysis/FOUR_TRACK_PROGRAM_20260918.md:218`/`:226`
   plan a W4 cell running "ACE via its public code". The Elasticizer releases no code - no repository
   link, no availability statement, and "All experiments are implemented from scratch by our setups".
   That cell is dead rather than pending, and TIER 1 on that paper will never be available to us.
6. The LRE sentence "recovers 93% of full-history accuracy on AppWorld at about half the peak" is
   half wrong. The 93% is right (41.1 against 44.0); "about half the peak" is not - it is 25% below
   full history on the mean prompt and 38.6% on the worst case, and the paper's 52% is measured
   against ACON's worst-case peak. `paper/DRAFT_related.md:248-249` has already been corrected by a
   parallel pass; `analysis/SUPERVISOR_BRIEF_20260920.md:107-108`, which is the copy quoted to a
   supervisor, has not.
7. `analysis/DIFFERENTIATION_20260921.md:72` instructs us to pick one description of LRE - verbatim
   extraction *or* learned relevance - and delete the other. Following that would introduce an error:
   LRE is Learned Relevance Eviction, a learned scorer selects the units and the selection is emitted
   byte-exact. Both halves are correct and belong in one sentence.

## What this file may not say

- "We beat ACON", or any arithmetic between our peak percentage and theirs. Different metric, corpus,
  retriever, model and task count.
- Any AgentDiet or ReSum number inside a comparison. TIER 3, second-hand, never re-opened.
- Any claim about what a system we read only at abstract level does *not* do.
- Any ACON dependency figure quoted as 61.5% without the caveat that it does not reproduce from the
  row the 54.5% comes from: Table 2(b) history ACON-UT is 1.57 against 3.32, i.e. 52.7%, while
  1.28/3.32 = 61.4% belongs to the observation-compression row, whose peak cut is 52.0%, not 54.5%.
  Re-checked against the retained extract this session. The peak figure we quote is sound; the
  dependency figure is the paper's own slip and we must not inherit it.
