# HAZARD PROBE READY - 20260920T035134Z

Track C' (PREREG_C `analysis/PREREG_C_20260918.md`) probe instruments: state of the
instrument after the Week-2 hardening pass. Written 2026-09-20. **No live model call was
made in this round.** Every number below names the file or command it came from.

Owner of this round: probe builder (`tests/test_hazard_probe.py`, `eval/hazard_probe.py`,
`eval/hazard_table.py`). `eval/divergence_probe.py` was read and imported, never modified.

---

## 1. What the instrument does

`eval/hazard_probe.py` generalises `eval/divergence_probe.py` from one decision state to
every recorded model call of a run.

- **State j** is an index into `workspace/.prompts.jsonl`. The history at state j is taken
  to be trace rows `[0, j)` of `workspace/.trace.jsonl`.
- **Window k** selects which of the pages read before j stay raw. Modes:
  `recency` (last k reads), `earliest` (first k), `random` (k reads drawn with
  `seed = state index`, so a cell is reproducible). `k = all` keeps every page; `k >= pages`
  degrades to all.
- **Rebuild** = `[system, task, slots]` copied verbatim from the recorded prompt j, plus the
  selected pages re-read from the run's own workspace through `harness.tools.Toolbelt`, plus
  (default `--keep-actions trailing`) the non-read tool steps that trail the last read, all
  emitted in trace order. Every other page is absent, which is how the policy's diary mode
  renders an evicted page.
- **5-way label per sample** (PREREG_C section 2):
  `ACT` (write_file / edit_file / finish), `READ-UNREAD`, `REREAD-IN-WINDOW`,
  `REREAD-OUT-OF-WINDOW` (= loop entry), `TEXT`, `OTHER` (list_dir / grep / shell).
  `h_j(k)` = REREAD-OUT-OF-WINDOW rate at state j under window k.
  A text tool call is parsed through the harness shim (`<tool name="...">{...}</tool>` always;
  the plain `read_file{...}` form when `shim` is on) and labelled, not counted as TEXT.
- **Ledger**: one jsonl row per sample with `prompt_tokens`, `completion_tokens`, `usd_call`,
  `usd_cum`. A transport error is written as a `transport` row and never carries a label.
- `eval/hazard_table.py` consumes only those JSONs: Wilson 95% CIs per (state, k) and pooled,
  per-state monotonicity and the K2 count, one-sided Fisher exact between adjacent k, and
  Cochran-Armitage trend. `--check-old` re-labels the old `divergence_probe` rows 5-way.

### Added this round (hardening)

`check_alignment(prompts, trace)` in `eval/hazard_probe.py`. Every state index assumes the
run made exactly one tool call per model call, so that prompt j's last tool result is the
result of trace row j-1. The function verifies that for every state, reports the mismatches,
and `main()` now refuses to run (exit code 2) on a misaligned run unless `--allow-misaligned`
is passed. The report is also carried in the probe meta under `"alignment"`.

Measured (`hazard_equivalence_20260920T034935Z.json`, field `alignment`):

| run | prompts | trace rows | checked states | mismatches | aligned |
|---|---|---|---|---|---|
| `T31C_C4_llm_s0_20260915T145721Z` (E1 source) | 27 | 27 | 26 | 0 | yes |
| `T31_C7_llm_s0_20260915T064209Z` (old divergence run) | 5 | 12 | 4 | 2 (states 3, 4) | no |

`tests/test_hazard_probe.py` (new, 27 tests, all passing) drives everything above with an
in-process **stub client**: no network, no `LLMClient`, no `.env`. It covers the 5-way label
set, the three window modes and their seeding, the `--max-usd` stop rule (including the case
where the real bill is 1000x the pre-call estimate), jsonl resume keyed on
(state, k, mode, sample), transport rows, `--dry-run` making no call at all (the stub raises
on any attribute access), the rebuild equivalence below, and the alignment guard.

---

## 2. Equivalence with `eval/divergence_probe.py` (k = 4)

