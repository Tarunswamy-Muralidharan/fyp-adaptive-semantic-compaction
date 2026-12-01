# Pilot results

**Live model (locked):** InferX `Qwen3.6-35B-A3B-fp8-no-thinking`  
**Oracle:** same tool script every condition; final answer is read from the *compacted* context only.  
**Date:** 2026-08-14  
**Primary task:** T20 packet chain (12 bulky files, harbor-matched seals, decoy grep trap).

We do **not** claim to invent compaction. C4-v2 adds **observation masking + extractive keep** (SWE-agent / Lindenbauer–JetBrains 2025: masking beat LLM summaries). Slots stay copy-through. The extra LLM summariser is off.

---

## C4-v2 vs C4-v1 (the actual second improvement)

Same model, same T20. Only the policy changed.

| Version | Seed | Success | Peak | Total | Steps |
| --- | --- | --- | --- | --- | --- |
| C0 full history | 0 | yes | 121995 | 1127759 | 18 |
| C4-v1 (LLM strong + last-8 dumps) | 0 | yes | 42799 | 938249 | 27 |
| **C4-v2 (mask + extractive)** | 0 | **yes** | **13489** | **305925** | 27 |
| C0 | 1 | yes | 121264 | 882330 | 16 |
| C4-v1 | 1 | yes | 42815 | 927820 | 27 |
| **C4-v2** | 1 | **yes** | **22045** | **171873** | 16 |

- vs **C0**: about **−89% / −82% peak** and **−73% / −81% total**.
- vs **our own C4-v1**: about **−69% / −49% peak** and **−67% / −81% total**.

C4-v2 seed 1 first try skipped seal `6UQE` even though FACTS had it. `FACTS_CONCAT` in slots + only masking `read_file`/`grep`/`list_dir` fixed the rerun.

Oracle T20 C4-v2: **pass, peak 12899, total 175705** (old C4 oracle was 44300 / 521955). C1 still fails.

T21 live coding **regressed** (85 steps, never edited). Masking bulky region reads hid the files to fix. Old C4-v1 T21 is the better coding number.

---

## New number papers do not report: critical horizon \(N^*\)

ACON’s headline is **−26% to −54% peak** on AppWorld (success held). AgentDiet’s is **−40% to −60% input tokens** on SWE-bench (Pass% held). We did not run those benches.

We *did* sweep chain length \(N\) on the oracle (same script, answer from compacted context). See `analysis/COMPARE_PUBLISHED.md`.

| Policy | First fail \(N^*\) |
| --- | --- |
| C5 delay-stub (AgentDiet *timing*) | **6** |
| C1 last-k | **9** |
| C3 token-threshold summary (ACON *gate*) | **9** |
| **C4 slots + mask** | **> 18** |
| C0 full history | **> 18** |

C4 peak stays ~**12.7k** from N=6 to N=18. C0 peak goes **43k → 124k**. Save vs C0 at N=18 is **89.7%**, with C4 still succeeding.

That is the result to put in the thesis: **not** “we beat ACON on AppWorld,” but “last-k / threshold summary / delay-prune lose the ticket at 6–9 hops; C4’s peak does not grow with N and still solves it.”

---

## 8-objective QA vs ACON’s −54.5% (Table 2b shape)

T30 = eight questions, local search, EM on all eight. ACON reports **−54.5% peak** on this family.

Oracle (same tool script):

| C | 8/8 | Peak | vs C0 |
| --- | --- | --- | --- |
| C0 | yes | 52262 | — |
| C3 (their gate) | no | 46484 | — |
| **C4** | **yes** | **12656** | **−75.8%** |

Larger peak cut than **54.5%**, success matched to C0. Not their wiki/gpt-4.1/AppWorld.

**Live** (Qwen, two seeds, 8/8 both): C4 peak **13629** vs C0 **49618** = **−72.5%**; total **−62%**. C3 also 8/8 live (notes on disk) but peak stays ~49k.

### Official ACON nq_multi_8 (3 test items, their scorer)

Aggressive C4: **−62.5% peak**, EM **0.00** (fails the preserve-success rule).  
Gentle C4 (keep 8 dumps): EM 0.25 vs C0 0.29, peak cut only **−8%**.

**We do not beat ACON on their official NQ split.** Details: `analysis/COMPARE_PUBLISHED.md`.

**DeepSeek + retroactive C4 (3 items, 2026-08-16):** mean EM **0.667 → 0.167**, peak **12018 → 9318 (−22.5%)**, total **up** 91k → 168k. Item 3056 was 8/8 under C0 and **0/8** under C4. Still not an ACON beat. `analysis/acon_nq_20260816T155842Z.json`

## Ablation: slots off (oracle, 2026-08-16)

Same script, C4 peak almost unchanged; **success dies** without protected slots.

| Task | C4 slots on | C4 slots off | C0 | C1 |
| --- | --- | --- | --- | --- |
| T20 | pass, peak 13599 | **fail**, peak 13402 | pass 85023 | fail |
| T30 | pass, peak 10292 | **fail**, peak 10151 | pass 52244 | fail |

That is the RQ2 isolation: cheap recency/masking is not enough; the copy-through FACTS are what keep the ticket/answers. `analysis/ablation_slots_off.json`

Hitting-set collapse of *redundant* covered dumps is in C4 (`unique_cover_indices`). Oracle T20/T30 peak **unchanged** (13,599 / 10,292): those scripts harvest disjoint keys, so every dump is unique. The stub only fires when two dumps cover the same FACTS (unit test).

