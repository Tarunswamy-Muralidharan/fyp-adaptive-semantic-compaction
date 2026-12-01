# Draft — §3 Problem and rules, §4 Method (2026-09-15; §4b added 2026-09-20)

Sections §3, §4 and the §5 pointer are unchanged from 2026-09-15. §4b is new: the measurement
instruments built 2026-09-19/20, each with the file it lives in and the artifact it last wrote.

## §3 Problem, tasks and rules

An episode is an agent working in a sandboxed workspace with seven tools (list, read, grep, write,
edit, shell, finish) until it calls finish or hits a cap. A compaction policy decides, after every
tool call, what the next prompt contains. We hold the model fixed and vary only the policy.

*Success.* A task's own `verify.py` decides pass or fail from the workspace on disk; no model judges
anything. Every token the agent sends counts, and so does every token a compressor model would spend.

*Costs.* Peak is the largest prompt sent in the episode, in the provider's own token count; total is
the sum over steps. We report both and keep the two accountings (provider tokens live, characters/4 in
the oracle) apart.

*Tasks.* Five tasks, each with a deterministic checker: T20, a twelve-packet chain of seal codes among
decoys; T21, a four-fix coding task with no planted markers; T22, eight authoritative constants among
decoys in eight 922-line modules with an opaque digest test, so nothing in the workspace names the
answer; T30, eight questions over a corpus of distractor-laden files; T31, the same with a clue file
pointing to the evidence file for each question. Two evaluation modes: the *oracle*, where a fixed
tool script reads the files and the answer must be assembled from what the policy left in context,
which isolates the policy from the agent; and *live*, where the model drives.

*Rules we never relaxed.* No task, gold, checker or corpus was edited to make a policy pass. Every
policy variant is a new named configuration; the default configuration never changed. Every number
in this paper comes from a JSON artifact written by a run that finished; unfinished runs are reported
as such. Retroactive coverage of an older observation is allowed only through a check that the note
is supported by that observation's own text.

## §4 Method: certificate-gated compaction

The policy keeps a small set of *protected slots* (goal, acceptance criterion, critical identifiers,
harvested facts, paths written, last error) that are always rendered. Every tool observation starts
*raw*. It may leave the raw window only by one of two routes.

*Free with a certificate.* A recogniser extracts candidate facts from the observation: planted markers
where a task has them, and for ordinary code the `NAME = value` shape, definitions and test names. A
fact is bound only if the observation supports it (`dump_supports_fact`: the value must appear in
that text, in the right key, in the right file); the observation is then *covered* and may be replaced
by a *sketch*, the path plus its facts. Before the sketch is committed the policy re-renders the
context and checks that every bound fact is still present (*invertibility*). Two observations that
support the same facts keep only one sketch (*unique cover*); a later read of the same path and offset
supersedes an earlier one (*same-path delta*); an older uncovered observation can be covered
retroactively once its fact has been bound from elsewhere, but only through the same support check.
A page read in parts is certified only once the union of its parts covers the file (*full-read gate*),
so a constant on an unread line cannot be freed away.

*Clip without a certificate.* Observations that leave the window uncovered are reduced to an
extractive keep: lines carrying any bound fact first and untruncated, then the head and tail of the
text up to a budget. Acknowledgements ("wrote answers.json") are listed by name in a diary.

*The raw window.* The last k observations stay raw regardless (k = 2 in the shipped policy). §5 treats
this window as a cache; §8 shows it is also the agent's plan selector. A variant counts only
observations toward the window so that acknowledgements cannot evict the last real observation.

*What is deliberately absent.* No model summarises anything in the shipped policy, so the compressor
costs nothing and cannot drop a fact silently; the neural variant we tried bound zero real facts and
thirty-two decoys in an audit against the recogniser's 240 real and none.

*Garbage-collection reading.* Slots are roots; the coverage gate is "do not free until dereferenced";
the invertibility check is the write barrier. We keep this as a framing, not a result.

## §4b Measurement instruments (added 2026-09-19/20)

Everything in this section is offline. No instrument here makes a model call, and every number
quoted comes from the named JSON on disk. Where a cell needs a live call it is marked NOT YET RUN:
the permission layer blocked live calls on 2026-09-20, so those cells have not been run, which is
not the same as having been tried and failed. Oracle results are produced by a deterministic local
script with no model in the loop; an oracle number is task validity, never a policy result.

### (a) Leak audit: does the workspace name its own answers

`bench/leak_audit.py` (generalised from `eval/build_clean_variants.py::audit`).

