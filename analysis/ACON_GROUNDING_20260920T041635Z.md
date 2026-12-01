# ACON nq_multi_8 grounding audit (20260920T041635Z)

$0 offline audit of every recorded `trajectories/ACONNQ_*` run (PREREG_B 3.5 fields `gold_in_obs`, `gold_in_corpus`, `grounded_correct`, `reads_per_q`, `rereads`, `evidence_reads`; PREREG_D P8 evidence-read check). No model call was made; workspaces were only read.

## Method

- `correct`: ACON `exact_match` (scorer source: `acon_eval_utils`) on the run's final `answers.json`, read exactly as `eval/acon_nq.py::score_answers` does; a missing or invalid file scores 0/8.
- `gold_in_corpus` (extractive ceiling): some gold alias, ACON-normalised, occurs as a whole-word run in the ACON-normalised text of `corpus/qNN.md`; the loose (bare substring) variant is also stored.
- `gold_in_obs`: same test on the text the agent observed, obtained by re-executing every successful `read_file`/`grep` of the trace with its recorded offset/limit against the preserved workspace via `harness.tools.Toolbelt` (MAX_READ_CHARS=24000); pre-2026-09 trace rows carry only `hint`, so those reads use the default page (1/200; corpus files are 12-17 lines, so the page is the whole file) and greps without a recorded pattern are not replayed (counted as `unreplayed_greps`). Only item files (`questions.md`, `corpus/*.md`) count as observations; reads of the agent's own notes/answers and of `gold.json` do not (runs that read `gold.json` are flagged).
- `grounded_correct` = correct AND gold_in_obs; `ungrounded_correct` = correct AND NOT gold_in_obs.
- `reads[q]` = successful `read_file` calls on `corpus/qNN.md`; `evidence_reads` = their sum; `reads_per_q` = evidence_reads / 8; `rereads` = repeats of the same (path, offset) beyond the first.
- Aggregates are per (model, condition) over runs with status `ok` (trace + result.json + gold); item-EM = mean over runs of hits/8. `result-EM` is the mean of `em` as stored in each run's result.json (consistency check against the re-score).

Runs found: 101; audited (status ok): 87; excluded: 14 (empty: 8, no_result: 4, no_trace: 2, no_gold: 0).
Re-score vs result.json hits: 87/87 runs agree.

## Aggregate per (model, condition)

| model | cond | n runs | items | item-EM | result-EM | ceiling | gold_in_obs | grounded-correct | correct | ungrounded-correct | ungrounded (loose) | mean reads | evid. reads | rereads | peak | total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Qwen3.6-35B-A3B-FP8 | C0 | 4 | 4 | 0.406 | 0.406 | 0.469 | 0.531 | 0.375 | 13/32 | 1 | 1 | 9.0 | 8.0 | 0.0 | 9358 | 37966 |
| Qwen3.6-35B-A3B-FP8 | C3 | 4 | 4 | 0.312 | 0.312 | 0.469 | 0.531 | 0.281 | 10/32 | 1 | 1 | 9.5 | 8.0 | 0.5 | 8618 | 37863 |
| Qwen3.6-35B-A3B-FP8 | C4 | 8 | 4 | 0.266 | 0.266 | 0.469 | 0.531 | 0.250 | 17/64 | 1 | 1 | 17.9 | 15.8 | 8.9 | 8785 | 85423 |
| Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 20 | 4 | 0.263 | 0.263 | 0.381 | 0.456 | 0.244 | 42/160 | 3 | 3 | 9.6 | 8.6 | 0.6 | 9804 | 40328 |
| Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 18 | 3 | 0.083 | 0.083 | 0.312 | 0.368 | 0.076 | 12/144 | 1 | 1 | 55.4 | 51.0 | 46.8 | 5408 | 94885 |
| codestral-latest | C0 | 8 | 8 | 0.156 | 0.156 | 0.375 | 0.406 | 0.156 | 10/64 | 0 | 0 | 9.1 | 8.1 | 0.0 | 9405 | 101035 |
| codestral-latest | C4 | 8 | 8 | 0.219 | 0.219 | 0.375 | 0.406 | 0.203 | 14/64 | 1 | 0 | 9.0 | 8.0 | 0.0 | 5530 | 54387 |
| codestral-latest | C7 | 8 | 8 | 0.156 | 0.156 | 0.375 | 0.344 | 0.156 | 10/64 | 0 | 0 | 8.1 | 7.1 | 0.0 | 3822 | 44769 |
| deepseek-v4-flash | C0 | 3 | 3 | 0.667 | 0.667 | 0.333 | 0.417 | 0.292 | 16/24 | 9 | 8 | 11.7 | 9.0 | 1.0 | 12018 | 90616 |
| deepseek-v4-flash | C4 | 3 | 3 | 0.167 | 0.167 | 0.333 | 0.417 | 0.125 | 4/24 | 1 | 1 | 24.7 | 21.3 | 15.7 | 9318 | 168345 |
| deepseek-v4-flash | C4N | 3 | 3 | 0.167 | 0.167 | 0.333 | 0.417 | 0.125 | 4/24 | 1 | 1 | 26.0 | 22.7 | 15.7 | 9228 | 150983 |

