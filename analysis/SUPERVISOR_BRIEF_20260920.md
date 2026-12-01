# Supervisor brief - 2026-09-20

Every number carries the file it comes from; nothing is quoted from memory. One model family this
round (Codestral); no number here is paired with one from another family.

## 1. What this is

An empirical evaluation of context-compaction policies for long-horizon LLM agents: which rule for
discarding history keeps the agent working, and at what token cost. One harness, built tasks, only the
discard rule varies; tokens, success and files read are recorded.

## 2. What exists and is checked

- **Built and audited.** Nine discard rules [`compactor/policies.py`], 15 task folders [`tasks/`], two
  built this round (T32C, 12 hops; T23, 16 references, 8 past the first page); tests 156 on 2026-09-18
  -> 261 today [`analysis/FROZEN_BASELINE_RECHECK_20260920T043733Z.md`]; the grounding audit read 101
  runs, 87 scorable, re-score agreeing 87 of 87 [`analysis/ACON_GROUNDING_20260919T141339Z.md`].
  Failure labels, deterministic and with no model call: the 2026-09-18 snapshot over 697 recorded runs
  (309 with a trace) is PASS 420 / TRANSPORT 42 / LOOP 42 / PARROT 5 / STOP_EARLY 17 / CHANNEL 44 /
  INFORMATION 27 / RESOURCE 13 / OTHER 87 [`analysis/failure_labels_20260918T140926Z.json`,
  `analysis/FAILURE_LABELS.md`]; the 2026-09-20 refresh covers 796 runs (364 with a trace) and adds a
  GRADED label, so the two totals are not comparable row by row
  [`analysis/failure_labels_20260920T053418Z.json`].
- **Certificate**, which frees an observation only after a mechanical check that a named fact was
  extracted from it and traces back: on T22, live on Codestral, it cut peak prompt tokens by 66-67%
  against full history at 6/6 verify passes - 8,729-8,988 vs C0's 26,542 - while the shipped recency
  baseline frees nothing on this task (27,055, arm `A0_baseline`, not full history)
  [`analysis/knob_sweep_20260915T043058Z/043120Z/043146Z/043633Z/043649Z/043706Z.json`;
  `analysis/matrix_llm_20260915T043001Z.json`; `analysis/knob_sweep_20260915T043034Z.json`]. Earlier
  recordings on other models are frozen history, not paired with this row.
- **Ratio and probe.** On the four replayed runs that carry a competitive ratio, all on the original T31 at observed final
  window k = 6, non-compulsory misses were 27 / 34 / 34 / 32: exactly LRU(6) on the same sequence and
  2.67-3.00x the hindsight optimum there, against a bound of 6; the replay covers 96 trajectories, so
  the ratio rests on those four episodes and nothing else; 16 of the 96 replayed runs carry the loop signature, and only these four carry a ratio
  [`analysis/paging_replay_20260915T063310Z.json`]. Re-asking one recorded decision prompt: at 2 raw
  pages it looped back to a read page 3 of 20 times, at 3/4/6 pages 0 of 30, at everything raw it kept
  reading unread evidence 10 of 10 [`analysis/divergence_probe_20260915T064822Z.json`, `...065814Z`].

## 3. What we found this week

**(a) Three defects the audits found in our own tasks.** T30 and T31 leaked the other questions'
answers into their own corpora (640 and 360 leak lines; 8 of 8 answers also guessable as famous facts)
[`analysis/leak_audit_20260918T141212Z.json`], so a compacted run could pass after one evidence file:
the headline -92.2% saving (6,943 vs 88,596) is retracted. Rebuilt with unguessable answers it becomes
-90.7% (8,116 and 8,224 vs 88,755), 2 of 3 passes, 8 of 8 evidence files read in every pass
[`analysis/CODESTRAL_TABLE.md`]: the saving survived, but the original number was the right size for
the wrong reason. Third, T20 shipped `gold.txt`, the file its
checker reads, in the workspace [same audit, row `T20_packet_chain`, key `ticket`]; 41 of the 121
recorded T20 run directories carry a trace and **0** of those 41 read it, so the recorded T20 numbers
stand and T20B removes the file [`paper/DRAFT_results.md` section 10.1]. Each was found by an
instrument we built, not by a reader of the results. (History, not this week: on 2026-09-10 a fourth
leak put T22's answer in its own test file and withdrew six live runs
[`analysis/paper_claim_sheet.md`].)

