# Adaptive shredder = a method chooser with undo (policy C7) — plan v2, 2026-09-15

Status: PLAN, nothing built. Every arm is a NEW named config; `configs/default.yaml`, tasks,
verify.py, gold and the Qwen/Codestral tables stay untouched. Model fixed: codestral-latest,
prompt v2, tool shim on. Hard budget for this plan: $2.50 of the remaining ~$5.50 Mistral credit.

## 1. The idea in one paragraph

We have six compaction methods (C0 keep-all, C1 last-k, C2/C3 LLM summary, C4 harvest-and-free,
C6 leave-on-disk pointer, plus the extractive clip). Each one is a *global* choice today: an episode
runs under one method from start to finish. C7 makes the choice **per observation** (each tool
output) using signals the policy can already see, and **re-decides** when the agent's behaviour
shows the choice was wrong, by restoring the original text (undo) and changing the rule that
produced it. Nothing about the safety gate changes: a file is freed only after a certificate that
traces the kept note back to that file.

## 2. The method table

Each observation gets exactly one treatment at the time it leaves the raw window. The chooser reads
the table top to bottom and takes the first row whose condition holds.

| # | condition (all observable at decision time) | method applied to this observation | certificate required | cost of the method itself |
|---|---|---|---|---|
| M1 | a fact was harvested from it AND `dump_supports_fact` links the fact to this dump | **FREE** → sketch = path + facts (C4) | yes, existing gate + invertibility | 0 |
| M2 | classified PROSE and a query is known | **SENTENCE STUB** → path + the 1–3 sentences with highest query overlap (`_harvest_prose_answer`) | kept sentences must be verbatim substrings of the dump | 0 |
| M3 | classified PROSE, no query, budget pressure ≥ high | **LLM SUMMARY** of this dump only (C3 machinery, `compactor/summarise.py`) | summary must contain every slot fact value that this dump supports (invertibility over the summary) | compressor tokens, counted in total |
| M4 | it is an ACK (write/edit/finish confirmation, < 200 chars) | **DROP** (a one-line diary entry) | none needed: acks carry no facts | 0 |
| M5 | it is on disk (a `read_file` of a workspace path) AND budget pressure ≥ high | **POINTER** → path + line range + first line (C6) | none: the text is recoverable by re-reading | 0 now, a re-read later |
| M6 | anything else | **CLIP** → extractive keep (anchored lines first) | anchored lines never truncated | 0 |
| M0 | inside the raw window (the last `k_obs` observations) | **RAW** (C0) | — | the peak |

"Budget pressure" = estimated context tokens / episode context budget, in three bands (low < 0.5,
mid, high ≥ 0.8). The bands are the only tunables and are fixed before any live run.

## 3. The undo-and-re-decide rule (what makes it adaptive)

The policy keeps `raw_backup` for every observation it shreds and records every read in `visited`.
Signals and responses:

| signal | meaning | response | bound |
|---|---|---|---|
| U1 the agent **re-reads a path** that was shredded by M1/M2/M3/M5 (same path, overlapping offset) | the note was not enough | **undo**: restore `raw_backup` for that step, pin it raw for `w=4` steps; `k_obs += 1`; **demote** the rule that shredded it for this *text class* (M1→M6, M2→M6, M3→M6, M5→M6) for the rest of the episode | `k_obs ≤ k_max=6` |
| U2 a **text-only turn** (the harness nudge fires) right after a free | the agent lost its footing | `k_obs += 1` | same |
| U3 the agent **acts on a note**: a write/edit whose content contains a slot fact value whose source dump is already freed | the note was enough | after `w` steps, `k_obs -= 1`, re-promote the demoted rule for that class | `k_obs ≥ 1` always (COST_FLOOR: below one raw observation every model thrashes) |
| U4 budget pressure enters *high* | cost is the problem now | allow M3/M5 rows (they are gated on pressure) | — |

Every response is logged as a `compact_events` entry (`unfree`, `demote`, `promote`, `widen`,
`narrow`) with the step index, so a trajectory shows the chooser's path: which method each
observation received, and every change of mind.

`k_obs` starts at 2. Prediction: on Codestral it settles at 3–4 by itself (today those are set by
hand); on Qwen it would stay at 2.

## 4. The classifier (no model call)

`compactor/router.py: classify(step) -> STRUCTURED | PROSE | ACK | LOG | UNKNOWN`

- ACK: tool is write_file/edit_file/finish, or output < 200 chars starting with "wrote"/"edited".
- STRUCTURED: ≥ 30% of lines match `NAME = value`, `key=value`, `{{...}}`, `def `/`class `, JSON/YAML shapes.
- LOG: ≥ 30% of lines start with a timestamp or level token (ERROR/WARN/INFO).
- PROSE: ≥ 60% of lines are sentence-like (> 6 words, ends with `.`), symbol density low.
- UNKNOWN otherwise. Ties: STRUCTURED beats PROSE (code with docstrings is code).

Calibration set: 40 hand-labelled samples drawn from T22 refs, T20 packets, T30 corpus, T31
evidence, NQ wiki extracts, pytest outputs, write acks. Target ≥ 95% agreement; stored in
`tests/fixtures/router_labels.json` so the test is reproducible.

