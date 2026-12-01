# Pre-registration - single-family, near-zero-cost round (Codestral only), 2026-09-19

Written 2026-09-19/20, BEFORE any live call of this round. This file is the amendment that
`analysis/SESSION_LOG.md` (2026-09-19) makes a precondition for spending: "no live call may happen before
that pre-registration file exists". It supersedes nothing in `PREREG_A_20260918.md`, `PREREG_B_20260918.md`,
`PREREG_C_20260918.md`, `PREREG_D_20260918.md`; it records how far short of them this round falls, and it
narrows, never loosens.

Standing rule, unchanged: **no number may be reported from a run not listed in this file.** A cell not in
Section 2, an arm whose knobs differ from the `eval/knob_sweep.py` ARMS entry named here, or an episode
without `result.json` + `.trace.jsonl` (+ prompt dumps where the cell says so) is not a result and is not
cited. Every artifact is a NEW timestamped file under `analysis/`; nothing existing is overwritten.

## 0. The facts this round is built on

- **One model.** On 2026-09-19 the student directed that Codestral (`codestral-latest` via
  `https://api.mistral.ai/v1`, Mistral free plan, `configs/model_codestral.yaml`) is the only model and that
  **no OpenRouter credit will be added**. The four-to-six family programme of PREREG_A/C/D is therefore not
  executable this round, and not partly executable: a one-family table is not a small version of a
  cross-family table, it is a different object.
- **Money.** Recorded list-price Codestral spend this month: **$6.22 over 146 runs**. Re-derived today from
  the same 146 `trajectories/*/result.json` files: 20,167,602 input + 193,901 output tokens;
  20,167,602 x $0.30/M = $6.0503, 193,901 x $0.90/M = $0.1745, sum **$6.2248**, which is the $6.22 headline.
  (The SESSION_LOG intermediate counts "19.82M input / 192.2k output" sum to $6.119 and are ~1.7% low; the
  headline dollar figure is the one that reproduces. Compressor tokens in all 146 runs are 0.)
  Price row: `analysis/price_table.json`, `codestral-latest`, $0.30/M input and $0.90/M output,
  `placeholder: false`, `verified_on 2026-09-18`.
- **Cap.** The hard cap for live calls in this round is **$2.50 total at list price**. Any HTTP 402 or 429
  stops the round.
- **Reachability.** The PONG probe on 2026-09-19T13:49Z reached `codestral-latest` in 7.134 s
  (`analysis/pong_probe_20260919T134905Z.json`). The usage payload now carries
  `prompt_tokens_details.cached_tokens` (value 0) and `prompt_tokens_details.cache_write_tokens` (value
  null). The fields exist; they carried no cache this probe, so **no cache-adjusted sentence is licensed
  this round**.
- **Machine.** sklearn cannot load (Application Control policy blocks a DLL); numpy 2.5.1 and scipy import.
  Every fit and every interval this round is numpy/scipy or pure python.
- **New arms that exist in `eval/knob_sweep.py` ARMS** (verified today, 49 arms): `K1_obs`..`K6_obs`,
  `C7_undo_kmax12`, `C1_k8_obs`, alongside `C0` (a `eval/matrix.py` condition), `A0_baseline`,
  `K4_shipped_kraw4`, `C7_full`, `C3_consts_fullread`, `C4_consts_visited`.
- **New tasks, oracle only so far.** T32C_ledger_chain (12-hop code chain, `bench/hops/T32C.json` = 12 hops),
  T23_config_drift (16 paged refs, `bench/hops/T23.json` = 16 hops), T20B_packet_chain_b (gold moved out of
  the workspace, `bench/hops/T20B.json` = 12 hops). All three pass their leak audits
  (`leak_audit_20260919T141400Z / 141417Z / 141133Z.json`) and T32C and T23 satisfy the must-pass rule
  (oracle C0 pass, C1 fail): T32C C0 peak 14,968 total 208,258; T23 C0 peak 15,654 total 191,275; T20B C0
  peak 85,034 total 738,307 against T20's 85,039 / 738,412 today, A0 13,663 vs 13,668.

---

## 1. Deviations from A', B', C', D' - one by one, with the cost in claim strength

**The single governing deviation.** One family means: **no cross-family claim, no transfer claim, no
Cochran-Mantel-Haenszel, no Pareto-agreement statistic, no model-specific-window claim.** Every sentence
this round can license begins "on Codestral, on tasks of these shapes". Whenever a sentence below would
need a second family, it is not written at all - it is not written weakly.

### 1.1 Track A' (cross-family fixed-arm table + gated offline window rule)