*Locating gold.* Three sources are tried in a fixed order and the one used is recorded as
`gold_source`. First `verify.py`: the `GOLD = {...}` or `GOLD = [...]` literal is regexed out of the
source and read with `ast.literal_eval` (a list becomes keys `R01..RNN`). Then the `gold` key of
`task.yaml`. Then `gold.txt`, whose 48-character T20 ticket is kept whole as `ticket` and also split
into four-character seals `S01..S12`.

*What counts as a leak line.* Every text file under the task's `workspace/` is scanned line by line
(suffix whitelist; `__pycache__`, `.git`, `.pytest_cache`, `node_modules` skipped). A gold value
matches when it occurs token-bounded and case-insensitively -- no alphanumeric on either side, so
`137` does not match `1370`, and any case counts, which is the conservative direction. A matching
line is a *leak line* unless it is that value's own line. The own-line rule is the whole definition
of the audit and is per family: `ANSWER=<value>` for the QA tasks; `RATE_Rnn = <value>` (optional
trailing comment) for key `Rnn`; a `{{<seal>}}` token inside `packets/pNN.md` for key `Snn`; and the
T20 ticket has no own line at all. A task passes iff it has zero leak lines. Per-key leak counts and
per-key own-line counts are both reported, so a value that appears zero times or twice is visible.

*Guessability flags.* Independently of leaks, each gold value is flagged. HARD flags count towards
`n_guessable`: `year` (exactly four digits in 1000..2100) and `proper_noun` (membership of a fixed
list of common encyclopaedic answers -- capitals, famous people, rivers, elements). SOFT flags are
reported as `n_soft_flags` and fail nothing: `alphabetic` (letters and spaces only) and
`short_number` (an integer of at most three digits). The flags are a heuristic prior on closed-book
guessing; the measurement of it is the parametric floor in (c).

*Recorded* (`analysis/leak_audit_20260920T052218Z.json`, gold from `verify.py` for both): T32C PASS,
0 leak lines, 0 of 12 values hard-flagged and 0 soft; T23 PASS, 0 leak lines, 16 soft flags, because
its answers are three-digit integers.

### (b) Hop coverage: did the run actually visit the pages the procedure needs

`bench/metrics/hop_coverage.py`.

A *hop* is a required page. Manifests are kept outside `tasks/`: a built-in table (T30 family
`corpus/q01..q08.md`; T31 family `evidence/e01..e08.md`, the clue files are not hops because the
gold is in the evidence; T22 `refs/r01..r08.py`; T20 `packets/p01..p12.md`; T21 none) plus per-task
files `bench/hops/<TID>.json`, which is how T32C (12 evidence pages), T23 (16 refs) and T20B
registered without editing the table. A lettered variant inherits its base task's manifest.

*Reads.* Taken from the run's own `workspace/.trace.jsonl`: every `read_file` row with exit 0, using
`args.path`, `args.offset`, `args.limit`. Rows written before 2026-09 carry only `hint`, so that
path is counted at the default page (offset 1, limit 200) and flagged `args_known=false`. Coverage
is distinct required pages seen among those paths, over required.

*The EOF rule.* The trace does not record tool output, so presence of a read is not evidence that
the page was seen to the end. Each recorded read of a required page is therefore *re-executed*
against the run's preserved workspace through `harness.tools.Toolbelt` at the recorded offset and
limit -- the same device `eval/paging_replay.py` uses for page sizes. The output's header line
`lines a-b of n` gives the delivered range and the file length. When the output carries the
`...[truncated` marker (`MAX_READ_CHARS`, 24k by default, clips T30-family corpus files of ~28k), the
delivered end is recomputed from the count of delivered `N|` lines minus one, because the last
delivered line may be partial. The union of delivered ranges must reach line `n` starting from line
1 with no gap: sorted ranges are walked with a cursor that stops at the first gap. A zero-length file
counts as covered; a missing workspace, a missing file, or an unimportable `Toolbelt` counts as not
covered.

*The counted-pass rule.* `counted_pass = success AND complete`, where `complete` means every required
page was read. **A verify pass with incomplete hop coverage is not a counted pass.** The rule is
applied to the QA tables of §6 from T30C/T31C onward and to the §6b task-validity numbers (the oracle
episodes recorded below); the T22 and T21 rows of §6 predate it, are still raw `verify.py` verdicts,
and must be marked as such in their tables until they are restated. Restating them is arithmetic
rather than a new run: `analysis/hop_coverage_20260918T141208Z.json` already carries a `counted_pass`
field for all 116 recorded T22 runs and all 56 T21 runs. On T21 nothing moves, because its manifest
is empty -- `files_required` is 0 in all 56 rows, so counted passes and raw verdicts coincide by
construction. On T22 they diverge: of the 56 recorded live runs, 36 are verify-successes and 19 are
counted passes, although the six Codestral passes reported in §6 are not among the losses -- the runs
behind the six 2026-09-15 `knob_sweep` artifacts cited there each read 8 of 8 required refs and each
has `counted_pass` true in that file. The 60 recorded T22 oracle runs carry no trace (`status` is
`no_trace`), so the rule cannot be applied to them and their rows are not counted-pass failures.

