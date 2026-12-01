# T22 ref_chain — consolidated results (2026-09-10)

The task: eight read-only Python modules (`refs/r01..r08.py`, ~29k chars, 922 lines each),
each holding one authoritative `RATE_Rnn = <int>` at ~line 177 among decoy constants
(`_RATE_Rnn_DEBUG` line 5, `RATE_Rnn_LEGACY` line 91, `RATE_Rnn_PROPOSED` line 263), then
one edit to `target.py`. **Zero planted markers** — the recogniser reads ordinary
`CONSTANT = value` lines. `tests/test_target.py` asserts a sha256 of the list (opaque).

## Valid results

### Oracle (fixed tool script, answer must come from compacted context)
`knob_sweep_20260910T080046Z.json`; re-confirmed after the test-file fix (`…094303Z` run
family, every arm +52 tokens = the longer test file, ratio identical).

| arm | peak | vs C0 | pass |
|---|---:|---:|:--:|
| C0 no compaction | 29,035 | — | ✅ |
| shipped C4 (regex harvest) | 29,019 | −0.1% | ✅ |
| C4 + defs+consts harvest | 19,443 | −33% | ✅ |
| **C4 + consts-only harvest** | **4,959** | **−82.9%** | ✅ |

### Live, Qwen3.6-35B-A3B-FP8 (InferX)
Environment, identical for all arms: `ASCC_DISABLE_TOOLS=grep`, `ASCC_SHELL_ALLOW="python -m
pytest"`, `ASCC_PIN_PATHS=README.md,target.py` (neither contains an answer value), opaque
test. Window k=8, k_raw=2.

| run | arm | peak | total | steps | refs | read limit | facts held | pass |
|---|---|---:|---:|---:|---:|---|---:|:--:|
| 1 `…102102Z` | shipped C4 | 28,373 | 85,436 | 14 | 8 | (pre-args) | 0/8 | ✅ |
| 1 `…102102Z` | **consts-only** | **9,288** | 22,846 | 14 | 8 | (pre-args) | 8/8 | ✅ |
| 2 `…105208Z` | shipped C4 | 25,722 | 214,445 | 21 | 8 | 200 ×8 | 0/8 | ✅ |
| 2 `…105208Z` | **consts-only** | **9,285** | 19,482 † | 13 | 8 | 200 ×8 | 8/8 | ✅ |

**consts-only vs shipped: −67.3% (run 1), −63.9% (run 2).** Read limits matched at 200 in
run 2 (pre-registered confound, resolved). consts-only peak stable to 3 tokens.
† run 2 consts-only ended on `APIConnectionError` *after* writing the gold `target.py`
(late-verify counted it); total is truncated — cite peak, or run 1's total (−73.3%).

### Live, DeepSeek-V4-Flash-0731 (InferX), same environment
| run | arm | peak | steps | refs | read limits | pass |
|---|---|---:|---:|---:|---|:--:|
| `…115949Z` | shipped C4 | 18,504 | 26 | 12 | {15×6, 20, 50, 200×2, 300, 400} | ✅ |
| `…115949Z` | consts-only | — | 8 | 1 | — | **transport** (429) |
| retry, alone | consts-only | — | 0 | 0 | — | **transport** (tenant quota exceeded at ping) |

DeepSeek pages refs with tiny limits (15 lines ×6). A 15-line read never reaches line 177.
Pre-registered: if consts-only reads the same way, expect premature free (≈0/8 held) and
a fail — a model-behaviour instance of the gate's weakness, not transport.

## Mechanism findings (trace-backed)

1. **Premature free on partial read** (`…094303Z`, no pinning): consts-only read all 8
   refs with limits short of line 177, harvested only the decoys that precede it (2/8
   authoritative), and the gate — certifying on *any* fact — freed six files before their
   real constant was ever in context. Zero `edit_file` calls; 68 consecutive blocked
   shell attempts; fail. "Contributed a fact" is too weak a certificate.