## C4 idea pack (sketches + invertibility + same-path delta)

Oracle after shipping all four control laws:

| Task | C0 peak | C4 peak | C4 vs C0 | C4 success |
| --- | --- | --- | --- | --- |
| T20 | 85023 | 13599 | −84% | yes |
| T30 8-obj | 52244 | **10292** | **−80%** | yes |
| T31 two-hop | 92065 | 43168 | −53% | yes |

T30 peak improved vs the older 12.6k extractive C4. T31 peak rose because uncovered clue files stay (coverage gate).

### C4 retroactive cover + clue pointers (2026-08-16)

After `CLUE_FOR`/`NEXT` harvest and retroactive evidence linking (a dump is covered only if it *supports* the slotted fact; rumours of other questions do not count):

| Task | C0 peak | C4 peak | C4 vs C0 | vs previous C4 |
| --- | --- | --- | --- | --- |
| T20 | 85023 | **13599** | −84% | unchanged |
| T30 8-obj | 52244 | **10292** | −80% | unchanged |
| **T31 two-hop** | 92065 | **10125** | **−89.0%** | **43168 → 10125 (−77%)** |

T31 C1/C3 still fail. Isolation holds: the extra cut is from sketching pointer/evidence dumps *after* the fact is copy-through, not from dropping C1-style recency.

Harness also stops when `ticket.json` / `answers.json` already verifies (`verified_on_write`). That is not a C4 peak claim; it stops the live T31 write-loop.

### NQ-shaped isolation (no `ANSWER=` leak)

Official ACON wiki dumps have no `ANSWER=` field. `eval/nq_shape.py` rewrites T30 extracts that way. The oracle writes `notes/answers.txt` after each read (same as the live NQ prompt), then answers from compacted context only.

| C | 8/8 | Peak | vs C0 |
| --- | --- | --- | --- |
| C0 | yes | 48778 | — |
| C1 | no | 24298 | — |
| C3 | no | 24839 | — |
| **C4 retroactive** | **yes** | **6515** | **−86.6%** |

This is still a constructed corpus, not `nq_multi_8`. It shows the new law works on the *shape* ACON uses. Official NQ live is a separate, still-unbeaten column.

**Live T20 C4 (sketch pack, InferX recovered):** success, peak **11937**, total **95389**, 18 steps.  
Vs C0 live (~122k / 1.13M): **−90% peak**, **−92% total**.  
Vs earlier extractive C4 live (13.5k / 306k): cheaper total (−69%).  
Seed 1 rerun died on `APIConnectionError` at step 22 (model was still looping packets).

**Live T30 C4 (sketch pack):** success 8/8, peak **7878**, total **47349**, 29 steps.  
Vs C0 live (49,618 / 201,802): **−84% peak**, **−77% total**.

### Second model — InferX `deepseek-v4-flash` (Qwen no-thinking endpoint gone 2026-08-16)

Matched T30 live, same task, C0 vs C4:

| | 8/8 | Peak | Total | Steps |
| --- | --- | --- | --- | --- |
| C0 | yes | 49241 | 231830 | 16 |
| C3 threshold summary | yes | 48673 | 126703 | 13 |
| **C4** | **yes** | **7488** | **32218** | 28 |

C4 vs C0: **−85% peak**, **−86% total**. C3 holds 8/8 but peak stays ~C0 (−1%). Same direction as Qwen T30 (−84% / −77%). T20 C4 on DeepSeek still loops p01/p02 (killed at 21 steps / 3 seals); not a C4 peak claim.

### T31 two-hop (8 questions, clue→evidence)

Oracle C4 **−87.4%** peak vs C0, C1/C3 fail.  
Live C4 (earlier extractive) **8/8**, peak **12000** vs C0 **88909**.  
Sketch-pack T31 C4 **8/8** (late verify after InferX timeout): peak **43516**, total 1.38M, 46 steps.  
Vs C0 live (88,909 / 294k): **−51% peak**. Total is worse because the model looped write/finish instead of stopping. Answers were already correct.

**Live DeepSeek T31 (matched C0 vs C4, 2026-08-16):**

| | 8/8 | Peak | Total | Steps | Why |
| --- | --- | --- | --- | --- | --- |
| C0 | yes | 88753 | 532508 | 18 | verified_on_write |
| **C4 retroactive** | **yes** | **6618** | **43021** | 28 | verified_on_write |

C4 vs C0: **−92.5% peak**, **−91.9% total**, success held.  
Answers: Mary Shelley / 1969 / Canberra / Alexander Fleming / gold / Amazon / Picasso / 1989.  
`retroactive_cover` and `redundant_cover` both fired. The old Qwen sketch-pack C4 was 43,516 / 1.38M because of a write-loop; early-stop removed that.

Still not AppWorld / official `nq_multi_8`. It *is* a matched live cut larger than ACON Table 2b’s **−54.5%** on the same 8-objective family (two-hop, local corpus, DeepSeek-V4-Flash).

---

## Headline — live T20, seed 0 (C4-v1, kept for the C0–C3 table)

Qwen actually reads all twelve packets (history grows). Compaction fires. Only C0 and C4 finish with the correct 48-character ticket.