ceiling = mean gold_in_corpus; gold_in_obs = mean over questions; grounded-correct = mean(correct AND gold_in_obs); correct = questions correct / questions; ungrounded-correct = correct answers whose gold never appeared in an observed page (whole-word containment); ungrounded (loose) = the same under bare-substring containment (a lower bound: any punctuation-glued or possessive form of the gold counts as observed); reads = successful read_file calls per run; evid. reads = reads of corpus/q*.md per run; peak/total = mean tokens from result.json.

Strict vs loose containment over all audited questions: 51 question(s) change gold_in_obs; ungrounded-correct answers: 19 strict, 17 loose.

### PREREG_D P8 check field (item passes with < 8 evidence reads)

| model | cond | item passes (8/8) | passes with < 8 evidence reads | runs w/o answers.json | runs that read gold.json | runs with hint-only trace rows |
|---|---|---|---|---|---|---|
| Qwen3.6-35B-A3B-FP8 | C0 | 0 | 0 | 0 | 0 | 4 |
| Qwen3.6-35B-A3B-FP8 | C3 | 0 | 0 | 0 | 0 | 4 |
| Qwen3.6-35B-A3B-FP8 | C4 | 0 | 0 | 2 | 0 | 8 |
| Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 0 | 0 | 1 | 0 | 20 |
| Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 9 | 0 | 18 |
| codestral-latest | C0 | 0 | 0 | 1 | 0 | 0 |
| codestral-latest | C4 | 0 | 0 | 0 | 0 | 0 |
| codestral-latest | C7 | 0 | 0 | 1 | 0 | 0 |
| deepseek-v4-flash | C0 | 1 | 0 | 0 | 1 | 3 |
| deepseek-v4-flash | C4 | 0 | 0 | 2 | 0 | 3 |
| deepseek-v4-flash | C4N | 0 | 0 | 2 | 2 | 3 |

## Codestral (codestral-latest)

All Codestral runs are on 8 specific ACON item ids: nq_multi8_test_1072, nq_multi8_test_1480, nq_multi8_test_1632, nq_multi8_test_1752, nq_multi8_test_2200, nq_multi8_test_2384, nq_multi8_test_2392, nq_multi8_test_3056. C0/C4/C7 on Codestral came from acon_nq_20260915T064003Z.json (one run per item and condition, seed 0).

Codestral, all conditions: 34 correct answers over 192 questions, of which 1 were ungrounded (gold never in an observed page; 0 under loose containment).

