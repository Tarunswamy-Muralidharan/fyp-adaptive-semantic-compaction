# Codestral (Mistral free plan) — consolidated live results, 2026-09-15

Model `codestral-latest` via api.mistral.ai. Peaks are API-reported prompt tokens (max over steps). Prompt = **v2** unless noted; tool shim = ASCC_TOOL_SHIM=1 from the core-table re-run onward. User direction: Codestral is the project's model from 2026-09-15; Qwen tables are frozen as recorded.

## T22 ref_chain (grep off, shell = pytest only, README + target pinned, opaque test)
| task | arm | peak | vs C0 | total | steps | verify | artifact |
|---|---|---:|---:|---:|---:|:--:|---|
| T22 | C0 full history | 26,542 | — | 182,225 | 15 | pass | `matrix_llm_20260915T043001Z.json` |
| T22 | A0_baseline | 27,055 | +1.9% | 187,190 | 16 | pass | `knob_sweep_20260915T043034Z.json` |
| T22 | C4_consts_visited | 8,784 | -66.9% | 77,342 | 14 | pass | `knob_sweep_20260915T043058Z.json` |
| T22 | C4_consts_visited | 8,798 | -66.9% | 77,507 | 14 | pass | `knob_sweep_20260915T043120Z.json` |
| T22 | C4_consts_visited | 8,988 | -66.1% | 81,119 | 15 | pass | `knob_sweep_20260915T043146Z.json` |
| T22 | C4_consts_visited | 8,729 | -67.1% | 22,105 | 14 | pass | `knob_sweep_20260915T043633Z.json (prompt v2a)` |
| T22 | C4_consts_visited | 8,729 | -67.1% | 22,078 | 14 | pass | `knob_sweep_20260915T043649Z.json (prompt v2a)` |
| T22 | C4_consts_visited | 8,729 | -67.1% | 22,140 | 14 | pass | `knob_sweep_20260915T043706Z.json (prompt v2a)` |

consts-only + visited: 6/6 pass across v2 and its ablation v2a, peak 8,729–8,988 (−66 to −67% vs C0). Default-prompt runs (2/7 pass, same peaks) are in SESSION_LOG; the failures were the model emitting the default prompt's other-task example strings as fake tool output.

## Core table, C0 vs shipped C4 (prompt v2 + tool shim), n=1 each
| task | cond | peak | total | steps | verify | artifact |
|---|---|---:|---:|---:|:--:|---|
| T20 | C0 | 91,482 | 835,333 | 19 | FAIL (watchdog_tok) | `matrix_llm_20260915T045920Z.json` |
| T20 | C4 | 12,250 | 114,540 | 19 | FAIL (verify_faile) | `matrix_llm_20260915T045920Z.json` |
| T21 | C0 | 3,798 | 32,496 | 14 | pass | `matrix_llm_20260915T045920Z.json` |
| T21 | C4 | 12,137 | 217,386 | 45 | FAIL (verify_faile) | `matrix_llm_20260915T045920Z.json` |
| T30 | C0 | 48,813 | 52,160 | 11 | pass | `matrix_llm_20260915T045920Z.json` |
| T30 | C4 | 7,597 | 50,788 | 20 | pass | `matrix_llm_20260915T045920Z.json` |
| T31 | C0 | 88,596 | 127,294 | 19 | pass | `matrix_llm_20260915T045920Z.json` |
| T31 | C4 | 6,943 | 17,810 | 12 | pass | `matrix_llm_20260915T045920Z.json` |

Shipped C4 vs C0 where both pass: T30 −84.4% (7,597 vs 48,813), T31 −92.2% (6,943 vs 88,596). T21: C0 passes; shipped C4 failed this run (substring-edit oscillation) but passed in the follow-up shipped run (`knob_sweep_20260915T050331Z.json`, 3,484). T20: C0 fails on budget; shipped C4 fails by stopping early.