**(b) The learned per-page rule does not generalise.** 122 episodes, 1,115 pre-loop rows, 106
positives; registered score 0.6504 against a 0.65 bar, margin 0.0004; labels destroyed 0.5526;
bootstrap chance of clearing the bar 0.504; task identity alone 0.8389; 6 of 9 folds carry a positive
and one task holds 73 of the 106 [`analysis/HAZARD_FIT_20260920T052000Z.md`]. Not met, not decidable
here, learned cell stays locked.

**(c) The external question set does not show the predicted effect on our slice.** We expected
compacted runs to answer without reading the evidence; 1 of 34 correct answers was ungrounded, and
accuracy sits near the retrieval ceiling: 0.156 full history, 0.219 certificate, 0.156 chooser, against
an extractive ceiling of 0.375 and gold in an observed page 0.406 / 0.406 / 0.344
[`analysis/ACON_GROUNDING_20260919T141339Z.md`]. That column measures our corpus, not our policy.

**(d) Both new tasks are valid, on the oracle only** - the oracle is a deterministic local script with
no model in it and costs nothing, so each number here is task validity, never a policy result. On T23 the two constant-harvesting arms complete
it (12,510 and 12,136) and the other four arms fail (13,738, 13,723, 13,723, 13,225)
[`analysis/knob_sweep_20260920T052435Z.json`]; on both tasks full history completes and the
last-8-observations baseline fails [`analysis/matrix_oracle_20260920T052322Z.json`], with 0 leak lines
on both and 16 soft `short_number` flags on T23, whose parametric floor must therefore be measured
[`analysis/leak_audit_20260920T052218Z.json`], and every required file read in each full-history run,
12 of 12 and 16 of 16 [`analysis/hop_coverage_20260920T052457Z.json`].

## 4. What is honestly novel

1. **The certificate** (section 2). Objection: the recogniser is structural, so it needs facts of
   regular shape. For: none of the systems we cite states an equivalent per-observation guarantee, as
   far as we read them - the full texts of TokenPilot, CWL and Scroll were not read; the Elasticizer (2606.31564), TRACER (2608.29363), VISTA (2606.30005), ACON (2510.00615) and LRE (2606.20954) were read in full on 2026-09-21, with extracts kept in `refs/papers/`
   [`paper/DRAFT_related.md`].
2. **A competitive ratio on real agent traces.** Objection: on a self-generated cyclic scan it takes
   the textbook value, and it rests on four episodes of the 16 that carry the loop signature. For: published ratios are on synthetic
   traces.
3. **The decision-step measurement.** Objection: one prompt, one model, 10 samples per setting, and the
   prompt came from the leaked task; suggestive, not decisive (one-sided Fisher p = 0.058)
   [`analysis/CHOOSER_RESULTS.md`]. For: it measures a dependence the theory only assumes.
4. **The audit toolchain and the three defects it caught.** Objection: an audit is not a result. For:
   the retracted number is a concrete way these evaluations go wrong.
5. **The negative in 3(b)**, decided by a rule written before the data was read. Objection: one model,
   our traces. For: it closes a branch cheaply and in public.

## 5. What is NOT a breakthrough

- **Paging framing and behavioural failure: prior art** - MemGPT (2310.08560), Demand Paging
  (2603.09023), Neural Paging (2603.02228, which already defines the hindsight optimum); 2608.16370 and
  2608.06503 reach behavioural failure before us; 2602.03664 gives a mechanism
  [`paper/DRAFT_related.md`].