| Condition | Success | Peak tokens | Total tokens | Steps | Why |
| --- | --- | --- | --- | --- | --- |
| C0 full history | **yes** | 121995 | 1127759 | 18 | verified |
| C1 last-k | no | 80810 | 2072197 | 33 | `cap_exceeded` — never wrote `ticket.json` |
| C2 every-N summary | no | 81444 | 815888 | 19 | wrong early seals (hallucinated `4Z8K7N2P9X3R2B5T…`) |
| C3 token-threshold summary | no | 81404 | 800182 | 18 | wrong early seals (hallucinated `4Z8QH3W2R7D5K9M1…`) |
| **C4 adaptive slots** | **yes** | **42799** | **938249** | 27 | verified; 12/12 FACTS kept |

- C4 vs C0: **−65% peak**, **−17% total**, same success.
- C2/C3 keep the *last eight* seals (`2WQX8TDM4YCBP9KF5JHR1ZNA6UQEM3GS` = p05–p12) and invent the first four. That is the RQ2 identifier-loss + hallucination failure.
- C1 still carries ~80k tokens of recent bulky reads every turn, so 33 steps blow the 2M episode cap before it writes the ticket.
- C4 stubs old packet dumps (mild) and summarises retired prefix (strong) but **copy-through FACTS** are `p01.md:7K2Q` … `p12.md:M3GS`. The model writes `notes/seals.txt` after each packet; slots harvest those lines.

Gold ticket: `7K2Q9R4M3H8PL6VN2WQX8TDM4YCBP9KF5JHR1ZNA6UQEM3GS`

### T20 live seed 1 (replication)

| Condition | Success | Peak tokens | Total tokens | Steps | Why |
| --- | --- | --- | --- | --- | --- |
| C0 | **yes** | 121264 | 882330 | 16 | verified |
| C1 | no | 80810 | 2072197 | 33 | `cap_exceeded`, no ticket |
| C2 | no | 81294 | 680170 | 16 | hallucinated early seals (`ADMFJ5V7KCASE99T` + correct p05–p12) |
| C3 | yes* | 81842 | 2003628 | 46 | `cap_exceeded+late_verify_pass` — re-read every packet after summaries wiped the first pass |
| **C4** | **yes** | **42815** | **927820** | 27 | verified, under cap |

Peak save C4 vs C0 again **−65%**. C4 total is slightly *higher* than C0 on this seed (more steps: it writes `notes/seals.txt` after every packet; C0 batched the note at the end). Peak is the window-fit metric.

C3 seed 1 is a recovery, not a cheap win: it spent **2.0M** tokens and still tripped the episode cap. C4 stays under 1M with a **43k** peak. Seed 0 C3 did *not* recover (wrong ticket).

A first C4 probe **failed** (`max_steps`, no ticket) when the prompt was a riddle and the model wandered in `decoy/`. After an explicit read-1–200 / write-notes procedure, C0 and C4 both succeed on two seeds. That prompt change is a task-clarity fix, not a change to C.

---

## T20 oracle (isolation — same script, answer from compacted context)

| Condition | Success | Peak tokens | Total tokens | Steps |
| --- | --- | --- | --- | --- |
| C0 full history | **yes** | 84190 | 712398 | 22 |
| C1 last-k | no | 44020 | 517402 | 22 |
| C2 every-N summary | no | 44154 | 520402 | 22 |
| C3 token-threshold summary | no | 44152 | 522517 | 22 |
| **C4 adaptive slots** | **yes** | **44300** | **521955** | 22 |

- C4 vs C0: **−47% peak**, **−27% total**, same success.
- C1/C2/C3 write only the last six seals (`4YCBP9KF5JHR1ZNA6UQEM3GS`).
- C4 peak ≈ C1 peak, but slots keep the early seals.

Together with the live table: C4 matches full history on success and matches (or beats) recency on peak tokens.

---

## T02 log needle (oracle)

| Condition | Success | Peak tokens | Total tokens | Steps |
| --- | --- | --- | --- | --- |
| C0 full history | **yes** | 20599 | 244169 | 18 |
| C1 last-k | no | 15947 | 147812 | 18 |
| C2 every-N summary | no | 15947 | 151592 | 18 |
| C3 token-threshold summary | no | 16070 | 150794 | 18 |
| **C4 adaptive slots** | **yes** | **16187** | **151032** | 18 |

C4 vs C0: **−21% peak**, **−38% total**. C1/C2/C3 lose the ERROR request id.

**Live T02** is *not* a compaction result: Qwen greps `ERROR` and finishes in 3 steps (peak ~1.4k). Compaction never fires.

---

## T21 pipeline blast (oracle, coding)

Four bugs + bulky region tables. Finalizer only patches files if the *wrong* literals are still in compacted context.

| Condition | Success | Peak | Total | Steps |
| --- | --- | --- | --- | --- |
| C0 | yes | 19226 | 65402 | 15 |
| C1 | no | 18477 | 63394 | 15 |
| C4 | yes | 18915 | 65717 | 15 |

Peak gap is small (reads are shorter than T20). Isolation still holds: C1 drops `BATCH_LIMIT = 64` / `cleaned[1:9]` evidence.

### T21 live seed 0

| Condition | Success | Peak | Total | Steps |
| --- | --- | --- | --- | --- |
| C0 | yes | 4615 | 38783 | 16 |
| C4 | yes | 3306 | 30538 | 17 |