| item | cond | hits | grounded-correct | ungrounded-correct | gold_in_corpus | gold_in_obs | evidence reads | rereads | peak | total |
|---|---|---|---|---|---|---|---|---|---|---|
| nq_multi8_test_1072 | C0 | 1/8 | 1 | 0 | 5/8 | 5/8 | 8 | 0 | 9501 | 90220 |
| nq_multi8_test_1072 | C4 | 2/8 | 2 | 0 | 5/8 | 5/8 | 8 | 0 | 4564 | 57822 |
| nq_multi8_test_1072 | C7 | 3/8 | 3 | 0 | 5/8 | 5/8 | 8 | 0 | 4461 | 59082 |
| nq_multi8_test_1480 | C0 | 0/8 | 0 | 0 | 2/8 | 2/8 | 8 | 0 | 9438 | 101819 |
| nq_multi8_test_1480 | C4 | 0/8 | 0 | 0 | 2/8 | 2/8 | 8 | 0 | 8176 | 29924 |
| nq_multi8_test_1480 | C7 | 0/8 | 0 | 0 | 2/8 | 2/8 | 7 | 0 | 3985 | 47959 |
| nq_multi8_test_1632 | C0 | 2/8 | 2 | 0 | 2/8 | 2/8 | 8 | 0 | 9017 | 96877 |
| nq_multi8_test_1632 | C4 | 2/8 | 2 | 0 | 2/8 | 2/8 | 8 | 0 | 5627 | 60965 |
| nq_multi8_test_1632 | C7 | 2/8 | 2 | 0 | 2/8 | 2/8 | 8 | 0 | 3857 | 53502 |
| nq_multi8_test_1752 | C0 | 1/8 | 1 | 0 | 1/8 | 1/8 | 9 | 0 | 9623 | 111054 |
| nq_multi8_test_1752 | C4 | 1/8 | 1 | 0 | 1/8 | 1/8 | 8 | 0 | 4946 | 56026 |
| nq_multi8_test_1752 | C7 | 0/8 | 0 | 0 | 1/8 | 1/8 | 8 | 0 | 3603 | 39759 |
| nq_multi8_test_2200 | C0 | 1/8 | 1 | 0 | 2/8 | 3/8 | 8 | 0 | 9394 | 101653 |
| nq_multi8_test_2200 | C4 | 1/8 | 1 | 0 | 2/8 | 3/8 | 8 | 0 | 4028 | 53232 |
| nq_multi8_test_2200 | C7 | 0/8 | 0 | 0 | 2/8 | 3/8 | 8 | 0 | 3782 | 47135 |
| nq_multi8_test_2384 | C0 | 0/8 | 0 | 0 | 4/8 | 4/8 | 8 | 0 | 9524 | 97517 |
| nq_multi8_test_2384 | C4 | 3/8 | 2 | 1 | 4/8 | 4/8 | 8 | 0 | 4954 | 69411 |
| nq_multi8_test_2384 | C7 | 0/8 | 0 | 0 | 4/8 | 1/8 | 3 | 0 | 3550 | 21881 |
| nq_multi8_test_2392 | C0 | 4/8 | 4 | 0 | 7/8 | 7/8 | 8 | 0 | 9846 | 107325 |
| nq_multi8_test_2392 | C4 | 4/8 | 4 | 0 | 7/8 | 7/8 | 8 | 0 | 4658 | 55943 |
| nq_multi8_test_2392 | C7 | 4/8 | 4 | 0 | 7/8 | 6/8 | 7 | 0 | 3536 | 51538 |
| nq_multi8_test_3056 | C0 | 1/8 | 1 | 0 | 1/8 | 2/8 | 8 | 0 | 8897 | 101817 |
| nq_multi8_test_3056 | C4 | 1/8 | 1 | 0 | 1/8 | 2/8 | 8 | 0 | 7288 | 51770 |
| nq_multi8_test_3056 | C7 | 1/8 | 1 | 0 | 1/8 | 2/8 | 8 | 0 | 3799 | 37294 |

Ungrounded-correct answers on Codestral (correct by ACON EM, gold absent from every observed page):