- **Adaptive retention: prior art** - ACE (2606.31564) assigns each step raw / abstract / drop with
  restoration, TRACER (2608.29363) learns per-tool retention ratios, 2608.01056 benchmarks the
  reliability-versus-compression frontier [same file]. The raw-window size at which this model's plan
  changes is something we measured on one model at one prompt; we make no claim about any other model.
- **The evidence is thin:** one model family (Codestral); n=3 per cell, n=1 for the new tasks'
  registered cells; seeds at temperature 0 repeat one call sequence rather than sampling
  [`analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`].
- **Nothing here would change what the ACON (2510.00615), ACE, TRACER or Neural Paging authors
  believe:** a zero-compressor eviction baseline (2606.20954, full text read 2026-09-21, extract in
  `refs/papers/lre2.txt`) already recovers 93% of full-history task-goal completion on AppWorld
  test_normal (41.1 against 44.0 over 168 tasks, gpt-4.1-mini) with no compressor calls and a mean
  prompt 25% below full history; their headline 52% peak saving is against ACON's worst-case peak,
  not against full history. No head-to-head against our policy exists.

## 6. What is left, and the one ask

Every live cell of this round is **not yet run** - task floors, external-set floor, loop pilot, the
ten viability episodes and, since 2026-09-21, six head-to-head cells - because the permission layer
blocked the command that spends the model account, so nothing was attempted twice and nothing
failed [`analysis/SESSION_LOG.md`].

| cell | what it buys | central | worst case |
|---|---|---:|---:|
| Task floors | our questions with the documents removed | $0.008 (registered central $0.0075) | $0.082 |
| External-set floor | the same, 100 borrowed items | $0.050 (registered central $0.0495) | $0.757 |
| T32C viability, 4 cells | the new 12-hop task at all | $0.317 | $0.468 |
| T23 viability, 6 cells | the new paged-reference task at all | $0.579 | $0.660 |
| Loop pilot, windows 1/2/4 | loop rate at 8 recorded decision states | $0.954 | $0.954 |
| Loop pilot, full window | the same at full raw history | $0.607 | $0.607 |
| Summariser head-to-head, 6 cells | what a summarising policy costs on **our** tasks with **our** model, its compressor tokens billed to it | $0.567 | $0.567 |

The central column is the registered pair of `analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md` sections
2.1-2.2 ($0.0075 and $0.0495) rounded for the spend ledger; the $0.0048 / $0.0273 / $0.0321 of
`analysis/floor_dryrun_20260920T035202Z.json` are the dry-run inventory's own accounting at a flat 16
completion tokens per call and are not the registered prices.

The six head-to-head cells were added on 2026-09-21 as Amendment 2 of
`analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`, with prediction P15 and its losing condition
registered before any of them runs. They exist because a check of the whole recorded corpus found
**no live summariser run on this round's model on any of our tasks**: every recorded
threshold-summary episode is on a model we no longer use. Without those six cells the project
cannot say what a summarising policy costs under the same model, prompt, watchdog and token
accounting, and "our reduction is larger" would compare our tasks with somebody else's.

The batch plan `analysis/batch_plan_viability_codestral_20260919.json` now holds 16 cells and
dry-runs at $1.6947 at the watchdog ceilings; adding the floors and the loop pilot brings the
registered list to about $3.08 central against a $2.50 cap, so the last cell (loop pilot at full
raw history) carries the stop rule in section 2.5 and drops to n=3 or does not run. The plan file
governs where it and the pre-registration prose disagree, because it is what `eval/batch.py` reads.

**The one ask:** permission to spend at most $2.50 this month on the model account. Every live cell is
blocked without it.

## 7. Questions for you

1. Is the negative in 3(b) a section, or an appendix?
2. Which venue, given an evaluation plus two audits rather than a new method?
3. Is one model family acceptable for a thesis chapter if every sentence carries the qualifier?
4. Should the audit tools be released separately, and under whose name?