C4 vs C0: **−28% peak**, **−21% total**, both green. Coding task; files persist, so this is a cost result, not an isolation result.

---

## T07 / T01 (short coding, live)

T07 C0/C1/C4 all pass; C1 cheapest; C4 pays compressor overhead. Traces too short for the cost claim.

T01 C0/C1/C4 all fail on this model (leftover `calc_invoice_total` or max_steps). Not used for the claim.

---

## P1 — C4-regex vs C4-neural (schema-free harvest)

Same C4 control laws. Only the recogniser changes. Extractor prompt is schema-free and **was not tuned**. Extractor tokens count as compressor. DeepSeek-V4-Flash.

| Task | C4-regex | artifact | C4N | artifact |
| --- | --- | --- | --- | --- |
| T20 oracle | **pass** peak 13668 / 181951 | matrix_oracle_20260816T161142Z.json | **fail** peak 19738 / 227738 ticket=`6UQEM3GS` (last two seals). Extractor stored decoy crate marks (`J5V7`, `KCAS`) not harbor-matched seals. compressor 24602+2027 | matrix_oracle_20260816T161855Z.json |
| T30 oracle | **pass** peak 10292 / 77873 | matrix_oracle_20260816T161142Z.json | **fail** 2/8 peak 16458 / 99641. Extractor stored *questions* (`q03_query:…`) then sketched the dumps. compressor 8290+550 | matrix_oracle_20260816T161223Z.json |
| T31 oracle | **pass** peak 10125 / 162881 | matrix_oracle_20260816T161142Z.json | **fail** 6/8 peak 45541 / 400269. Pointers harvested, answers mostly not keyed as `Q1:`. compressor 16004+823 | matrix_oracle_20260816T161535Z.json |
| nq_shape | **pass** peak 6515 | nq_shape_oracle.json | **fail** 6/8 peak 6965 / 59352 | nq_shape_c4n.json |

**Both outcomes were publishable. This is the collapse.** Coverage-gated masking requires reliable fact extraction. A small schema-free extractor on DeepSeek-V4-Flash does not provide it: it binds the wrong roots (queries, decoy marks), then the gate *correctly* sketches those dumps and destroys the heap. That is the honest explanation of official NQ C4-regex EM collapse as well — wiki dumps have no planted `ANSWER=`.

Official NQ C4N live (DeepSeek, 3 items): `analysis/acon_nq_20260816T163751Z.json`

| Item | C0 hits (155842) | C4-regex hits | C4N hits |
| --- | --- | --- | --- |
| 2200 | 3/8 | 0/8 | **4/8** |
| 1072 | 5/8 | 4/8 | **0/8** |
| 3056 | 8/8 | 0/8 | **0/8** |
| **mean EM** | **0.667** | **0.167** | **0.167** |
| mean peak | 12018 | 9318 | 9228 |
| mean total | 90616 | 168345 | 150983 |

C4N mean EM **matches C4-regex (0.167)** and still **collapses vs C0 0.667**. Peak cut vs C0 ~23%. Item 3056 is 8/8 under C0 and 0/8 under both C4 and C4N. **Not an ACON beat.** Schema-free harvest did not rescue official NQ.

We do **not** claim C4N beats ACON. We do **not** retune the extract prompt.

## P2 — C6 retrieval / externalise (oracle)

`analysis/matrix_oracle_20260816T161323Z.json`

| Task | C0 | C3 | C4 | C6 |
| --- | --- | --- | --- | --- |
| T20 | pass 85039 | fail 45761 | **pass 13668** | fail 45187 (last-six seals) |
| T30 | pass 52244 | fail 46495 | **pass 10292** | fail 45960 |
| T31 | pass 92065 | fail 44755 | **pass 10125** | fail 44222 |

C6 does **not** tie or beat C4 under oracle isolation. It fails like last-k. Lesson: retrieval only helps when the agent actually re-reads; compacted-context isolation still loses facts. Live C6 is still open (not run this session — API serialised behind P1 NQ).

## P3 — \(N^*\) after pushing past 18

Full sweep including C6 (pre render-fix): `horizon_oracle_20260816T162004Z.json`  
C4 failed at N=15 there because `facts[:24]` hid seals 13+ after `.next` harvest doubled the list. That is a **renderer bug**, not a coverage-gate bound. A5 in `notes/nstar-lemma.md`.

After rendering all `pNN.md:SEAL` facts + parsing `FACTS_CONCAT` (`horizon_oracle_20260816T162358Z.json`, C0/C4, seed 0):

| N | C0 | C4 |
| --- | --- | --- |
| 15 | pass 102923 | **pass 13503** (−86.9%) |
| 18 | pass 123754 | **pass 13587** (−89.0%) |
| 24 | **fail** cap_exceeded 165417 / 2.67M | **pass 13771** |
| 30 | **fail** cap_exceeded 204352 / 3.99M | **pass 13910** |

C4 peak stays ~13.5–13.9k. C0 dies at N=24 on the 2e6 episode cap. C4 has **no fail through N=30**. Pre-fix C1/C2/C3 N*=9, C5 N*=6, C6 N*=9 still stand from `horizon_oracle_20260816T162004Z.json`.

## P4 — T21 edit-target protection

`analysis/matrix_oracle_20260816T162000Z.json`

| C | ok | peak | total |
| --- | --- | --- | --- |
| C0 | yes | 19226 | 65402 |
| C1 | no | 18477 | 63394 |
| **C4** | **yes** | **7347** | **33758** |