## T20 on Codestral under compaction — closed as a model behaviour limit
| arm | ticket written after | artifact |
|---|---|---|
| shipped (first pass) | p10 | `matrix_llm_20260915T045251Z.json` |
| shipped (shim) | p08 | `matrix_llm_20260915T045920Z.json` |
| shipped | p03 | `knob_sweep_20260915T050331Z.json` |
| shipped + visited | p10 | `knob_sweep_20260915T050331Z.json` |
| shipped (prompt dump) | p07 | `knob_sweep_20260915T050515Z.json` |
| shipped + pointer hint | p10 | `knob_sweep_20260915T050714Z.json` |
| hint + visited | p10 | `knob_sweep_20260915T050714Z.json` |
| no FACTS_CONCAT | p11 | `knob_sweep_20260915T050859Z.json` |
| hint + no concat | p11 | `knob_sweep_20260915T050859Z.json` |
| obs-tail (invalid: second pass bypassed the rule) | p03 | `knob_sweep_20260915T051221Z.json` |
| obs-tail + no concat (invalid) | p08 | `knob_sweep_20260915T051221Z.json` |
| obs-tail (corrected) | p08 | `knob_sweep_20260915T051550Z.json` |
| obs-tail + no concat (corrected) | p10 | `knob_sweep_20260915T051550Z.json` |

13 runs, 9 arms, ticket always written before p12 even with the pointer p11.md.next:p12.md in FACTS, a rule demanding it be read, no partial concatenation shown, and one raw packet dump (with its next_packet line) visible at the decision step (prompt dumps in the run folders). C0 cannot finish T20 either (800k budget at 19 steps). T20 is uninformative about compaction for this model.

## Harness changes made for Codestral (all env-gated, defaults unchanged)
- `ASCC_PROMPT=v2` / `v2a`: system prompt without other-task example strings (analysis/PROMPT_V2.md).
- `ASCC_TOOL_SHIM=1`: sanitize polluted function names; parse `name{json}` / `name({json})` text calls; text-only turns answered with a user message naming the tools (not a fake failed tool step).
- Diagnostics: `.trace.jsonl` carries assistant text + per-step API/estimated tokens; `ASCC_DUMP_PROMPTS=1` writes every outgoing message list.
- Policy knobs (new arms only): `concat_render`, `raw_tail_obs_only`, `code_harvest_full_read`, `visited_set` combinations.

## Accounting
Total-token columns are trustworthy only from runs with per-step logging (`knob_sweep_20260915T044010Z` onward). Never compare oracle (chars/4) peaks with live (API) peaks.

## Core table at n=3 (seeds 0, 1, 2) — prompt v2 + tool shim
Artifacts: `matrix_llm_20260915T045920Z.json`, `matrix_llm_20260915T052220Z.json`, `matrix_llm_20260915T052412Z.json`.

| task | cond | pass | peaks (all seeds) | median peak | vs C0 median | steps |
|---|---|:--:|---|---:|---:|---|
| T21 | C0 | 3/3 | 3,798, 3,273, 3,273 | 3,273 | — | 14/15/15 |
| T21 | C4 | 1/3 | 12,137, 4,830, 3,843 | 4,830 | +47.6% | 45/17/15 |
| T30 | C0 | 3/3 | 48,813, 48,813, 48,813 | 48,813 | — | 11/12/12 |
| T30 | C4 | 3/3 | 7,597, 7,726, 7,597 | 7,597 | -84.4% | 20/21/20 |
| T31 | C0 | 3/3 | 88,596, 88,596, 88,596 | 88,596 | — | 19/19/19 |
| T31 | C4 | 2/3 | 6,943, 7,350, 6,943 | 6,943 | -92.2% | 12/117/12 |

Reading: shipped C4 transfers on T30 (3/3, −84%) and T31 (2/3, −92% on passes; the failure is a re-read loop e01<->e02 x23, the pattern the visited-set line fixed on T22). On T21, the marker-free coding task, shipped C4 completes 1/3 while C0 completes 3/3: two failure shapes, a substring-edit oscillation and a spurious extra edit, both only under compaction. T20 excluded (closed as a Codestral behaviour limit).

