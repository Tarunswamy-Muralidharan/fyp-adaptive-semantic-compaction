# C4 trigger spec

Member B deliverable. Deterministic harness rules. The agent does **not** get a compact tool in the main matrix.

---

## Slots (copy-through)

Maintained by the harness, not by free-form summary.

| Slot | Written by | Update rule |
| --- | --- | --- |
| `goal` | task file | Immutable after start |
| `acceptance` | task file | Immutable |
| `rules` | system prompt excerpt | Immutable |
| `paths_ids` | regex / explicit `state:` lines from tool output | Union; never delete |
| `last_error` | last non-zero stderr / failed test block (truncated) | Overwrite |
| `plan_status` | last parsed plan line or `progress:` marker | Overwrite |

Summariser output is **concatenated after** these slots. If a summary contradicts a slot, the slot wins (harness ignores the conflicting sentence; we can log a `slot_conflict` flag for RQ2).

---

## Triggers

Evaluate after every tool step, in this order. First match fires.

| Name | Condition | Aggression |
| --- | --- | --- |
| `strong_budget` | `tokens_now >= B_strong` | strong |
| `mild_budget` | `tokens_now >= B_mild` | mild |
| `progress_waste` | `progress_event` **and** oldest uncompressed tool blob `> θ` | mild |

Defaults (tune after smoke, record in YAML):

```text
B_mild: 3000
B_strong: 5000
k: 8
theta: 500
```

`tokens_now` = estimated tokens of (system + slots + summary + raw tail), same estimator as C3.

---

## Progress events (explicit, not model-judged)

A progress event is true if **any**:

1. Task ships numbered subgoals and a verifier hook or file artifact for subgoal `i` appears  
2. Agent writes a line matching `PROGRESS: <step> done` **and** the named artifact exists  
3. A test file goes from fail to pass (detected by the harness scanning the last tool output)

If we cannot detect progress on a task, that task only uses **budget** triggers. That is fine and must be recorded in the shortlist column “progress signal.”

---

## What mild vs strong do

**Mild (C4-v2, 2026-08-14)**

- Do not touch slots  
- **Observation masking** (SWE-agent / JetBrains Junie): last `k_raw` tool dumps stay raw  
- Older dumps longer than `θ` are replaced by an **extractive keep** (headers + identifier/error/seal lines), not a one-line stub and not an LLM rewrite  
- Cite Lindenbauer et al. / JetBrains 2025: masking beat LLM summaries on cost; we do not claim to invent masking  

**Strong**

- Same protections  
- Default `llm_strong: false` — no extra compressor call (C2/C3 already test LLM summary)  
- Optional `llm_strong: true` still summarises retired cycles (old C4)

---

## What we will not do in C4

- No compact tool  
- No rubric the model must “understand”  
- No UT/CO guideline search  
- No vector memory  
- No rewriting `goal` / `acceptance` / `rules`