2. **Framing displacement** causes both the shallow reads and the lock-in. With README and
   the target placeholder pinned (hypothesis b), the same arm read to the constant on all
   eight (8/8), freed them safely, wrote the edit once, zero blocked calls. Window k=32
   (hypothesis a) also removed the lock-in — because a 32-step window keeps README
   visible through a 21-step run; same cause, less isolated.
3. **Precision beats recall**: harvesting helper `def`s alongside constants cut the oracle
   gain from −83% to −33% (channel overflow → invertibility refuses frees).
4. **Channel bound recurred**: 8/8 constants held, one dropped by the `[:24]` render cap,
   finalizer wrote a zero. Same failure as the N=15 packet cliff; cap raised to 64.

## EXCLUDED — do not cite
Every live T22 run before `…091757Z` (six runs: leaky batch, DeepSeek batch, grep-off
batch, k=32 batch): `tests/test_target.py` contained the literal gold list. The k=32
"first live pass" is withdrawn on that basis (that run read `r01.py` twelve times and
still wrote the exact answer). Also excluded: `…091329Z` (pinned the leaking test),
`…082444Z`/`…083101Z` (orphans), both DeepSeek transport deaths.

## Harness changes made for this task (all opt-in, default off)
`ASCC_DISABLE_TOOLS`, `ASCC_SHELL_ALLOW`, `ASCC_PIN_PATHS`, `code_harvest`,
`code_harvest_defs`; slot render cap 24→64; `_merge_user_runs` (Mistral alternation);
tool args persisted to `.trace.jsonl`. Oracle regression on T20/T30/T22 unchanged after each.


## Live, Codestral (Mistral free plan, api.mistral.ai) — added 2026-09-15, user direction: Codestral is the model from here

Same environment as the Qwen runs (grep off, shell = pytest only, README + target pinned, opaque test, k=8, k_raw=2).
Prompt: **v2** (`analysis/PROMPT_V2.md`; the shared default prompt carried literal examples from other tasks, which
Codestral parroted as fake tool output once compaction removed the raw dumps — see SESSION_LOG 2026-09-15).

| arm | peak | vs C0 | total | steps | facts held | pass | artifact |
|---|---:|---:|---:|---:|---:|:--:|---|
| C0 full history | 26,542 | — | 182,225 | 15 | — | ✅ | `matrix_llm_20260915T043001Z.json` |
| shipped C4 | 27,055 | +1.9% | 187,190 | 16 | 0/8 | ✅ | `knob_sweep_20260915T043034Z.json` |
| **consts-only + visited** (run 1) | **8,784** | **-66.9%** | 77,342 | 14 | 8/8 | ✅ | `knob_sweep_20260915T043058Z.json` |
| **consts-only + visited** (run 2) | **8,798** | **-66.9%** | 77,507 | 14 | 8/8 | ✅ | `knob_sweep_20260915T043120Z.json` |
| **consts-only + visited** (run 3) | **8,988** | **-66.1%** | 81,119 | 15 | 8/8 | ✅ | `knob_sweep_20260915T043146Z.json` |

**consts-only + visited vs C0: -66.9% to -66.1% peak, n=3, 3/3 pass, peak stable to 204 tokens.**
Arm differs from the Qwen consts-only arm by `visited_set: true` (ALREADY_DONE / LAST_ACTION lines); without it Codestral
re-read the refs in a loop under the default prompt (`…041059Z`, 0/1).

### Under the default prompt (superseded, kept for the record)
shipped C4: 26,539 / 26,884 pass (2/2). consts-only + visited: 8,731 pass, 8,896 FAIL, 9,119 FAIL (1/3);
diagnostic run 4 9,571 FAIL. Every failure held 8/8 constants; none was an information loss. Failure = the model
emitting the prompt's example strings as fake tool output (24–76 text-only turns) or stopping at r06 and guessing.

### Not claimable from this section
- That the Qwen and Codestral columns are under one prompt (Qwen = default prompt, Codestral = v2).
- That v2's gain comes from example removal alone until ablation v2a is recorded.
- Anything beyond T22 for Codestral (T21 smoke passed once; no other task run on it).