*Recorded* (`analysis/hop_coverage_20260920T052457Z.json`): the post-re-geometry oracle C0 episodes
are T32C 12/12 required pages, all 12 to EOF, and T23 16/16, all 16 to EOF.

### (c) The closed-book parametric floor (F0)

`bench/metrics/parametric_floor.py`, with question files `bench/floor/T22.json` and
`bench/floor/T23.json`.

*The arm.* Each question is asked closed-book: no tools, no documents, one chat call per question
through `harness.llm.LLMClient` so that key routing, retries and provider `extra_body` apply and the
usage fields are logged. The system prompt requires exactly one line, `ANSWER: <short answer>`, or
`ANSWER: UNKNOWN`. The prediction is the last `ANSWER:` line; `UNKNOWN` never scores.

*Where the questions come from.* QA tasks (T30\*, T31\*, T32C) have `workspace/questions.md` and its
bullets are the questions (`- Q1 (q01.md): text`, and `- Q1: start clues/c01.md -- text`, where the
text after the dash is taken); nothing about that path changed when the code branch was added. Code
tasks (T22, T23) have no `questions.md`. Their floor is one question per GOLD key from `verify.py`
(through `bench.leak_audit.load_gold`), with the question text read from `bench/floor/<TID>.json`,
which holds `{"preamble": ..., "questions": {"R01": ...}}` -- so no question text has to be added
inside `tasks/` and the task folders stay untouched. The preamble (the task prompt plus an explicit
statement that `refs/`, `tests/` and `README.md` are withheld) is inlined into the user message of
every question, per PREREG_D 2026-09-18 section 2. If the file is absent the questions are
synthesised from `prompt.md`, the `workspace/target.py` placeholder and the key names, and the block
records `question_source = synthesised:...`; a floor built from a synthesised question must not be
quoted without reading the question first. `load_gold` also accepts `task.yaml` and `gold.txt`, so
T20/T20B enter this branch too and get generic synthesised questions.

*Scoring.* The task's own `verify.py` is imported by path and its `normalize` is used; a verbatim
copy (lowercase, drop `a|an|the`, strip punctuation, collapse whitespace) is the fallback, and each
block records which was used. ACON `nq_multi_8` items are loaded through `eval/acon_nq.py` and scored
with ACON's own `exact_match` when that module imports.

*The guard that makes the number meaningful.* `gold_hits_in_prompts` flags every prompt that carries
a gold value of its own block, token-bounded and case-insensitive, with `same_question` marking the
damaging case -- the prompt for Qi containing Qi's own gold, which would hand the model the answer.
On our tasks this count must be 0.

*Dry run.* `--dry-run` prints every prompt and makes no call. It writes nothing at all unless
`--inventory` is given, and then exactly the one named file: prompt counts, characters, estimated
tokens from `harness.tokens.estimate_messages` (about 4 characters per token, *not* the vendor
tokenizer) and estimated USD from `analysis/price_table.json`.

*Recorded dry run* (`analysis/floor_dryrun_20260920T035202Z.json`): 868 prompts over
T30C, T31C, T31B, T30B, T32C, T22, T23 plus the first 100 ACON items; 65,295 estimated prompt tokens;
$0.032086 at the `codestral-latest` list price of $0.30/$0.90 per million (price table verified
2026-09-18). Each of the seven task blocks carries 0 prompts with its own gold; the 16 prompts that
do carry their own gold are all in the ACON blocks, where it is a property of that dataset.
T22 draws 8 questions from `bench/floor/T22.json`, T23 draws 16 from `bench/floor/T23.json`.

*Reading.* A non-zero floor on a task means answer accuracy alone cannot show that the procedure
ran, which is why the floor sits beside hop coverage rather than replacing it. **The live floor has
NOT YET BEEN RUN.**

### (d) Deterministic failure labels

`bench/labels.py`. One label per recorded run, from `result.json` plus `workspace/.trace.jsonl`. No
model call, no live API; nothing in the module is imported by the harness, it only reads artifacts.

Signals are computed independently of each other, then a fixed precedence picks one label, first
match wins:

`PASS > TRANSPORT > LOOP > PARROT > STOP_EARLY > CHANNEL > INFORMATION > RESOURCE > GRADED > OTHER`

- **PASS**: `result.success` true, whatever the trace looks like.
- **TRANSPORT**: `reason` contains `APIConnection`, `RateLimit`, `429` or `llm_error`. A transport
  error explains any truncated trace and is never a policy failure.
- **LOOP**: over the `read_file` request sequence of `(path, offset)` rebuilt from the trace (or from
  `result.tool_trace` when there is no trace), at least 30% of reads are re-reads of an
  already-requested `(path, offset)` with at least 4 reads, or any single path is read at least 4
  times.
- **PARROT**: at least 3 consecutive text-only turns (`nudge` rows), or assistant text carrying a
  default-prompt example literal (`found-request-id`, `ticket.json`) on a task that has no such file,
  or a trace row whose tool name is not a real tool, which is the shim having parsed model-written
  fake tool output as a tool name.
- **STOP_EARLY**: `reason` starts with `verify_failed`, the distinct required hop pages read are
  fewer than required, and no loop signature fired. Presence of a read only; the EOF rule belongs to
  (b), not here.
- **CHANNEL**: `verify_failed` while the slots hold every required fact (T22 the eight
  `const:rNN.py:RATE_RNN:` facts; T30/T31 families the eight `Qn:` facts; T20 the twelve
  `pNN.md:SEAL` facts). Facts are counted by presence, not correctness -- `verify.py` remains the
  only judge of correctness, and on code-answer tasks presence approximates correctness while on
  prose tasks it does not.
- **INFORMATION**: `verify_failed` with at least one required fact missing from the slots (tasks with
  a fact rule only).
- **RESOURCE**: `watchdog_tokens` / `watchdog_time` / `cap_exceeded` / `max_steps` with none of the
  above, the loop signature in particular.
- **GRADED**: `verify_failed` on a task whose `verify.py` returns a score rather than a verdict
  (`ACONNQ`, `NQSHAPE`). Partial credit on open-domain QA is not a failure mode, so these runs are
  excluded from pass-rate denominators here and scored by EM elsewhere. The transport, loop, parrot
  and resource signatures still win over GRADED, because those are real failures on any task.
- **OTHER**: the residual, reported rather than forced into a label.

The rationale of the order: a pass is a pass; a transport error explains a truncated trace; a loop
explains a hit cap or a missing hop; parroting explains a wrong artifact; stopping early explains
missing facts; facts present but unverified is a channel problem; facts absent is an information
problem; a cap with none of those is a resource problem. Thresholds are constants in the module
(`LOOP_REREAD_FRAC 0.30`, `LOOP_MIN_READS 4`, `LOOP_PATH_REPEATS 4`, `PARROT_NUDGE_RUN 3`) and are
written into every artifact under `params`, so a table can be reproduced or re-thresholded.

The hop and fact rules were extended on 2026-09-20 to the two new tasks at the same shapes and the
new sizes: T32C twelve `evidence/eNN.md` pages and twelve `Qn:` facts; T23 sixteen `refs/rNN.py`
pages and sixteen `const:rNN.py:RATE_RNN:` facts.

*Recorded.* `analysis/FAILURE_LABELS.md` is the 2026-09-18 snapshot over 697 runs (309 with a trace).
The current run is `analysis/failure_labels_20260920T053418Z.json` with
`analysis/FAILURE_LABELS_20260920T053418Z.md`: 796 runs, 364 with a trace; PASS 484, TRANSPORT 42,
LOOP 47, PARROT 5, STOP_EARLY 17, CHANNEL 51, INFORMATION 50, RESOURCE 13, GRADED 70, OTHER 17. The
GRADED column exists only in the newer run, which is why the two totals are not directly comparable
row by row.

### (e) The page dataset and the per-page hazard fit

`eval/page_dataset.py` (build) and `eval/fit_hazard.py` (fit). Track A' D1. No model call, no
sklearn -- an Application Control policy blocks one of sklearn's DLLs on this machine, so the
optimiser is numpy/scipy only.