## 5. What stays exactly as it is
Protected slots, coverage gate, invertibility check, same-path delta, hitting-set/unique cover,
retroactive cover through `dump_supports_fact`, the `read_file` 400-line cap, all task files,
verify.py, `configs/default.yaml`. With router and undo switched off, C7 must reproduce C4
byte-for-byte in the oracle (S0 below).

## 6. Implementation steps

| step | what | files | check |
|---|---|---|---|
| S0 | `C7Chooser(C4Adaptive)` with `router=False, undo=False`; `make_policy("C7")`; arm `C7_off` | compactor/policies.py, eval/knob_sweep.py | oracle T20/T21/T22/T30/T31 == A0 exactly (`tests/test_c7_regression.py`) |
| S1 | Undo on re-read (U1) + dynamic `k_obs` (U2, U3), observation-only raw tail | compactor/policies.py | unit tests with synthetic re-reads; oracle unchanged (the oracle never re-reads) |
| S2 | Classifier + fixture + test | compactor/router.py, tests/ | ≥ 95% on the 40 samples |
| S3 | Method table rows M2, M4, M5, M6 (M1 is C4 today; M3 last) | compactor/policies.py, harness/slots.py | unit test per row; every freed step has a certificate event |
| S4 | M3 LLM-summary row, gated on pressure, compressor tokens counted | compactor/summarise.py hook | oracle NQ subset (ASCC_PROSE=1) |
| S5 | Arms: `C7_off`, `C7_undo_only`, `C7_router_only`, `C7_full`, `C7_full_nollm` | eval/knob_sweep.py | — |
| S6 | Oracle sweep (free): five tasks × five arms + NQ 40-question subset | analysis/knob_sweep_<ts>.json | pre-registered: `C7_off` == A0; `C7_full` ≤ A0 peak on every task; NQ EM ≥ C4's |
| S7 | Live on Codestral, n=3: T21, T31, T22, NQ-20 × {A0_baseline, K4_shipped_kraw4, C7_undo_only, C7_full}. Watchdog 600k. ≈ 48 episodes ≈ 2.5M tokens ≈ $1.00; loop cost bounded by the watchdog | analysis/ | numbers only from finished runs |
| S8 | Write-up: "A method chooser with undo" section; CODESTRAL_TABLE and claim sheet from artifacts | analysis/, paper/ | — |
| S-lit | Related-work check before any novelty claim: search for per-observation method routing with undo in the 2026 set (VISTA, ACE elasticizer, Slipstream, Addressable Recall Compaction, AGORA) and ACON; record the answer in paper/OUTLINE.md | paper/ | one paragraph, cited |

Order: S0 → S1 → S2 → S3 → S5 → S6 → S7 → S8, with S4 and S-lit in parallel where free.
S0+S1 alone (undo + dynamic window) are a complete result if the rest slips.

## 7. Pre-registered predictions and kill criteria

| id | prediction | pass | if it fails |
|---|---|---|---|
| P1 | `C7_undo_only` on Codestral T31: 3/3, median peak between k_raw=2 (6,943) and k_raw=4 (17,590), `k_obs` ends at 3–4 without being set | as stated | undo does not stop the loop → reported; chooser continues without U1 |
| P2 | `C7_undo_only` on T21: completion ≥ 2/3 (from 1/3) | ≥ 2/3 | T21 failures are not window failures → reported |
| P3 | `C7_full` on NQ-20 (prose): EM ≥ C0 − 0.05 (C4 today is −0.125) with total tokens < C0 | as stated | prose rows M2/M3 rejected for the paper |
| P4 | no regression: `C7_full` keeps 3/3 on T22 and T30 with peak ≤ 1.10 × the C4 arm | holds | tune `w` once, re-run once, then report whatever it shows |
| P5 | `C7_full` total tokens ≤ A0 total on every task where A0 looped (loops cost 250–575k) | holds | — |
| P6 | the chooser's log shows at least one demote or undo in every failed-under-C4 task, and none in T30 | holds | if it never fires, the "adaptive" claim is dropped |

Paper success = P1 + P4 + P6. The others are bonuses; every failed prediction is written up as a finding.

## 8. Timeline and budget
- Day 1: S0, S1, unit tests, oracle regression. $0.
- Day 2: S2, S3, S5, S6 oracle sweep, S-lit. $0.
- Day 3: S4 if time, then S7 live. ≤ $1.50 all-in.
- Day 4: S8. $0.
Hard stop at $2.50 spent. What is measured by then is what gets reported.

## 9. Risks, stated plainly
- The chooser can look good on peak and bad on total if M3 (LLM summary) fires often. Both are reported; P5 guards it.
- Undo raises the peak at the worst moment (when the agent is confused). `k_max=6` and P4 bound it.
- Misrouting mixed files (code with docstrings). STRUCTURED wins ties; P4 catches damage on T22.
- T20 on Codestral is a model limit (13 runs) and is not in scope here.
- Rule tables are hand-made. A learned chooser (bandit over methods) needs hundreds of episodes and is future work, stated as such.