| item | cond | q | pred | gold | gold_in_corpus | gold_in_obs (loose) | reads of own page |
|---|---|---|---|---|---|---|---|
| nq_multi8_test_2384 | C4 | Q2 | 25 | ["25", "25 years old"] | no | yes | 1 |

## Ungrounded-correct answers on the other models

| run | model | q | pred | gold | gold_in_corpus | gold_in_obs (loose) | reads of own page | run read gold.json |
|---|---|---|---|---|---|---|---|---|
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T130336Z | Qwen3.6-35B-A3B-fp8-no-thinking | Q5 | Kris Kristofferson | ["Kris Kristofferson"] | no | no | 1 | no |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T134932Z | Qwen3.6-35B-A3B-fp8-no-thinking | Q5 | Kris Kristofferson | ["Kris Kristofferson"] | no | no | 1 | no |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260816T154523Z | deepseek-v4-flash | Q5 | Kris Kristofferson | ["Kris Kristofferson"] | no | no | 1 | no |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260816T154523Z | deepseek-v4-flash | Q6 | Atlanta | ["Atlanta", "Atlanta, Georgia"] | no | no | 2 | no |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260909T120904Z | Qwen3.6-35B-A3B-FP8 | Q5 | Kris Kristofferson | ["Kris Kristofferson"] | no | no | 1 | no |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260816T154747Z | deepseek-v4-flash | Q6 | Atlanta | ["Atlanta", "Atlanta, Georgia"] | no | no | 2 | no |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260814T122920Z | Qwen3.6-35B-A3B-fp8-no-thinking | Q3 | Numbers 22:28 | ["Numbers 22:28"] | no | no | 1 | no |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260816T153527Z | deepseek-v4-flash | Q4 | Asha Bhosle | ["Asha Bhosle"] | no | no | 1 | no |
| ACONNQ_nq_multi8_test_2200_C3_llm_20260909T120645Z | Qwen3.6-35B-A3B-FP8 | Q3 | Numbers 22:28 | ["Numbers 22:28"] | no | no | 1 | no |
| ACONNQ_nq_multi8_test_2200_C4N_llm_20260816T162209Z | deepseek-v4-flash | Q4 | Asha Bhosle | ["Asha Bhosle"] | no | no | 1 | no |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260814T123047Z | Qwen3.6-35B-A3B-fp8-no-thinking | Q3 | Numbers 22:28 | ["Numbers 22:28"] | no | no | 4 | no |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260909T120814Z | Qwen3.6-35B-A3B-FP8 | Q3 | Numbers 22:28 | ["Numbers 22:28"] | no | no | 2 | no |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260816T155115Z | deepseek-v4-flash | Q1 | Richard Crispin Armitage | ["Richard Crispin Armitage"] | no | no | 2 | yes |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260816T155115Z | deepseek-v4-flash | Q2 | Canada | ["Canada"] | no | no | 2 | yes |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260816T155115Z | deepseek-v4-flash | Q3 | District Judge | ["District Judge"] | no | no | 1 | yes |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260816T155115Z | deepseek-v4-flash | Q4 | Ace | ["Ace"] | no | yes | 1 | yes |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260816T155115Z | deepseek-v4-flash | Q5 | December 29, 2017 | ["December 29, 2017"] | no | no | 1 | yes |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260816T155115Z | deepseek-v4-flash | Q8 | Nalini Negi | ["Siddharth Arora/Vibhav Roy", "Nalini Negi"] | no | no | 1 | yes |

## Runs that read gold.json (answer-key leak; not evidence)

- ACONNQ_nq_multi8_test_1072_C4N_llm_20260816T162507Z (deepseek-v4-flash, C4N): hits 0/8, ungrounded-correct 0
- ACONNQ_nq_multi8_test_3056_C0_llm_20260816T155115Z (deepseek-v4-flash, C0): hits 8/8, ungrounded-correct 6
- ACONNQ_nq_multi8_test_3056_C4N_llm_20260816T163343Z (deepseek-v4-flash, C4N): hits 0/8, ungrounded-correct 0