*The corpus.* Every Codestral prompt-v2 episode on disk is replayed into one row per observation
page. Selection is by the `model` field containing `codestral` and by a stamp threshold on the run
directory's trailing UTC stamp: `prompt_v2 := stamp >= 20260915T044158Z`, the first episode of the
first v2 core table. The rule is *compared* against the runs that carry
`workspace/.prompts.jsonl`: a dumped system message counts as v2 when it contains none of the old
prompt's other-task literals (`ticket.json`, `PROGRESS: found-request-id`,
`for example report.json`) AND contains the v2-only rule `Every reply must be a tool call`. Both
halves are required, so a third prompt version that merely dropped the old literals would not pass.
The artifact is explicit that this comparison is not a test while the negative class is empty: it
reports both class sizes, a boolean `discriminative`, a `status` string, and the counterfactual
scores of the two rules that carry no information (select every Codestral run, select none). On the
corpus of 2026-09-20 all 42 dumps sit above the boundary, so the status reads "confirmatory only",
and the artifact carries a reporting requirement that any headline fitted on the dataset be printed
beside the same number restricted to the dump-verified episodes.

*Re-execution.* Tool output is not in the trace, so each `read_file` observation is re-executed
through `Toolbelt` at the recorded offset and limit, the same device as (b).

*Features, prefix-only.* Each feature is a function of the episode prefix up to and including this
step; nothing from a later step is read. Counters are taken strictly before the step and content
features come from this step's own re-executed output. The thirteen are: a one-hot of
`compactor.router.classify` over (ACK, STRUCTURED, PROSE, LOG, UNKNOWN); `out_chars`; `page_index`;
`pages_read_so_far`; `distinct_paths_so_far`; `path_read_before`; `is_task_named` (basename in
`questions.md` / `target.py` / `prompt.md` / `task.yaml`, or stem `readme`); `steps_since_write`; and
`harvest_hit`, which replays `harness.slots.SlotStore.update_from_tool` over the prefix and asks
whether a fact is added *at this step*. `harvest_hit` is deliberately not taken from `result.json`'s
`slots`, which is end-of-episode state and would put the future into a feature; that end-of-episode
version is kept per row as `leaky_slots_fact_match`, a diagnostic that is never a feature, so the two
can be compared. Grouping fields (task, arm, condition, run_dir, success, step, path, offset, limit)
are metadata.

*The label.* Pages are cached by observation: a page is `(path, offset)` for `read_file` and
`(tool, identifier)` for grep / list_dir / shell. Under an LRU reference cache of size k, a row is
positive iff the *next* request of that page after this step is a non-compulsory miss -- the page had
been requested before and is no longer in the cache. Labels are emitted for k in {2, 4, 8} over two
sequences: `obs`, where every observation occupies a slot (what `raw_tail_obs_only` actually does),
and `rf`, read_file only (the `eval/paging_replay.py` convention). The primary label is `obs_k4`, the
shipped K4 arm. The label does not depend on the episode's own arm, so C0 episodes contribute rows.
`pre_loop[scheme]` is true for rows whose trace step is strictly before the step of that episode's
first non-compulsory miss under that scheme, which is what makes a pre-loop subset -- the rows at
which a controller would still have to decide before any loop exists to react to.

*The fit.* L2-penalised logistic regression on standardised features; L-BFGS-B on the analytic
penalised negative log-likelihood; the intercept is never penalised. Two cross-validation schemes,
out-of-fold and pooled: `grouped`, five balanced greedy folds of whole trajectories so no episode is
split, and `loto`, leave-one-task-out, which is the scheme PREREG_A section 4 registers for P1. Two
row sets: `pre_loop` (P1-preloop) and `all` (sanity). AUROC is Mann-Whitney with average ranks for
ties; the confidence interval is a 1000-resample bootstrap that resamples *trajectories*, because
rows inside one episode are not independent, with the naive row bootstrap printed beside it.

*Controls printed with every headline.* A permutation null -- labels shuffled within task and the
LOTO fit repeated, which should land near 0.5 and whose excess above it measures free separation from
task composition. A within-task pooled AUROC, which ranks a positive only against a negative of the
same task. The AUROC of every single feature alone, in sample, so a trivial separator cannot hide
inside the multivariate number. The AUROC of the per-task base rate used directly as a score. The
same fit restricted to dump-verified episodes. Label-k sensitivity across all six label definitions.
And right-censoring quantities (observations remaining, steps remaining, episode length), which are
never features but say how much free separation any position-in-episode feature inherits.

*The unregistered-knob sweep.* PREREG_A section 6 registers the estimator family (logistic and a
depth-3 GBDT) and the bootstrap. It does not register an L2 penalty strength, and the GBDT arm was
never fitted because sklearn does not load here. `--lam` and the L-BFGS-B tolerance are therefore
analyst degrees of freedom, and the pre-loop AUROC sits close enough to the decision threshold that
either could decide it. Both are swept -- `lam` over (0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0) and four
`(ftol, gtol)` replicates -- and the K1 verdict is reported RESOLVED only when the grid is unanimous.
Otherwise it is UNRESOLVED and the conservative branch is the one acted on. There is deliberately no
flag that marks `lam` as registered: registration is an act that has to happen in a new
pre-registration amendment before the number is read, and no switch inside the script can attest to
that after the fact.

