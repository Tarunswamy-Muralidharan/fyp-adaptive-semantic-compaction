# PREREG_FREECHECKS_20261021: three model-free checks

Written 2026-10-21, after the code below was written and before any of the runs below. No model is
called in any of them; they cost $0. **Not committed:** the project has no git repository. The record
is this file, the SHA-256 values quoted in it, and the result artifacts, each of which is written
after this file and names it.

Why: the formal guarantee section of the journal draft (`paper/journal/main.tex`, sec:guarantee)
found that the shipped substring check cannot refuse a page credited with 16 or fewer facts, argued
that a corrected check would have made the same frees, and left two questions open: whether the
attribution rule, rather than the task format, is what keeps decoys out of the notes, and whether the
page-bounded statement parser holds up on code it was not written against.

## A. The corrected certificate

**Change.** `adaptive.certify_notes_only` (`compactor/policies.py`, `_apply_sketch` and
`_apply_redundant_stub`): check every credited value against the rendered notes alone. Default off.
`tests/test_certify_notes_only.py` (6 tests) pins the difference; the suite has 287 passing tests.
Arms in `eval/knob_sweep.py`: `N1_notes_check` = `A0_baseline` + flag; `N2_consts_vis_notes` =
`C4_consts_visited` + flag.

**A0. Off is inert.** `python -m eval.knob_sweep T20,T21,T22,T30,T31 oracle A0_baseline` gives peaks
13,668 / 7,347 / 29,019 / 10,292 / 10,125, and T24 under `C4_consts_visited` gives peak 20,891 and total
306,245. *Kill:* any difference voids part A.

**A1. Replay of the recorded episodes** (`eval/replay_recorded.py`), the six C4 head-to-head episodes
of `demo/compare.py` (RUNS with RETRIES). *Fidelity:* with the flag off, every rebuilt prompt equals
the recorded prompt (`.prompts.jsonl`), and the compaction events and the notes equal `result.json`.
An episode that fails fidelity is reported and no A1 or B result is drawn from it. *Prediction*
(the argument of sec:guarantee): with the flag on, every prompt and every compaction event is
identical to the recorded ones, in all six episodes. *Kill:* any difference in a faithful episode
withdraws the sentence "these episodes are also episodes of the policy with the check corrected".

**A2. Scripted runs, flag off against on**, reporting for each pair whether success, peak, total,
steps and compaction events are identical: `A0_baseline` against `N1_notes_check` on T20, T21, T22,
T30, T31, T30C, T31C; `C4_consts_visited` against `N2_consts_vis_notes` on T22, T23, T24.
*Prediction:* identical on T30C and T31C. No prediction for the other tasks, where pages can carry many
constants; every difference is reported as found.

## B. Does the attribution keep decoys out?

**Variant.** `UnattributedSlots` (`eval/replay_recorded.py`): the write path's `Qk=value` rule, which
has no attribution (`harness/slots.py`, `_harvest_qa_answers`), applied to every observation instead
of only to files the agent writes. Everything else is the shipped harvester. Notes only: no policy and
no model, over the recorded observations of the same six episodes.

**Metric.** A *decoy note* is a fact whose key is a question Qn and whose value contains Qn's decoy
code (`DECOY` in the task's `make_corpus.py`). Reported per episode: decoy notes at the end, the most
at any step, at each write to `answers.json`, the questions ever decoyed, and their overlap with the
questions the agent left blank.

**Predictions,** derived from the corpus generators before running:
- **B1.** T30C: 0 decoy notes in all three episodes. Its decoy lines ("Distractor mention of Q2
  candidate PV2Q9X") have no `Qk=` form.
- **B2.** T31C: at least one decoy note in each of the three episodes. Each reads an evidence page,
  whose rumour lines have the form `Q2=PV2Q9X`.
- **B3.** T31C seed 1, the failed episode: at the end, a decoy note for each of the six questions it
  left blank.

**What B does not measure:** what the agent would have answered with those notes. That needs the
model, and no model is called.

## C. Held-out test of the statement parser

This is H1 of the registration sketch in `analysis/JEV_FIT_20260924.md` §7, run as written there.

- **Corpus rule.** Every top-level `.py` file of the standard library of the interpreter running the
  test: Python 3.14.6, `C:\Users\tmswa\scoop\apps\python\current\Lib`, sorted by name. That is 153
  files, frozen in `analysis/heldout_corpus_manifest_20261021.json` (written 20261021T093441Z,
  manifest SHA-256 `7399ddddaee70cd435c71d6f119af60b177e9e1e41ed027bb99242d59e40719e`). The files are
  unmodified, written by nobody on this project, and not in T24. They were not consulted when
  `page_stmt` was written; it was written against T24 on 2026-09-24.
- **Exclusions.** Only files the whole-file parser cannot parse, each one listed.
- **Code.** `page_stmt` and the measuring code in `eval/extractor_probe.py` (`measure`, `summarise`,
  `file_ast`, `regex`, `norm`, `is_const`, `HEAD`) and `CONST_RE`, SHA-256
  `4df7268e260a177bdd6b406b575af1a911d016b4aec8653d14d83e69609e6474`. `eval/extractor_heldout.py`
  refuses to run if the code or any corpus file differs. The refactor that exposed `measure()`
  reproduced the T24 artifact exactly (`analysis/extractor_probe_20261021T093254Z.json` against
  `…20260924T034642Z.json`: same summary, same rows).
- **Ground truth and statuses.** Exactly as `eval/extractor_probe.py`: module-level upper-case names
  of at least three characters, the whole-file value source, 200-line pages, and the statuses whole /
  cut_by_page_edge / missed / wrong.
- **H1 prediction.** `page_stmt` binds at least 90% of the constants whole, with 0 wrong values;
  `CONST_RE` is reported beside it. *Kill:* any wrong value, or under 80% whole. Between 80% and 90%
  with no wrong value, the verdict is "not met, not killed".
- **Secondary, declared now.** Wrong values are split into names assigned more than once at top level
  (the ground truth takes the last assignment, while the parser, like the harvester, keeps the first)
  and all others. The cut_by_page_edge and missed counts are reported.
- **One run.** If it crashes, the crash is fixed without changing any measuring code (the hash check
  enforces this) and the run is repeated, and that is recorded.
- **Odds.** The sketch asked the student to record odds before the run. None were supplied, so none
  are recorded.

## Sentences committed to in advance, used verbatim if the result goes against us

- A: "With the check corrected, the policy's decisions changed on <task>: <what changed>."
- B: "Without attribution, no decoy value would have entered the notes on T31C either, so on these
  tasks the attribution rule is not what kept decoys out."
- C: "On held-out code the parser produced <n> wrong values (or: bound <x>% whole, below the 80% kill
  line), so its result on T24 does not carry over."