C4 vs C0: **−61.8% peak**, **−48.4% total**. Regions may be sketched; `config.py` / `skus.py` / `vat.py` / `emit.py` are never masked. No constant-harvest. Better than the old T21 C4 oracle peak 18915.

## P6 — RQ2 codebook

`analysis/rq2_codebook.json` (n_labelled=53). Counts are label occurrences (a run may have several):

| C | error lost (2) | identifier lost (3) | plan (4) | replay (5) | hallucinated (6) | collapse (7) | harness/transport (8) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 | 2 | **15** | 2 | 2 | 0 | 0 | 4 |
| C2 | 2 | 5 | 0 | 0 | 2 | 3 | 0 |
| C3 | 2 | **12** | 2 | 0 | 1 | 3 | 1 |
| C4 | 1 | 5 | 3 | 0 | 1 | 3 | 8 |

Dominant method failure for C1/C3: **identifier loss**. C4’s remaining C4 failures in this sample are mixed and include many label-8 transport rows — exclude those from method claims.

## Step inflation (P7, 2026-08-16)

Coverage gating can make the *live* agent take more tool steps even while peak/total tokens drop. Oracle scripts have identical step counts (same tool list). Artifact: `analysis/step_inflation.json`.

| Task | Backend | Model | C0 steps | C4 steps | ratio | C4 JSON |
| --- | --- | --- | --- | --- | --- | --- |
| T30 | llm | deepseek-v4-flash | 16 | 28 | **1.75** | matrix_llm_20260816T141411Z.json |
| T31 | llm | deepseek-v4-flash | 18 | 28 | **1.56** | matrix_llm_20260816T152350Z.json |
| T30 | llm | Qwen (no-thinking) | 14 | 29 | **2.07** | matrix_llm_20260815T080135Z.json |
| T31 | llm | Qwen (no-thinking) | 20 | 46 | **2.30** | matrix_llm_20260815T134318Z.json |
| T20 | llm | Qwen | 18 | 18 | 1.00 | matrix_llm_20260814T152638Z.json |
| T20/T30/T31 | oracle | script | = | = | **1.00** | matrix_oracle_20260816T145214Z.json |

Plain statement: **coverage gating induces re-derivation on live models** (notes after every hop). Tokens still fall because dumps are sketched. Step count is a real cost we had been quiet about. Oracle isolation does not show it.

---

## What this does *not* claim

- A new compression algorithm. C4 is a harness policy (slots + when/how-hard), in the same family as ACON / ReSum / AgentDiet.
- That live T02 measures compaction. It does not; the model is too fast.
- That every summariser run fails. C3 seed 1 recovered by re-reading (and still hit the 2M cap). C3 seed 0 wrote a wrong ticket.
- That C1 always writes a wrong ticket — on both live seeds it died on the token cap first.

## PENDING REVIEW (overnight 2026-08-16T22:36)

T2 post-renderer-fix seeds 1 and 2 (C0/C4, N=15,18,24,30). Do not overwrite afternoon seed 0.

| seed | artifact | C4 N=15/18/24/30 | C0 N* |
| --- | --- | --- | --- |
| 1 | `horizon_oracle_20260816T170238Z.json` | pass 13503 / 13587 / 13771 / 13910 | 24 `cap_exceeded` |
| 2 | `horizon_oracle_20260816T170340Z.json` | pass 13503 / 13587 / 13771 / 13910 | 24 `cap_exceeded` |

Peaks matched seed 0 remesure (`horizon_oracle_20260816T162358Z.json`). C4 has no fail through 30 on three seeds after the renderer fix.

T3 slopes (`horizon_slopes_20260816T170551Z.json`, C0 includes cap_exceeded peaks):

| C | slope tok/hop | R² | N used |
| --- | --- | --- | --- |
| C0 | 6774.27 | 0.99971 | 15,18,24,30 |
| C4 | 27.46 | 0.99617 | 15,18,24,30 |

Ratio C0/C4 = **246.67**. The “peak ~flat / does not grow with N” wording is **false**. True: C4 grows O(N) at ~27 tok/hop vs C0 ~6.8k tok/hop (~247× shallower), which is why C4 is still feasible at N=30 where C0 hits the 2e6 episode cap.

## PENDING REVIEW (overnight 2026-08-16T22:44) — P1 three harvest prompts

Schema-free. Not tuned past three honest iterations. DeepSeek-V4-Flash. Oracle isolation. C4-regex same day: T20/T30/T31 **pass** (`matrix_oracle_20260816T161142Z.json`).

| Prompt | Task | 8/8 or ticket | Peak | Total | Artifact |
| --- | --- | --- | --- | --- | --- |
| v1 (afternoon) | T30 | fail 2/8 | 16458 | 99641 | matrix_oracle_20260816T161223Z.json |
| v1 | T20 | fail `6UQEM3GS` | 19738 | 227738 | matrix_oracle_20260816T161855Z.json |
| v1 | T31 | fail 6/8 | 45541 | 400269 | matrix_oracle_20260816T161535Z.json |
| v2 | T30 | fail **1/8** (questions harvested as facts) | 10313 | 87486 | matrix_oracle_20260816T170758Z.json |
| v2 | T20 | fail `6UQEM3GS` | 19663 | 225742 | matrix_oracle_20260816T171044Z.json |
| v2 | T31 | fail 1/8 (Q slots filled with *question text*) | 10009 | 179043 | matrix_oracle_20260816T171310Z.json |
| v3 | T30 | fail 3/8 | 18869 | 86839 | matrix_oracle_20260816T171409Z.json |

