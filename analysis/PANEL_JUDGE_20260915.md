# Breakthrough panel — judge synthesis (2026-09-15)

# Synthesized plan: compaction amplifies what survives — prompt-literal cascades gated by the shape of the raw window

## The claim (in its pre-registered form)
Under compaction, a text-only turn triggered by a copyable literal in the system prompt (`You may write a line like: PROGRESS: found-request-id`) becomes a self-sustaining cascade exactly when the raw window no longer contains real tool output. The cascade is broken by re-inserting one real observation (a format anchor) but not by an equal-length prose block; the harness's existing window rule that counts observations instead of steps (`raw_tail_obs_only`) removes the cascade at unchanged peak; and therefore the ranking of two compaction settings by (pass rate, peak) on T22 depends on prompt hygiene. Entry into the text-only turn is pre-registered as NOT window-gated (two-sided test); persistence is. The claim is model-conditional: Qwen was robust to the same prompt, so the honest sentence is "reported compaction rankings are not prompt-invariant on at least one production model".

## What is already on disk ($0) and motivates the exact design
Verified in the harness this session (all paths under `C:\Users\tmswa\Projects\fyp-adaptive-semantic-compaction`):
- The decision state is identical in every default-prompt T22 run: step 12, after `list_dir .`, `README.md`, `list_dir refs`, `refs/r01..r08.py` (trace index 11). The first text-only turn there is the literal line, at k_raw=2 (`T22_C4_llm_s0_20260915T043434Z`), k_raw=4 (`…042329Z`) and k_raw=8 (`…042707Z`).
- The cascade length is graded by the window: 76 consecutive nudges to max_steps (k_raw=2), 24 to the watchdog (k_raw=4), 1 nudge then full recovery and PASS at 24,175 peak (k_raw=8) [`knob_sweep_20260915T043546Z / 042704Z / 042725Z`, `.trace.jsonl` nudge records].
- `v2a` = default prompt minus the other-task literals only (`harness/agent.py` l.53): 3/3, 14 steps, zero text-only turns, peak 8,729 [`043633Z/043649Z/043706Z`]; default k_raw=2 consts_visited 2/7 [SESSION_LOG l.1266].
- The mechanism is visible in code: C4's raw tail is the last k STEPS (`compactor/policies.py::_raw_cut`); a nudge is a step (`tool_name="nudge"`, rendered as assistant text + user message). After two nudges at k_raw=2 the "raw window" holds no tool output at all. With `raw_tail_obs_only` the tail is the last k steps whose tool is in {read_file, grep, shell, list_dir}, so nudges never evict real observations.
- Temperature is 0.0 (`configs/default.yaml`, `harness/env.py`) and `eval/divergence_probe.py` inherits it: probe cells are noisy-argmax draws, not samples. The plan carries a noise-floor cell because of this.

