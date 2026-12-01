# Paper outline v2 — thesis-first (2026-09-15; section map re-cut 2026-09-20)

Title: **Certified context compaction for long-horizon agents: measured paging behaviour, and why compaction fails
through the agent's plan rather than information loss**

(The title's "rather than information loss" is the scoped statement below - no INFORMATION label on
this round's model - and not a universal claim that no fact is ever lost.)

One-sentence claim (restated 2026-09-20, one model): A compaction policy that frees a tool
observation only after a verifiable fact has been extracted from it did not produce a demonstrable
information-loss event on this round's model (no Codestral run carries the INFORMATION label; 0 of
146 recorded Codestral runs, `analysis/failure_labels_20260918T140926Z.json`), a weaker statement
than "no fact was ever lost" - the corpus carries 27 INFORMATION labels, all of them oracle-script
runs (T22 12, T30 12, T20 2, T31 1); it cuts peak context substantially on structured work, and
fails, when it fails, because the agent's plan depends on how much raw text it can see - a dependence
we measure directly.
Scoping mirrors `paper/DRAFT_results.md` §7, which refuses the stronger reading for want of a
slot-store artifact, and `paper/NOVELTY_STATEMENT.md` §1, which records that the certified-channel
property is not evidenced behaviourally on this round's model at all.

Model for all live results in v2: Codestral (Mistral), prompt v2, tool shim on. The Qwen and DeepSeek
tables stay in the paper as recorded results under the prompt they were run with, labelled as such.
**No claim is made that anything transfers between models**; we have one model for the live work of
this round. Every number cites its JSON.

## How to read this map

Each section carries a status tag and the artifacts that back it.

- **[BACKED]** - artifact on disk, opened and checked in the 2026-09-20 pass.
- **[CARRIED]** - number stands from the 2026-09-15 outline; the artifact is named but was not
  re-opened in this pass. Re-verify before it goes into the paper.
- **[WAITING]** - needs a live cell that has **not yet been run**. The permission layer blocked live
  API calls on 2026-09-20, so every live cell of this round is "not yet run", never "did not work".

Section numbers §1-§11 are unchanged so that cross-references in the other drafts still resolve; new
material is added as lettered sections (§4b, §6b, §7b, §9b).

## §1 Introduction — 700w — [CARRIED, contributions re-cut]
- Agents drag every observation along; summarisation-based compaction (ACON, VISTA, Slipstream)
  measures answer quality after the fact and cannot say what it dropped.
- Our question is not "how small" but "what is safe to free and what happens when you do".
- Contributions, each a section:
  (C1) certificate-gated freeing, with marker-free results on T22 and now a second marker-free task
  (T23) whose oracle arm sweep separates the arms as a task-validity result only (the oracle is a
  deterministic local script with no model), with no live T23 episode;
  (C2) building on the paging framing of prior work, competitive ratios measured on our own recorded
  agent traces, with certified notes making fact requests miss-free;
  (C3) the behavioural failure taxonomy, now a deterministic labeller with a fixed precedence over
  every recorded run;
  (C4) the window-dependent decision, measured at one recorded prompt and now generalised to a
  state-indexed instrument;
  (C5) an adaptive chooser whose successes and failures are both pre-registered;
  (C6) the validity toolchain - leak audit, hop coverage with an EOF rule, closed-book parametric
  floor - that says what a pass is allowed to mean;
  (C7) a negative, pre-registered result: a per-page eviction hazard learned from model-free features
  does not generalise across tasks on our traces.
- Wording rules for this section: no "first" without an explicit "as far as we know" and a citation
  check; no comparison against ACON's own benchmark numbers; no cross-model generalisation.

## §2 Related work — 700w — DRAFTED (paper/DRAFT_related.md, after the 2026-09-15 literature check) — [CARRIED]
ACON; VISTA (latent context managers); Governance Decay / constraint pinning; Slipstream; Addressable
Recall Compaction; ACE elasticizer; AGORA; Decision-Aware Memory Cards; EMNLP 2026 survey; classical
paging (Sleator–Tarjan 1985, Belady 1966); Demand Paging 2603.09023; Neural Paging 2603.02228; ACE 2606.31564;
TRACER 2608.29363. State plainly: the paging framing is prior art; what is ours is the certificate, the
measured ratio on real traces, the divergence probe, and the negative widening result.