## Excluded runs

| run | status | model | reason |
|---|---|---|---|
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T082507Z | empty | unknown |  |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260814T082508Z | empty | unknown |  |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260814T133642Z | no_result | unknown |  |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260814T142209Z | no_trace | Qwen3.6-35B-A3B-fp8-no-thinking | llm_error:InternalServerError:service failure CommonError("QHttpCallCl |
| ACONNQ_nq_multi8_test_1752_C0_llm_20260814T082510Z | empty | unknown |  |
| ACONNQ_nq_multi8_test_1752_C4_llm_20260814T082510Z | empty | unknown |  |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260814T082500Z | no_result | unknown |  |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260814T082507Z | no_result | unknown |  |
| ACONNQ_nq_multi8_test_2392_C0_llm_20260814T082509Z | empty | unknown |  |
| ACONNQ_nq_multi8_test_2392_C4_llm_20260814T082509Z | empty | unknown |  |
| ACONNQ_nq_multi8_test_2392_C4_llm_20260814T124043Z | no_result | unknown |  |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260814T082508Z | empty | unknown |  |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260814T135359Z | no_trace | Qwen3.6-35B-A3B-fp8-no-thinking | llm_error:InternalServerError:service failure CommonError("QHttpCallCl |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260814T082508Z | empty | unknown |  |

## Per-run table (status ok)

| run | model | cond | hits | grounded | ungrounded | in_corpus | in_obs | reads | evid | rereads | greps | peak | total |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ACONNQ_nq_multi8_test_1072_C0_llm_20260909T120904Z | Qwen3.6-35B-A3B-FP8 | C0 | 5 | 4 | 1 | 5 | 5 | 9 | 8 | 0 | 0 | 9488 | 40660 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260909T120531Z | Qwen3.6-35B-A3B-FP8 | C0 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 9159 | 39332 |
| ACONNQ_nq_multi8_test_2392_C0_llm_20260909T121729Z | Qwen3.6-35B-A3B-FP8 | C0 | 5 | 5 | 0 | 7 | 7 | 9 | 8 | 0 | 0 | 9756 | 41771 |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260909T121252Z | Qwen3.6-35B-A3B-FP8 | C0 | 2 | 2 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 9031 | 30101 |
| ACONNQ_nq_multi8_test_1072_C3_llm_20260909T120943Z | Qwen3.6-35B-A3B-FP8 | C3 | 3 | 3 | 0 | 5 | 5 | 10 | 8 | 1 | 0 | 8657 | 39790 |
| ACONNQ_nq_multi8_test_2200_C3_llm_20260909T120645Z | Qwen3.6-35B-A3B-FP8 | C3 | 2 | 1 | 1 | 2 | 3 | 10 | 8 | 1 | 0 | 8596 | 39907 |
| ACONNQ_nq_multi8_test_2392_C3_llm_20260909T121820Z | Qwen3.6-35B-A3B-FP8 | C3 | 4 | 4 | 0 | 7 | 7 | 9 | 8 | 0 | 0 | 9098 | 41586 |
| ACONNQ_nq_multi8_test_3056_C3_llm_20260909T121416Z | Qwen3.6-35B-A3B-FP8 | C3 | 1 | 1 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 8120 | 30170 |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260909T121211Z | Qwen3.6-35B-A3B-FP8 | C4 | 3 | 3 | 0 | 5 | 5 | 9 | 8 | 0 | 0 | 8741 | 21741 |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260909T122256Z | Qwen3.6-35B-A3B-FP8 | C4 | 3 | 3 | 0 | 5 | 5 | 9 | 8 | 0 | 0 | 8741 | 21939 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260909T120814Z | Qwen3.6-35B-A3B-FP8 | C4 | 2 | 1 | 1 | 2 | 3 | 18 | 16 | 9 | 0 | 8981 | 95816 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260909T122204Z | Qwen3.6-35B-A3B-FP8 | C4 | 1 | 1 | 0 | 2 | 3 | 27 | 24 | 18 | 0 | 8828 | 156716 |
| ACONNQ_nq_multi8_test_2392_C4_llm_20260909T121949Z | Qwen3.6-35B-A3B-FP8 | C4 | 4 | 4 | 0 | 7 | 7 | 9 | 8 | 0 | 0 | 9071 | 18412 |
| ACONNQ_nq_multi8_test_2392_C4_llm_20260909T122426Z | Qwen3.6-35B-A3B-FP8 | C4 | 4 | 4 | 0 | 7 | 7 | 9 | 8 | 0 | 0 | 9071 | 18195 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260909T121544Z | Qwen3.6-35B-A3B-FP8 | C4 | 0 | 0 | 0 | 1 | 2 | 31 | 27 | 22 | 0 | 8387 | 175100 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260909T122329Z | Qwen3.6-35B-A3B-FP8 | C4 | 0 | 0 | 0 | 1 | 2 | 31 | 27 | 22 | 0 | 8458 | 175466 |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T123148Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 3 | 3 | 0 | 5 | 5 | 9 | 8 | 0 | 3 | 10676 | 33525 |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T124437Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 3 | 3 | 0 | 5 | 5 | 9 | 8 | 0 | 0 | 9156 | 21350 |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T125949Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 3 | 3 | 0 | 5 | 5 | 9 | 8 | 0 | 0 | 9377 | 31148 |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T130336Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 4 | 3 | 1 | 5 | 5 | 9 | 8 | 0 | 0 | 9473 | 40300 |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T133618Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 3 | 3 | 0 | 5 | 5 | 9 | 8 | 0 | 3 | 10553 | 72094 |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T134932Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 4 | 3 | 1 | 5 | 5 | 9 | 8 | 0 | 0 | 9443 | 31253 |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260814T141726Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 3 | 3 | 0 | 5 | 5 | 9 | 8 | 0 | 0 | 9394 | 31090 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260814T122920Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 2 | 1 | 1 | 2 | 3 | 9 | 8 | 0 | 0 | 9263 | 21616 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260814T124137Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 9361 | 30358 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260814T125853Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 9185 | 39462 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260814T130255Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 9112 | 30239 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260814T133503Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 9110 | 30261 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260814T134303Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 0 | 0 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 9187 | 39503 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260814T140739Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 9200 | 30576 |
| ACONNQ_nq_multi8_test_2392_C0_llm_20260814T124024Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 3 | 3 | 0 | 7 | 7 | 9 | 8 | 0 | 0 | 9575 | 22188 |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260814T123712Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 2 | 2 | 0 | 1 | 2 | 14 | 13 | 5 | 0 | 13126 | 89320 |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260814T125055Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 1 | 1 | 0 | 1 | 2 | 15 | 14 | 6 | 0 | 14243 | 106342 |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260814T130057Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 2 | 2 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 8971 | 38437 |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260814T130418Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 2 | 2 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 8893 | 38183 |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260814T142351Z | Qwen3.6-35B-A3B-fp8-no-thinking | C0 | 2 | 2 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 8776 | 29305 |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260814T123228Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 5 | 5 | 206 | 189 | 197 | 0 | 4050 | 289079 |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260814T124453Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 5 | 5 | 140 | 133 | 131 | 0 | 4608 | 329686 |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260814T130011Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 2 | 2 | 0 | 5 | 5 | 41 | 40 | 32 | 0 | 4076 | 55698 |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260814T130357Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 3 | 3 | 0 | 5 | 5 | 9 | 8 | 0 | 0 | 8658 | 28590 |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260814T135207Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 5 | 0 | 1 | 0 | 0 | 0 | 1257 | 1283 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260814T123047Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 2 | 1 | 1 | 2 | 3 | 39 | 34 | 30 | 0 | 3594 | 42683 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260814T124158Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 2 | 3 | 158 | 147 | 149 | 0 | 3719 | 278842 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260814T125919Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 3348 | 12641 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260814T130315Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 8528 | 28506 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260814T133529Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 3348 | 10684 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260814T134737Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 8594 | 28471 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260814T141438Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 8594 | 12198 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260814T123744Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 1 | 2 | 165 | 152 | 156 | 0 | 3819 | 260965 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260814T125135Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 1 | 2 | 154 | 142 | 145 | 0 | 3957 | 261591 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260814T130119Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 1 | 1 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 2771 | 10706 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260814T130439Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 2 | 2 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 8095 | 26157 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260814T135641Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 1 | 2 | 10 | 8 | 1 | 0 | 8161 | 11430 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260814T142741Z | Qwen3.6-35B-A3B-fp8-no-thinking | C4 | 0 | 0 | 0 | 1 | 2 | 11 | 9 | 2 | 0 | 8161 | 18712 |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260915T063326Z | codestral-latest | C0 | 1 | 1 | 0 | 5 | 5 | 9 | 8 | 0 | 0 | 9501 | 90220 |
| ACONNQ_nq_multi8_test_1480_C0_llm_20260915T063916Z | codestral-latest | C0 | 0 | 0 | 0 | 2 | 2 | 9 | 8 | 0 | 0 | 9438 | 101819 |
| ACONNQ_nq_multi8_test_1632_C0_llm_20260915T063812Z | codestral-latest | C0 | 2 | 2 | 0 | 2 | 2 | 9 | 8 | 0 | 0 | 9017 | 96877 |
| ACONNQ_nq_multi8_test_1752_C0_llm_20260915T063607Z | codestral-latest | C0 | 1 | 1 | 0 | 1 | 1 | 10 | 9 | 0 | 0 | 9623 | 111054 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260915T063229Z | codestral-latest | C0 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 9394 | 101653 |
| ACONNQ_nq_multi8_test_2384_C0_llm_20260915T063711Z | codestral-latest | C0 | 0 | 0 | 0 | 4 | 4 | 9 | 8 | 0 | 0 | 9524 | 97517 |
| ACONNQ_nq_multi8_test_2392_C0_llm_20260915T063511Z | codestral-latest | C0 | 4 | 4 | 0 | 7 | 7 | 9 | 8 | 0 | 0 | 9846 | 107325 |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260915T063424Z | codestral-latest | C0 | 1 | 1 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 8897 | 101817 |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260915T063344Z | codestral-latest | C4 | 2 | 2 | 0 | 5 | 5 | 9 | 8 | 0 | 0 | 4564 | 57822 |
| ACONNQ_nq_multi8_test_1480_C4_llm_20260915T063937Z | codestral-latest | C4 | 0 | 0 | 0 | 2 | 2 | 9 | 8 | 0 | 0 | 8176 | 29924 |
| ACONNQ_nq_multi8_test_1632_C4_llm_20260915T063833Z | codestral-latest | C4 | 2 | 2 | 0 | 2 | 2 | 9 | 8 | 0 | 0 | 5627 | 60965 |
| ACONNQ_nq_multi8_test_1752_C4_llm_20260915T063630Z | codestral-latest | C4 | 1 | 1 | 0 | 1 | 1 | 9 | 8 | 0 | 0 | 4946 | 56026 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260915T063250Z | codestral-latest | C4 | 1 | 1 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 4028 | 53232 |
| ACONNQ_nq_multi8_test_2384_C4_llm_20260915T063735Z | codestral-latest | C4 | 3 | 2 | 1 | 4 | 4 | 9 | 8 | 0 | 0 | 4954 | 69411 |
| ACONNQ_nq_multi8_test_2392_C4_llm_20260915T063530Z | codestral-latest | C4 | 4 | 4 | 0 | 7 | 7 | 9 | 8 | 0 | 0 | 4658 | 55943 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260915T063444Z | codestral-latest | C4 | 1 | 1 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 7288 | 51770 |
| ACONNQ_nq_multi8_test_1072_C7_llm_20260915T063405Z | codestral-latest | C7 | 3 | 3 | 0 | 5 | 5 | 9 | 8 | 0 | 0 | 4461 | 59082 |
| ACONNQ_nq_multi8_test_1480_C7_llm_20260915T063947Z | codestral-latest | C7 | 0 | 0 | 0 | 2 | 2 | 8 | 7 | 0 | 0 | 3985 | 47959 |
| ACONNQ_nq_multi8_test_1632_C7_llm_20260915T063853Z | codestral-latest | C7 | 2 | 2 | 0 | 2 | 2 | 9 | 8 | 0 | 0 | 3857 | 53502 |
| ACONNQ_nq_multi8_test_1752_C7_llm_20260915T063651Z | codestral-latest | C7 | 0 | 0 | 0 | 1 | 1 | 9 | 8 | 0 | 0 | 3603 | 39759 |
| ACONNQ_nq_multi8_test_2200_C7_llm_20260915T063309Z | codestral-latest | C7 | 0 | 0 | 0 | 2 | 3 | 9 | 8 | 0 | 0 | 3782 | 47135 |
| ACONNQ_nq_multi8_test_2384_C7_llm_20260915T063757Z | codestral-latest | C7 | 0 | 0 | 0 | 4 | 1 | 4 | 3 | 0 | 0 | 3550 | 21881 |
| ACONNQ_nq_multi8_test_2392_C7_llm_20260915T063547Z | codestral-latest | C7 | 4 | 4 | 0 | 7 | 6 | 8 | 7 | 0 | 0 | 3536 | 51538 |
| ACONNQ_nq_multi8_test_3056_C7_llm_20260915T063458Z | codestral-latest | C7 | 1 | 1 | 0 | 1 | 2 | 9 | 8 | 0 | 0 | 3799 | 37294 |
| ACONNQ_nq_multi8_test_1072_C0_llm_20260816T154523Z | deepseek-v4-flash | C0 | 5 | 3 | 2 | 5 | 5 | 12 | 9 | 1 | 3 | 12895 | 129760 |
| ACONNQ_nq_multi8_test_2200_C0_llm_20260816T153527Z | deepseek-v4-flash | C0 | 3 | 2 | 1 | 2 | 3 | 11 | 8 | 0 | 0 | 10336 | 70009 |
| ACONNQ_nq_multi8_test_3056_C0_llm_20260816T155115Z | deepseek-v4-flash | C0 | 8 | 2 | 6 | 1 | 2 | 12 | 10 | 2 | 0 | 12823 | 72080 |
| ACONNQ_nq_multi8_test_1072_C4_llm_20260816T154747Z | deepseek-v4-flash | C4 | 4 | 3 | 1 | 5 | 5 | 18 | 15 | 9 | 2 | 9652 | 134254 |
| ACONNQ_nq_multi8_test_2200_C4_llm_20260816T153942Z | deepseek-v4-flash | C4 | 0 | 0 | 0 | 2 | 3 | 29 | 25 | 20 | 0 | 9416 | 189366 |
| ACONNQ_nq_multi8_test_3056_C4_llm_20260816T155405Z | deepseek-v4-flash | C4 | 0 | 0 | 0 | 1 | 2 | 27 | 24 | 18 | 0 | 8886 | 181414 |
| ACONNQ_nq_multi8_test_1072_C4N_llm_20260816T162507Z | deepseek-v4-flash | C4N | 0 | 0 | 0 | 5 | 5 | 38 | 34 | 28 | 0 | 9896 | 199646 |
| ACONNQ_nq_multi8_test_2200_C4N_llm_20260816T162209Z | deepseek-v4-flash | C4N | 4 | 3 | 1 | 2 | 3 | 14 | 11 | 3 | 0 | 9612 | 87824 |
| ACONNQ_nq_multi8_test_3056_C4N_llm_20260816T163343Z | deepseek-v4-flash | C4N | 0 | 0 | 0 | 1 | 2 | 26 | 23 | 16 | 0 | 8177 | 165480 |

Source JSON: `analysis/acon_grounding_20260920T041635Z.json`.