Source: `analysis/hazard_equivalence_20260920T034935Z.json`; permanent check:
`tests/test_hazard_probe.py::test_rebuild_matches_divergence_probe_at_k4`.

State: `trajectories/T31_C7_llm_s0_20260915T064209Z`, prompt index **4** (recorded step 5),
the prompt whose last tool result is the `evidence/e08.md` read. It is the same object
`divergence_probe.decision_prompt()` returns (asserted). `divergence_probe.read_order()`
gives 10 pages: `questions.md, clues/c01..c08.md, evidence/e08.md`.

**Result: IDENTICAL.** With the same base prompt and the same read order,
`hazard_probe.rebuild(base, seq, window_indices(10, 4, "recency", seed=4), tb)` and
`divergence_probe.rebuild(base, seq, 4, tb)` serialise to the same JSON.

- window indices `[6, 7, 8, 9]` -> raw pages `clues/c06.md, clues/c07.md, clues/c08.md, evidence/e08.md`
- 11 messages each (3 head + 4 read pairs)
- sha256 of `json.dumps(msgs, sort_keys=True)` both
  `44209d494bab1fe86a85c0858a97560f369c8f98a0746571693b01507c2cedad`

Knob sweep at the same state (which settings reproduce the old probe):

| setting | identical | msgs | why |
|---|---|---|---|
| `--keep-actions trailing` (default) | yes | 11 | every trace row before the last read is a read, so nothing trails; no action is added |
| `--keep-actions none` | yes | 11 | literal divergence_probe rebuild |
| `--keep-actions all` | **no** | 13 | adds back the `list_dir` step (trace row 0). Intended: divergence_probe drops all non-read steps |
| `--diary recorded` (default) | yes | 11 | slots block copied verbatim |
| `--diary strip` | **no** | 11 | cuts the `RUNNING_SUMMARY` / `MASK_DIARY` tail off the slots block. Intended and off by default |

So **the shipped defaults reproduce `divergence_probe` exactly**; the only two ways to differ
are the two documented, non-default knobs.

### The one real difference, and why

End-to-end, `hazard_probe.build_cell(prompts, trace, 4, 4, "recency", ...)` on that run does
**not** equal the divergence rebuild: it produces 9 messages with
`read_before = [questions.md, clues/c01.md, clues/c02.md]`.

Cause: `build_cell` derives the history from `read_order(trace, j)` = trace rows `[0, j)`.
That run made **8 parallel `read_file` calls in one turn** (trace rows 2-9 =
`clues/c01..c08.md`, all from step 3), so its 12 trace rows map to only 5 prompts and rows
`[0, 4)` are `list_dir, questions.md, clues/c01.md, clues/c02.md` - not the 10 pages
`divergence_probe` walks by scanning the trace to the `e08.md` row.

This is a difference in **state indexing**, not in the rebuild. It is *not* intended, and it
is exactly why `check_alignment` was added: the E1 source trace
`T31C_C4_llm_s0_20260915T145721Z` is one row per call (27/27, 0 mismatches), so the pilot is
unaffected, but the probe now refuses any batched run rather than silently drawing the window
from the wrong pages. This also confirms the PREREG_C note that "T30C Codestral batches all
eight corpus reads in one turn, no per-state prompts" - the same batching is visible here.

---

## 3. Gate W2 - 5-way classifier reproduction

Command run now:

```
python -m eval.hazard_table --check-old analysis/divergence_probe_20260915T064822Z.json analysis/divergence_probe_20260915T065814Z.json
```

Artifact: `analysis/hazard_classify5_check_20260920T034120Z.json`.
Both files are the same source run `T31_C7_llm_s0_20260915T064209Z`, decision step 5,
read order 10 pages, recorded raw = `questions.md, evidence/e08.md` (the recorded window).