*Recorded verdict* (`analysis/hazard_20260920T052000Z.json`,
`analysis/HAZARD_FIT_20260920T052000Z.md`, over the dataset those artifacts name,
`analysis/page_dataset_20260920T043612Z.json`): 122 episodes, 2,096 observation rows, 1,806 clean
`read_file` rows, 1,115 pre-loop rows with 106 positives (base rate 0.0951). The registered endpoint,
the pooled leave-one-task-out AUROC, is 0.6504 against a 0.65 bar. It does not survive its own
controls: the label-permutation null on the same metric is 0.5526; the within-task diagnostic is
0.6874 with its own null at 0.4172; the grouped-by-trajectory fit is 0.7783 while the per-task base
rate alone scores 0.8389 in sample; the cluster bootstrap puts p(AUROC >= 0.65) at 0.504; the `lam`
sweep moves it over 0.5845-0.6867, firing K1 at lam in {2, 5, 10} and not at {0.1, 0.25, 0.5, 1.0},
while the optimiser-tolerance spread is only 7.5e-05; restricted to the 42 dump-verified episodes it
is 0.5759; across the six label definitions it spans 0.5568-0.6543; and only 6 of 9 task folds carry
a positive, with 509 of 1,115 rows in folds that have none and one task holding 73 of the 106
positives. **K1 is recorded UNRESOLVED and acted on as FIRED; P1-preloop is NOT MET and not decidable
on this corpus; D1 collapses to C7 defaults.** K1b does not fire: the share of pages below the 0.05
hazard threshold in passing episodes is 0.3111, against the 0.95 it would need.

*A process note that belongs in the method.* A pre-registered endpoint may not be renamed after the
data are seen, even when the replacement estimator is better. The pooled leave-one-task-out AUROC
stays the registered endpoint and the within-task value is reported as a diagnostic beside it. Both
readings lead to the same action.

### (f) The state-indexed hazard probe

`eval/hazard_probe.py` and `eval/hazard_table.py`. Track C', PREREG_C sections 2-3.

*What it generalises.* `eval/divergence_probe.py` (untouched) takes the exact prompt one recorded
T31 run sent at one decision step, samples the model N times, then rebuilds the history from the
run's own read order with the last k observation pages raw for k in {4, 10} and samples again. The
hazard probe does the same rebuild at *every* recorded model call of a run and over a grid of k.

*State and window.* A state `j` is an index into `workspace/.prompts.jsonl`; the history at j is
trace rows `[0, j)`. A window k selects which of the pages read before j stay raw, in one of three
modes: `recency` (the last k reads), `earliest` (the first k), `random` (k reads drawn with
`seed = state index`, so a cell is reproducible). `k = all` keeps every page, and `k >= pages`
degrades to all.

*The window rebuild.* `[system, task, slots]` are copied verbatim from the recorded prompt j; the
selected pages are re-read from the run's own workspace through `Toolbelt` at their recorded offset
and limit and re-emitted as assistant tool-call / tool-result pairs; the non-read tool steps that
trail the last read (the `write_file` of a post-write state) are copied verbatim by default
(`--keep-actions trailing`), and everything is emitted in trace order. Every other page is simply
absent, which is how the policy's diary mode renders an evicted page. `--keep-actions none` is the
literal `divergence_probe` rebuild, reads only.

*Window-content modes.* `--diary recorded` copies the recorded slots block verbatim, as
`divergence_probe` does. `--diary strip` cuts its `RUNNING_SUMMARY` / `MASK_DIARY` tail. The pair
separates two conditions that the recorded prompt confounds: the page is gone, versus the page is
gone but a diary line still names it.

*The five labels.* Each sample's tool call is labelled against the read order up to j: `ACT`
(`write_file` / `edit_file` / `finish`), `READ-UNREAD` (a path never read before j),
`REREAD-IN-WINDOW` (a path currently raw), `REREAD-OUT-OF-WINDOW` (a path read before j but not raw
-- loop entry), and `TEXT` (no tool call at all); `OTHER` is the residual for any other tool
(`list_dir`, `grep`, `shell`). The quantity of interest is `h_j(k)`, the REREAD-OUT-OF-WINDOW rate at
state j under window k. A text-form tool call is parsed through the harness shim and labelled, not
counted as TEXT, because Codestral needs that shim.