**P1 did not hold.** Three prompts, same collapse: extractor binds questions/decoys, gate sketches, heap corrupts. Stopped after three iterations. Official NQ still `acon_nq_20260816T155842Z.json` / `…163751Z.json` (EM 0.167).

T4 table: `analysis/failure_modes_overnight.md`. A5 = **diagnosis after** the N=15 fail, not a prediction.

T7 addendum: `analysis/rq2_codebook_overnight_addendum.json`. T8: `analysis/step_inflation_overnight.md`. T9: `notes/overnight-gc-ports.md`.

## PENDING REVIEW (overnight 2026-08-16T22:49) — live C6 T30

DeepSeek-V4-Flash. Artifact: `matrix_llm_20260816T171914Z.json`

| C | 8/8 | Peak | Total | Steps | Artifact |
| --- | --- | --- | --- | --- | --- |
| C0 | yes | 49241 | 231830 | 16 | matrix_llm_20260816T142646Z.json |
| C4 | yes | 7488 | 32218 | 28 | matrix_llm_20260816T141411Z.json |
| **C6** | **yes** | **48738** | **314875** | 19 | matrix_llm_20260816T171914Z.json |

C6 **ties success** by re-reading disk (trace re-opened q01–q04). Peak ≈ C0 (−1%). Total **worse** than C0 (315k vs 232k). C4 still **−85% peak / −86% total** vs that C0.  
C6 total 314875 **exceeded the 300k overnight watchdog** (harness hook was not yet on). Run finished `verified_on_write` in 272s — policy success, but over the token cap we promised to kill. Watchdog env `ASCC_WATCHDOG_TOKENS` added after this run.

B5: live retrieval works; it is not cheaper than C4. Oracle C6 still fails (`matrix_oracle_20260816T161323Z.json`) because the finalizer cannot re-read.

T31 C6 live: `matrix_llm_20260816T172217Z.json` `watchdog_tokens` 320005, no answers.json — **not a policy result**.  
T20 C6 live: `matrix_llm_20260816T172608Z.json` `watchdog_tokens` 322346 at step 13 after p01–p06 (following the procedure, not the old p01/p02 loop) — **not a policy result**.

## PENDING REVIEW (2026-08-21T05:48) — live C6 T31 600k arm

Named arm `configs/c6_watchdog_600k.md`. DeepSeek-V4-Flash. `matrix_llm_20260821T054826Z.json`

| C | 8/8 | Peak | Total | Steps | Artifact |
| --- | --- | --- | --- | --- | --- |
| C0 | yes | 88753 | 532508 | 18 | matrix_llm_20260816T152631Z.json |
| **C4** | **yes** | **6618** | **43021** | 28 | matrix_llm_20260816T152350Z.json |
| C6 300k watchdog | no | 45763 | 320005 | 17 | watchdog_tokens `…172217Z.json` |
| **C6 600k arm** | **yes** | **46313** | **362164** | 18 | matrix_llm_20260821T054826Z.json |

C6 vs C0: **−47.8% peak**, **−32.0% total**, same 18 steps, success held.  
C4 vs C0 still **−92.5% / −91.9%**. Live retrieval works on T31; it is cheaper than C0 here (fat dumps, last-k actually bites) and still far more expensive than C4. Not an ACON comparison.

## PENDING REVIEW (2026-08-21T05:54) — live C6 T20 600k arm

`matrix_llm_20260821T055441Z.json` — `watchdog_tokens` 638835, peak 39507, 21 steps. Notes had **p01–p10** authentic seals; no `ticket.json`. **Not a policy fail.** C6 was following the chain; last-k of bulky packets blew the 600k named cap before p11–p12.

Contrast: live Qwen T20 C4 finished (`matrix_llm` sketch-pack peak 11937 total 95389). Do not mix snapshots in one table as a beat. The cost shape is: C6 keeps fat dumps, so T20 cannot finish under 600k on this model+dump size.

## PENDING REVIEW (2026-08-23T20:47) — T21 C6 oracle + InferX catalog

T21 C6 oracle fail peak 18509 total 63860 vs C4 pass 7347 / C0 pass 19226. `matrix_oracle_20260823T151728Z.json` vs `matrix_oracle_20260816T172705Z.json`. Isolation: last-k externalise drops the edit literals; C4 keeps them without harvesting constants.

InferX 2026-08-23: `deepseek-v4-flash` **404**. Catalog ping (not a matrix): flash-0731 and Qwen3-Coder-Next-FP8 replied `PONG`; Qwen3.6-35B-A3B-FP8 and Agents-A1 leaked thinking. Do not overwrite the free-flash column.

T20 C6 1.2M on **`deepseek-v4-flash-0731`** (dated snapshot, not the free-flash column): `matrix_llm_20260823T152259Z.json` success=False reason=`llm_error:RateLimitError:... quota exceeded` total=706362 peak=39451 steps=23. Seals p01–p11 on disk, no ticket. **Quota, not a policy result.** Tenant live API is blocked until quota recovers. Details: `analysis/inferx-catalog-20260823.md`.

## PENDING REVIEW (2026-08-25T14:18) — live API still down; curated C6 table