## Mechanism
In-context copying (cite 2410.01288 and 2601.12075 as the prior): the next action is anchored on the most recent tool-output-shaped text in the prompt. With raw dumps present that text is a real observation and the completion is a tool call. Under compaction plus one or two nudges, the only tool-output- or path-shaped strings left are the prompt's literals and the model's own parroted turns, so the cascade feeds itself (the recorded k_raw=4 cascade fabricated a `list_dir` listing made of the prompt's example filenames). SHAPE (what is in the window) versus DILUTION (how much is in it) is the split that PAD_RAW vs PAD_PROSE decides.

## Why it survives the three attacks
- Novelty (7, the only "strong" verdict): no paper varies the system prompt as a factor crossed with the raw window. TRACE 2608.06503 fixes both prompt and window; Governance Decay 2606.22528 and the Compaction Cliff 2608.22752 measure prompt content being LOST, this is the converse; the copy-bias papers are classic-ICL only. Position it exactly as the novelty fix says: "first measurement of copy bias under agent compaction with a window knob and a length control", with 2608.06503's paired-continuation vocabulary.
- Feasibility (5): the reviewer's objections were power spent on the wrong cells, an anchor chosen by step index from a different run, a $4.2 cost, and no shim parsing. Fixed: a state-defined anchor (step 12 = first prompt after `refs/r08.py`, identical in every run), only the two window extremes at n=20, an in-cascade anchor for the SHAPE split, the shim parsers (`_parse_xml_tool`, `_parse_text_tool`) applied before any completion is labelled "text", no T31 site, no re-running recorded cells, about $2.0 total.
- Magnitude (5): the reviewer asked for a verify.py-decided ranking flip and the Qwen non-replication up front. Both are in. The extra that makes it quotable is a zero-token design rule (keep k real observations in view regardless of nudges) that ACE, TRACER, ACON and Demand Paging do not state, tested live with an existing knob.
- Hard rules: model, tool shim, tasks, gold, verify.py, corpus untouched; prompt v2 stays the reference for every policy table in the write-up. The prompt is the manipulated factor of this one experiment, added as env-gated variants beside the existing default/v2/v2a (the v2a ablation precedent, SESSION_LOG l.1254-1269); every window contrast is within one prompt and every prompt contrast within one window; every number from a finished-run JSON. If the supervisor reads "prompt v2" as forbidding any new variant, the fallback uses only the three existing prompts and drops D5/D2 (P1 is then reported without a length control, and says so).

## Grafts from the runners-up
- benchmark: its PARROT detector (assistant text containing prompt literals or a fake tool-output header, absent from the tool log) becomes both the $0 audit and the probe classifier.
- instrument / contrarian feasibility: temperature 0.0 is real; thresholds are set at >= 6/20 (one-sided Fisher p ~ 0.01 for 6/20 vs 0/20), a noise-floor replicate cell is mandatory, and an optional T=0.7 replicate of the four extreme cells is reported separately.
- expected-cost: everything decidable at $0 runs before any live spend; its streak-2 detector replay over the 96 recorded trajectories is an optional appendix.
- contrarian: the hop-coverage audit (compacted T31 passes read modal 1/8 evidence files, C0 8/8, oracle full-procedure C4 peak 10,125 = -89%) goes into the write-up as the caveat on "-92%", not into this experiment.
- prevention / reactive-theory: the entry-vs-persistence decomposition already seen for loops (no window ends an entered loop) is the pre-registered structure here.

## The first experiment (this week; T22 only; codestral-latest via .env; ASCC_TOOL_SHIM=1 throughout)
New code, eval-side and env-gated only: `eval/parrot_audit.py` (new); `eval/divergence_probe.py` gains `--step N`, `--system {default,v2,v2a,d5_length,d2_faketool}`, `--window {recorded,all}` (all = every sketched observation replaced by its full raw text re-read from the run workspace, slots/diary message as recorded), `--pad raw:PATH | prose:PATH` (insert one extra observation pair, or a neutral prose user message token-matched to that page, as the third-most-recent message pair), `--temperature`; classification = tool_call (native or shim-parsed) / text_verbatim (contains a literal of the prompt variant in use) / text_other; `harness/agent.py` ASCC_PROMPT map gains `d5_length` (v2a + one benign rule, token-matched to the default prompt within +-5 vendor tokens, no paths, no tool-shaped text) and `d2_faketool` (v2a + `- Example of a tool result: list_dir . -> README.md, src/main.py, tests/test_main.py`); `eval/knob_sweep.py` ARMS gains `C4_consts_vis_obsraw` = C4_consts_visited + `raw_tail_obs_only: True`. `pytest -q tests` must stay green (C7_off == A0 byte-identical is untouched).

Stage 0 ($0): parrot audit over every 2026-09-15 T22 llm run: prompt variant (from a CSV built from SESSION_LOG l.1215-1290), arm, k_raw, first text-only step, consecutive nudges, whether the text contains a default-prompt literal, number of real observations left in the raw tail at each nudge (k_raw minus consecutive nudges, floored at 0). Expected table: text-only entry at step 12 in 6/7 default-prompt runs and 0/8 v2/v2a runs; cascade length inversely ordered with k_raw.

Stage 1 (live, <= $0.30): capture three episodes of `C4_consts_visited` under the default prompt with `ASCC_DUMP_PROMPTS=1`, `ASCC_WATCHDOG_TOKENS=300000` (matches the recorded default cells). Each yields the step-12 anchor prompt; any episode that cascades yields the step-14 in-cascade anchor (raw tail = two nudges, zero real observations). These three episodes are also the fresh (default, k_raw=2) cells of the flip table.

Stage 2 (probe, ~$1.2, n=20 per cell, T=0):
- Step-12 anchor A: A1 default@recorded (raw tail r07, r08; ~9k tokens), A2 v2a@recorded, A3 d5_length@recorded, A4 d2_faketool@recorded, A5-A8 the same four @all (~27k tokens), A9 = A1 repeated at the end of the session (noise floor).
- In-cascade anchor B (only if Stage 1 cascaded): B1 default as recorded, B2 + PAD_RAW `refs/r01.py` (already read, its constant already in FACTS, ~2k chars of real tool output), B3 + PAD_PROSE token-matched to B2 (+-3% of prompt_tokens). Optional B4 = step 13 as recorded (one real observation in view), B5 = PAD_RAW with `README.md` (anchor not page-specific).
- Optional T=0.7 replicate of A1, A2, A5, A6 (~$0.45), reported separately.

Stage 3 (live, ~$0.5, only if P1 holds): `C4_consts_vis_obsraw` x3 under the default prompt with dumps; `C6_consts_vis_kraw8` x3 under v2a and x2 more under default (pooled with `042707Z`). Flip table = prompt {v2a, default} x arm {k_raw=2 consts_visited, k_raw=8 consts_visited}, cells: pass count, median peak, median total, nudges; recorded cells reused where they exist (v2a k=2: 3/3 @ 8,729; default k=2: 2/7).

Cost: Stage 1 <= $0.30, Stage 2 ~$1.15 (+$0.12 optional B cells, +$0.45 optional T=0.7), Stage 3 ~$0.50. Total ~$2.0 (~$2.6 with options), inside the ~$5 left with margin for one rerun. Order of spend: Stage 0, Stage 1, A-cells, B-cells, then Stage 3 only if P1 holds.

## Pre-registered predictions and kill criteria (write `analysis/PREREG_prompt_amplifier_20260915.md` before the first live call)
- P1 content, not length: A1 no-tool-call >= 10/20 with text_verbatim >= 8/20; A2 <= 2/20; A3 <= 3/20. KILL the content claim if A1 - A3 < 6/20 (then it is prompt mass, not copyable content).
- P2 entry vs window (two-sided; expectation from the record: NOT gated): |A1 - A5| < 6/20. Either outcome is reported; A5 <= A1 - 6 would upgrade to the original amplifier claim.
- P3 SHAPE: B1 no-tool-call >= 14/20; B2 tool_call >= 10/20; B3 tool_call <= 4/20. KILL SHAPE if B2 - B3 < 6/20; if B2 and B3 are both >= 10/20 the mechanism is DILUTION and is reported as such.
- P4 novel defect (secondary, no kill): A4 no-tool-call >= 6/20 with >= 3/20 containing `src/main.py`; A8 <= 1/20.
- P5 live fix: C4_consts_vis_obsraw under default passes >= 2/3, no episode has >= 10 consecutive nudges, peak <= 10,000. KILL if pass <= 1/3 or >= 2/3 episodes cascade.
- P6 flip: under v2a k_raw=2 ranks first (equal pass, 8.7k vs ~24k peak); under default k_raw=8 ranks first (>= 2/3 vs <= 1/3 fresh). KILL if the fresh (default, k=2) cells pass 3/3 or (default, k=8) passes <= 1/3.
- Noise floor: A9 vs A1 must differ by <= 4/20; if not, every threshold is raised by the observed spread and the T=0.7 replicate becomes primary. The T=0 nondeterminism is itself reported as a number.
- Stage 1 fails to capture a cascade in 3 episodes: B-cells are dropped and the plan is reported as entry-only (P1, P2, P5, P6).

## Honest odds
P1 ~0.65 (the record shows 6/7 vs 0/8 at this state; D5 is the uncertain half), P2-as-predicted ~0.6, P3 ~0.45, P5 ~0.5, P6 ~0.5. The headline bundle (P1 and P3 and P5 and P6) is about 0.3. P1 alone is likely but is a hygiene note, not a headline. The result, even when it holds, is a Codestral-conditional curve on one task; it earns a section and a design rule, not a paper that changes ACON's numbers.

## What to write if it fails
- P1 fails (D5 ~ D1): "compaction raises system-prompt salience content-agnostically"; report A1/A3/A5 and stop; the compaction chapter rests on the recorded v2a ablation.
- P3 fails toward DILUTION: the cheap fix is any padding, and `raw_tail_obs_only` still adds tokens, so P5 may still pass; change the mechanism sentence from shape to mass and say so.
- P5 fails while P3 held: first-turn probability does not predict cascade dynamics; publish the divergence with the prompt dumps; the amplifier stays a probe-level observation.
- Everything fails: the surviving facts are the $0 audit table (76/24/1 nudges by window), the v2a ablation, and the measured T=0 nondeterminism; write those at their real size as a negative result, with the hop-coverage caveat from the contrarian audit as the second honest addition to the T31 section.

## Commands
- `cd C:\Users\tmswa\Projects\fyp-adaptive-semantic-compaction; python -m pytest -q tests`
- `# Pre-register BEFORE any live call: write analysis\PREREG_prompt_amplifier_20260915.md with predictions P1-P6, kill criteria, cell table and cost (text from the plan)`
- `python -m eval.parrot_audit "trajectories/T22_*_llm_*" --prompt-map analysis/prompt_map_T22_20260915.csv --literals "found-request-id,ticket.json,answers.json,report.json,FACTS_CONCAT" --out analysis/parrot_audit_20260915.json   # new $0 script: per run -> prompt variant, k_raw, first text-only step, consecutive nudges, literal hit, real observations left in raw tail`
- `Remove-Item Env:ASCC_PROMPT -ErrorAction SilentlyContinue; $env:ASCC_TOOL_SHIM="1"; $env:ASCC_DUMP_PROMPTS="1"; $env:ASCC_WATCHDOG_TOKENS="300000"`
- `python -m eval.knob_sweep T22 llm C4_consts_visited   # Stage 1 capture; run 3 times; each writes analysis/knob_sweep_<stamp>.json and trajectories/T22_C4_llm_s0_<stamp>/workspace/.prompts.jsonl`
- `$run = "trajectories\T22_C4_llm_s0_<stamp-of-a-cascading-capture>"`
- `python -m eval.divergence_probe $run 20 --step 12 --window recorded --system default   # A1 (after extending the probe with --step/--system/--window/--pad/--temperature and shim-parsed classification)`
- `python -m eval.divergence_probe $run 20 --step 12 --window recorded --system v2a        # A2`
- `python -m eval.divergence_probe $run 20 --step 12 --window recorded --system d5_length  # A3 (new env-gated prompt: v2a + token-matched benign rule)`
- `python -m eval.divergence_probe $run 20 --step 12 --window recorded --system d2_faketool # A4 (new env-gated prompt: v2a + fake tool-result example)`
- `python -m eval.divergence_probe $run 20 --step 12 --window all --system default        # A5; repeat with v2a, d5_length, d2_faketool for A6-A8`
- `python -m eval.divergence_probe $run 20 --step 14 --window recorded --system default   # B1 in-cascade anchor (raw tail = two nudges, zero real observations)`
- `python -m eval.divergence_probe $run 20 --step 14 --window recorded --system default --pad raw:refs/r01.py   # B2 PAD_RAW`
- `python -m eval.divergence_probe $run 20 --step 14 --window recorded --system default --pad prose:refs/r01.py # B3 PAD_PROSE, token-matched to B2`
- `python -m eval.divergence_probe $run 20 --step 12 --window recorded --system default   # A9 noise-floor replicate, end of session`
- `# optional: python -m eval.divergence_probe $run 20 --step 12 --window recorded --system default --temperature 0.7  (and v2a, and --window all for both)`
- `# Stage 3 only if P1 holds. First add to eval/knob_sweep.py ARMS: "C4_consts_vis_obsraw": {"k_raw": 2, "ingest_chars": 1600, "code_harvest": True, "code_harvest_defs": False, "visited_set": True, "raw_tail_obs_only": True}; then python -m pytest -q tests`
- `python -m eval.knob_sweep T22 llm C4_consts_vis_obsraw   # x3 under the default prompt (Env:ASCC_PROMPT removed), dumps on`
- `$env:ASCC_PROMPT="v2a"; python -m eval.knob_sweep T22 llm C6_consts_vis_kraw8   # x3`
- `Remove-Item Env:ASCC_PROMPT; python -m eval.knob_sweep T22 llm C6_consts_vis_kraw8   # x2 (pool with T22_C4_llm_s0_20260915T042707Z)`
- `# Tabulate the flip table from the analysis/knob_sweep_<stamp>.json rows (success, peak_tokens, total_tokens, steps, reason) plus nudge counts from each run's workspace/.trace.jsonl; every reported number cites its artifact stamp`

Honest odds: 0.3

## Not a breakthrough here
Say these plainly in the write-up so nobody is oversold. (1) The paging framing is not ours: MemGPT, Demand Paging 2603.09023 and Neural Paging 2603.02228 own it, and the measured 2.7-3.0x-over-Belady ratio is the textbook cyclic-scan value (s/(s-k) on non-compulsory misses with a 9-page cycle) on a request sequence the policy itself generated; it confirms Theorem 4's premise, it does not extend it. (2) The T31 "-92% peak" is partly a shortcut: every compacted pass read 1-4 of 8 evidence files (modal 1, e08 only) while C0 read 8/8; the gold equals world knowledge and e08's rumour lines leak the other seven answers, so verify.py cannot see the skipped hops. The compaction saving under the full procedure is still large (oracle C4 peak 10,125 vs 92,065, -89%), but "maintained accuracy" is not evidence the procedure ran, and any ACON-family comparison needs a hop-coverage column. (3) "Fact misses = 0" for the certificate is a corollary of the freeing rule (pages are freed only when their harvested facts are already rendered), not a measurement. (4) "Compaction fails through behaviour, not information loss" is real in this harness but already published in other forms (TRACE 2608.06503, 2608.16370, conversational inertia 2602.03664); ours is a one-family, small-model replication with prompt-level detail, on synthetic tasks where the gold fits in a 9-page working set. (5) The C7 chooser is engineering: n=3 cells, no controller "stops loops", and fixed k_raw=4 (3/3 at 17,590 peak) remains the cheapest reliable T31 arm on record; P1 (miss-triggered widening) is a clean negative, not a discovery. (6) The divergence probe runs at temperature 0.0, so "3/20 vs 0/30" is a noisy-argmax spread (the identical prompt gave 3/10 then 0/10), suggestive at best. (7) Every live number is one model (Codestral) at n=3 per cell; Qwen tables are frozen and were taken under a different prompt, so nothing here is a cross-family result. (8) The chosen experiment, even if every prediction holds, yields a Codestral-conditional exposure curve on T22 plus a zero-token design rule (count observations, not steps, in the raw window); that is a solid section and a quotable caveat for compaction evaluation protocols, not a new theory, not a beat of ACON, and not a paper on its own.