| # | Deviation | What it costs |
|---|---|---|
| A-1 | 1 family, not 4 (min) / 6 (full). | A's **primary** claim ("the reliable raw window is model-specific") and **Gate G-A** cannot be evaluated at all. P-table, P3 (transfer), P4 (D2 leave-one-family-out) are dead, not weakened. The word "model-specific" may not appear in any sentence produced by this round. |
| A-2 | n=1 (seed 0), not n=3/5. | No replicate spread, no rate. A pass is one observation. All prose is counts ("C0 passed its one episode"), never rates ("C0 passes"). Note that T=0 seeds were never independent anyway (SESSION_LOG 2026-08-30), so this costs less than it looks, but n=1 removes even the spread number. |
| A-3 | 2 live tasks (T32C, T23), not 6. | A's K4 ("fewer than 6 tasks -> no cross-task claim") fires by construction. No cross-task sentence. T21, T22, T30C, T31C get no new live episode this round; their recorded numbers stay as recorded. |
| A-4 | 4-6 arms, not 7. `A0_baseline` and `C3_threshold` get no live episode. | No arm ranking. The comparison is between the arms actually run, at n=1, and cannot be called a frontier. `C3_threshold` absent means no billed-compressor arm runs, so "zero-compressor eviction is cheaper once the compressor is billed" gets no new evidence. |
| A-5 | The learned track (C8Learned, D1, D2) does not run. Only the **$0** pre-loop hazard fit (K1/K1b) is attempted. | P2, P3, P7 unevaluated. The round can only *unlock* or *close* October's C8 cell; it cannot report one. |
| A-6 | Watchdog 600k for C0 (A' specifies max(300k, 4 x oracle C0 total) = 833k for T32C and 765k for T23) and 300k for compacted arms. | A C0 censored at 600k is **RESOURCE**, not a policy failure, and a censored C0 cell may not appear in any "compaction beats C0" sentence. Because the recorded T31C `K4_shipped_kraw4` passes already cost 295,477 and 295,646 total tokens, the 300k watchdog is expected to bind on the 12-hop T32C (Section 2.4); censoring there is a budget artefact and is labelled as one. |
| A-7 | Budget $2.50, not $100-300. | Everything in this round is a pilot whose purpose is to decide October's cells, not to produce a results table. |

### 1.2 Track B' (nq_multi_8 validity audit)

**B' becomes a validity note on OUR nq_multi_8 slice.** Not one sentence this round is about ACON's own
numbers, and none is a head-to-head. The Table 2b figures stay a transcription in
`analysis/COMPARE_PUBLISHED.md` and are not compared to anything we run.

| # | Deviation | What it costs |
|---|---|---|
| B-1 | Model is Codestral, not `openai/gpt-4.1`. | Nothing we measure speaks to ACON's reported setting. "Beats / matches / approaches ACON" was already forbidden (odds 0.1); it stays forbidden, and now even "on ACON's benchmark" must be narrowed to "on our 8-item slice of ACON's nq_multi_8 items". |
| B-2 | Retriever is the Wikipedia-API **extract** fallback, and in the recorded slice it is weaker than B' even specified: `eval/acon_nq.py` uses `exintro=1` and truncates each extract to 1,800 chars, where PREREG_B's fallback says "no exintro, 3 titles, 6,000 chars". ACON's wiki-18 BM25 retriever was never installed (the WSL2 3-day gate was never opened). | The documents our agent saw are intro paragraphs, not ACON's passages. The recorded extractive ceiling on our 8 items is **0.375** (`ACON_GROUNDING_20260919T141339Z.md`), i.e. on 5 of 8 items the gold is simply not in the corpus we built. Accuracy differences on this slice are bounded above by our retriever, not by compaction. |
| B-3 | Only the `F0_floor` arm runs live. `C0`, `C1_k5`, `C8_acon_hist`, `C7_full_nq` do not. The comparison arms are the **recorded** 8-item rows of 2026-09-15 at n=1 (`analysis/acon_nq_20260915T064003Z.json`: C0 0.15625, C4 0.21875, C7 0.15625). | No non-inferiority test (P2, P3, P4), no bootstrap CI, no cache-adjusted-bill claim (P6), no replicate (P7). The F0-vs-C0 comparison is a difference of two recorded means at n=1 per item, reported as a difference with a Wilson interval on the 64-question binomial and **not** as a test. |
| B-4 | 100 items for F0, but the only arm to compare against covers 8 of them. | The 100-item number is a **floor level** for the item pool. The floor-vs-full-history comparison is restricted to the 8 recorded ids (nq_multi8_test_1072, 1480, 1632, 1752, 2200, 2384, 2392, 3056) and is labelled n=8. |
| B-5 | `C8AconHistory` and `tests/test_c8_acon.py` do not exist. | No sentence may name ACON's history compressor as something we ran. |
| B-6 | Procedures P-A-hold / P-A-notes are not implemented. | The design that could show the certificate doing work does not exist this round. No certificate sentence on prose. |
| B-7 | **The grounding prediction is contradicted on our own family.** `ACON_GROUNDING_20260919T141339Z.md`: across all Codestral conditions, 34 correct answers over 192 questions, of which **1** was ungrounded; grounded-correct 0.156 / 0.203 / 0.156 against item-EM 0.156 / 0.219 / 0.156 and gold_in_obs 0.406 / 0.406 / 0.344. | B' P5 and D' P8 ("a measurable share of compacted accuracy-maintained passes were not grounded") are **not supported on Codestral** and must not be claimed. The ungrounded-correct effect appears only in the `deepseek-v4-flash` rows (9 of 16 correct answers ungrounded, n=3 runs, one of which read `gold.json`), which is another family and another round. The validity point that survives is the *level* one: the accuracy column sits at or under the extractive ceiling for every arm. |

### 1.3 Track C' (window-indexed hazard and escape curves)

| # | Deviation | What it costs |
|---|---|---|
| C-1 | E1 on the **8 evidence states** {4,7,10,13,16,19,22,25} only, not the 16 states (evidence + post-write). | C' P2 ("<= 2 states carry >= 80% of the hazard at k=2, the post-write state after e01 among them") cannot be evaluated, because the post-write states {5,8,11,14,17,20,23,26} - where all three recorded k=2 loop entries occurred - are not sampled. This is the cell most likely to carry the hazard and it is the one the budget cuts. Say so next to every curve. |
| C-2 | k in {1,2,4,all}, not {1,2,3,4,6,8,all}. | k* (the smallest k whose pooled h upper bound is <= 0.05) can only be located in {1,2,4}; if h(2) is already flat, k* is reported as "<= 2", never as a number. No knee *shape* claim between 4 and all. |
| C-3 | n=10 per (state,k), n=5 at k=all, not n=20. | Wilson intervals are wide: 0/10 gives an upper bound of **0.278**, 1/10 gives [0.018, 0.404] (`eval/hazard_table.py::wilson`, z=1.959963984540054; an earlier draft printed 0.308 here, which is the Clopper-Pearson upper bound, not the Wilson one this file uses throughout). Any "h(k) <= 0.02" sentence is unreachable at this n and is not attempted. Pooled over 8 states (n=80) the intervals are usable; per-state they are not, and per-state numbers are reported as counts only. |
| C-4 | No E2 (escape q(k)), no E4 (content modes), no E3 (live loop rate with K1_obs..K6_obs), no loop capture, no `C7_undo_only`, no `C7_undo_kmax12` episodes. | C' P3, P4, P5, P7 unevaluated. Theorem 2's k_opt cannot be compared with an empirical argmin. Theorem 3 (miss-reactive widening does not end an entered loop) gets **no new evidence** and stands only on the recorded 2026-09-15 runs. |
| C-5 | No E1-T0 temperature check. | C' P8 unevaluated: the T=0.7 curve cannot be tied back to the T=0 grid that produced the trajectory. |
| C-6 | One family. | C' P6 (k* differs between families) and P9 (frontier branch) dead. |
| C-7 | Source trace unchanged: `trajectories/T31C_C4_llm_s0_20260915T145721Z` (K4 arm, PASS 8/8, 27 steps, 17 reads, 0 repeats, one prompt per step; 27 prompts vs 27 trace rows confirmed in the dry run). | No deviation. The prompt-drift confound stands: hazards are measured at one trajectory's prompts, and live T=0.7 episodes would produce different prompts. |

### 1.4 Track D' (CompactAudit)

| # | Deviation | What it costs |
|---|---|---|
| D-1 | Floors at n=1 on one family, not 3 samples x 4-6 families. | A 0/8 floor at n=1 is one sample. It is enough to *fail* a task (a non-zero floor is a non-zero floor) and not enough to certify one. Report "0/8 at n=1", never "the floor is zero". |
| D-2 | D' P1 (CMH across >= 4 families) - impossible. | Dropped. |
| D-3 | D' P3 / P7 (top-Pareto agreement across families, permutation null) - impossible. | Dropped. No Pareto sentence of any kind. |
| D-4 | D' P6 (plan-sensitivity curves, 2-3 families x 3 anchors x 20) - not run. | Dropped. |
| D-5 | D' P9 (outsider cold run) - not run. | Dropped. |
| D-6 | D' P4 (competitive ratio on relevance-based policies) - not run live; the $0 replay over the 96 recorded rows stands as recorded. | No new ratio. |
| D-7 | T20B gets **no live cell**. | It is an oracle-and-audit artefact this round: "T20B is byte-identical to T20 except that `gold.txt` is outside the workspace, and the oracle difference is the 5 tokens of the missing `FILE gold.txt` line". Nothing about live behaviour. |
| D-8 | Hop coverage, leak audit and failure labels are $0 and do run. | No deviation except family count. Hop coverage is printed next to every QA number, as required since 2026-09-16. |

---

## 2. The live cells for this round, with the arithmetic

### 2.0 Fixed call shape for every live cell

`ASCC_CONFIG=configs/model_codestral.yaml`, `ASCC_PROMPT=v2`, `ASCC_TOOL_SHIM=1`, temperature 0.0 except
the E1 probe (0.7 via the probe's `--temperature`, which uses today's `ASCC_TEMPERATURE` override in
`harness/llm.py`), `max_tokens` 1024 as in the config, seed 0. Viability episodes additionally set
`ASCC_DUMP_PROMPTS=1`. Watchdog: `ASCC_WATCHDOG_TOKENS=300000` for compacted arms, `600000` for C0
(`harness/agent.py` checks `agent_pt + agent_ct + compressor tokens` at the top of every step).
peak := max over agent calls of API `prompt_tokens`; total := `result.json` agent + compressor fields,
never a trace sum.

**Pricing basis used in every estimate below.** Over the 146 recorded Codestral episodes the completion
share of all tokens is 193,901 / 20,361,503 = 0.00952. Blended list rate
B = 0.99048 x $0.30/M + 0.00952 x $0.90/M = **$0.3057 per million total tokens**. Where an estimate is per
call rather than per episode, input and output are priced separately.

### 2.1 Cell A - task parametric floors (all current QA tasks, n=1, T=0)

`bench/metrics/parametric_floor.py` asks every question closed-book, one chat call per question, no tools,
no documents. Prompt sizes counted today with the module's own loader (no call made):

| task | questions | message chars | est. prompt tokens (chars/4) |
|---|---:|---:|---:|
| T30 | 8 | 2,604 | 651 |
| T30B | 8 | 2,604 | 651 |
| T30C | 8 | 2,792 | 698 |
| T31 | 8 | 2,589 | 647 |
| T31B | 8 | 2,589 | 647 |
| T31C | 8 | 2,792 | 698 |
| T32C | 12 | 4,191 | 1,048 |
| **total** | **60** | **20,161** | **5,040** |

Arithmetic: 5,040 x $0.30/M = **$0.00151**. Completion at the recorded Codestral rate (41 tokens/call,
`result.json` 1,111/27) = 60 x 41 = 2,460 x $0.90/M = **$0.00221**. **Cell A central = $0.0037.**
T22 (8 three-digit answers) and T23 (16 three-digit answers) have no `workspace/questions.md`; their floor
questions live in **`bench/floor/T22.json` and `bench/floor/T23.json`** - **not** in
`tasks/T23_config_drift/floor_questions.md` or any T22 counterpart. Those two paths were named in an earlier
draft of this line and **do not exist** (`ls` returns "No such file or directory"; nothing has been added
inside any task folder since 2026-09-20T00:00Z). The floor builder put the question text outside `tasks/`
deliberately, so the no-question-text-inside-the-task-folder requirement keeps holding;
`bench/metrics/parametric_floor.py::load_code_task_questions` reads `bench/floor/<TID>.json` when it exists
and falls back to synthesising from `prompt.md` + `workspace/target.py` when it does not, and its recorded
`question_source` field is the authority for which branch ran.

Re-priced today with the module's own loader and `harness.tokens.estimate_messages` (no call made), against
`bench/floor/*.json` as they actually are - the preamble is inlined into **every** question
(`compose_code_question`, PREREG_D s.2), which is why the per-question cost is ~4.5x the ~90 tokens the
earlier draft assumed:

| task | questions | message chars | est. prompt tokens | per question |
|---|---:|---:|---:|---:|
| T22 | 8 | 11,424 | 2,856 | 357 |
| T23 | 16 | 27,520 | 6,880 | 430 |
| **total** | **24** | **38,944** | **9,736** | 406 |

Arithmetic for the add-on: 9,736 x $0.30/M = **$0.00292**; completion 24 x 41 = 984 x $0.90/M =
**$0.00089**; add-on = **$0.0038**, giving **Cell A central = $0.0075** (not the $0.0053 of the earlier
draft). If `bench/floor/T22.json` / `bench/floor/T23.json` are absent or fail their key check when this cell
runs, the T22/T23 floors are recorded as **did not finish** and P7 below is not decided.
**Absolute ceiling** (every call running to `max_tokens` 1024, all 84 calls): (5,040 + 9,736) x $0.30/M
= 0.0044, plus 84 x 1024 x $0.90/M = 0.0774, = **$0.082**.

**Deviation from PREREG_D s.2, recorded here.** D' s.2 defines the T22 floor message as "README + target
placeholder inlined into the task message". `bench/floor/T22.json` inlines **`tasks/T22_ref_chain/prompt.md`**
plus `workspace/target.py`, not `workspace/README.md` (the file's own `_note` and `_sources` say so, and
state that prompt.md carries the same instructions verbatim). This is a deviation in the *source file named*,
not in the content class, and every T22 floor number this round is reported with it attached. No gold value
and no ref-file content appears in either JSON.

### 2.2 Cell B - ACON F0 floor on 100 test items (800 closed-book calls)

Counted today with `bench.metrics.parametric_floor.load_acon_items(100)` (no call made): 100 items,
**800 questions**, 265,902 message chars -> **66,476** est. prompt tokens (mean 332 chars = 83 tokens/call).

Arithmetic: 66,476 x $0.30/M = **$0.01994**. Completion 800 x 41 = 32,800 x $0.90/M = **$0.02952**.
**Cell B central = $0.0495.**
**Absolute ceiling** (every call to `max_tokens` 1024): 0.01994 + 800 x 1024 x $0.90/M = **$0.757**. This is
the single largest unbounded risk in the round, so Cell B runs in two stages: `--acon 50` (400 calls) first,
then the ledger is read; `--acon 100` runs only if the recorded completion tokens of the first stage imply a
full-cell cost <= $0.10. Otherwise the 50-item artifact is the result and the cell is reported as 50 items.

### 2.3 Cell C - E1 hazard pilot

Source: `trajectories/T31C_C4_llm_s0_20260915T145721Z`. States {4,7,10,13,16,19,22,25} (the eight evidence
states; each is a `read_file` of `evidence/eNN.md`, 134 lines, pages_read 3..17, recorded `prompt_tokens`
6,476..12,788). k in {1,2,4} at n=10, plus k=all at n=5, mode recency, keep-actions trailing, diary
recorded, shim on, T=0.7. Costs are the dry run's own per-k figures
(`analysis/hazard_probe_dryrun_20260919T141326Z.json`, `dry_run_per_k`, same price row, completion_est 41):

| k | calls | mean est. prompt tokens | USD |
|---|---:|---:|---:|
| 1 | 8 x 10 = 80 | 6,382 | 0.15612 |
| 2 | 8 x 10 = 80 | 11,669 | 0.28301 |
| 4 | 8 x 10 = 80 | 21,334 | 0.51496 |
| all (n=10, **not run**) | 80 | 50,448 | 1.21370 |
| all at **n=5** | 8 x 5 = 40 | 50,448 | 1.21370 / 2 = **0.60685** |

**Cell C central = 0.15612 + 0.28301 + 0.51496 + 0.60685 = $1.5609**, 280 calls. k=all at n=10 alone
would be $1.21 of a $2.50 round, which is why the dry run's own recommendation (cut k=all to n=5) is
adopted here. Per-sub-cell guard: the probe's `--max-usd` is set to 0.20 / 0.35 / 0.60 / 0.70 respectively,
so the tool stops itself; the jsonl is resumable, so a stop is not a loss.

### 2.4 Cell D - viability episodes on T32C and T23 (seed 0)

Arms: T32C - `C0`, `K4_shipped_kraw4`, `C7_full`, `C1_k8_obs` (4 episodes). T23 - the same four plus
`C3_consts_fullread` and `C4_consts_visited` (6 episodes). 10 episodes in all.

Central estimates are by analogy from **recorded live Codestral totals** (`trajectories/*/result.json`),
scaled by hop count, then capped by the watchdog:

| cell | analogue (recorded live total tokens) | scale | scaled tokens | priced at | USD |
|---|---|---|---:|---|---:|
| T32C C0 | mean of the two 8-hop code-task C0 cells: T31C 128,760 (n=3) and T30C 53,876 (n=3) -> 91,318 | 12/8 = 1.5 | 136,977 | $0.3057/M | **0.042** |
| T32C K4 / C7_full / C1_k8_obs (x3) | mean of the four recorded passing compacted T31C totals 195,734 / 160,471 / 295,477 / 295,646 -> 236,832 | 1.5 | 355,248 -> **watchdog 300,000 binds** | $0.3057/M | **0.0917** each = 0.275 |
| T23 C0 | recorded T22 C0 live total 196,991 (mean of 2) | 16/8 = 2 | 393,982 (under the 600k cap) | $0.3057/M | **0.120** |
| T23 five compacted arms | recorded T22 compacted live mean total 154,460 (n=21) | 2 | 308,920 -> **watchdog 300,000 binds** | $0.3057/M | **0.0917** each = 0.459 |

**Cell D central = 0.0419 + 0.2751 + 0.1204 + 0.4585 = $0.896.**

**Hard per-episode ceiling** (the watchdog is exact; it fires at the top of a step, so one further call can
overshoot by at most that arm's peak): compacted 300,000 x $0.3057/M = $0.0917 + one call at <= 30k
($0.009) = **$0.101**; C0 600,000 x $0.3057/M = $0.1834 + one call at <= 90k ($0.028) = **$0.211**.
**Cell D ceiling = (0.211 + 3 x 0.101) + (0.211 + 5 x 0.101) = 0.514 + 0.716 = $1.230.**

Registered in advance: because `K4_shipped_kraw4` on the 8-hop T31C already costs ~295k total tokens, the
300k watchdog is **expected to censor at least one T32C compacted arm**. A censored episode is RESOURCE, is
never a policy failure, and is excluded from any comparison with C0.

### 2.5 Order of spend, running cap check, stop rule

Cheapest-and-most-decisive first. "Central" is Sections 2.1-2.4; "ceiling" is the bound the guards enforce.

| # | cell | central USD | cumulative central | ceiling USD | cumulative ceiling |
|---|---|---:|---:|---:|---:|
| 1 | Cell A, task floors (60-84 calls) | 0.008 | 0.008 | 0.082 | 0.082 |
| 2 | Cell B, ACON F0 (50 then 100 items) | 0.050 | 0.058 | 0.757 | 0.839 |
| 3 | Cell D-1, T32C viability (4 episodes) | 0.317 | 0.375 | 0.514 | 1.353 |
| 4 | Cell D-2, T23 viability (6 episodes) | 0.579 | 0.954 | 0.716 | 2.069 |
| 5 | Cell C, E1 at k = 1, 2, 4 (240 calls) | 0.954 | 1.908 | 0.954 | 3.023 |
| 6 | Cell C, E1 at k = all, n=5 (40 calls) | 0.607 | **2.515** | 0.607 | 3.630 |

(Row 1 carries the re-priced Cell A of Section 2.1: $0.0075 central, $0.082 ceiling. The earlier draft's
$0.005 / $0.079 under-counted the T22/T23 add-on by 4.5x; correcting it raises every cumulative figure by
$0.003 and does not change any cut decided below.)

**The round as pre-registered does not fit.** At the central estimate it lands at $2.515 against a $2.50
cap; at the ceiling it is $3.63. The cut is decided here, in advance, and is not a judgement call made on
the night:

- **Running cap check.** A ledger line is appended to `analysis/zerocost_ledger_<stamp>.jsonl` after every
  cell, carrying the cell name, recorded `prompt_tokens`, `completion_tokens`, USD at list, and the
  cumulative USD. The next cell starts only if `cumulative + 1.10 x (that cell's central estimate) <= 2.50`.
- **The swing cell is #6.** After cell 5, run k=all at the largest n in {5, 3, 0} satisfying
  `spent + 1.10 x $0.121369 x n <= 2.50` (k=all costs $0.0151712 per call, 8 calls per n).
  At the central path (spent 1.908) that is **n=3** ($0.364, cumulative $2.272; the same check at n=5 gives 1.908 + 1.10 x 0.607 = 2.576 > 2.50). At the ceiling path
  (spent 2.069 after cell 4) cell 5 already exhausts the cap, so cells 5 and 6 are cut to whatever fits and
  the remainder is written as **did not finish**.
- **If a cell is cut**, the artifact that exists is reported with its real n, and the missing n is written as
  "did not finish". No cell is silently re-scoped.
- **Stop rule.** Any HTTP **402** (credit) or **429** (rate limit; the free plan's recorded limits are 125
  req/min and 625k tok/min) **stops the whole round**. It is logged in the ledger as `transport`, the
  partial artifact is kept, and the remaining cells are "did not finish".
- **Transport failures** (`llm_error`, provider no-choices, HTTP 5xx after retries) are labelled TRANSPORT,
  separated from policy outcomes, and rerun **once** each. They are never counted as policy results. A
  TRANSPORT rerun that itself fails leaves the cell as "did not finish".
- **No arm, task, prompt or knob is edited mid-round.** Any change is a new arm name and a rerun from seed 0,
  which in this round means: it does not happen.

### 2.6 Exact commands (registered)

```
# every cell: ASCC_CONFIG=configs/model_codestral.yaml ASCC_PROMPT=v2 ASCC_TOOL_SHIM=1
# cell 1
python -m bench.metrics.parametric_floor --tasks T30,T30B,T30C,T31,T31B,T31C,T32C,T22,T23 --config configs/model_codestral.yaml --samples 1
#   T22 and T23 are IN this command (P7 depends on them); their questions come from bench/floor/T22.json
#   and bench/floor/T23.json, and the artifact's question_source field must say so or the cell is void.
# cell 2 (two stages; the 50-item artifact is kept either way)
python -m bench.metrics.parametric_floor --acon 50  --config configs/model_codestral.yaml --samples 1
python -m bench.metrics.parametric_floor --acon 100 --config configs/model_codestral.yaml --samples 1
# cells 3 and 4 (ASCC_DUMP_PROMPTS=1; watchdog per arm class)
ASCC_WATCHDOG_TOKENS=600000 python -m eval.matrix --tasks T32C --conditions C0 --backend llm --seed 0
ASCC_WATCHDOG_TOKENS=300000 python -m eval.knob_sweep T32C llm K4_shipped_kraw4,C7_full,C1_k8_obs
ASCC_WATCHDOG_TOKENS=600000 python -m eval.matrix --tasks T23 --conditions C0 --backend llm --seed 0
ASCC_WATCHDOG_TOKENS=300000 python -m eval.knob_sweep T23 llm K4_shipped_kraw4,C7_full,C1_k8_obs,C3_consts_fullread,C4_consts_visited
# cells 5 and 6
python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z --states 4,7,10,13,16,19,22,25 --k 1   --n 10 --temperature 0.7 --mode recency --max-usd 0.20
python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z --states 4,7,10,13,16,19,22,25 --k 2   --n 10 --temperature 0.7 --mode recency --max-usd 0.35
python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z --states 4,7,10,13,16,19,22,25 --k 4   --n 10 --temperature 0.7 --mode recency --max-usd 0.60
python -m eval.hazard_probe trajectories/T31C_C4_llm_s0_20260915T145721Z --states 4,7,10,13,16,19,22,25 --k all --n 5  --temperature 0.7 --mode recency --max-usd 0.70
# $0, no live call, run before or after anything: the pre-loop hazard fit that decides K1
python -m eval.page_dataset
python -m eval.fit_hazard --label obs_k4 --lam 1.0
```

`eval/fit_hazard.py` has **no `--preloop` flag** - an earlier draft registered one, and that command exits
with `error: unrecognized arguments: --preloop` and produces nothing. Pre-loop and all-rows are both fitted
unconditionally; `--preloop` was never a switch. Under the standing rule ("a cell not exactly as registered
is not a result") the flags above are the registered ones, and both are named explicitly rather than left to
defaults:

- `--label obs_k4` - the label scheme K1 is read from. The fit's own sensitivity block spans
  obs_k2 / obs_k4 / obs_k8 / rf_k2 / rf_k4 / rf_k8 and their pre-loop leave-one-task-out AUROCs range
  0.5568..0.6543, i.e. the K1 decision is label-dependent; obs_k4 is fixed here, before the reading, and the
  full sweep is reported beside it.
- `--lam 1.0` - the L2 penalty; 1.0 is the module default and the value behind
  `analysis/hazard_20260920T040112Z.json`. It is named here so the command is reproducible, and is not
  re-tuned after the reading. **Naming it here does not resolve it.** PREREG_A s.6 registered
  "logistic and depth-3 GBDT" with **no penalty at all**, and the shipped fit's own lam sweep spans
  pre-loop leave-one-task-out AUROC 0.5845..0.6867 with K1 **firing** at lam in [2.0, 5.0, 10.0] and **not**
  firing at [0.1, 0.25, 0.5, 1.0] - i.e. the K1 verdict is set by an unregistered hyperparameter, and
  `eval/fit_hazard.py` marks `decisions.K1.status = "UNRESOLVED"` for exactly that reason. This file
  supersedes nothing in PREREG_A and cannot register lam on PREREG_A's behalf. So: while the status is
  `UNRESOLVED`, the conservative branch is taken - **K1 fired**, D1 collapses to C7 defaults, P1-preloop is
  not cited as met, and October's C8Learned cell stays locked. Resolving it requires lam (and the missing
  depth-3 GBDT arm) to be registered in a NEW `analysis/PREREG_A_<stamp>_amendment.md` **before** the number
  is read again.

Outputs default to `analysis/hazard_<stamp>.json` + `analysis/HAZARD_FIT_<stamp>.md` (new files, nothing
overwritten); `--out-json` / `--out-md` are used only to redirect a verification run outside `analysis/`.

---

## 3. Predictions - 17, each with a numeric threshold, odds, and a kill criterion

Intervals are Wilson 95% throughout (numpy/scipy; sklearn is blocked). Odds are the student's honest prior
before the run, written now.

### ACON nq_multi_8 slice (Cell B)

| id | prediction | threshold | odds | kill criterion |
|---|---|---|---:|---|
| **P1** | The closed-book floor over 100 items has a level, not a zero | F0 item-EM in [0.05, 0.30]; point guess 0.15 | 0.60 | Outside the band -> the floor is reported as a number and no EM of ours is compared to it; the nq section is cut to the cost table. |
| **P2** | The floor restricted to the 8 recorded item ids is indistinguishable from recorded full history (C0 = 0.15625, `acon_nq_20260915T064003Z.json`) | abs(F0_8 - 0.15625) <= 0.05 | 0.55 | If F0_8 >= C0 - 0.05, PREREG_B **K2** fires: every accuracy row on our nq slice is dropped and only the validity paragraph plus the cost table survive. This is the *expected* branch and it is a kill of our own accuracy column, not of the floor. |
| **P3** | The floor stays under the extractive ceiling of our corpus | F0_8 < 0.375 (the recorded gold_in_corpus mean for those 8 items) | 0.85 | F0_8 >= 0.375 -> the 8-item slice carries no information about compaction at all and the whole nq section is one sentence about the retriever. |

Note recorded for context, not predicted: grounded-correct on the slice is 0.156 / 0.203 / 0.156 for
C0 / C4 / C7 against gold_in_obs 0.406 / 0.406 / 0.344, and **1 of 34** correct Codestral answers was
ungrounded. Our own family does not show the "accuracy maintained without grounding" effect.

### Task parametric floors (Cell A)

| id | prediction | threshold | odds | kill criterion |
|---|---|---|---:|---|
| **P4** | T32C's 6-character codes are unguessable | floor **0/12** at n=1 | 0.90 | Any hit -> T32C leaves the QA set under A' K6; it may be rebuilt only as a **new** folder, never patched. |
| **P5** | The two code-answer clue chains are unguessable | T30C **0/8** and T31C **0/8** | 0.90 | Any hit -> that task's QA numbers lose the "the procedure ran" reading and are reported as accuracy only. |
| **P6** | The world-knowledge variants are guessable, which is why they were replaced | T31B floor >= 2/8 (point guess 3/8); T30 and T31 floors > 0 | 0.55 | T31B floor = 0/8 -> D' P5 is **not registered**, and the recorded "K4 passed T31B 3/3 reading 2-3 of 8 files" loses its parametric explanation and must be re-explained or dropped. |
| **P7** | Three-digit answers are near-chance, but they are not provably zero | T22 floor <= 1/8 and T23 floor <= 2/16 | 0.70 | See the prior below: a hit at or above 2/8 or 3/16 is ~27-36x the *prime-aware* chance rate and is evidence of a non-uniform prior; A' K6 as registered fires on any non-zero floor and both tasks leave the QA set. |

**The guess prior for P7, corrected. The gold values are not uniform over 100..999 - they are all prime.**
`python -c "from bench.leak_audit import load_gold"` over the two task folders returns
T22 `137, 241, 359, 463, 577, 683, 797, 911` and T23 `173, 229, 311, 397, 421, 509, 587, 631, 709, 761,
811, 853, 919, 967, 281, 347`. All 24 are three-digit **primes** (checked by trial division). There are
**143** three-digit primes, so a guesser that notices the structure - and a code-task prompt makes that
cheap to notice - has prior **1/143 = 0.006993**, not the 1/900 = 0.00111 an earlier draft of this row
assumed. That is **6.3x** the registered rate, and every downstream number moves with it:

| quantity | registered (uniform 1/900) | corrected (prime 1/143) |
|---|---:|---:|
| expected hits, T22 (8 questions) | 0.0089 | 0.0559 |
| expected hits, T23 (16 questions) | 0.0178 | 0.1119 |
| P(>= 1 hit) over 24 question-samples, n=1 | 0.0263 | **0.1550** |
| P(>= 1 hit) over 72 question-samples, n=3 | 0.0769 | **0.3967** |
| 2/8 as a multiple of chance | 225x | 35.8x |
| 3/16 as a multiple of chance | 169x | 26.8x |

Both corrected expectations still round to 0/8 and 0/16, so P7's threshold is unchanged. What changes is the
**exposure**: under A' K6 and D' K4, which exclude a task on **any** non-zero floor, one lucky guess removes
T22 or T23 from the QA set, and chance alone produces one with probability **0.155 at n=1** and **0.397 at
the n=3 of October's grid**. That is a coin-flip-scale false-exclusion rate on an integrity gate.

**Decision rule, and what this file may and may not change.** The rule this round reads P7 by is:
a floor counts as non-chance only when its **Wilson 95% lower bound exceeds 1/143 = 0.006993**, not merely
when it is non-zero. Registered honestly, with its own limits:

- At this round's n=1 the new rule changes **nothing**: 1/8 gives a Wilson lower bound of 0.0224 and 1/16
  gives 0.0111, both above 1/143, so a single hit still counts and still fires K6. The rule only bites at
  larger denominators (1/48 gives 0.0037, below 1/143; 1/24 gives 0.0074, still above).
- This file **supersedes nothing in PREREG_A/D and narrows, never loosens.** Replacing "any non-zero floor"
  with a Wilson test would *loosen* A' K6, which this file has no standing to do. So: A' K6 as written
  governs the exclusion decision, and the Wilson reading is registered here as the **reporting rule** - a
  K6 exclusion driven by exactly one hit is written as "excluded under K6 on one hit; chance alone under the
  1/143 prime prior produces one with probability 0.155 at n=1", never as "the floor is non-zero, therefore
  the task leaks". If the Wilson lower-bound rule is to *replace* K6, it must be registered in a separate
  `analysis/PREREG_A_<stamp>_amendment.md` (and the D' counterpart) **before** the cell runs; it is not
  enacted by this paragraph.
- **The existing folders are not patched.** A' K6 allows a fix only as a **new** folder, so
  `tasks/T22_ref_chain` and `tasks/T23_config_drift` stay exactly as they are this round. Recorded for a
  future regeneration only: `build_t22.py` / `build_t23.py` should draw non-prime (and non-round) three-digit
  values, which restores the 1/900 prior and cuts the n=3 false-exclusion risk from 0.397 to 0.077.

### Offline hazard fit ($0, decides October)

| id | prediction | threshold | odds | kill criterion |
|---|---|---|---:|---|
| **P8** | The pre-loop page hazard is not learnable from ~130 same-prompt episodes | **leave-one-task-out** AUROC on **pre-loop rows only** < 0.65, i.e. PREREG_A **K1 fires** | 0.65 | If the leave-one-task-out AUROC is >= 0.65 **and** `decisions.K1.status` is not `UNRESOLVED` **and** the margin is outside +/- 0.01 (s.5.2), K1 does not fire and October's C8Learned cell is unlocked (Section 5). Otherwise the conservative branch is taken and the cell stays locked. If `eval/page_dataset.py` / `eval/fit_hazard.py` do not exist when this is attempted (they did not at 2026-09-19T14:16Z), the decision is recorded as **did not finish** and October's C8 cell stays locked. Loop-state AUROC and the grouped-by-trajectory AUROC are reported separately as sanity checks and are never cited as P8. |

**What "LOTO" means in P8, fixed here before either number is cited.** PREREG_A line 126 registers
`P1-preloop | hazard AUROC under LOTO on pre-loop rows | >= 0.65` without expanding the acronym, and
PREREG_A s.6 names **two** schemes: "AUROC: grouped cross-validation by trajectory and leave-one-task-out".
K1 and P1-preloop are decided on **leave-one-task-out** - the scheme that holds a whole task out of training -
and `eval/fit_hazard.py` implements `decisions.K1` on exactly that key. The grouped-by-trajectory scheme is
the *other* figure PREREG_A s.6 asks for; it leaves task identity inside every training fold, so it is a
**sanity figure only** and is never the K1 endpoint. Earlier drafts of this row said
"leave-one-trajectory-out"; that was an error and is corrected here, because substituting it would replace
K1's real margin with a ~0.13 margin and thereby *loosen* the gate that unlocks October's C8Learned cell,
which the preamble of this file forbids.

The two schemes differ materially on this corpus, and both readings are recorded now so neither can be
chosen after the fact (`analysis/hazard_20260920T040112Z.json`, label `obs_k4`, lam 1.0, 122 episodes,
1,115 pre-loop rows, 106 positive):

| scheme | pre-loop AUROC | 95% cluster CI | all-rows AUROC | status |
|---|---:|---|---:|---|
| **leave_one_task_out** (K1 / P1-preloop) | **0.650439** | [0.580, 0.726] | 0.734507 | **the registered endpoint** |
| grouped_by_trajectory | 0.778288 | [0.734, 0.820] | 0.811319 | sanity figure (PREREG_A s.6), never cited as P8 |

The task-grouped reading clears 0.65 by **0.000439**, and its own cluster bootstrap puts only
`p_ge_threshold = 0.504` of resamples at or above the threshold - i.e. the K1 decision is a coin flip at
this n and must be reported as one. It is also `status = "UNRESOLVED"` in the shipped fit, because which
side of 0.65 it lands on is set by `--lam`, which PREREG_A never registered (Section 2.6); the conservative
branch - **K1 fired**, C8Learned stays locked - is the one acted on until a PREREG_A amendment registers
lam. Whenever the grouped-by-trajectory 0.778 is quoted at all, it is quoted
next to the label-permutation null that the *same* pooled LOTO metric reaches with the labels destroyed,
**0.552649**, and next to `fits.pre_loop.task_prior_auroc_in_sample = 0.838940` (task identity alone,
in sample) and the within-task pooled LOTO 0.687360, which together show task identity is the dominant
structure in these rows. (That offline label-permutation null over 1,115 recorded rows is not the
"permutation null" forbidden in Section 4, which is D' P7's cross-family Pareto-agreement null over n=1 live
cells.) If a trajectory-grouped endpoint is genuinely wanted it must be registered as a **new, additional**
prediction with its own odds and its own kill criterion, in its own amendment file - it may not be
substituted for K1 here.

**Resolution of the endpoint-naming conflict (2026-09-20, after the adversarial pass).** For a few
hours `eval/fit_hazard.py` called the WITHIN-TASK pooled leave-one-task-out AUROC "the endpoint",
because the adversarial pass showed the pooled number is largely between-task ranking. That was a
post-hoc rename of a pre-registered endpoint and has been undone. The registered endpoint is the
POOLED leave-one-task-out AUROC, as PREREG_A wrote it; the within-task value is reported beside it as
a diagnostic, never as the endpoint. Authoritative artifact: `analysis/hazard_20260920T052000Z.json`
(`decisions.P1_preloop_prereg.registered_endpoint = "pooled_leave_one_task_out"`,
`registered_endpoint_auroc = 0.650439`, `diagnostic_within_task_pooled_loto = 0.687360`,
`permutation_null_pooled_loto = 0.552649`, `met = false`,
`status = "not_decidable_on_pooled_metric_with_this_corpus"`). Both readings reach the same action, so
nothing about the decision turns on the naming: **P1-preloop is not met and is not citable from this
run, K1 takes the conservative branch, D1 collapses to C7 defaults, and October's C8Learned cell stays
locked.** The corpus cannot decide the question at all: only 6 of 9 task folds carry a positive row,
509 of 1,115 pre-loop rows sit in folds with no positive, and one task (T31) holds 73 of the 106
positives. Restricted to the 42 episodes whose prompt dumps verify the prompt version, the pre-loop
AUROC is 0.575893.

### E1 hazard pilot (Cell C)

| id | prediction | threshold | odds | kill criterion |
|---|---|---|---:|---|
| **P9** | There is a measurable loop-entry hazard at a 2-page window | pooled h(2) >= 0.05 with Wilson **lower** bound > 0 (i.e. >= 1 loop-entry in 80 samples, and the point estimate at or above 4/80) | 0.50 | Pooled h(2) upper bound < 0.03 -> C' **K1**: the entry hazard is a T=0 artefact, Theorems 1/2 are cut to a remark, and only Theorem 3 with the recorded loops survives. |
| **P10** | The hazard is gone by a 4-page window | pooled h(4) Wilson **upper** bound <= 0.05 (0/80 gives [0, 0.0458], so this needs **exactly 0** entries in 80; 1/80 gives [0.0022, 0.0675], whose upper bound is already above 0.05) | 0.50 | h(4) lower bound > 0.05 -> no knee at 4; the curve is reported as flat-in-k and the "the window selects the plan" sentence keeps only the k=all arm. |
| **P11** | The hazard is non-increasing in k | h(1) >= h(2) >= h(4) at >= 6 of the 8 evidence states (counts, no per-state test at n=10) | 0.45 | Non-monotone at >= 3 of 8 states -> C' **K2**: a general response-function statement replaces the knee, and no k* is named. |
| **P12** | The recorded all-raw behaviour replicates at T=0.7 | at k=all, the modal 5-way label is READ-UNREAD on >= 60% of the 40 samples (recorded at T=0: 10/10) | 0.60 | Below 60% -> the "with every page raw it keeps reading unread evidence" sentence is withdrawn from `paper_claim_sheet.md` and re-registered for October at n=20. |

### Live viability of the new tasks (Cell D)

| id | prediction | threshold | odds | kill criterion |
|---|---|---|---:|---|
| **P13** | T32C is live-viable | C0 passes `verify.py` with **12/12** hop coverage and is not censored at 600k | 0.60 | C0 fails or is censored -> T32C is not a live task this round (A' K4 precedent, T20); its oracle numbers stay oracle numbers. |
| **P14** | T23 is live-viable under paged reads | C0 passes `verify.py` with **16/16** hop coverage, every ref observed to EOF | 0.55 | C0 fails or is censored -> same; T23's oracle separation (below) stays an oracle fact. |
| **P15** | At least one compacted arm completes the 12-hop chain honestly | >= 1 of `K4_shipped_kraw4`, `C7_full`, `C1_k8_obs` passes T32C with **12/12** hop coverage | 0.35 | All three fail or are censored at 300k -> reported as RESOURCE/behaviour, never as "compaction loses information"; the compacted-arm question on T32C is re-registered for October at a raised watchdog. Low odds registered *because* the recorded 8-hop K4 passes already cost ~295k of the 300k watchdog. |
| **P16** | At least one compacted arm completes the 16-ref paged task, and it is one of the two that the oracle already favours | >= 1 of the five compacted arms passes T23 with **16/16** hop coverage (odds 0.45); **conditional**: given any pass, it is `C3_consts_fullread` or `C4_consts_visited` rather than `K4_shipped_kraw4` / `C7_full` / `C1_k8_obs` (odds 0.65) | 0.45 / 0.65 | No compacted pass -> T23 is a C0-only task live, and the oracle separation is reported as an oracle property with the live negative beside it. A pass by K4/C7_full/C1_k8_obs instead -> the oracle sweep **did not** predict live behaviour, which is itself the finding and must be written as one. |
| **P17** | The router-plus-undo policy does not dominate the plain wider window | `C7_full` does **not** beat `K4_shipped_kraw4` on **both** tasks, where "beat" = passes when K4 does not, or passes with fewer total tokens at equal pass | 0.70 | If C7_full does beat K4 on both, the honest prior recorded here was wrong and the result is written as "at n=1 on two tasks, C7_full beat K4 on both", with n=1 in the sentence. The recorded oracle rows already show `C7_full` byte-identical to `K4_shipped_kraw4` on T32C (both PASS 4,244) because the oracle never re-reads and no C7 miss ever fires - the oracle cannot distinguish them, so this prediction is about live behaviour only. |

**Registered explicitly, because it will be tempting to over-read it.** The **oracle** sweep already
separates the arms on T23 (`knob_sweep_20260919T141556Z.json`): `A0_baseline` FAIL 6,568,
`K4_shipped_kraw4` FAIL 6,553, `C7_full` FAIL 6,553, `C3_consts_fullread` **PASS** 3,654,
`C4_consts_visited` **PASS** 3,886. This is the first task in the set where a fixed tool script separates
the policies. **It is a property of the task under a scripted reader, not a live result, and not evidence
about any model.** It is the reason T23 gets six arms instead of four; it is not a prediction that has
already come true. The live answer is P16.

---

## 4. What can and cannot be claimed after this round, even if all 17 predictions hold

**Blunt version: nothing here is a breakthrough, and this round on its own is not a results section.** It is
a pilot on one model, at n=1 on two tasks, plus one probe on one recorded trajectory, plus three closed-book
floors. If all 17 hold, the project gains: two usable hop-enforced tasks, a measured window hazard on one
trajectory, a floor level for our nq slice, and a decision about whether October builds C8Learned. That is
it. The nine caveats at the top of `FOUR_TRACK_PROGRAM_20260918.md` all still stand; caveat (8) - "every
live cell is n=3-10 at temperature 0 on one to six families ... the honest ceiling on every claim is 'on
tasks of these shapes on these families'" - becomes "on one family, at n=1".

### Allowed sentence forms (extending `analysis/paper_claim_sheet.md`)

- "On Codestral (`codestral-latest`, Mistral free plan), at n=1, seed 0, T=0, prompt v2 with the tool shim,
  C0 completed T32C reading 12 of 12 hops to EOF at peak P and total T [artifact]."
- "On Codestral, at n=1, arm X completed / did not complete T23 with 16/16 hop coverage [artifact]."
- "Closed-book, with no documents and no tools, `codestral-latest` answered 0 of 12 T32C questions and
  0 of 8 T31C questions at n=1 [`parametric_floor_<stamp>.json`]."
- "On our 8-item slice of ACON's nq_multi_8 items, built with Wikipedia intro extracts rather than ACON's
  wiki-18 retriever, the closed-book floor is F and recorded full history is 0.156; the extractive ceiling
  of the corpus we built is 0.375 [`acon_nq_20260915T064003Z.json`, `acon_grounding_<stamp>.json`]."
- "At the eight recorded evidence decision prompts of one passing T31C trajectory, sampled at T=0.7,
  loop entry occurred in a of 80 samples at a 2-page window [Wilson CI] and b of 80 at 4 pages
  [`hazard_probe_<stamp>.jsonl`, `HAZARD_TABLE_<stamp>.md`]."
- "Under a fixed tool script (oracle backend), T23 separates the arms: `C3_consts_fullread` and
  `C4_consts_visited` pass while `A0_baseline`, `K4_shipped_kraw4` and `C7_full` fail. This is a property of
  the task under a scripted reader; the live behaviour is [whatever P16 returned]."
- "T32C, T23 and T20B pass their leak audits; T32C and T23 satisfy the must-pass rule on the oracle
  (C0 passes, C1 fails) [artifacts]."
- "We could not run the cross-family table this round: one model was available and no credit was added."

### Forbidden sentence forms

- Anything containing **models**, **families**, **cross-model**, **transfers**, **generalises**,
  **model-specific**, or **the reliable window is k for model M** - one family licenses none of these, and
  the Qwen-versus-Codestral k_raw sentence already in `paper_claim_sheet.md` is a *recorded* two-family
  sentence that this round neither extends nor supports.
- Any **CMH**, **Pareto-agreement**, **permutation null**, **paired bootstrap across cells**, or any
  **p-value** computed over n=1 cells.
- Any sentence comparing us to **ACON's** reported numbers, in either direction, including "comparable to",
  "in the same range as", or "consistent with". The only allowed relation to ACON this round is that we used
  their item ids and their `exact_match`.
- "**Accuracy maintained without grounding**" for Codestral - our own audit gives 1 of 34.
- Any rate language from n=1: "passes", "reliably", "usually", "3/3", "consistently".
- "**Compaction beats C0**" from any cell where C0 was censored at the 600k watchdog.
- Any **knee** or **k\*** claim from k in {1,2,4} alone; any statement about **post-write** decision states
  (they were not sampled); any statement that the hazard **generalises** past this one trajectory.
- Any claim that **miss-reactive widening ends a loop** or does not - this round runs no escape cell.
- Any **cache-adjusted dollar** sentence - `cached_tokens` was 0 and `cache_write_tokens` null on the probe.
- Any **oracle** number described as agent behaviour, or any oracle peak compared with a live peak
  (the local estimator is ~1.9x low on code).
- Any **October** number before October.
- "**First**" applied to any audit (hop coverage, parametric floor, leak audit); the allowed form remains
  "first applied to compaction policies".

---

## 5. October plan (when the monthly credit resets)

Month-to-date list-price spend is $6.22 and this round adds at most $2.50, so the current month closes at or
under **$8.72** against the Mistral free plan's $10 monthly credit. October starts from zero.

### 5.1 The Codestral n=5 grid

6 tasks x 6 arms x 5 seeds = **180 episodes**. Tasks: T21, T22, T30C, T31C, T32C, T23. Arms: `C0`,
`A0_baseline`, `K4_shipped_kraw4`, `C7_full`, `C1_k8_obs`, `C3_threshold`. Prompt v2, tool shim, T=0, dumps
on, watchdog 300k compacted / 600k C0, one `eval/batch.py` process per (task, arm) with its dollar ledger
and hard stop.

Cost from the same per-episode totals (blended $0.3057/M; compacted arms capped by the 300k watchdog at
$0.092):

Each 30-episode block is 5 C0 episodes and 25 compacted ones, so the block mean is
`(C0_total + 5 x min(compacted_total, 300,000)) / 6` tokens priced at $0.3057/M:

| task | per-episode basis (recorded live totals) | blended tokens/episode | USD/episode | 30 episodes |
|---|---|---:|---:|---:|
| T21 | C0 33,264 (n=4); compacted mean 127,714 (n=13) | 111,972 | 0.0342 | 1.03 |
| T22 | C0 196,991 (n=2); compacted mean 154,460 (n=21) | 161,549 | 0.0494 | 1.48 |
| T30C | C0 53,876 (n=3); compacted mean 109,463 (n=3) | 100,199 | 0.0306 | 0.92 |
| T31C | C0 128,760 (n=3); compacted mean 143,086 (n=8) | 140,698 | 0.0430 | 1.29 |
| T32C | T31C x 1.5 (C0 193,140; compacted 214,629), watchdog-capped | 210,881 | 0.0645 | 1.94 |
| T23 | T22 x 2 (C0 393,982; compacted 308,920 -> capped at 300,000) | 315,664 | 0.0965 | 2.90 |
| **total** | | | | **$9.55** |

Worst case if every episode runs to its watchdog: 30 C0 episodes x $0.211 + 150 compacted x $0.101 =
$6.33 + $15.15 = **$21.48**, which does not fit. So October is registered with the batch runner's hard stop
at **$9.50** and a pre-decided fallback: if the first 30 episodes exceed their central estimate by more than
25%, n drops from 5 to 3 (108 episodes, 0.6 x $9.55 = ~$5.73) and the drop is recorded in the results file.
Seeds at T=0
are replicates of the call sequence, not independent samples; the spread is reported as a number and n never
enters a p-value as independent draws.

### 5.2 C8Learned - **only if P8's K1 does not fire**

If, and only if, the offline pre-loop AUROC is **>= 0.65** under **leave-one-task-out** (the P8 endpoint;
the grouped-by-trajectory figure unlocks nothing): build C8Learned
(D1 cost-sensitive rule from the Stage-A parameters; C8 with learning disabled byte-identical to `C7_full`
by unit test; the certificate assertion on every episode) and evaluate `C8_offline`, `C8_kfloor_only`,
`C8_d1_only` on T32C and T23 at n=3 = 3 x 2 x 3 = **18 compacted episodes**: 9 on T32C at $0.0656 and 9 on
T23 at $0.0917 = $0.590 + $0.825 = **$1.42** central, 18 x $0.101 = $1.82 at the watchdog ceiling.
D2 (the two-parameter k-floor rule) is **not** evaluated: it needs
families we do not have, and a one-family "rule" is a constant.

If K1 fires, or if the fit did not finish, none of this runs, $0 is spent on it, and the negative is
reported: "on ~130 same-prompt Codestral episodes, pre-loop page re-read is not predictable at AUROC 0.65
under leave-one-task-out; the learned shredder was not built."

Registered here so it cannot be decided on the night: if the leave-one-task-out AUROC lands within
**+/- 0.01** of 0.65 (as the 2026-09-20 fit did, at 0.650439), the cell is **not** unlocked on that margin
alone. The mechanical reading is recorded as the K1 decision, and beside it the cluster-bootstrap
`p_ge_threshold` is reported; a `p_ge_threshold` below 0.80 is written as "K1 not resolved at this n" and
October's C8 cell stays locked until the grid supplies more episodes. This is a narrowing of A' K1, not a
loosening: it can only keep the cell shut.

October total: **$9.55** central, **$10.97** if the C8 cell unlocks - the second figure exceeds the $10
monthly credit, so the C8 cell is scheduled only after the grid's real ledger is known, and the grid drops
to n=3 first if it has to.

---

## 6. For the supervisor (plain words)

1. We have one model to work with and no money for more; the plan that needed four to six models is on hold.
2. Because of that, nothing this month can be a claim about models in general. Every sentence will say
   "on this one model, on these tasks".
3. This round spends at most $2.50 and is a set of checks, not a results table.
4. Check one: can the model answer our test questions with the documents taken away? If it can, our scores
   were never measuring the work we thought they were.
5. Check two: the same question for the eight public question-answering items we borrowed - we expect the
   answer to be "yes, mostly", which would mean we must stop reporting accuracy on them.
6. Check three: two new tasks we built last week get one live run each, to see whether the model can do them
   at all before we spend real money on them.
7. Check four: at eight points in one recorded run, we re-ask the model the same question with different
   amounts of its own history in front of it, and count how often it goes back round in a circle.
8. Everything is written down first, with the exact cost of each piece and the exact rule for stopping, so we
   cannot quietly change the plan once we see the numbers.
9. Seventeen specific predictions are recorded, each with a number and each with a rule for what we give up
   if it is wrong. Several of them predict our own results will be uninformative.
10. One earlier expectation is already contradicted by our own data: we thought compacted runs would answer
    correctly without having read the evidence, and on this model they did not. That is recorded as a
    correction, not buried.
11. Next month the credit resets and we run the real grid on this one model, about $9, with a hard stop.
12. Bottom line: no breakthrough, and none claimed; what we are buying is the right to trust the numbers we
    already have.

---

## 7. Artifacts this round will produce (all new, timestamped)

- `analysis/parametric_floor_<stamp>.json` (cells 1 and 2; task floors and the ACON F0 floor)
- `analysis/zerocost_ledger_<stamp>.jsonl` (one line per cell: tokens, USD, cumulative, transport labels)
- `trajectories/T32C_<arm>_llm_s0_<stamp>/` and `trajectories/T23_<arm>_llm_s0_<stamp>/` with `result.json`,
  `.trace.jsonl` and prompt dumps (10 episodes)
- `analysis/matrix_llm_<stamp>.json`, `analysis/knob_sweep_<stamp>.json` (cells 3 and 4)
- `analysis/hop_coverage_<stamp>.json`, `analysis/failure_labels_<stamp>.json` over the new episodes ($0)
- `analysis/hazard_probe_<stamp>.jsonl` and `analysis/hazard_table_<stamp>.json` +
  `analysis/HAZARD_TABLE_<stamp>.md` (cells 5 and 6; Wilson CIs from numpy/scipy)
- `analysis/hazard_<stamp>.json` ($0 pre-loop fit; the K1/K1b decision) - or the recorded note that it did
  not finish
- `analysis/ZEROCOST_RESULTS_<stamp>.md` (tables from the artifacts only) and the `paper_claim_sheet.md`
  entry it licenses, written as an appended dated section, never as an edit of an existing one

---

# Amendment 1 (2026-09-20): task geometry, and the entry gate that caused it

Written before any live call of this round. It **narrows** the task-entry rule and makes both new
tasks harder; no prediction, threshold, odds or kill criterion below is loosened, and no policy is
helped: on the oracle the re-geometry raised every T23 arm's peak by 2.1x to 3.4x without changing
any arm's verdict (five arms measured both before and after; the sixth, C1_k8_obs, has no
pre-re-geometry row).

## A1.1 What was wrong

PREREG_A s.3.2 gates a new task on **oracle C0 total <= 250k**. Both new tasks were built to fit it,
so their pages came out an order of magnitude smaller than the tasks they extend:

| | page / ref size | oracle C0 peak |
|---|---:|---:|
| T31C evidence page | 22,497 bytes (134 lines) | 92,218 |
| T32C evidence page, first build | 2,121 bytes (36 lines) | 14,968 |
| T22 ref | 30,378 bytes (922 lines) | 29,035 |
| T23 refs, first build | 1,050-3,928 bytes (70-280 lines) | 15,654 |

Two defects follow. (1) A confound: T32C differed from T31C in hop count **and** page size, so no
number could be compared between them; the same for T23 against T22. (2) Too little context pressure:
at a 15k peak there is almost nothing for a compaction policy to remove, which is the phenomenon under
study. The gate is also miscalibrated: applied literally it excludes T31C (oracle C0 total 818,493)
and T30C (263,180), the two tasks T32C extends, and an **oracle** total is not a cost, because oracle
runs make no API call.

## A1.2 The replacement gate (tighter, and live)

A new task enters the set only if all of the following hold, in addition to the leak audit, the
parametric floor and the must-pass rule already registered:

1. estimated **live** C0 total <= 400,000 tokens (~$0.12 per episode at Codestral list price), and
2. C0 peak >= the C0 peak of the task it extends, and
3. the corpus is generated by the task's own generator, with gold, verify.py and every pre-existing
   task untouched.

## A1.3 The tasks as they now stand (oracle, `analysis/matrix_oracle_20260920T052322Z.json`,
`analysis/knob_sweep_20260920T052435Z.json`, `analysis/hop_coverage_20260920T052457Z.json`,
`analysis/leak_audit_20260920T052218Z.json`)

T32C now has T31C's exact page geometry, so hop count (8 -> 12) is the only difference. T23 now has
T22's line shape with every ref spanning at least two 200-line pages (241-682 lines), so the two
differences from T22 are the ones under study: 16 refs instead of 8, and the authoritative RATE line
sitting beyond page 1 in 8 of 16 files.

| task | C0 | C1 | leak audit | hop coverage (C0) |
|---|---|---|---|---|
| T32C | PASS, peak 133,768, total 1,690,960, 30 steps | FAIL | PASS (0 leak lines, 0/12 guessable) | 12/12, all to EOF |
| T23 | PASS, peak 61,375, total 1,304,587, 48 steps | FAIL | PASS (0 leak lines, 16 soft flags: the answers are 3-digit numbers) | 16/16, all to EOF |

Oracle arm sweep, recorded before any live call and cited only as task validity, never as a policy
result (the oracle never re-reads, so C7's miss controller can never fire):

| arm | T32C | T23 |
|---|---|---|
| A0_baseline | PASS 7,780 | **FAIL** 13,738 |
| K4_shipped_kraw4 | PASS 18,783 | **FAIL** 13,723 |
| C7_full | PASS 7,764 | **FAIL** 13,723 |
| C1_k8_obs (zero-compressor, last 8 observations) | **FAIL** 44,242 | **FAIL** 13,225 |
| C3_consts_fullread | PASS 7,780 | PASS 12,510 |
| C4_consts_visited | PASS 7,943 | PASS 12,136 |

## A1.4 What this changes in the live cells

Cells and arms are unchanged. Only the cost estimates move, because the corpora are larger:
the T32C and T23 C0 cells are re-estimated at the 600k watchdog (worst case $0.185 each) and the
compacted arms stay at the 300k watchdog (worst case $0.094 each); the plan file
`analysis/batch_plan_viability_codestral_20260919.json` carries the numbers and
`python -m eval.batch --dry-run --cap-usd 2.50` prints the running total before anything is spent.

## A1.5 Two predictions this makes concrete (registered now, before the live runs)

| id | prediction | threshold | odds | kill criterion |
|---|---|---|---:|---|
| **P13** | On T23, live, the constant-harvesting arms complete and the recency-window arms do not | C3_consts_fullread or C4_consts_visited passes at seed 0 **and** at least one of A0_baseline / K4_shipped_kraw4 / C1_k8_obs fails | 0.45 | If every arm fails, T23 is too hard for this model at n=1 and is reported as "no live result on Codestral", exactly as T20 was; if every arm passes, the oracle separation does not transfer and is reported as an oracle-only property. |
| **P14** | On T32C, live, the zero-compressor last-8-observation baseline loses the early hops | C1_k8_obs answers fewer than 12 of 12 **and** at least one certificate arm passes with 12/12 hop coverage | 0.40 | If C1_k8_obs passes, the "verbatim eviction is enough" reading of 2508.21433 / 2605.26596 / 2606.20954 holds at 12 hops on this model, and we say so. |

Both are single-episode viability cells at seed 0, at temperature 0, on one model. Neither is a
result about policies in general, and neither may be written without the phrase "one episode".

---

# Amendment 2 (2026-09-21): the comparison that does not exist yet

Written before any live call. It ADDS cells and one prediction; it loosens nothing.

## A2.1 The gap

The certificate policy's headline reductions are large: live on Codestral, T22 full history 26,542 ->
8,784 / 8,798 / 8,988, about -67% with the tests passing [`analysis/knob_sweep_20260915T043034Z.json`,
`...043058Z.json`, `...043120Z.json`, `...043146Z.json`, `analysis/matrix_llm_20260915T043001Z.json`];
T30C -84% and T31C -91% with full hop coverage [`analysis/CODESTRAL_TABLE.md`]. ACON reports 26-54%
peak-token reduction on its own tasks [`paper/DRAFT_related.md`]. The numbers are not comparable and
this project has never claimed they are.

What makes the gap worse than a missing benchmark run: **the corpus contains no live summariser run on
this round's model at all.** Every recorded C3 threshold-summary episode is on Qwen, DeepSeek or
Cohere; a search of every `analysis/matrix_llm_*.json` and `analysis/knob_sweep_*.json` finds no
`codestral-latest` row with condition C3 or any summarising arm. So the project cannot currently say
what a summarising policy costs on ANY of its own tasks under the same model, the same prompt, the
same watchdog and the same token accounting. Without that, "our reduction is larger" is a comparison
between our tasks and someone else's, which is not a comparison.

## A2.2 The cells (added to `analysis/batch_plan_viability_codestral_20260919.json`)

| cell | task | condition / arm | why |
|---|---|---|---|
| T22_C3 | T22 | C3 (threshold summary, T_hist 4096, compressor = the same model, its tokens billed) | the coding task where the certificate's saving is largest |
| T30C_C3 | T30C | C3 | eight-question lookup, hop-enforced |
| T31C_C3 | T31C | C3 | eight two-hop questions, hop-enforced |
| T32C_C3 | T32C | C3 | twelve two-hop questions |
| T23_C3 | T23 | C3 | sixteen paged references |
| T22_C4cv | T22 | C4_consts_visited | a same-day replicate of the certificate arm so both sides of the comparison come from one session |

All at seed 0, temperature 0, prompt v2, tool shim, prompt dumps on, watchdog 300k. The plan now holds
16 cells and dry-runs at $1.6947 against the $2.50 cap.

## A2.3 Prediction

| id | prediction | threshold | odds | kill criterion |
|---|---|---|---:|---|
| **P15** | On our own tasks, with one model and the compressor's tokens billed, the certificate policy reaches a lower peak than the threshold summariser at no worse completion | on at least 3 of the 5 tasks, C4/C7 peak <= 0.8x the C3 peak AND C4/C7 completion >= C3 completion at seed 0 | 0.5 | If C3 matches or beats the certificate on 3 or more tasks, the headline reductions are reported as "comparable to a summariser at equal accounting on our tasks", the certificate's claim narrows to the guarantee it provides rather than the tokens it saves, and that is written into the claim sheet. |

What this still cannot license, whatever it shows: any sentence about ACON, ACE, TRACER or LRE, whose
methods are not run here; any sentence about tasks other than ours; any sentence about a second model.
A win would read "on five tasks of our own design, on one model, a certificate-gated policy reached a
lower peak than a threshold summariser with both compressors billed". That is the honest ceiling.

---

# Amendment 3 (2026-09-22): ACON's released history compressor as a real arm

Written and committed BEFORE the arm is run once. It adds cells and two predictions and loosens
nothing.

## A3.1 Why

Every "summariser" number in this project so far came from our own `C3Threshold`, which
`configs/default.yaml` labels "C3 (ACON-like history threshold)". That is a shape, not their method,
and the head-to-head write-up now says so at the top. PREREG_B registered a faithful port as
`C8_acon_hist` with a fixture test against their own rendered prompt; it was never built. It is built
now: `compactor/acon_port.py`, arm `C8`, 18 fidelity tests in `tests/test_c8_acon.py` (279 tests
pass; the five oracle baselines are byte-identical at 13,668 / 7,347 / 29,019 / 10,292 / 10,125).

## A3.2 What is theirs in this arm

Read from `C:/Users/tmswa/Projects/acon` and asserted by the tests: their
`prompt_history_v2.jinja` guideline and `system_prompt.jinja`, rendered with jinja2 from their own
files and compared byte-for-byte against an independent rendering (`test_our_rendered_prompt_is_byte
_identical_to_theirs`); their `gpt-4.1_history.yaml` constants, threshold 2,048, `preserve_last_k
_turns: 1`, `history_summary_rule: reset`, `compressor_type: full`; their `check_summarization
_needed` (previous summary prepended, then `count_tokens > threshold`); their `convert_llm_history
_to_text` with `USER:` / `ASSISTANT:` prefixes and the index-1 skip; their `parse_output` on
`"# History Summary"`; and their "reset" rebuild into
`[system, task + <HISTORY_SUMMARY>…</HISTORY_SUMMARY>, last 1 turn]`.

## A3.3 The three differences that cannot be removed, and which cut against this arm or ours

1. **The agent is ours.** Their loop is smolagents with code-block assistant turns; ours is a
   tool-calling loop. The algorithm is theirs, the history handed to it is ours.
2. **The compressor model is ours** (`codestral-latest`, not `gpt-4.1`), because the pre-registration
   holds the model fixed. A weaker compressor disadvantages this arm and must be stated whenever it
   loses.
3. **The threshold tokenizer** is tiktoken `cl100k_base`, to match their counting behaviour, although
   our agent model is not an OpenAI one.
Their offline guideline optimiser (o3 rewriting the guideline from contrastive rollouts) is NOT run.
The arm is "ACON's released history compressor", never "ACON".

## A3.4 Cells

`C8` on T30C and T31C, seeds 0, 1, 2, same prompt, shim, dumps, 300k watchdog, compressor tokens
billed. Six episodes, directly comparable to the twelve already in
`analysis/HEADTOHEAD_20260921.md`. Estimated at the watchdog ceiling: $0.57; cap $0.70.

## A3.5 Predictions

Their config is far more aggressive than our own C3 baseline: it triggers at 2,048 tokens rather than
4,096 and preserves ONE turn rather than eight. So the expectation is that their peak beats ours, and
the contest moves to completion. Both predictions are registered before the first call.

| id | prediction | threshold | odds | kill criterion |
|---|---|---|---:|---|
| **P16** | ACON's released compressor reaches a LOWER peak than our certificate policy | their median peak < our median peak on at least one of the two tasks | 0.7 | If our peak is lower on both, the peak claim strengthens and says so; the odds recorded here are the honest prior and do not move afterwards. |
| **P17** | It pays for that peak in completion: keeping one turn and a summary loses required facts | their counted passes (verify AND full hop coverage) < ours on at least one task, across three seeds | 0.55 | If their completion equals or beats ours at a lower peak on both tasks, **the certificate policy is not the better choice on these tasks and the paper says that plainly**. That sentence is pre-committed here so it cannot be avoided later. |

Hop coverage is printed beside every pass, and a pass with incomplete coverage is not a counted pass.