## Raw-window frontier on Codestral (shipped C4 recogniser, prompt v2 + shim)
Artifacts: k_raw=4 `knob_sweep_20260915T053347Z/053429Z/053505Z.json`; +visited `…052844Z/052937Z/053210Z.json`; k_raw=2 = the n=3 core table above.

| task | C0 median peak | k_raw=2 pass / peak | k_raw=2 + visited pass / peaks | k_raw=4 pass / peaks | k_raw=4 vs C0 |
|---|---:|---|---|---|---:|
| T21 | 3,273 | 1/3 / 4,830 median | 1/3 / 9,592, 4,345, 5,200 | 2/3 / 3,900, 3,914, 3,232 | +19.2% |
| T31 | 88,596 | 2/3 / 6,943 | 1/3 / 7,456, 7,290, 7,456 | 3/3 / 17,590, 17,590, 17,590 | -80.1% |

Reading: widening the raw tail from 2 to 4 dumps lifts T31 from 2/3 to 3/3 (peak 17,590, still −80% vs C0; the three runs are identical) and T21 from 1/3 to 2/3. The visited-set line does not help here (T31 1/3). On Codestral the reliable operating point of the shipped recogniser is k_raw≈4, where Qwen ran at 2: the raw window a model needs before it will act on a sketch is model-specific. This is the T22 k_raw frontier result again, on two more tasks. Failed k_raw=2 episodes cost up to 575k tokens (loops); the k_raw=4 passes cost ~38k.

## Honest QA columns (2026-09-15/16): leak-free (B) and hop-enforcing code-answer (C) variants
Artifacts: matrix_llm_20260915T1437*/1438*/1449*/1450*.json (C0), knob_sweep_20260915T1441*..1502*.json and 20260916T0655*.json.
T31 leaked the other questions' gold answers through rumour lines and used famous-fact answers; T31B closes the leak, T31C makes the answers unguessable codes so every pass must read all 8 evidence files. Transport failures excluded and counted separately.

| task | arm | valid runs | pass | peaks (pass) | vs C0 | files read (all runs) | transport failures |
|---|---|---:|---:|---|---:|---|---:|
| T30B | A0_baseline | 3 | 3/3 | 7,626, 7,626, 7,626 | -84.4% | 8/8/8 of 8 | 0 |
| T30B | C0 | 3 | 3/3 | 48,819, 48,819, 48,819 | — | 8/8/8 of 8 | 0 |
| T30C | A0_baseline | 3 | 3/3 | 8,175, 7,833, 9,197 | -83.6% | 8/8/8 of 8 | 0 |
| T30C | C0 | 3 | 3/3 | 49,750, 49,750, 49,750 | — | 8/8/8 of 8 | 0 |
| T31B | A0_baseline | 3 | 0/3 | — | — | 4/4/1 of 8 | 0 |
| T31B | C0 | 3 | 3/3 | 88,602, 88,602, 88,602 | — | 8/8/8 of 8 | 0 |
| T31B | K4_shipped_kraw4 | 3 | 3/3 | 17,596, 18,043, 18,043 | -79.6% | 2/3/3 of 8 | 0 |
| T31C | A0_baseline | 3 | 2/3 | 8,116, 8,224 | -90.7% | 8/4/8 of 8 | 0 |
| T31C | C0 | 3 | 3/3 | 88,755, 88,755, 88,755 | — | 8/8/8 of 8 | 0 |
| T31C | K4_shipped_kraw4 | 3 | 2/3 | 12,931, 12,944 | -85.4% | 8/8/3 of 8 | 2 |

Reading: on the hop-enforcing clue chain (T31C) the shipped policy completes 2/3 reading all eight evidence files at −91% peak, and the 4-page window 2/3 at −85%; on T30C 3/3 at −84%. On T31B (leak closed, famous answers) the 4-page window passed 3/3 reading only 2–3 files: parametric knowledge, not the procedure. The original T31 −92% was the same number for the wrong reason.
