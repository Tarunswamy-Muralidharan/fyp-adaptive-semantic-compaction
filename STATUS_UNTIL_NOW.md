# FYP status — what has been done so far

**Project:** Adaptive Semantic Context Compaction for Long-Horizon LLM Agents  
**Type:** undergraduate empirical paper / eval (not a product)  
**Repo:** `C:\Users\tmswa\Projects\fyp-adaptive-semantic-compaction`  
**This file:** 2026-08-25 snapshot of the whole run so far.

We hold the **model** fixed and vary only the **compaction policy** `C`. Success is `verify.py` only. Compressor tokens count. We do **not** claim to invent compaction, and we do **not** claim to beat ACON on AppWorld or official `nq_multi_8`.

Longer logs: `analysis/SESSION_LOG.md`, `analysis/MORNING_REPORT.md`, `HANDOFF_FOR_CLAUDE.md`, `PROTOCOL.md`, `analysis/RESULTS.md`.

---

## 1. What the system is

A ReAct tool agent with pluggable compaction:

| ID | Meaning |
| --- | --- |
| C0 | Full history |
| C1 | Last-k FIFO |
| C2 | Every-N LLM summary |
| C3 | Token-threshold summary (ACON-like *gate* only) |
| **C4** | Protected slots + coverage-gated sketches + invertibility + retroactive cover |
| C4N | Same C4 laws, schema-free LLM fact harvest (P1 ablation) |
| C5 | AgentDiet *timing* stub |
| C6 | Retrieval / externalise (prune history, files stay on disk) |

Tasks that actually measure compaction: **T20** packet seals, **T21** coding + bulky tables, **T30** 8-obj QA, **T31** two-hop QA, official ACON `nq_multi_8` (local wiki extracts).

---

## 2. What was built in code

- Harness: `harness/agent.py` (ReAct, `verified_on_write`, optional token/time watchdog)
- Compaction: `compactor/policies.py`, `extractive.py`, `harvest.py` (C4N prompts v1–v3)
- Slots: planted-marker harvest for C4-regex; `dump_supports_fact` so T31 rumours are not treated as evidence
- Eval: `eval/matrix.py`, `oracle_agent.py`, `horizon.py`, `acon_nq.py`, `nq_shape.py`, slope/scoreboard scripts
- Tests: `tests/test_policies.py` — **21 passed** as of 2026-08-25

---

## 3. Headline empirical results (honest)

### Oracle isolation (same tool script; answer from compacted context)

C4-regex **passes** T20 / T30 / T31; C1 / C3 / C6 **fail** (lost early facts).  
T21: C4 **pass** peak 7347 vs C0 19226 vs C6 **fail** (`matrix_oracle_20260816T172705Z.json`, `matrix_oracle_20260823T151728Z.json`).

Slots-off ablation: peak stays cheap, **success dies**. Copy-through FACTS are what keep the ticket.

### Critical horizon \(N^*\) (packet chain)

Pre-renderer-fix full sweep (`horizon_oracle_20260816T162316Z.json`, 98 rows, seeds 0–1):

| Policy | First fail |
| --- | --- |
| C5 | 6 |
| C1 / C2 / C3 / C6 | 9 |
| C4 | 15 (all seals were harvested; renderer hid p13+) |
| C0 | 24 (`cap_exceeded` at 2e6 episode cap) |

That C4 fail at 15 is a **channel** bound (A5), diagnosed *after* the fail, not a pre-registered prediction.

After rendering all `pNN.md:SEAL` + `FACTS_CONCAT`: C4 **passes N=15, 18, 24, 30** (seeds 0–2) and **N=36** seed 0, peak **14005**.  
`horizon_oracle_20260816T162358Z.json`, `…170238Z.json`, `…170340Z.json`, `…172732Z.json`.

C4 peak is **not flat**. Slopes (`horizon_slopes_20260816T172755Z.json`): C0 **~6789 tok/hop** (R² 0.9999), C4 **~24 tok/hop** (R² 0.985), about **278× shallower**.