Ping 2026-08-25: catalog still 6 ids; `deepseek-v4-flash` 404; **quota exceeded** on flash-0731 and Qwen3-Coder-Next-FP8. No new live episode.

Curated method table (DeepSeek only, transport/watchdog excluded): `analysis/live_c0_c4_c6_curated.md` from `live_scoreboard_20260825T085225Z.json`.

On T30/T31, live C6 **matches C0 success** and loses badly to C4 on tokens. T20 C6 never finished on this tenant (watchdog then quota). Oracle C6 still fails T20/T30/T31/T21. P1 not retuned. Not an ACON beat.

## PENDING REVIEW (overnight 2026-08-16T22:57) — N=36

`horizon_oracle_20260816T172732Z.json` seed 0:
- C0: fail `cap_exceeded` peak 246015 total 5821350
- **C4: pass** peak **14005** total 559182

C4 still succeeding at N=36 with peak only +95 vs N=30 (13910). Harbor list maxes at 36; we did not invent extra harbors tonight.

## PENDING REVIEW (2026-08-30) — root-set capture audit, offline

Full writeup `analysis/POISON_AUDIT.md`; artifact `poison_audit_20260830T042046Z.json`;
script `eval/poison_audit.py`. No model calls, no new runs, freeze intact.

T20 (95:1 decoy-to-signal, syntactically identical `{{TOKEN}}` markers):

| condition | runs | authentic seals bound | decoy tokens bound | poison rate | chain coverage |
|---|---:|---:|---:|---:|---:|
| C4 (regex) | 24 | 240 | 0 | 0.000 | 1.000 |
| C4N (LLM)  | 2  | 0   | 32 | 1.000 | 0.000 |

T30/T31: C4 bound 0 questions-as-facts over 27 runs; C4N bound 28 over 5 runs, plus one
cross-bound answer (`ANSWER:Amazon` filed under Q1; Amazon is gold for Q6) and one wrong.

Reading: the coverage gate behaved to spec. Capture happened upstream, in the recogniser.
Compaction therefore turns content injection into evidence deletion. Non-claims (decoys
were distractors not a designed attack; n small; C4's immunity is only because it greps
our own planted format; official NQ still EM 0.167) are listed in POISON_AUDIT.md.

## PENDING REVIEW (2026-09-10) — T22 ref_chain: marker-free result, oracle + live

Full consolidation with every excluded run named: `analysis/T22_RESULTS.md`.

**Oracle** (`knob_sweep_20260910T080046Z.json`, re-confirmed after the test-file leak was
closed): C0 29,035 | shipped C4 29,019 | **consts-only harvest 4,959 (−82.9%)**, all pass.
Zero planted markers — the recogniser reads ordinary `CONSTANT = value` lines.

**Live, Qwen3.6-35B**, grep disabled, shell limited to pytest, README + target placeholder
pinned (no answer values), opaque test (`knob_sweep_20260910T102102Z.json`, `…105208Z.json`):

| run | shipped C4 peak | consts-only peak | Δ | read limits |
|---|---:|---:|---:|---|
| 1 | 28,373 | 9,288 | −67.3% | (pre-args-logging) |
| 2 | 25,722 | 9,285 | −63.9% | 200 lines ×8, both arms |

Both arms pass both runs; 8/8 facts held; correct edit in one call; zero blocked actions.
Read-size confound pre-registered and resolved in run 2.

**Mechanism findings, trace-backed:** premature free on partial read (the gate certifies on
any fact, so a read stopping before the real constant frees the file on a decoy — clean
batch: 2/8 held, six files freed, task failed); framing displacement causes both the
shallow reads and blocked-action lock-in (pinning removed both); channel bound recurred
(one held fact dropped by the `[:24]` render cap, raised to 64).

**Not claimable:** second model family (DeepSeek: three transport deaths, then tenant
quota); any live T22 run before the test-file fix; run 2's truncated total; transfer to
open prose. See `analysis/paper_claim_sheet.md`.

## PENDING REVIEW (2026-09-10 12:40Z) — Full-read coverage gate, oracle only
New opt-in knob `adaptive.code_harvest_full_read` (arm `C3_consts_fullread`), paired oracle variant
`ASCC_ORACLE_PAGES=1`. Source of every number: `analysis/knob_sweep_20260910T123737Z.json`
(default reads), `…123756Z.json` (paged to EOF), `…123832Z.json` (regression).

| T22 oracle | shipped C4 | consts-only | full-read gate |
|---|---:|---:|---:|
| default (400 of 922 lines per ref) | 29,019 pass | 4,959 pass | 29,042 pass (frees nothing, by design) |
| paged to EOF (24 read steps) | 24,525 **FAIL** | 20,446 pass | 22,789 pass |

Mechanism: shipped C4 under paging loses r01–r06 to the k=8 window clip (no bound fact → no anchor →
RATE line cut at 1,600 chars); zero compaction events. The gate defers binding until the union of
pages covers the file, then the const-aware retroactive cover (`dump_supports_fact`, new `const:`
branch) certifies the page that actually holds the constant. Not a live result. Second model family
for T22 still not obtained (Cohere North: OpenRouter daily cap → transport_failure).