## §3 Problem and safety rules — 400w — [BACKED for the task set]
Success = verify.py only. Compressor tokens count. Model fixed, policy varies. Retroactive cover only
through dump_supports_fact. Tasks in one paragraph each: T20, T21, T22, T30, T31 (as drafted), plus
the two built this round - T32C (twelve-hop clue chain, unguessable six-character codes) and T23
(sixteen reference modules with the authoritative line paged beyond line 200 in 8 of 16). T22 and T23
are marker-free. T20B exists (T20 with gold.txt moved out of the workspace) and is recorded as built,
not as a result.
Artifacts: `analysis/leak_audit_20260920T052218Z.json`, `analysis/matrix_oracle_20260920T052322Z.json`,
`analysis/hop_coverage_20260920T052457Z.json`.
Draft: `paper/DRAFT_method.md` §3.

## §4 Method: certificate-gated compaction (C1) — 700w — [CARRIED]
Protected slots; coverage gate; invertibility; same-path delta; hitting-set cover; retroactive cover;
the full-read gate (FULL_READ_GATE.md) as the fix for partial-read frees. GC framing in one paragraph.
Draft: `paper/DRAFT_method.md` §4 (unchanged).

## §4b Measurement instruments (C6) — 700w — NEW, [BACKED]
Everything offline, no model call. Drafted in full at `paper/DRAFT_method.md` §4b:
- (a) leak audit - `bench/leak_audit.py`; what a leak line is, the own-line rule per family, where
  gold is found (verify.py, task.yaml, gold.txt), the hard/soft guessability flags.
  Artifact: `analysis/leak_audit_20260920T052218Z.json` (T32C PASS 0 leaks 0 hard flags; T23 PASS 0
  leaks, 16 soft flags).
- (b) hop coverage - `bench/metrics/hop_coverage.py`; manifests outside `tasks/` (`bench/hops/*.json`),
  re-execution of the recorded reads at their recorded offset and limit, the EOF union rule including
  the truncation correction, and the rule that a verify pass with incomplete coverage is not a counted
  pass. Artifact: `analysis/hop_coverage_20260920T052457Z.json` (T32C 12/12 to EOF, T23 16/16 to EOF).
- (c) closed-book parametric floor - `bench/metrics/parametric_floor.py`, `bench/floor/T22.json`,
  `bench/floor/T23.json`; the code-task branch (one question per GOLD key, question text outside
  `tasks/`), the inlined preamble, the own-gold guard.
  Artifact: `analysis/floor_dryrun_20260920T035202Z.json` (868 prompts, $0.032086 estimated, 0 task
  prompts carrying their own gold). The live floor itself is **[WAITING]**.
- (d) deterministic failure labels - `bench/labels.py`; ten labels, fixed precedence, thresholds in
  the artifact. Artifacts: `analysis/FAILURE_LABELS.md` (697 runs, 2026-09-18) and
  `analysis/failure_labels_20260920T053418Z.json` (796 runs; PASS 484 / TRANSPORT 42 / LOOP 47 /
  PARROT 5 / STOP_EARLY 17 / CHANNEL 51 / INFORMATION 50 / RESOURCE 13 / GRADED 70 / OTHER 17).
- (e) page dataset + hazard fit - `eval/page_dataset.py`, `eval/fit_hazard.py` (the result is §9b).
- (f) state-indexed hazard probe - `eval/hazard_probe.py`, `eval/hazard_table.py` (the pilot is §8b).
- (g) the two generators and the amended entry gate - `tasks/T32C_ledger_chain/make_corpus.py`,
  `tasks/T23_config_drift/build_t23.py`, Amendment 1 of
  `analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`.
- (h) ACON grounding audit - `bench/metrics/acon_grounding.py`;
  `analysis/ACON_GROUNDING_20260919T141339Z.md`.