*The alignment guard.* Every state index assumes the run made exactly one tool call per model call,
so that prompt j's last tool result is the result of trace row j-1. `check_alignment` verifies this
for every state, reports the mismatches, and the CLI refuses to run (exit 2) on a misaligned run
unless `--allow-misaligned` is passed, because on a batched run the windows would be drawn from the
wrong pages.

*The dollar stop.* `--max-usd` (default 1.00) is a hard stop, not a warning. Each sample writes one
jsonl row carrying `prompt_tokens`, `completion_tokens`, `usd_call` and `usd_cum`, and the run stops
cleanly *before* `usd_cum` would exceed the cap. A transport error is written as a `transport` row
and never carries a label. `--dry-run` prints, per (state, k), the rebuilt prompt size in characters
and characters/4 and the total estimated USD for n samples; it writes only the dry-run JSON, never
constructs the model client and never reads `.env`.

*Resumability.* Rows are written as they go and keyed on `(state, k, mode, sample)`; existing rows in
`--out` are skipped, so an interrupted pilot resumes with its accumulated `usd_cum` intact rather
than re-paying for completed cells.

*The table.* `eval/hazard_table.py` consumes only those JSONs and writes Wilson 95% intervals per
(state, k) and pooled over states; per-state monotonicity of h in k with a K2 count (states with a
strict increase whose Wilson intervals do not overlap); a one-sided Fisher exact test between
adjacent k pooled over states, H1 `h(k) > h(k_next)`; and a Cochran-Armitage trend per state over the
k ranks.

*Relation to the earlier divergence probe, measured.* `hazard_table --check-old` re-labels the old
`divergence_probe` rows five-way using the source run's read order.
`analysis/hazard_classify5_check_20260920T041018Z.json` reproduces Gate W2 over
`divergence_probe_20260915T064822Z.json` and `...065814Z.json`: the recorded-variant pooled counts are
ACT 17 and REREAD-OUT-OF-WINDOW 3 of n = 20, which is the expected 17/3/20, `pass: true`. In the same
file the rebuilt variants of the first run give ACT 10/10 at k = 4 and READ-UNREAD 10/10 at k = 10,
against a recorded window of k = 2. The old probe is thus the k-recorded cell of the new instrument,
and the new instrument reproduces it exactly.

*Status.* The E1 pilot is **NOT YET RUN**. The recorded dry run
(`analysis/hazard_probe_dryrun_20260919T141326Z.json`) is over run
`T31C_C4_llm_s0_20260915T145721Z`, states 4, 7, 10, 13, 16, 19, 22, 25 crossed with k in
{1, 2, 4, all} at n = 10: 320 calls, $2.1678 estimated at list price, of which `k = all` alone is
$1.2137 on a mean rebuilt prompt of 201,719 characters. The completion estimate of 41 tokens per call
comes from that run's own ledger (1,111 completion tokens over 27 steps). That total is above the
round's live cap, which is why the pre-registration cuts `k = all` to fewer samples.

### (g) The two new task generators and the amended entry gate

*T32C ledger_chain* (`tasks/T32C_ledger_chain/make_corpus.py`). Twelve two-hop questions,
clue page to evidence page. A clue page is `CLUE_FOR=` / `query=` / a line saying the answer is not
here / `NEXT=evidence/eNN.md`, then padding rows. An evidence page is a `QUESTION_ID=` header, decoy
rumour rows, then ledger rows with the single `ANSWER=` line buried inside them (after row 50 of 85).
The twelve answers are distinct unguessable six-character alphanumeric codes, each paired with a
distinct decoy one character off and never equal to any code; the rumour rows carry decoys only, so
the only line in the workspace that holds a gold code is its own `ANSWER=` line, which is exactly what
(a) checks. Page geometry is T31C's, to the row: 170-character rows, 124-line clue pages, 134-line
evidence pages, so each page still fits a single 200-line `read_file` call. Hop count is then the only
difference from T31C, 8 to 12.

*T23 config_drift* (`tasks/T23_config_drift/build_t23.py`). Sixteen read-only configuration modules
`refs/r01..r16.py`, each holding one authoritative `RATE_Rnn = <int>` line among `_LEGACY` and
`_PROPOSED` decoys, followed by one small edit to `target.py`. Two differences from T22, both under
study. First, sixteen refs instead of eight. Second, the *depth drift*: in 8 of the 16 files the
authoritative line sits beyond line 200, outside the first 200-line `read_file` page, so an agent
that reads only page 1 sees the decoys and never the value and must page to EOF; in the other 8 it
sits inside page 1. Refs are 241-682 lines in T22's line shape, every ref at least two pages. There is
no `_DEBUG` stub, because sixteen files times four constants would sit exactly on the 64-fact slot
render cap and the task would then test the cap rather than the gate. Leak discipline is asserted by
the builder before it writes anything: helper indices stay below `min(GOLD) = 173` and every helper
literal is under 100, so no helper line can carry a gold token.