Three failure modes: `analysis/failure_modes_overnight.md` (resource vs information vs channel).

### P1 — schema-free harvest (C4N) **did not hold**

Same C4 gate; only recognition changed. Three honest prompts on DeepSeek. Extractor bound questions / decoy seals; the gate then sketched those dumps.

C4-regex still **passes** T20/T30/T31. C4N **fails** all three. Official NQ mean EM **0.167** for both C4 and C4N vs C0 **0.667**. **Not an ACON beat.**  
`notes/overnight-p1-boundary.md`.

### Live DeepSeek-V4-Flash (second column; do not overwrite Qwen tables)

Curated table: `analysis/live_c0_c4_c6_curated.md`

| Task | C0 | C4 | C6 |
| --- | --- | --- | --- |
| T30 | 49241 / 231830 pass | **7488 / 32218** pass | 48738 / 314875 pass |
| T31 | 88753 / 532508 pass | **6618 / 43021** pass | 46313 / 362164 pass (600k arm) |
| T20 | Qwen column (C4 sketch-pack 11937 / 95389) | — | never finished (watchdog / quota) |

Live C6 can **match success** by re-reading disk. It does **not** beat C4 on cost. Oracle C6 still fails because the finalizer cannot re-read.

Live T20 C4 on DeepSeek previously looped p01/p02 (model-following, not a C4 peak claim). Qwen T20 C4 is the live T20 column.

### Step inflation

Live C4 takes **1.5–2.3×** C0 steps on T30/T31; oracle step ratio is 1.0. Coverage gating induces re-derivation. `analysis/step_inflation.json`.

### RQ2 codebook

`analysis/rq2_codebook.json` + `RQ2_CODEBOOK.md`. Identifier loss dominates C1/C3. Label 8 (transport) excluded from method claims.

---

## 4. APIs — what broke, what works

### InferX (locked live provider for Qwen / DeepSeek tables)

**Not a DNS/site outage.** Console is up. Two separate issues:

1. Free models we locked were **removed** from Endpoints (`deepseek-v4-flash`, `Qwen3.6-35B-A3B-fp8-no-thinking`).
2. Billing: balance **-$0.03**, quota **$0.00**, status **Quota Exceeded** after a paid `flash-0731` run (~$0.03). While that status is set, **even 100%-off models refuse** every ping.

Still listed as 100% off ($0): Qwen3.6-35B-A3B-FP8, Qwen3.8-27B-FP8, Qwen3-Coder-Next-FP8, Devstral. Those would be a **new snapshot column**, not a silent overwrite. Unblock: add credits on Billing ($1→$5 offer was still showing). Details: `analysis/inferx-why-down-20260825.md`.

### OpenRouter Ox Alpha (checked 2026-08-25)

User pasted an OpenRouter key in Notepad (`sk-or-v1-…`). Not InferX.

- Base URL: `https://openrouter.ai/api/v1`
- Model: `stealth/ox-alpha`
- Chat PONG: **works**
- Tool call `add(7,5)`: **works**
- Listed **free**, 1M context, cost **$0** on those probes

Key was **not** written into `.env`. Wiring it as a new live column is waiting on an explicit go-ahead.

---

## 5. What is still open

- Wire OpenRouter `stealth/ox-alpha` as a **new** live column (if you want).
- Finish live C6 T20 under a named cap, only after InferX quota recovers or on OpenRouter.
- Do **not** retune C4N prompts to force a pass.
- Official ACON NQ still not beaten.
- Paper write-up: slope claim, three-mode taxonomy, GC framing (`notes/gc-framing.md`, `notes/nstar-lemma.md`).

---

## 6. Hard rules that stayed in force

- Do not weaken tasks or `verify.py`.
- Do not overwrite old analysis JSON; new runs get timestamped files.
- Qwen tables stay; DeepSeek is a second column.
- `watchdog_tokens` / `llm_error` / quota are **not** policy results.
- Retroactive cover goes through `dump_supports_fact` (T31 rumours).