## §5 The paging framing — 600w (PAGING_THEORY.md) — [CARRIED]
Model (RAW / NOTE / DROPPED), A1–A3, Propositions 1–4, Theorem with proof sketch, §6b: A2 measured.
Say what the theorem covers (a fixed sequence) and what it does not (agents change the sequence).

## §6 Results I: structured work — 800w — [table corrected and re-opened 2026-09-20]
Table (Codestral only; the T30C and T31C rows are counted passes under §4b(b), the T22 and T21
rows are raw verify.py verdicts pending restatement): T22 live −66/−67 (6/6, v2 + v2a, hop
coverage to be printed per run); T30C −84% median
(3/3, 8/8 hops; 8,175 / 7,833 / 9,197 vs C0 49,750); T31C −91% (2/3, 8/8 hops on both passes;
8,116 / 8,224 vs C0 88,755) and −85% at window 4 (2/3, 8/8 hops on both passes; 12,931 / 12,944,
2 further runs excluded as transport); T21 shipped 1/3 vs C0 3/3.
The headline deltas are rounded; the exact per-run deltas in the artifacts are T30C −83.6% median,
T31C −90.9 / −90.7%, window 4 −85.4 / −85.4%. The T22 oracle delta has moved to §6b, where
it is task validity.
The two readings of a pass diverge on T22, which is why the header says which one this table
prints: of the 56 recorded live T22 runs, 36 are verify-successes and only 19 are counted passes
under §4b(b) [`analysis/hop_coverage_20260918T141208Z.json`]; on T21 nothing moves, because its hop
manifest is empty. The six Codestral T22 passes in the row above are not among the losses: each of
the six runs behind the 2026-09-15 `knob_sweep` artifacts reads 8 of 8 required refs and carries
`counted_pass` true in that file.
The original T30/T31 rows, including the retracted −92%, are withdrawn: that corpus leaked the other
answers and the saving was partly seven skipped hops. Earlier Qwen rows stay in the paper as frozen
history in their own labelled table, never beside a Codestral number.
T20 on Codestral: closed as a model limit — 15 recorded Codestral runs over nine compaction arms
plus full history, none passing, of which 13 carry STOP_EARLY, 1 PARROT and 1 RESOURCE
[`analysis/failure_labels_20260918T140926Z.json`, T20 x codestral-latest]. (13 is the STOP_EARLY
count, not the run count.) Prose (NQ-8): C7 item-EM = C0 item-EM (0.156 = 0.156) at −59% peak and
−56% total, with the fewer-evidence-reads caveat (7.1 vs 8.1 evidence reads per run; gold present
in an observed page 0.344 vs 0.406); Codestral is weak in every condition, every arm below the
extractive ceiling of 0.375 (C0 0.156, C4 0.219, C7 0.156)
[`analysis/acon_grounding_20260919T141339Z.json`]. Qwen prose rows stay in their own frozen-history
table with their own artifact and are never quoted in this section.
Artifacts: `analysis/CODESTRAL_TABLE.md`, `analysis/T22_RESULTS.md`,
`analysis/hop_coverage_20260918T141208Z.json` (peak and coverage for every T30C/T31C row above),
`paper/DRAFT_results.md` §6 and `analysis/SUPERVISOR_BRIEF_20260920.md` §3(a) for the retraction.
The NQ-8 prose numbers above are read from `analysis/ACON_GROUNDING_20260919T141339Z.md` (aggregate
per model/condition; source `analysis/acon_nq_20260915T064003Z.json`): codestral-latest C0 item-EM
0.156 / peak 9,405 / evidence reads 8.1 / gold in observed page 0.406, C7 item-EM 0.156 / peak 3,822 /
evidence reads 7.1 / gold in observed page 0.344.
**Action before submission:** the T22 / T30C / T31C / T21 rows above were re-opened against those
artifacts in the 2026-09-20 pass, and the NQ-8 prose line was re-opened against the grounding artifact
in the 2026-09-20 repair pass; still outstanding is the per-run T22 hop-coverage print.

