# Novelty statement - for the supervisor (revised 2026-09-21)

Project: Adaptive Semantic Context Compaction for Long-Horizon LLM Agents.
Every number below comes from a named artifact on disk (paths are repo-relative); nothing is from
memory and nothing is copied from another agent's summary. A background literature search on
2026-09-15 (`paper/DRAFT_related.md`) found prior work we had not cited; the claims below are the
ones that survive it, as revised by the 2026-09-19/20 audit round and by the 2026-09-21
differentiation audit (`analysis/DIFFERENTIATION_20260921.md`) plus the four full-text comparator
readings taken the same day (ACON 2510.00615v3, the Elasticizer 2606.31564, TRACER 2608.29363,
VISTA 2606.30005, and LRE 2606.20954v2).

Three standing conditions on everything below.

- **Tiers on every comparator claim.** TIER 1 = their code or config on disk, quotable by file and
  line. TIER 2 = their full text, read and cited by section. TIER 3 = abstract only, which **cannot**
  support a claim that a system does *not* do something. Claims the 2026-09-21 audit killed are
  listed under "What we do not claim", with the reason, rather than quietly dropped.

- **One model.** This round has a single model, `codestral-latest`. The Qwen and DeepSeek tables are
  frozen prior history; no number in this document compares them with a Codestral number, and nothing
  here is a transfer, cross-family or model-ranking claim.
- **No live cell of the 2026-09-19 round has run.** The closed-book floors, the ACON F0 floor, the E1
  hazard pilot and the T32C/T23 viability episodes are pre-registered, costed and **not yet run**
  (the permission layer blocked the live command on 2026-09-20). They are "not yet run", never "did
  not work". Everything below is either an earlier live result, an offline fit, or an oracle result.

## What is new

### 0. THE HEADLINE, measured 2026-09-21: the exchange rate between peak context and total tokens

On two hop-enforced tasks, three seeds each, one model, against a threshold summariser configured
shaped after ACON's history compression but NOT a validated port of it (see the baseline note below),
with both compressors' own tokens billed to the policy that spends them:

| task | arm | passes | peak median | total median | re-reads across seeds |
|---|---|---|---:|---:|---|
| T30C | summariser | 3/3 | 49,533 | 57,045 | 0, 0, 0 |
| T30C | ours | 3/3 | 7,999 | 77,728 | 8, 34, 12 |
| T31C | summariser | 3/3 | 46,272 | 100,555 | 0, 0, 0 |
| T31C | ours | 2/3 | 7,925 | 150,958 | 2, 9, 2 |

[`analysis/HEADTOHEAD_20260921.md`; ledgers `analysis/batch_ledger_20260921T064719Z.json`,
`...T074408Z.json`, `...T110149Z.json`, `...T145105Z.json`; hop coverage
`analysis/hop_coverage_20260921T145246Z.json`. One seed-2 episode ended in
`llm_error:APIConnectionError`, is labelled TRANSPORT, excluded from every count, and replaced by its
single permitted rerun.]

**The claim.** A certificate-gated policy holds the peak prompt at 0.162x and 0.171x of the
summariser's, lower in all six paired episodes, and pays for it with 1.36x and 1.50x the total tokens,
because the agent re-reads pages the policy freed. The summariser re-reads nothing in any of its six
episodes: 9 reads and 12 steps on T30C, 17 reads and 19 steps on T31C, identical at every seed. Ours
re-reads 2 to 34 times and takes 20 to 59 steps. Completion is equal on T30C and one episode worse on
T31C.

**What the baseline is, exactly.** `C3` is OUR policy, `C3Threshold` in `compactor/policies.py`:
when the rendered history reaches `T_hist` (4,096 tokens, `configs/default.yaml`) it retires the
prefix into a running summary written by `compactor/summarise.py::LLMSummariser` using the same
model, and keeps the last 8 uncompacted steps. `configs/default.yaml` calls it "C3 (ACON-like
history threshold)" and that is the correct strength of claim: it is the SHAPE ACON's history
compression uses - a token threshold, a model-written summary, a recency exemption - implemented in
our harness. **We did not run ACON.** Their code is on this machine
(`C:/Users/tmswa/Projects/acon`) and was read, but the faithful port PREREG_B registered as
`C8_acon_hist`, with a fixture test against their rendered prompt, was never built: there is no
`tests/test_c8_acon.py` and no ACON arm in `eval/knob_sweep.py`. So no row in this table is a
measurement of ACON, and no sentence anywhere may say we compared against ACON. Until that port
exists the honest phrasing is "against a threshold summariser of the same shape, in our harness".

