# Protocol card (frozen in Phase 0)

**Project:** Adaptive Semantic Context Compaction for Long-Horizon LLM Agents  
**Type:** Empirical systems / evaluation research  
**Independent variable:** compaction policy `C`  
**Held fixed:** model family + snapshot, tool set, task suite, episode caps  
**Last freeze:** 2026-08-14

Change this file only with a dated note at the bottom. Do not silently edit RQ wording.

---

## Claim (one sentence)

A training-free harness policy that **never rewrites protected semantic slots** and chooses **when** and **how hard** to compact from remaining token budget and task-progress events can improve the success–cost trade-off of long-horizon tool agents versus full history, last-k, and fixed-schedule / token-threshold summarisation, and can be shown to fail in labelled ways when it does fail.

## Novelty paragraph (use in every writeup)

Prior work compresses agent context with token-threshold summaries (ACON, ReSum, Anthropic), waste pruning (AgentDiet), or model-invoked compact tools (SelfCompact, Focus, SWE-MeM). We study a **training-free harness policy** that (1) never rewrites protected semantic slots and (2) chooses **when** and **how hard** to compact from remaining budget and task-progress events, evaluated under **matched episode budgets** with a **compaction-failure taxonomy**.

We do **not** claim to invent compaction.

---

## Research questions

**RQ1.** Under a fixed language model and a suite of long-horizon tool-using tasks, does adaptive semantic compaction (protected slots + budget- and progress-triggered compaction with mild/strong aggression) improve the success–cost trade-off relative to (i) full history, (ii) sliding-window last-k, and (iii) fixed-schedule / token-threshold summarisation?

**RQ2.** When compaction hurts, which information is lost — goal/acceptance constraints, error text, identifiers/paths, plan status, or completed-work memory — and does the adaptive policy reduce those failure types versus fixed-threshold summary?

---

## Method sketch (not implemented in Phase 0)

```
history → C (protect slots · compress low-value bulk · adaptive trigger)
       → compact context → frozen LLM → tools → …
```

### Protected slots (verbatim; never summarised)

- Task goal and acceptance criteria
- System / safety / tool-use rules
- Critical state: key paths, IDs, last error, current plan status

### Compressible

Older bulky tool results, completed-subtask chatter, redundant listings.

### Aggression

- **Mild:** shrink old tool dumps only; keep slots + last `k` turns
- **Strong:** also summarise completed cycles; still keep slots + last `k` turns

See `notes/trigger-spec.md` for when C4 fires.

---

## Conditions

| ID | Name | Role | Phase |
| --- | --- | --- | --- |
| C0 | Full history (hard cap = stop/fail) | Upper fidelity / upper cost | 2 |
| C1 | Last-k / FIFO | Non-semantic recency | 2 |
| C2 | Every-N-turn LLM summary | Non-adaptive schedule | 2 |
| C3 | Token-threshold LLM summary | Production-like fixed trigger | 2 |
| **C4** | **Adaptive Semantic Compactor** | **Proposed** | 2 |
| C5 | AgentDiet-style delayed prune | Optional prune baseline | 3+ if C0–C4 clean |
| C4N | C4 + schema-free LLM harvest | P1 ablation (recogniser only) | 3 |
| C6 | Retrieval / externalise (files stay on disk) | Reviewer baseline; was listed as unused LLMLingua-2 | 3 |

**Main matrix = C0–C4 only.**

---

## Metrics

### Primary

| Metric | Definition |
| --- | --- |
| Success | Binary result of `verify.py` (no LLM-as-judge for the main table) |
| Peak tokens | Max input tokens of any agent call in the episode |
| Total tokens | Agent in+out **plus** compressor in+out |
| Steps | Number of agent tool-loop iterations |

### Secondary (RQ2 codebook)

Label each failed run, and each run that succeeds under C0 but fails under a compressor:

1. Lost goal / acceptance constraint
2. Lost error / stack / test name
3. Lost identifier / path / ID
4. Lost plan / progress state
5. Repeated already-finished work
6. Compressor hallucination / invented state
7. Context collapse / over-brief rewrite
8. Other (harness or tool bug — **exclude from method claims**)

---

## Accounting rules

1. One model ID, temperature, `max_tokens`, `max_steps`, `max_tokens_episode` for all conditions.
2. Hard kill when `max_steps` or `max_tokens_episode` is hit. That episode is a failure, not a hang.
3. Compressor tokens always counted. A “cheaper” method that hides compressor cost is invalid.
4. Seeds logged. Pilot: 2 seeds. Main matrix: 3 seeds if budget allows, else 2 with that limitation written down.
5. YAML in `configs/` is a paper artifact. Pin model snapshot strings.

### Model (lock before Phase 1, not in this file yet)

Candidates (pick one after a 3-task cost sketch):

- Cheap API chat model with tool calling (preferred)
- Small open model on a consumer GPU only if tool-calling is reliable

Do **not** use a frontier model for the compressor and a different weak model for the agent unless that pair is itself a registered ablation.

---

## Task rules

See `tasks/SHORTLIST.md`. Every task must:

1. Need multi-step file/shell tools
2. Have an automatic verifier
3. Be long by construction (target ≥ 15 tool steps **or** bulky dumps)
4. Use public / synthetic data only
5. Run on a laptop + one API

Primary substrate: student-authored mini-suite. Not AppWorld, not full SWE-bench, not GAIA, not BrowseComp.

---

## Pre-registration (what we will report even if C4 loses)

- Full C0–C4 table: success, peak tokens, total tokens, steps
- RQ2 label counts on failures
- Ablations in Phase 4 if time: slots-off, budget-only, progress-only
- Negative or mixed results stay in the paper

---

## Change log

| Date | Change |
| --- | --- |
| 2026-08-14 | Initial freeze from Phase 0 plan |
| 2026-08-14 | Locked model `z-ai/glm-4.7-flash-free` (Zenmux). Raised `max_tokens_episode` to 2e6 after C0 T02 exceeded 200k honest total tokens. |
| 2026-08-14 | Slots extract IDs only from ERROR-level lines; last_error is sticky. |
| 2026-08-14 | Locked live model to NVIDIA NIM `nvidia/nemotron-3.5-lightning-30b-a3b` (thinking off). |
| 2026-08-14 | Switched live model to InferX `Qwen3.6-35B-A3B-fp8-no-thinking` after free-model bakeoff. |
| 2026-08-16 | InferX removed `Qwen3.6-35B-A3B-fp8-no-thinking` (404). Second live model: `deepseek-v4-flash` via `ASCC_MODEL`. Qwen tables stay as the locked-snapshot results; DeepSeek is a new column, not a silent overwrite. |
| 2026-08-16 | Harness: stop the episode when `write_file` of ticket.json / answers.json / report.json already passes `verify.py` (`verified_on_write`). This is not a C4 claim; it stops the T31 write-loop. |
| 2026-08-16 | C4 retroactive cover: after a FACT is slotted, older dumps that *support* that fact (QUESTION_ID / ANSWER= / CLUE_FOR / packet path) may be sketched. Cross-question rumours do not count. Slots also harvest `CLUE_FOR`+`NEXT` pointers. |
| 2026-08-16 | P1: condition `C4N` = C4 control laws + schema-free LLM fact extract (`compactor/harvest.py`). Extractor tokens count as compressor. First prompt frozen; do not tune to force a pass. |
| 2026-08-16 | C6 reassigned from unused LLMLingua-2 stub to retrieval/externalise baseline (history pruned; workspace stays on disk). RQs unchanged. |