| file | variant | ACT | READ-UNREAD | REREAD-IN-WINDOW | REREAD-OUT-OF-WINDOW | TEXT | OTHER |
|---|---|---|---|---|---|---|---|
| `divergence_probe_20260915T064822Z.json` | recorded | 7 | 0 | 0 | **3** | 0 | 0 |
| | k=4 | 10 | 0 | 0 | 0 | 0 | 0 |
| | k=10 | 0 | 10 | 0 | 0 | 0 | 0 |
| `divergence_probe_20260915T065814Z.json` | recorded | 10 | 0 | 0 | 0 | 0 | 0 |
| | k=3 | 10 | 0 | 0 | 0 | 0 | 0 |
| | k=6 | 10 | 0 | 0 | 0 | 0 | 0 |

**Pooled over the two `recorded` variants (the recorded window): ACT 17/20,
REREAD 3/20 (all 3 are REREAD-OUT-OF-WINDOW), n = 20. Expected ACT 17 / REREAD 3 / n 20.
Gate W2 classifier item: PASS.**

Two side notes, both from the table above, neither of which changes the gate:

- All 3 re-reads at the recorded window are **loop entries** (out of window), not in-window
  re-reads. That is the event PREREG_C calls `h_j(k)`.
- The `k=10` variant of `064822Z` scores 10/10 `READ-UNREAD`, not ACT. That is correct under
  the 5-way rule: `read_order` up to the state ends at `evidence/e08.md`, so the 10 samples
  asked for pages outside it (`evidence/e01..e07`, the second hop) which had not been read.
  The old binary classifier folded those into "reread". The 5-way labelling is the reason
  PREREG_C section 2 demanded it.

Other Gate W2 items checked this round:

- `pytest -q` on the whole repo: **236 passed** (0 failed), including the 27 new ones.
- `n_reads 17 / n_rereads 0` for `T31C_C4_llm_s0_20260915T145721Z`: confirmed directly from
  `workspace/.trace.jsonl` (27 rows = 1 `list_dir` + 17 `read_file` + 9 `write_file`;
  17 distinct paths, 0 repeats). `eval.paging_replay` was **not** run, because it overwrites
  the pre-existing `analysis/PAGING_REPLAY.md`, which this round must not touch.

---

## 4. The E1 pilot we can afford - commands and estimates

Source run for all of it: `trajectories/T31C_C4_llm_s0_20260915T145721Z` (PREREG_C section 2
E1 source; K4 arm, PASS 8/8, 27 steps, 17 reads, 0 repeats, aligned 27/27).
States = the 8 evidence states `4,7,10,13,16,19,22,25`. Mode `recency`. T = 0.7.
Price row `codestral-latest` from `analysis/price_table.json`
(input $0.30/1M, output $0.90/1M, `verified_on 2026-09-18`, `placeholder: false`).
Completion estimate 41 tokens/call, from `result.json` (1111 completion tokens / 27 steps).

Note this pilot is **smaller than the pre-registered W3 E1 cell** (which is
k in {1,2,3,4,6,8,all} at n=20 = 2,240 calls, budgeted $12-25). This is the affordable shape:
k in {1,2,4} at n=10 plus k=all at n=5.

### Block A - k in {1, 2, 4}, n = 10 (240 calls)

Dry run executed now:
`analysis/hazard_probe_dryrun_20260920T034952Z.json`

```
python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z \
  --dry-run --states 4,7,10,13,16,19,22,25 --k 1,2,4 --n 10 \
  --temperature 0.7 --mode recency --max-usd 1.00
```

| k | cells | mean chars | mean chars/4 | est USD (n=10) | calibrated USD |
|---|---|---|---|---|---|
| 1 | 8 | 25,519 | 6,382 | 0.1561 | 0.1595 |
| 2 | 8 | 46,661 | 11,669 | 0.2830 | 0.2891 |
| 4 | 8 | 85,306 | 21,334 | 0.5150 | 0.5266 |
| **total** | 24 | | | **0.9541** | **0.9752** |

**Under the $1.00 target: yes, $0.9541 (chars/4 estimate) and $0.9752 on the calibrated
estimate.** "Calibrated" rescales each cell's chars by the recorded prompt's own
chars-per-API-token ratio (field `chars_per_token_recorded`, 3.843-3.977 across these states);
it runs 2.2% above chars/4. Headroom against $1.00 is therefore only ~2.5%, so the live
command below splits the block by k, one output file and one cap each, so that a stop cannot
starve k=4:

```
python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z \
  --states 4,7,10,13,16,19,22,25 --k 1 --n 10 --temperature 0.7 --mode recency \
  --max-usd 0.18 --out analysis/hazard_probe_e1_k1_<stamp>.jsonl

python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z \
  --states 4,7,10,13,16,19,22,25 --k 2 --n 10 --temperature 0.7 --mode recency \
  --max-usd 0.32 --out analysis/hazard_probe_e1_k2_<stamp>.jsonl

python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z \
  --states 4,7,10,13,16,19,22,25 --k 4 --n 10 --temperature 0.7 --mode recency \
  --max-usd 0.58 --out analysis/hazard_probe_e1_k4_<stamp>.jsonl
```

Caps 0.18 + 0.32 + 0.58 = **$1.08** worst case, ~10% above the calibrated $0.9752; each cap
is ~10% above its own calibrated k-total so an under-estimate does not truncate a k.

### Block B - k = all, n = 5 (40 calls)

Dry run executed now:
`analysis/hazard_probe_dryrun_20260920T035018Z.json`

```
python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z \
  --dry-run --states 4,7,10,13,16,19,22,25 --k all --n 5 \
  --temperature 0.7 --mode recency --max-usd 0.65
```

| k | cells | mean chars | mean chars/4 | est USD (n=5) | calibrated USD |
|---|---|---|---|---|---|
| all | 8 | 201,719 | 50,448 | **0.6068** | **0.6234** |

**Under the $0.65 target: yes, $0.6068 (chars/4) and $0.6234 calibrated.**
k=all grows from 3 raw pages at state 4 (11,754 chars/4) to 17 at state 25 (89,130 chars/4),
so state 25 alone is ~$0.134 of the block at n=5.

Live command:

```
python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z \
  --states 4,7,10,13,16,19,22,25 --k all --n 5 --temperature 0.7 --mode recency \
  --max-usd 0.65 --out analysis/hazard_probe_e1_kall_<stamp>.jsonl
```

### Totals and comparison with yesterday

| shape | calls | est USD (chars/4) | calibrated USD | source |
|---|---|---|---|---|
| yesterday: k 1,2,4,all at n=10 | 320 | 2.1678 | - | `hazard_probe_dryrun_20260919T141326Z.json` |
| of which k=all at n=10 | 80 | 1.2137 | - | same file |
| today block A: k 1,2,4 at n=10 | 240 | 0.9541 | 0.9752 | `hazard_probe_dryrun_20260920T034952Z.json` |
| today block B: k=all at n=5 | 40 | 0.6068 | 0.6234 | `hazard_probe_dryrun_20260920T035018Z.json` |
| **today total** | **280** | **1.5609** | **1.5986** | the two files above |

Halving n on k=all is what buys the cut: $1.2137 -> $0.6068 exactly.

### Table build (free, JSON only)

```
python -m eval.hazard_table analysis/hazard_probe_e1_k1_<stamp>.json \
  analysis/hazard_probe_e1_k2_<stamp>.json analysis/hazard_probe_e1_k4_<stamp>.json \
  analysis/hazard_probe_e1_kall_<stamp>.json
```

`hazard_table` merges cells across files by (mode, state, k), so the four separate output
files pool into one table. Note that at n=5, the k=all Wilson interval is wide (0 loops in 5
gives [0, 0.43]); k=all is a sanity anchor for this pilot, not a deciding cell.

---

## 5. Stop rules

Built into `eval/hazard_probe.py` and each covered by a test:

1. **Budget (`--max-usd`).** Before every call the probe adds the cell's chars/4 estimate to
   `usd_cum`; if that exceeds the cap it stops without calling
   (`stopped.reason = "max_usd"`). After every call it re-checks the *billed* `usd_cum` and
   stops if the cap is passed. **Maximum overshoot is one call** - tested both for a correct
   estimate and for an estimate 1000x too low
   (`test_max_usd_stops_and_overshoots_by_at_most_one_call`,
   `test_underestimated_cost_still_overshoots_by_at_most_one_call`). `--max-usd 0` makes no
   call at all.