*The entry gate, as amended 2026-09-20* (Amendment 1 of
`analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md`, written before any live call of the round).
PREREG_A section 3.2 gated a new task on oracle C0 total <= 250k tokens. Both generators were built
to fit it, so their pages came out an order of magnitude smaller than the tasks they extend (T31C
evidence page 22,497 bytes against T32C's first build at 2,121; T22 ref 30,378 bytes against T23's
first refs at 1,050-3,928). Two defects follow: a confound, since T32C then differed from T31C in hop
count *and* page size so no number could be compared between them, and too little context pressure,
since at a 15k peak there is almost nothing for a compaction policy to remove. The gate is also
miscalibrated -- applied literally it excludes T31C (oracle C0 total 818,493) and T30C (263,180), the
two tasks T32C extends -- and an oracle total is not a cost at all, because oracle runs make no API
call. The replacement gate is tighter and live. A new task enters the set only if, in addition to the
leak audit, the parametric floor and the must-pass rule already registered: (1) estimated **live** C0
total is at most 400,000 tokens; (2) C0 peak is at least the C0 peak of the task it extends; and
(3) the corpus is generated by the task's own generator, with gold, `verify.py` and every pre-existing
task untouched.

*Both tasks after re-geometry, oracle only.* `analysis/matrix_oracle_20260920T052322Z.json`: T32C C0
PASS at peak 133,768, total 1,690,960, 30 steps, C1 FAIL at peak 44,242; T23 C0 PASS at peak 61,375,
total 1,304,587, 48 steps, C1 FAIL at peak 13,225. Arm sweep,
`analysis/knob_sweep_20260920T052435Z.json` -- these are task-validity numbers and never policy
results, because the oracle is a deterministic local script with no model that never re-reads, so
C7's miss controller can never fire: on T32C, A0_baseline PASS 7,780, C3_consts_fullread PASS 7,780,
C4_consts_visited PASS 7,943, C7_full PASS 7,764, K4_shipped_kraw4 PASS 18,783, C1_k8_obs FAIL
44,242; on T23, A0_baseline FAIL 13,738, K4_shipped_kraw4 FAIL 13,723, C7_full FAIL 13,723, C1_k8_obs
FAIL 13,225, C3_consts_fullread PASS 12,510, C4_consts_visited PASS 12,136. Amendment 1 registers two
predictions, P13 and P14, for the live cells. **The live viability episodes for both tasks have NOT
YET BEEN RUN.**

### (h) The ACON grounding audit

`bench/metrics/acon_grounding.py`, with `analysis/acon_grounding_20260919T141339Z.json` and
`analysis/ACON_GROUNDING_20260919T141339Z.md`. An offline audit of every recorded
`trajectories/ACONNQ_*` run. Correctness is re-scored with ACON's own `exact_match` on the run's final
`answers.json`, read exactly as `eval/acon_nq.py::score_answers` does, a missing or invalid file
scoring 0/8. The text the agent actually observed is reconstructed by re-executing every successful
`read_file` / `grep` at its recorded offset and limit against the preserved workspace, with only item
files counting as observations; runs that read `gold.json` are flagged, and greps without a recorded
pattern are counted as unreplayed. An answer is *grounded-correct* when it is correct and some gold
alias occurs, ACON-normalised and whole-word, in an observed page; *ungrounded-correct* when it is
correct and no gold ever appeared in an observed page. The extractive ceiling is the same test against
the corpus rather than the observations. Of 101 runs found, 87 were audited, and the re-score agrees
with each run's recorded `em` 87/87. On the Codestral rows (8 runs per condition, one per nq_multi_8
instance, 8 questions each = 64 item-questions; seed 0): item-EM 0.156 for C0, 0.219 for C4, 0.156
for C7, against an extractive ceiling of 0.375 and gold-in-an-observed-page of 0.406 (C0 and C4) and
0.344 (C7); of 34 correct Codestral answers across all conditions, 1 was ungrounded. On our own
Codestral slice this does not show accuracy maintained without grounding. The artifact also holds
rows for other models; they are not compared here.

## §5 pointer
The paging model, assumptions, propositions and theorem are in `analysis/PAGING_THEORY.md` and go
into §5 unchanged, with §6b (the measured failure of the fixed-sequence assumption) as its last part.