## §6b Task validity on the oracle: the two new tasks, and the T22 reference sweep — 300w — NEW, [BACKED]
The oracle is a deterministic local script with no model and it never re-reads, so C7's miss
controller can never fire; these are task-validity numbers, never policy results.
T32C: C0 PASS peak 133,768 / total 1,690,960 / 30 steps; C1 FAIL peak 44,242; leak audit PASS;
12/12 hops to EOF. Arms: A0 PASS 7,780, C3_consts_fullread PASS 7,780, C4_consts_visited PASS 7,943,
C7_full PASS 7,764, K4_shipped_kraw4 PASS 18,783, C1_k8_obs FAIL 44,242.
T23: C0 PASS peak 61,375 / total 1,304,587 / 48 steps; C1 FAIL peak 13,225; leak audit PASS (16 soft
flags); 16/16 hops to EOF. Arms: A0 FAIL 13,738, K4 FAIL 13,723, C7_full FAIL 13,723, C1_k8_obs FAIL
13,225, C3_consts_fullread PASS 12,510, C4_consts_visited PASS 12,136.
T22 (the 2026-09-10 reference sweep, oracle only): full history C0 PASS at peak 29,035 and the
constants-only recogniser PASS at 4,959, −82.9%, a task-validity number from a deterministic
local script with no model and never a policy result
[`analysis/matrix_oracle_20260910T091746Z.json`, `analysis/knob_sweep_20260910T122933Z.json`].
Under the paged geometry of the same date the oracle separates the arms and the plain recency
baseline does not complete the task: `A0_baseline` verify_failed at peak 24,525 while
`C2_consts_only` PASSES at 20,446 and `C3_consts_fullread` at 22,789
[`analysis/knob_sweep_20260910T123756Z.json`]. Under whole-file reads of the same corpus the same
baseline completes at 29,019 [`analysis/knob_sweep_20260910T123737Z.json`, unchanged through
`analysis/knob_sweep_20260920T143533Z.json`]. No sentence may state either outcome without the read
geometry attached.
The entry gate that produced this geometry is Amendment 1 (live C0 total <= 400k tokens AND C0 peak
>= the extended task's peak AND generator-built with gold/verify/pre-existing tasks untouched).
Artifacts: `analysis/matrix_oracle_20260920T052322Z.json`,
`analysis/knob_sweep_20260920T052435Z.json`, `analysis/hop_coverage_20260920T052457Z.json`,
`analysis/leak_audit_20260920T052218Z.json`, and for the T22 sweep
`analysis/matrix_oracle_20260910T091746Z.json`, `analysis/knob_sweep_20260910T122933Z.json`,
`analysis/knob_sweep_20260910T123756Z.json`,
`analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md` (Amendment 1).
**Live:** the T32C and T23 viability episodes, and predictions P13 and P14, are **[WAITING]**.

## §7 Results II: how compaction fails — 800w (the paper's centre) — [CARRIED]
- No recorded Codestral run carries the INFORMATION label (0 of 146). The seven Codestral T22
  failures are 3 LOOP, 2 RESOURCE and 2 PARROT, and all seven terminated on a watchdog or a step
  cap with `verify_failed` false, so the channel was never put to the test in them
  [`analysis/failure_labels_20260918T140926Z.json`, T22 x codestral-latest: 23 runs, 16 PASS].
  Precedence caveat: LOOP, PARROT and STOP_EARLY outrank CHANNEL in the labeller, so a failure
  whose channel was intact is named by its behaviour rather than by the channel. The slot-store
  claim is not made: the stronger "held every fact" reading would need a slot-store inspection
  published as its own artifact, and none is on disk. The
  796-run snapshot agrees on both points (same 23 T22 rows, same 7 failures; its 50 INFORMATION
  labels are all oracle-script) [`analysis/failure_labels_20260920T053418Z.json`]; per §7b, quote one
  snapshot and say which.
- Failure shapes with prompt evidence: re-read loop (the heaviest are miss storms, T31 92–116 reads
  over 11–13 distinct pages; small working sets loop too); stop-early on the
  compacted view (T20 p03–p11, 15 recorded Codestral runs over nine compaction arms plus full
  history, none passing, 13 STOP_EARLY / 1 PARROT / 1 RESOURCE, cue present each time); parroting
  the prompt's own example
  strings as fake tool output (default prompt, fixed by v2, ablated by v2a); fake function names and
  text-form tool calls (tool shim).
- Replay of 96 trajectories: 23 carry a re-read, 16 carry the labeller's loop signature, 4 of those 16
  still verified (PAGING_REPLAY.md, paging_replay_20260915T063310Z, failure_labels_20260920T053418Z).
- Measured competitive ratio, on the four looping C7 runs that carry one (all T31, arms
  `C7_undo_only` and `C7_safe_narrow`, at the observed final window k = 6): non-compulsory
  misses 27/34/34/32, exactly equal to LRU(6) on the same recorded sequence (ratio 1.00 in all four)
  and 2.67–3.00× the hindsight Belady optimum at the same window, under the theorem's bound of 6;
  raw miss totals give 1.91–2.00× on the same four rows (37/19, 44/22, 44/22, 42/22) and are a
  different quantity. The ratio rests on four looping episodes:
  4 of the 96 replay rows carry
  `ratio_c7_over_opt_kfinal` (3.0, 2.83, 2.83, 2.67), all T31, `k_obs_final` 6
  [`analysis/paging_replay_20260915T063310Z.json`]. Statement about the read sequence only: no T31
  pass/peak number attaches to it.

## §7b The taxonomy as a deterministic rule over every recorded run — 400w — NEW, [BACKED]
The shapes of §7 are now a labeller with a fixed precedence
(PASS > TRANSPORT > LOOP > PARROT > STOP_EARLY > CHANNEL > INFORMATION > RESOURCE > GRADED > OTHER)
applied to every `trajectories/*` with a `result.json`, with the thresholds written into the artifact.
The GRADED label exists so that partial credit on open-domain QA cannot be read as a failure, and
those runs are excluded from pass-rate denominators. Facts are counted by presence, not correctness.
Artifacts: `bench/labels.py`, `analysis/FAILURE_LABELS.md` (697 runs),
`analysis/failure_labels_20260920T053418Z.json` and `analysis/FAILURE_LABELS_20260920T053418Z.md`
(796 runs, 364 with a trace).
Note for the write-up: the two snapshots differ in run count and in whether GRADED exists, so quote
one and say which.

## §8 Results III: the window selects the plan — 500w (divergence_probe_*.json) — [CARRIED]
At one recorded decision prompt on this round's model: 2 raw pages → loop entry 3/20; 3/4/6 → act
30/30; all raw → keep reading unread evidence 10/10 (Fisher p = 0.058 for the window-loop link; the
plan switch is robust) [`analysis/divergence_probe_20260915T064822Z.json`,
`analysis/divergence_probe_20260915T065814Z.json`]. What the knee of this curve is for any other
model is not something we measured, and no per-model window claim is made.
Fixed k=4's 3/3 was not luck. This is the quantitative failure of A2 and the reason a controller that
only reacts to misses cannot end a loop (P1 falsified): by the time it widens, the plan has changed.
**Partly re-verified 2026-09-20:** `analysis/hazard_classify5_check_20260920T041018Z.json` reproduces
the Gate W2 counts on the two recorded divergence files - pooled ACT 17, REREAD-OUT-OF-WINDOW 3 of
n=20, `pass: true`; in the same file the k=4 rebuild gives ACT 10/10 and k=10 gives READ-UNREAD 10/10.

## §8b From one decision state to a state-indexed hazard — 400w — NEW, instrument [BACKED], pilot [WAITING]
`eval/hazard_probe.py` generalises the divergence probe to every recorded model call: state index into
`.prompts.jsonl`, window k over the pages read before it in recency / earliest / random mode, rebuild
from the run's own workspace, five labels plus OTHER, `h_j(k)` = REREAD-OUT-OF-WINDOW rate. Diary
recorded vs stripped separates "page gone" from "page gone but the diary names it". Alignment guard,
resumable jsonl ledger, hard `--max-usd` stop. `eval/hazard_table.py` gives Wilson intervals,
monotonicity and the K2 count, adjacent-k Fisher, Cochran-Armitage trend.
Artifacts: `analysis/HAZARD_PROBE_READY_20260920T035134Z.md`,
`analysis/hazard_classify5_check_20260920T041018Z.json`,
`analysis/hazard_probe_dryrun_20260919T141326Z.json` (320 calls, $2.1678 estimated, k=all alone
$1.2137 - above the round's cap, so the pre-registration cuts k=all).
**The E1 pilot has not been run.** This section can be written up to the instrument and the Gate W2
reproduction; the h(k) curve itself is [WAITING].

## §9 The chooser (C7 policy) — 600w (ADAPTIVE_PLAN.md, CHOOSER_RESULTS.md) — [CARRIED]
Fetch-on-miss window, safe-narrow, loop notice, router rows. Pre-registered outcomes: P2 confirmed
(T21 1/3 → 3/3); P1 falsified (widening does not end a loop); loop notice breaks the loop at 1/8 the
cost without correctness; P3 met with its caveat (prose: C7 matched full-history item-EM 0.156 = 0.156
at −59% peak, while making fewer evidence reads, 7.1 vs 8.1, and observing gold in fewer pages, 0.344
vs 0.406; at 64 item-questions this is a difference we could not detect, not an absence of loss);
probe falsified (wrong decision
point) and replaced by the divergence probe. Cheapest T31 completions on record (6,921 peak / 17,766
total, in 2 of 3 runs; `analysis/knob_sweep_20260915T062906Z.json`, `...062919Z.json`; the third run
`...062853Z.json` died on `watchdog_tokens` at 23,532 / 610,487) — PRE-LEAK-FIX corpus, so a cost
observation only: no percentage against full history, no procedure claim, and the knob has not been
re-run on T31C.
Report both branches as findings; no tuning after the fact.

## §9b The learned per-page hazard, and why we do not ship it — 600w — NEW, [BACKED]
The pre-registered attempt to learn D1, a per-page eviction hazard from model-free prefix features,
and its negative result. Dataset: 122 Codestral prompt-v2 episodes, 2,096 observation rows, 1,806
clean read_file rows, 1,115 pre-loop rows with 106 positives (base rate 0.0951). Registered endpoint,
pooled leave-one-task-out AUROC: 0.6504 against a 0.65 bar. It does not survive its own controls:
label-permutation null 0.5526 on the same metric; within-task diagnostic 0.6874 with its own null
0.4172; grouped-by-trajectory 0.7783 while the per-task base rate alone scores 0.8389 in sample;
cluster bootstrap p(AUROC >= 0.65) = 0.504; the unregistered L2 penalty moves it over 0.5845-0.6867
and flips K1 (fires at lam in {2,5,10}, not at {0.1,0.25,0.5,1}) while the optimiser-tolerance spread
is 7.5e-05; dump-verified episodes only 0.5759; the six label definitions span 0.5568-0.6543; 6 of 9
task folds carry a positive, 509 of 1,115 rows sit in folds with none, one task holds 73 of the 106
positives. Verdict: K1 UNRESOLVED and acted on as FIRED, P1-preloop NOT MET and not decidable on this
corpus, D1 collapses to C7 defaults; K1b does not fire (0.3111 against 0.95).
The honest sentence: a per-page eviction hazard learned from model-free features does not generalise
across tasks on our traces, and what looks like signal is between-task separation.
Also a method point worth its own paragraph: a pre-registered endpoint may not be renamed after the
data are seen, even for a better estimator.
Artifacts: `analysis/hazard_20260920T052000Z.json`, `analysis/HAZARD_FIT_20260920T052000Z.md`,
the dataset those artifacts name (`analysis/page_dataset_20260920T043612Z.json`),
`eval/page_dataset.py`, `eval/fit_hazard.py`, `analysis/PREREG_A_20260918.md`.
Housekeeping: `analysis/SESSION_LOG.md` names `page_dataset_20260920T034820Z.json` as the dataset for
this fit while the fit artifact names `..._20260920T043612Z.json`; resolve before citing.

## §10 Discussion & limitations — 500w — [CARRIED, extended]
n=3 per cell; A2; prose; T20 outside the model; total-token accounting caveat (per-step logging from
2026-09-15 04:40Z only); harness fixes stated as method notes. Add: one model for this round's live
work, so nothing is claimed to transfer; the oracle is not a policy result; the prompt-v2 boundary is
confirmatory only (no excluded run carries a prompt dump, so the check has no discriminative power,
and the dump-verified-only number must be printed beside any fit on that dataset); sklearn is blocked
on the machine, so the pre-registered GBDT arm was never fitted; every live cell of the 2026-09-20
round is not yet run.
Also record here the grounding audit's failed prediction (§10.4 of `paper/DRAFT_results.md`): we
expected accuracy to be maintained without grounding once compaction removed the page, and on our
Codestral slice it is not - across all Codestral conditions 34 answers were correct over 192 questions
and exactly 1 of them was ungrounded, so the accuracy column here is essentially all grounded-correct
(item-EM 0.156 / 0.219 / 0.156 against grounded-correct 0.156 / 0.203 / 0.156, extractive ceiling
0.375) [`analysis/ACON_GROUNDING_20260919T141339Z.md`,
`analysis/acon_grounding_20260919T141339Z.json`]. It is reported as a failed prediction, not dropped.

## §11 Conclusion — 200w — [CARRIED]
Repeat the claim. Future work: a learned chooser (now with a recorded negative result to start from);
a replay-probe per model as the sizing tool; the live cells listed below.

## Figures (from JSON only)
F1 peak vs N (Qwen oracle, horizon_slopes) — [CARRIED];
F2 Codestral core table bars (matrix seeds 0-2) — [CARRIED];
F3 T31 window paths (compact_events k_obs vs step) for undo-only / safe-narrow / loop-break — [CARRIED];
F4 divergence probe bars (act / loop / read-more vs window) — [CARRIED];
F5 replay: misses vs k, LRU/OPT/C4-rule — [CARRIED];
F6 NEW [BACKED]: hazard-fit control panel - pooled LOTO vs within-task vs permutation null vs
per-task-base-rate, with the lam sweep beside it (hazard_20260920T052000Z.json);
F7 NEW [BACKED]: oracle arm sweep bars for T32C and T23, labelled "task validity, oracle only"
(knob_sweep_20260920T052435Z.json);
F8 NEW [WAITING]: h(k) with Wilson intervals from the E1 pilot.

## Still waiting on live cells (none of these has been run)
1. The closed-book parametric floor on T30C/T31C/T31B/T30B/T32C/T22/T23 (68 task questions;
   `analysis/floor_dryrun_20260920T035202Z.json`).
2. The ACON F0 floor (the 100-item block of the same inventory).
3. The E1 hazard pilot (`analysis/hazard_probe_dryrun_20260919T141326Z.json`).
4. The T32C and T23 viability episodes, and predictions P13/P14
   (`analysis/batch_plan_viability_codestral_20260919.json`, Amendment 1).
Each is "not yet run" because the permission layer blocked live API calls on 2026-09-20. None of them
may be written up as a negative result.

## Must NOT write
Beating ACON on nq_multi_8 or AppWorld; prose recovered; controller stops loops; probe demo;
Codestral vs Qwen under one prompt; total-token columns before per-step logging.
Added 2026-09-20: any cross-model or transfer claim (this round's live work is one model, Codestral);
"first" without an explicit qualifier and a citation check; breakthrough language; an oracle result
stated as a policy result (the oracle is a deterministic local script with no model, so an oracle
number is task validity only); P1-preloop cited as met; a pooled hazard AUROC quoted without its
permutation null, its within-task diagnostic and the lam sweep; a verify pass counted without hop
coverage; any live cell of this round described as having failed rather than as not yet run.