2. **Transport error.** Any exception from `client.complete` is written as a
   `{"transport": "...", state, k, mode, sample}` row with no `label` field, and the run halts
   (`stopped.reason = "transport"`). Transport rows are never counted in any cell, never enter
   the label counts, and do not mark that sample as done, so a resume re-samples it
   (`test_transport_error_is_recorded_as_transport_and_never_as_a_label`,
   `test_a_transport_row_does_not_block_the_resume_of_that_sample`).
3. **Resume.** Rows already in `--out` keyed on (state, k, mode, sample) are skipped and
   `usd_cum` continues from the file's maximum, so a re-run after a stop costs only the
   remaining calls and the cap stays global for that file
   (`test_existing_rows_are_skipped_and_the_ledger_carries_over`).
4. **Alignment.** A run whose prompts and trace rows do not line up one-to-one is refused with
   exit code 2 and a printed diagnosis; `--allow-misaligned` is the only override
   (`test_cli_refuses_a_misaligned_run_unless_overridden`).
5. **Dry run.** `--dry-run` never constructs a client and never reads `.env`; the client
   object is untouched (`test_dry_run_makes_no_call_and_never_touches_the_client`).

Pre-registered kill criteria that these cells feed (PREREG_C section 5): **K1** if pooled h(2)
at T=0.7 has an upper bound < 0.03; **K2** if the hazard is non-monotone at >= 3/8 states with
non-overlapping CIs. Both are read off `eval/hazard_table.py` output, which is computed from
the JSON only.

---

## 6. Caveats to carry into the write-up

- The pilot is n=10 (k in {1,2,4}) and n=5 (k=all), not the pre-registered n=20. Gate W3 asks
  for pooled h(2) >= 0.05 with a lower CI > 0; at n=80 pooled (8 states x 10) the smallest
  detectable non-zero rate is 1/80 = 0.0125 with Wilson lower bound 0.002. A pooled h(2) of
  0.05 would be 4/80, Wilson [0.020, 0.122] - so the gate is decidable at this n, but P1's
  second half (h(k) upper bound <= 0.05 for k in {4,6,8}) is **not**: 0/80 gives an upper bound
  of 0.046, which just clears, while 0/40 at k=all gives 0.088, which does not. Report k=all as
  an anchor only.
- Prompt-drift confound (PREREG_C section 6): every hazard here is measured on one recorded
  trajectory's prompts; live T=0.7 episodes produce different prompts.
- The temperature path is `ASCC_TEMPERATURE` on `LLMClient.from_config` (patched
  2026-09-19, `tests/test_temperature_env.py`), and `run_probe` also sets
  `client.temperature` directly from `--temperature`. Confirm the value that reaches the
  request payload before spending; the default everywhere else stays 0.0.
- The price row is a list price, not a billed figure. The ledger in each output JSON
  (`prompt_tokens`, `completion_tokens`, `usd`) is the number to report once the pilot runs.

---

## 7. Files this round

Written:

- `tests/test_hazard_probe.py` (new, 27 tests)
- `analysis/hazard_equivalence_20260920T034935Z.json`
- `analysis/hazard_classify5_check_20260920T034120Z.json`
- `analysis/hazard_probe_dryrun_20260920T034952Z.json` (block A)
- `analysis/hazard_probe_dryrun_20260920T035018Z.json` (block B)
- `analysis/HAZARD_PROBE_READY_20260920T035134Z.md` (this file)

Modified: `eval/hazard_probe.py` (added `check_alignment`, the `"alignment"` meta field,
`--allow-misaligned`, the CLI refusal, and two docstring lines). Nothing else.

Read but not modified: `eval/divergence_probe.py`, `eval/hazard_table.py`,
`analysis/PREREG_C_20260918.md`, `harness/llm.py`, `harness/tools.py`, `harness/agent.py`,
`analysis/price_table.json`, both trajectories.