**Why this is the novel part.** Peak and total are different currencies and the literature reports
them separately. ACON's headline 26-54% is a peak figure whose definition excludes the compressor
entirely (`refs/papers/acon_v3.txt:1241`: "the maximum number of tokens observed in any single
sequence throughout the agent's trajectory, excluding system prompts"), while its API-cost table does
charge the compressor. Two 2026 papers describe post-compaction re-acquisition qualitatively
(2608.16370) or penalise it inside a training reward (TRACER 2608.29363). Nobody has put peak and
total side by side for a certified policy and a summariser on the same task, the same model and the
same accounting, and named the exchange rate. That is what this table does.

**What it costs us to say it.** The single-seed version of this result, written earlier the same day,
said "one sixth of the context for the same completed work". Replication at three seeds kept the peak
half and reversed the total half: one cell cost 30,175 tokens at seed 0 and 280,854 at seed 1, a factor
of 9.3. The earlier sentence is withdrawn. A policy whose cost depends on how often the agent goes back
is also far less predictable than one set by a token threshold: the summariser's peak spans 18 tokens
across three seeds on T30C, ours spans 1,919.

**Scope, and it is narrow.** Two tasks of our own design, one model family, three seeds at temperature
0 which are replicates of one call sequence rather than independent draws, n=1 per cell on every other
task. No claim about any published system's own benchmark, and none about a second model.


### 1. Compaction with a certificate: a mechanical precondition checked before the free, not after

A tool observation is freed only after a verifiable fact has been extracted from it and traced back
to it (`dump_supports_fact`, invertibility check, coverage gate), and the swap is refused when the
check fails, so the dump stays raw (`compactor/policies.py:630-637`,
`compactor/extractive.py:205-212`).

**What the certificate is, stated the way the 2026-09-21 audit forces.** It is a step-cost guarantee
and an experimental control, not information safety. Our pages are re-readable files, so `DROPPED`
means "not in this prompt", never "destroyed"; what the check buys is that a re-read costs a step
rather than costing the fact, and that information loss is excluded by construction - which is what
licenses reading compacted failures as behavioural (Proposition 3, `analysis/PAGING_THEORY.md`;
`analysis/DIFFERENTIATION_20260921.md` rows 7 and 8). Its scope is narrower than this section's
title used to claim: two actions are certified, and only when the step carries at least one harvested
fact; the quantifier is `step.fact_keys`, what the recogniser happened to bind, not every fact the
page supports [`analysis/DIFFERENTIATION_20260921.md` section 3, final two rows].

**Against the comparators, at the tier the five full-text readings now support (2026-09-21).** Every
claim below is TIER 2 (their full text) or TIER 1 (their code on disk). An abstract licenses no
absence claim, and none is made from one here.

- **ACON** (Kang et al., arXiv:2510.00615v3, ICML 2026) states the absence in its own voice, so we no
  longer need to construct it: "In both cases, the compressor LLM selects information to preserve
  based on its learned prior knowledge of importance. However, there is no guarantee that the salient
  details required for successful task completion are retained" (section 3.2). Its only precondition
  on compressing is a length comparison (`T_hist` = 4096 for AppWorld and OfficeBench, 2048 on
  8-objective QA; `T_obs` = 1024 / 512 / 400), and compression is destructive substitution - "The
  compressed history replaces the raw history" - with no recall tool, archive or re-widening trigger
  anywhere in v3. The paper and the released code agree, so the old "released code, not the paper"
  hedge can go (TIER 1: `ctxopt/` greps empty for restore/rehydrate/decompress/revert/undo;
  `history_optimizer.py:161`). What ACON does have is a post-hoc loss diagnosis: the UT step
  contrasts uncompressed successes with compressed failures and asks an optimiser LLM what the
  compression cost, then rewrites the guideline for future runs. The contrast we are entitled to is
  therefore timing and granularity - their test is offline, trajectory-level, and changes the next
  run; ours sits in front of one deletion and is attached to one observation - not that they are
  blind to loss. [TIER 2; local extract `acon_v3.txt` / `acon_v3.html` in the session scratchpad,
  so the quotes are re-checkable rather than transcribed.]
- **LRE** (Lia and Mazumder, arXiv:2606.20954v2) is the closest published contrast: it also decides
  proactively, before the query exists, but by a learned relevance estimate, with no test applied to
  the content it drops and no recovery path. Its Limitations section says so: "the scorer can evict
  information that later becomes important. This limitation is inherent to proactive eviction and
  applies even with perfect training data". [TIER 2; local extract `lre2.txt`.]
- **The Elasticizer** (Liao et al., arXiv:2606.31564 - called "ACE" in earlier drafts of this
  document; see the naming note in `analysis/COMPARE_PUBLISHED.md`) does not need a precondition. Its
  message-maintenance layer is immutable, `Drop` means absent from this step's prompt, and a dropped
  step can be reinstated as `Raw` at the next step. Against that family our certificate addresses a
  hazard they do not have, and we say so here rather than let a reviewer say it for us.
  [TIER 2; local extract `ace.txt`.]
- **VISTA** (2606.30005) is the one archive-family system where the question stays live: `archive`
  writes exact payloads to disk behind a checksummed handle, but `delete(block_id, reason)` is
  permanent and its `reason` is unvalidated free text, the only restraint being a line of
  system-prompt guidance. Nothing tests reconstructibility before it executes. The qualifier belongs
  with the claim: their reported runs log archives and reads (69 and 105 per task) and we found no
  reported delete counts and no ablation that disables delete, so this is a gap in their interface,
  not a defect in their results. [TIER 2 via the 2026-09-21 reading of the arXiv HTML, v1 and v5; no
  local artifact was retained, and the two versions disagree on the GAIA row, so treat any single
  GAIA figure as unsettled.]
- **TRACER** (2608.29363) fires on a size trigger (`|c_t| > tau`), checks nothing about the content
  it removes, and has no restore path at all - recovery is the agent re-invoking the tool through its
  ordinary action loop. [TIER 2 via the arXiv HTML view;; local extract in `refs/papers/`.]

So the per-observation precondition remains "not found" rather than "novel": five systems now read
in full state none, and two of them (the Elasticizer, VISTA's archive path) do not need one because
nothing is destroyed. If a system we have not read states one, the contribution here reduces to the
specific recogniser and the invertibility check. The full texts of TokenPilot, CWL and Scroll remain
unread and license nothing.
[Cross-file: this document as it stood before this revision, and
`analysis/SUPERVISOR_BRIEF_20260920.md:80`, assert that the ACE and TRACER full texts were not read.
That is now false. `paper/DRAFT_related.md` carried the same sentence and has already been corrected
by a parallel pass; the remaining fixes are listed in `analysis/COMPARE_PUBLISHED.md`.]

Live, marker-free, on Codestral (T22 ref_chain, grep off, shell limited to pytest, README and target
pinned, opaque test): consts-only + visited cut peak by 66-67% vs full history at 6/6 verify passes,
peak 8,729-8,988 against C0's 26,542
[`analysis/knob_sweep_20260915T043058Z.json`, `...043120Z.json`, `...043146Z.json`,
`...043633Z.json`, `...043649Z.json`, `...043706Z.json`, `analysis/matrix_llm_20260915T043001Z.json`,
consolidated in `analysis/CODESTRAL_TABLE.md`].

**What today's work did to this claim - a scope limit, not a strengthening.** The deterministic
labeller re-derives the shape over the whole recorded corpus without a model call, and the result is
a scope limit rather than a strengthening. Of 697 recorded runs, 44 carry CHANNEL (verify failed
while the slot channel held every required fact) and 27 carry INFORMATION (a required fact missing);
but all 27 INFORMATION labels and 40 of the 44 CHANNEL labels are **oracle-script** runs, which
contain no model, and the remaining 4 CHANNEL labels are Qwen runs from frozen history. No Codestral
run carries either label [`analysis/failure_labels_20260918T140926Z.json`, counted by model;
`analysis/FAILURE_LABELS.md`; `bench/labels.py`]. The certified-channel property is therefore
evidenced on the oracle, where it is task validity, and is not evidenced behaviourally on this
round's model at all. The 2026-08-30 scope rule applies on top of that (`slots.facts` is telemetry
for every policy, so only a policy that renders slots can be read as a channel failure).

### 2. Compaction fails through the agent's behaviour, not through information loss

Failure shapes with prompt-level evidence: re-read loops (the heaviest are miss storms over working
sets larger than any raw window we allow - the looping T31 C7 runs sit at k* >= 9 over 10 distinct
pages, the replay's 9 being its "no compulsory-only k found at k <= 8" sentinel rather than a
measured value, and the heaviest T31 storms run 92-116 reads over 11-13 distinct pages - but width is
not what makes a loop: the Codestral run `T22_C4_llm_s0_20260915T043325Z` storms through 46 re-reads
at a working set of k* = 3, and small working sets loop too, one T21 C4 loop being 5 reads,
3 re-reads, 2 distinct pages)
[`analysis/paging_replay_20260915T063310Z.json`, `analysis/PAGING_REPLAY.md`;
`analysis/failure_labels_20260918T140926Z.json`, run `T21_C4_llm_s0_20260915T045707Z`], stopping
early on the compacted view (T20: 15 recorded Codestral runs over nine compaction arms plus full
history, none passing, of which 13 carry the STOP_EARLY label, 1 PARROT and 1 RESOURCE; the cue is
present at the decision step in the dumps we inspected)
[`analysis/failure_labels_20260918T140926Z.json`, T20 x codestral-latest], and the model emitting
the system prompt's own example strings as fake tool output
[`analysis/PAGING_REPLAY.md`, `analysis/CODESTRAL_TABLE.md`]. Two 2026 papers (2608.16370,
2608.06503) reach the behavioural conclusion before us on other benchmarks; ours adds per-shape
prompt-level evidence and the decision-step measurement.

**Strengthened today by scale and determinism.** The shapes are no longer hand-read from logs: a
fixed-precedence labeller (`PASS > TRANSPORT > LOOP > PARROT > STOP_EARLY > CHANNEL > INFORMATION >
RESOURCE`, no model call, no judge) assigns one label to each of the 697 recorded runs - PASS 420,
TRANSPORT 42, LOOP 42, PARROT 5, STOP_EARLY 17, CHANNEL 44, INFORMATION 27, RESOURCE 13, OTHER 87
[`analysis/FAILURE_LABELS.md`]. A refreshed run over 796 runs adds a GRADED label for the partially
scored QA tasks [`analysis/FAILURE_LABELS_20260920T053418Z.md`].

### 3. A competitive ratio computed for a live agent compaction policy against a hindsight Belady optimum on four recorded traces

The paging framing itself is not ours: MemGPT (2310.08560), Demand Paging for LLM Context Windows
(2603.09023) and Neural Paging (2603.02228) cast context management as virtual memory, and Neural
Paging defines a Semantic Belady optimum and reports ratios on synthetic Zipf traces. What we add is
treating raw tool observations as pages freed into certified notes and measuring a live policy's
misses against a hindsight optimum computed from the recorded reads. On the four looping C7 runs in
the replay, all on T31, at the observed final window k = 6: the controller's non-compulsory misses
are 27 / 34 / 34 / 32, exactly equal to LRU(6) on the same sequence (ratio 1.00 in all four), and
2.67x to 3.00x the Belady optimum at the same window
[`analysis/paging_replay_20260915T063310Z.json`, `analysis/PAGING_THEORY.md`].

**Standing guard (unchanged, stated because it is easy to miss).** Those four runs are T31 runs, and
the original T31 corpus leaked the other answers into the one evidence file that was read. The ratio
is a statement about the recorded *read sequence*, not about answer correctness, and no T31 pass/peak
number is used here as evidence that the procedure ran.

**The objection we have to answer, and have not.** On a cyclic scan over a working set of s pages
with a window of k, any demand policy takes s/(s-k) times the optimum. Our four runs are cyclic scans
the policy itself generated: each touches 10 distinct pages, and LRU misses on every read at every
k from 1 to 8, so the working set is at least 9 [`analysis/paging_replay_20260915T063310Z.json`, where
these rows carry `working_set_k: null`; the k* column of `analysis/PAGING_REPLAY.md` prints 9 for the
looping T31 arms as a sentinel for that null (`eval/paging_replay.py`), not as a measurement, so the
table supports k* >= 9 and no exact value]. At k = 6 the identity gives
exactly 3.00 at s = 9 and 2.50 at s = 10, and our four measurements are 3.00 / 2.83 / 2.83 / 2.67. So
the measurement may be recovering an arithmetic identity of the scan geometry rather than a property
of the controller. Our own file already states this objection and this document previously omitted
it: "our measured 2.7-3.0x ratio is the textbook cyclic-scan value s/(s-k) on a request sequence the
policy itself generated, and the hazard curves are an instantiation of Neural Paging's beta, not an
extension of Theorem 4" [`analysis/FOUR_TRACK_PROGRAM_20260918.md`, item 1]. What is genuinely ours
is the instrumentation - a hindsight optimum computed from a real agent's recorded reads - and the
observation that the controller lands exactly on LRU. Until the ratio is measured on a non-cyclic
trace, we report it as an instrument demonstration and not as a result about the policy.

### 4. The raw window selects the agent's plan, measured at a single recorded prompt

Neural Paging's Theorem 4 bounds, in theory, how policy-dependent access degrades the competitive
ratio. We measured the dependence directly: at the exact decision prompt of a live run, with 2 raw
pages the model re-entered a loop 3/20 times; with 3, 4 or 6 raw pages it wrote the answers 30/30;
with all pages raw it kept reading unread evidence 10/10
[`analysis/divergence_probe_20260915T064822Z.json`, `analysis/divergence_probe_20260915T065814Z.json`].
The window-to-loop link is suggestive at this n (Fisher p = 0.06); the plan switch at full raw
context is robust. Caveat, unchanged: the prompt came from the original leaky T31, so "wrote the
answers" there is a shortcut, not the procedure; the plan switch is real, its interpretation is
"shortcut vs procedure".

**Strengthened today by an independent re-derivation.** A separate 5-way classifier re-read both
probe artifacts and reproduced the counts exactly: at the recorded 2-page window, ACT 17 and REREAD 3
of n = 20 (expected 17 / 3, `pass: true`); at k = 3, k = 4 and k = 6, ACT 10/10 each; at all-raw
(k = 10), READ-UNREAD 10/10 [`analysis/hazard_classify5_check_20260920T041018Z.json`, Gate W2].

### 5. NEGATIVE result: a learned per-page eviction hazard does not generalise across tasks

This is a contribution in its own right and is reported as a failure of our own pre-registered idea.
On 122 Codestral prompt-v2 episodes (1,806 clean observation rows; 1,115 pre-loop rows; 106 positive,
base rate 0.0951; label `obs_k4` = non-compulsory miss under LRU k = 4), a logistic per-page hazard
fitted on model-free features scores a pooled leave-one-task-out AUROC of **0.6504** against the
pre-registered 0.65 bar - a margin of **0.000439**
[`analysis/hazard_20260920T052000Z.json`, `analysis/HAZARD_FIT_20260920T052000Z.md`; dataset
`analysis/page_dataset_20260920T043612Z.json`; code `eval/page_dataset.py`, `eval/fit_hazard.py`].

That margin does not survive its own guards, all printed with the number:

- the same pipeline with labels permuted within task scores **0.5526** on the same pooled metric, so
  a third of the above-chance separation survives label destruction and the fit's excess over that
  null is only **0.098**;
- the cluster bootstrap puts p(AUROC >= 0.65) at **0.5040**, a coin flip;
- the L2 penalty `lam` that decides the verdict was never pre-registered; over the sweep the AUROC
  moves **0.5845-0.6867** and the K1 decision flips inside the grid (fires at lam >= 2, does not fire
  at lam <= 1);
- only **6 of 9** task folds carry a positive row, **509 of 1,115** pre-loop rows sit in folds with
  none, and one task holds **73 of the 106** positives;
- the per-task base rate used directly as the score scores **0.8389** in sample, i.e. task identity
  alone out-scores the fit;
- the within-task pooled diagnostic (the metric the null cannot inflate) is **0.6874**;
- restricted to the 42 episodes whose prompt-v2 status is verified from a prompt dump: **0.5759**;
- across the six label definitions the pre-loop AUROC ranges **0.5568-0.6543**, and k = 4 is the only
  one at or above the bar;
- the registered depth-3 GBDT arm was never fitted (sklearn is blocked on this machine), so only the
  logistic arm exists.

Mechanical verdict, taken on the conservative branch: **P1-preloop NOT MET and not decidable on this
corpus**; K1 recorded UNRESOLVED and acted on as FIRED; D1 collapses to C7 defaults; the learned-cell
work stays locked until a new PREREG_A amendment registers `lam` and the missing arm. K1b does not
fire (31.11% of pages below the 0.05 threshold, against the 95% it would need). The honest sentence:
*a per-page eviction hazard learned from model-free features does not generalise across tasks on our
122 recorded episodes; what looks like signal is between-task separation.* One process error is
recorded with it: a fix had renamed the pre-registered endpoint to the (better) within-task estimator
after the data were seen; renaming a registered endpoint post hoc is not allowed, so the pooled value
is reported as the endpoint and the within-task value as a diagnostic. Both readings give the same
action.

### 6. Methods: an evaluation-validity toolchain, assembled for compaction experiments

Each instrument has ancestors in evaluation methodology - evidence-coverage reporting, closed-book
floors and trajectory-level failure taxonomies exist outside compaction (BrowseComp-Plus 2508.06600,
AgenticRAGTracer 2602.19127, AgentAtlas 2605.20530, DeFAb 2606.18557, Harness-Bench 2605.27922,
LOCA-bench 2602.07962, COMPINT 2608.11242; named with ids in
`analysis/FOUR_TRACK_PROGRAM_20260918.md`, items 7 and 9). As far as we know they have not been
applied together to compaction policies, and we make no stronger claim than that. What we can show
without a literature claim is that they found three defects in our own task corpora - the T30 leak,
the T31 leak and the T20 `gold.txt` exposure - before any reader of the results did, and weakened one
reading we were tempted by (`paper/DRAFT_results.md`, "the pattern across all three defects").
*Open action before this section is submitted: none of those seven systems is yet cited in
`paper/DRAFT_related.md`; the citation check that OUTLINE_v2 section 1 requires is not complete until
they are.*

- **Leak audit** (`bench/leak_audit.py`): every non-answer line of a task corpus is checked against
  gold, and guessable answer shapes are flagged. On the two new tasks: 0 leak lines each; T32C 0 of 12
  gold values carry a hard guessability flag and 0 carry a soft one; T23 0 leak lines with 16
  `short_number` soft flags, its answers being three-digit integers
  [`analysis/leak_audit_20260920T052218Z.json`]. A flag count is a heuristic prior on shape, not a
  measurement - the hard set is exactly two rules, `year` and `proper_noun`
  (`bench/leak_audit.py`, `HARD_FLAGS`) - and only the closed-book parametric floor measures
  guessability, which has not been run. This instrument is what found the original T30/T31
  leak, which is why the C variants exist.
- **Hop coverage** (`bench/metrics/hop_coverage.py`): every QA number is printed beside the count of
  required evidence pages actually read, to EOF. Oracle C0 on the re-geometried tasks: T32C 12/12
  files read to EOF with 0 re-reads; T23 16/16 to EOF
  [`analysis/hop_coverage_20260920T052457Z.json`].
- **Closed-book parametric floor** (`bench/metrics/parametric_floor.py`, `bench/floor/T22.json`,
  `bench/floor/T23.json`): an inventory of 868 closed-book prompts over 7 tasks plus 100 ACON items,
  priced at $0.032 in total at Codestral list price. The dry run already returned a finding before
  any call: 16 of the 800 ACON prompts contain their own gold string inside the prompt block, while
  the task blocks contain none [`analysis/floor_dryrun_20260920T035202Z.json`]. The floor itself is
  **not yet run**.
- **Deterministic failure labels** (`bench/labels.py`): one label per run under a fixed precedence,
  no model call and no LLM judge, over 697 recorded runs [`analysis/FAILURE_LABELS.md`].
- **Grounding audit for prose** (`bench/metrics/acon_grounding.py`): every recorded ACON nq_multi_8
  run is re-scored with the benchmark's own scorer, and each correct answer is checked against the
  text the agent actually observed, by re-executing its reads against the preserved workspace. 101
  runs found, 87 audited, re-scored EM agrees with each run's recorded EM 87/87. On our Codestral
  slice (8 runs per condition, one per nq_multi_8 instance, 8 questions each = 64 item-questions;
  seed 0): item-EM 0.156 (C0), 0.219 (C4), 0.156 (C7), against an extractive ceiling of 0.375 and
  gold present in an observed page 0.406 / 0.406 / 0.344; of 34 correct Codestral answers, exactly
  1 was ungrounded
  [`analysis/ACON_GROUNDING_20260919T141339Z.md`, `analysis/acon_grounding_20260919T141339Z.json`].
  **This weakens a reading we might have been tempted by**: on our own model the accuracy is not
  "maintained without grounding" - it sits near the extractive ceiling in every arm, which is the
  validity point we can make instead. The audit also flags three recorded runs that read `gold.json`
  (an answer-key leak); all three are pre-Codestral, and we make no cross-model comparison.

### 7. Two new tasks as instruments (oracle-only status)

Both are generated by their own generators, with gold, `verify.py` and every pre-existing task
untouched; the reasoning is Amendment 1 of `analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`, written
before any live call of this round.

- **T32C_ledger_chain** (`tasks/T32C_ledger_chain/make_corpus.py`): a 12-hop clue chain whose answers
  are unguessable 6-character codes, rebuilt at T31C's exact page geometry so that hop count (8 -> 12)
  is the only difference from the task it extends. Oracle: C0 PASS, peak 133,768, total 1,690,960,
  30 steps; C1 FAIL; leak audit PASS; hop coverage 12/12 to EOF
  [`analysis/matrix_oracle_20260920T052322Z.json`, `analysis/leak_audit_20260920T052218Z.json`,
  `analysis/hop_coverage_20260920T052457Z.json`].
- **T23_config_drift** (`tasks/T23_config_drift/build_t23.py`): 16 reference modules with T22's line
  shape (241-682 lines each, every ref spanning at least two 200-line pages), with the authoritative
  RATE line sitting beyond page 1 in 8 of the 16. Oracle: C0 PASS, peak 61,375, total 1,304,587, 48
  steps; C1 FAIL; leak audit PASS (16 soft flags); hop coverage 16/16 to EOF [same artifacts].
- **Oracle arm sweep** [`analysis/knob_sweep_20260920T052435Z.json`] - **task validity only, never a
  policy result.** The oracle is a deterministic local script with no model: it never re-reads, so
  C7's miss controller can never fire, and no arm ordering here transfers to an agent.
  T32C: A0_baseline PASS 7,780 | C3_consts_fullread PASS 7,780 | C4_consts_visited PASS 7,943 |
  C7_full PASS 7,764 | K4_shipped_kraw4 PASS 18,783 | C1_k8_obs (zero-compressor, last 8
  observations) FAIL 44,242. T23: A0_baseline FAIL 13,738 | K4_shipped_kraw4 FAIL 13,723 | C7_full
  FAIL 13,723 | C1_k8_obs FAIL 13,225 | C3_consts_fullread PASS 12,510 | C4_consts_visited PASS
  12,136. On T23 the oracle separates the arms - two arms PASS, four FAIL
  [`analysis/knob_sweep_20260920T052435Z.json`]. It is not the first task to do so: on 2026-09-10 the
  T22 oracle already separated them, A0_baseline FAIL at peak 24,525 against C2_consts_only PASS at
  20,446 and C3_consts_fullread PASS at 22,789 [`analysis/knob_sweep_20260910T123756Z.json`].
- **Live status: none.** No live episode of either task exists. The two predictions they were built
  for (P13 on T23, P14 on T32C) are registered with thresholds, odds and kill criteria, at seed 0,
  n = 1, "one episode" - and are not yet run.

**The reviewer objection, in our own words.** *"You built the tasks your own method wins on, and when
they came out too easy you rebuilt them. The T23 separation is a property of a scripted reader, not
of an agent, and the entry gate that shaped both corpora was yours and was wrong once already."* Our
answer: the gate defect was found and recorded by us before any live call; Amendment 1 **tightens**
the gate (estimated live C0 total <= 400k tokens AND C0 peak >= the extended task's peak) rather than
loosening it, and on the oracle - a deterministic script with no model, so this is task validity
only - the re-geometry raised the peak of every T23 arm the two sweeps share (A0 6,568 -> 13,738;
C3 3,654 -> 12,510; C4 3,886 -> 12,136; K4 and C7 6,553 -> 13,723) without changing any of those
verdicts - two PASS, three FAIL before and after, with the later sweep's sixth arm, C1_k8_obs, having
no pre-re-geometry row - so the separation is a property of the task rather than of the shrunken
pages [`analysis/knob_sweep_20260919T141556Z.json`, `analysis/knob_sweep_20260920T052435Z.json`];
both corpora come from their own generators with gold and `verify.py` untouched; the separation is
labelled oracle-only everywhere it appears; and the live predictions were registered, with kill
criteria, before the runs that have not yet happened. What we cannot answer yet is whether any of it
survives a live agent - and that is exactly what "not yet run" means.

## The adaptive chooser (what it is and is not)

**Naming, settled 2026-09-21.** "ACE" names two different papers and this document previously used
the bare acronym for one of them. (A) **the Elasticizer**, Liao et al., arXiv:2606.31564, Meituan +
SJTU, 30 Jun 2026 - per-step raw/abstract/drop orchestration within one trajectory, the system
compared here. (B) **ACE playbooks**, Zhang et al., arXiv:2510.04618, ICLR 2026 - cross-task playbook
evolution, the source of "brevity bias" and "context collapse" cited in `notes/`. They share nothing
but the acronym. House names: the Elasticizer, and ACE playbooks.

The Elasticizer (2606.31564, full text read 2026-09-21) assigns every historical step one of
`{Raw, Abs, Drop}` at every decision step, and its action space is exactly those three: the
orchestration function emits raw text, an abstraction or nothing, and its Table 5 ablates every
two-element composition of them. The assignment is re-predicted from scratch at each step by a
*separate* elasticizer LLM prompted with the task plus the abstractions of all history, so it decides
whether to restore a step without reading the text it would restore, and a step can oscillate
Raw -> Abs -> Drop -> Raw with nothing happening except that judgment changing. TRACER (2608.29363,
full text read 2026-09-21) assigns one continuous retention ratio per tool output, sampled from a
Beta distribution on [0.05, 1.0], at budget-triggered compression events, and has no restore path at
all: recovery is the agent re-invoking the tool through its ordinary action loop.

Our chooser differs on three axes, all now TIER 2 rather than abstract-level guesses. (i) The restore
trigger is the agent's own re-read detected as a cache miss - not an external relevance re-judgment
(the Elasticizer) and not absent (TRACER). (ii) The per-observation choice is among qualitatively
different methods (certified free, verbatim sentence stub, drop, clip) rather than a three-state
assignment or a scalar ratio; for both systems the full text describes no other action, which is as
close to an action-space exhaustiveness claim as the readings license. (iii) Accounting: our
compressor tokens enter the same episode budget that stops the run
(`total = agent_prompt + agent_completion + compressor_prompt + compressor_completion`, and the
watchdog sums the same four terms, `harness/agent.py:263`, `:426`). The Elasticizer's only token
metric is "the average per-step input token length of the main LLM", which excludes both its
per-step elasticizer call (same model as the agent) and its per-step GPT-4o abstraction call; on that
one metric the authors concede its own input length "overtakes that of the baselines" as the task
proceeds. For TRACER the licensed sentence is weaker and must stay weak: its policy network is a
102K-parameter CPU model that emits no tokens, and the paper does not state whether its compressor
backends' own LLM tokens enter the reported token ratio.

None of this is a quality comparison. We have run no head-to-head against either system, the
Elasticizer releases no code (so no TIER 1 about it will ever be available to us, and any planned
run-their-code cell is dead), and no number of ours is set beside a number of theirs.

Pre-registered outcomes, confirmed and falsified:

- confirmed: the coding task rose from 1/3 to 3/3 under fetch-on-miss
  [`analysis/knob_sweep_20260915T062209Z.json`, `...062352Z.json`, `...062505Z.json`];
- confirmed: on the 8-item ACON slice the chooser matched full-history item-EM (0.156 = 0.156) at
  mean peak 3,822 vs 9,405 (-59%) and mean total 44,769 vs 101,035 (-56%)
  [`analysis/ACON_GROUNDING_20260919T141339Z.md`, source runs `analysis/acon_nq_20260915T064003Z.json`]
  - with the audit's caveat that it did so while making fewer evidence reads (7.1 vs 8.1 per run) and
  observing gold in fewer pages (0.344 vs 0.406);
- confirmed: the measured ratio above, which rests on four looping T31 episodes and on no other row
  of the replay (equal to LRU, 2.67-3.00x OPT);
- **falsified**: miss-triggered widening does NOT end a loop once entered; a one-line loop notice ends
  it at about an eighth of the cost without restoring correctness [`analysis/CHOOSER_RESULTS.md`].
  We report this about our policy and our tasks. The surrounding literature claim is now licensed
  only in these two forms: TRACER has **no widening mechanism at all**, so "does widening end a loop"
  cannot be posed inside its framework - a mechanism claim, not an absence claim - and the
  Elasticizer's full text, 13 pages with no appendix and no limitations section, reports end-task
  accuracy, per-step input length and two hand-picked trajectories, and no loop or repetition
  analysis. Nothing is claimed about any system we have not read;
- **falsified**: the one-minute sizing probe (replaced by the divergence probe).

## Numbers a reader will ask for

- Peak reduction on structured work, tests passing, Codestral: T22 -66 to -67% (6/6),
  T30C -84% (3/3, hop coverage 8/8), T31C -91% (2/3 at window 2, hop coverage 8/8) or -85% at window
  4 (2/3, hop coverage 8/8 on both passes; the failing run read 3 of 8) [`analysis/CODESTRAL_TABLE.md`
  T31C K4 row; `analysis/hop_coverage_20260918T141651Z.json`]. The original T30/T31 corpora leaked
  answers and used famous facts; the C variants close both holes, and every QA number is printed
  beside its hop coverage.
- **What ACON reports, with its denominator, so the two are not mistaken for a delta.** ACON reports
  a 26-54% reduction in *peak tokens* - "the maximum number of tokens observed in any single sequence
  throughout the agent's trajectory, excluding system prompts", i.e. agent-side only, with the
  compressor's own calls outside the metric - against an uncompressed-context baseline, with gpt-4.1
  as both agent and compressor: 26.2% at the low end (AppWorld average, 168 test-normal tasks, peak
  9.93k -> 7.33k) and 54.5% at the high end (8-objective QA, 100 test tasks, 10.35k -> 4.71k, where
  EM/F1 also edge above the uncompressed baseline at 0.373/0.494 vs 0.366/0.488)
  [Kang et al., arXiv:2510.00615v3, sections 4.2 and B.2, Tables 1 and 2(b); TIER 2, read
  2026-09-21, extract retained]. Our percentages are peak *including* the system prompt, on our own
  tasks, our own model and our own harness. That is not a head-to-head, the two denominators differ,
  and no delta between them appears in this document or in `analysis/COMPARE_PUBLISHED.md`.
- Prose (8-item slice of ACON's benchmark): chooser matches full-history item-EM at -59% peak; the
  model is weak on prose in every condition and every arm sits near the extractive ceiling.
- Offline: hazard fit pooled LOTO AUROC 0.6504 vs a 0.65 bar, reported as NOT MET (section 5).
- Oracle, task validity only: T32C and T23 as above.

## What we do not claim

- That "compaction is paging" is our idea. It is MemGPT's, Demand Paging's and Neural Paging's; we
  cite them and build on them.
- Beating ACON on their benchmark, or anything about AppWorld.
- That the controller stops loops (falsified, reported).
- The one-minute sizing probe (falsified; replaced by the divergence probe).
- **That the learned per-page eviction rule works.** It does not generalise across tasks on our
  corpus, and the pooled number that clears the bar by 0.0004 is between-task separation (section 5).
- **Anything model-specific, cross-family or transfer.** This round has ONE model family, Codestral.
  No claim is made about model-specific raw windows, about a ranking between models, or about a
  result transferring from one model to another; the Qwen and DeepSeek rows are frozen history and are
  never compared with a Codestral number.
- **Any live result from the 2026-09-19 round.** No live cell of that round has run: not the
  closed-book floors, not the ACON F0 floor, not the E1 hazard pilot, not the T32C/T23 viability
  episodes. They are not yet run.
- That an oracle arm sweep says anything about a policy. The oracle is a deterministic local script
  with no model; an oracle result is task validity only.

**Deleted on 2026-09-21, with the reason, so they are not re-derived** (`analysis/DIFFERENTIATION_20260921.md`
rows 3, 4, 8-12, re-graded against the five full-text readings):

- **That we free more than published compaction methods report.** ACON's 26-54% and its -54.5% are
  real and correctly transcribed (verified against the v3 text this session), but they are peak
  *excluding* system prompts and excluding compressor calls, on 168/95/100 test tasks of AppWorld,
  OfficeBench and 8-objective QA with gpt-4.1 as agent and compressor. Ours are peak *including* the
  system prompt, on our corpora, with Codestral. The quantities are not commensurable and no delta
  between them is stated anywhere.
- **That the certificate protects information against the archive family.** Against ARC, the
  Elasticizer and VISTA's archive path, content is retained and our certificate addresses a hazard
  they do not have. It stays on-topic only for destructive frees - VISTA's `delete`, ACON's
  substitution, TRACER's compression, LRE's eviction - and it is a step-cost guarantee even there.
- **That "ACON does not count the compressor's own tokens".** That is FALSE and was corrected
  already: their end-to-end API cost includes both agent and compressor ($0.331 no compression ->
  $0.285 history, $0.272 observation per AppWorld task, Table 4), and a standalone compressor-cost
  analysis prices it separately. Only the narrow form survives: the *peak-token* metric their 26-54%
  headline is expressed in is agent-input-only by definition, and Dependency measures "the cumulative
  computational cost incurred by action generation", so the compressor never enters the metric the
  headline is quoted in - while our compressor tokens enter the same episode budget that stops the
  run (`harness/agent.py:263`, `:426`). [TIER 1 code + TIER 2 paper.]
- **That zero-compressor eviction being cheaper is ours.** It is prior art and is stronger in the
  prior art than in our framing: LRE reports 41.1 task-goal completion against 26.2 for an
  ACON-style compressed arm on AppWorld test-normal, at 0.00 compressor calls per task against 5.45
  [arXiv:2606.20954v2, Table 2; TIER 2, extract retained]. What survives as ours is only that the
  *certificate* costs no model call.
- **The competitive ratio as a differentiator.** Reported as an instrument demonstration only
  (section 3), because 2.67-3.00x is the cyclic-scan identity s/(s-k) on a sequence our own policy
  generated.
- **Any statement about loop persistence in systems we have not read.** For TRACER the licensed form
  is structural rather than an absence claim - it has no widening mechanism, so "does widening end a
  loop" cannot be posed in its framework - and for the Elasticizer it is a checkable absence over a
  13-page paper with no appendix and no limitations section, which reports end-task accuracy, per-step
  input length and two hand-picked trajectories. We say nothing about TokenPilot, CWL or Scroll.

## Where the evidence lives

`analysis/CODESTRAL_TABLE.md`, `analysis/CHOOSER_RESULTS.md`, `analysis/PAGING_REPLAY.md`,
`analysis/PAGING_THEORY.md`, `analysis/HAZARD_FIT_20260920T052000Z.md`,
`analysis/ACON_GROUNDING_20260919T141339Z.md`, `analysis/FAILURE_LABELS.md`,
`analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md` (+ Amendment 1),
`analysis/paper_claim_sheet.md` (allowed vs forbidden sentences), `paper/DRAFT_related.md`,
`analysis/SESSION_LOG.md`.

Comparator evidence, added 2026-09-21: `analysis/DIFFERENTIATION_20260921.md` (the audit that killed
the claims listed above) and `analysis/COMPARE_PUBLISHED.md` (published numbers with their
denominators, and the tier of every reading). The ACON, Elasticizer and LRE readings are backed by
text extracts retained in the session scratchpad (`acon_v3.txt`/`acon_v3.html`, `ace.txt`,
`lre2.txt`), so their quotes and table values can be re-checked rather than trusted; the VISTA and
TRACER readings were taken through a fetch tool's extraction and left; local extract in `refs/papers/`, which is why
every VISTA and TRACER sentence above carries that caveat.