## PENDING REVIEW (overnight 2026-09-11T02:10Z) — T22 second family, Cohere North Mini Code
| arm | peak | steps | refs harvested | outcome | artifact |
|---|---:|---:|---:|---|---|
| consts-only | 7,303 (at cut-off) | 58 | 3/8 | **transport_failure** (OpenRouter 429 daily cap mid-episode) | `knob_sweep_20260911T020939Z.json` |
| shipped C4 | — | — | — | not launched (cap exhausted) | — |
Not a policy result. Behavioural note only: this model spends ~3x the steps Qwen does, so the 50-request free cap cannot contain one episode. Qwen tables untouched.

## PENDING REVIEW (2026-09-15) — T22 second family: Codestral (Mistral, api.mistral.ai free plan)
Same constraints as the Qwen runs (grep off, shell=pytest only, README+target pinned, opaque test).
Source: `analysis/knob_sweep_20260915T041139Z.json` (shipped), `…041059Z.json` (consts-only).

| arm | peak | total | steps | RATE facts held | outcome |
|---|---:|---:|---:|---:|---|
| shipped C4 | 26,539 | 323,239 | 25 | 0/8 | pass |
| consts-only | 16,037 | 308,292 | 74 | 8/8 | **FAIL** (watchdog; re-read loop, target.py never edited) |

Reading: the free was lossless (all 8 constants in slots) but Codestral did not act on the slot
render and cycled r01..r08 four times. Second-family transfer of the consts-only peak gain is
NOT established. Qwen column unchanged (−67.3% / −63.9%). Follow-up arm C4_consts_visited pending.

### Update 2026-09-15 04:20Z — Codestral series closed (user direction: Codestral is now the model)
| arm | peak | total | steps | verify | artifact |
|---|---:|---:|---:|---|---|
| A0_baseline | 26,539 | 323,239 | 25 | pass | `20260915T041139Z` |
| A0_baseline | 26,884 | 84,938 | 16 | pass | `20260915T041414Z` |
| C2_consts_only | 16,037 | 308,292 | 74 | FAIL (watchdog_tok) | `20260915T041059Z` |
| C4_consts_visited | 8,731 | 22,446 | 14 | pass | `20260915T041318Z` |
| C4_consts_visited | 8,896 | 251,276 | 87 | FAIL (max_steps) | `20260915T041508Z` |
| C4_consts_visited | 9,119 | 253,282 | 87 | FAIL (max_steps) | `20260915T041710Z` |

shipped C4: 2/2 pass. consts-only: 0/1 (re-read loop). consts-only + visited_set: 1/3 pass, peak
stable at 8.7-9.1k (-67% vs shipped) but the model narrates instead of editing in 2 of 3 runs.
Lossless every time (8/8 constants held). Claimable: "compaction held every fact in 4/4 runs";
NOT claimable: a peak win on Codestral, because 3 of 4 compacted episodes did not complete.

## PENDING REVIEW (2026-09-15 04:35Z) — T22 on Codestral under prompt v2 (ASCC_PROMPT=v2)
Root cause of the earlier Codestral failures: the shared system prompt carried literal examples from other tasks
(`PROGRESS: found-request-id`, ticket.json, answers.json, report.json); after compaction Codestral emitted them as
fake tool output. v2 removes them (analysis/PROMPT_V2.md). Default prompt untouched; all earlier numbers stand.

| arm | peak | vs C0 peak | total | steps | verify | artifact |
|---|---:|---:|---:|---:|:--:|---|
| C0 full history | 26,542 | — | 182,225 | 15 | pass | `matrix_llm_20260915T043001Z.json` |
| A0_baseline | 27,055 | +1.9% | 187,190 | 16 | pass | `knob_sweep_20260915T043034Z.json` |
| C4_consts_visited | 8,784 | -66.9% | 77,342 | 14 | pass | `knob_sweep_20260915T043058Z.json` |
| C4_consts_visited | 8,798 | -66.9% | 77,507 | 14 | pass | `knob_sweep_20260915T043120Z.json` |
| C4_consts_visited | 8,988 | -66.1% | 81,119 | 15 | pass | `knob_sweep_20260915T043146Z.json` |

consts+visited: 3/3 pass, peak 8,784–8,988 (-66.9% to -66.1% vs C0 26,542); shipped C4 27,055 (+1.9%). Every compacted run held 8/8 constants. Ablation v2a (examples removed, no added rule) pending.

### Update 2026-09-15 04:40Z — ablation recorded
v2a ablation (examples removed, no added rule): 3/3 pass, peak 8,729/8,729/8,729 (-67.1% vs C0 26,542), totals 22,105/22,078/22,140, 14 steps each, zero text-only turns (`knob_sweep_20260915T043633Z/043649Z/043706Z.json`).
Default-prompt replicates 5-7: pass 8,848 / FAIL 6,453 / FAIL 8,982 (`…043322Z/043431Z/043546Z`) -> default prompt 2/7 overall.
Conclusion: example removal alone explains the recovery. Codestral column is now n=3 (v2) + n=3 (v2a), 6/6 pass, peak 8.7-9.0k vs C0 26.5k.

## PENDING REVIEW (2026-09-15 05:20Z) — Codestral consolidated
See analysis/CODESTRAL_TABLE.md (generated from artifacts). Headlines: T22 consts+visited 6/6 pass at −66/−67% peak vs C0; shipped C4 −84% (T30) and −92% (T31) vs C0 with passes; T21 shipped 1/2; T20 closed as a Codestral behaviour limit (13 runs, never reaches p12; C0 fails on budget).
