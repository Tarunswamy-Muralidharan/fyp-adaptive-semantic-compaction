# Baseline spec (C0–C3)

Member A deliverable. Algorithms only. Implementation is Phase 2.

Shared for all conditions:

- Same `system` prompt, tools, model, temperature, `max_steps`, `max_tokens_episode`
- Trajectory `T` is a list of steps `{assistant, tool}` plus the initial user task
- Token length = tokenizer used for the chosen model (or vendor usage if API)
- Last `k` steps are **never** rewritten in C1–C4 (C0 has nothing to rewrite)

---

## C0 — Full history

**Keep.** Entire `T` every call.

**When the window / episode cap is hit.** Stop. Mark fail (`cap_exceeded`). Do not silently truncate. Silent truncate would contaminate C0 with C1.

**Compressor tokens.** 0.

**Parent.** ACON “No Compression”; ReAct.

---

## C1 — Last-k / FIFO

**Keep.** System + user task + the last `k` steps. Drop older steps with no summary.

**Trigger.** Every call (always a sliding window).

**Default.** `k: 8` (tune after the 3-task smoke so C1 is cheaper than C0 but not empty).

**Compressor tokens.** 0.

**Parent.** ACON FIFO; ReSum “Recent History” (they used 22k tokens; we use step-count `k` so it is model-agnostic).

**Not allowed.** Sneaking a summary of the dropped prefix into C1. That would be C2.

---

## C2 — Every-N-turn LLM summary

**Keep.** System + user task + **one running summary** + last `k` raw steps.

**Trigger.** After every `N` completed tool steps (`N` default 6), if there exists uncompressed history older than `k`.

**What the summariser sees.** The previous summary (if any) + the block of steps being retired. It must **not** be asked to rewrite the protected slot block (C2 has no protected slots; that is C4). For a fair “dumb summary” baseline, the prompt is generic: “Summarise the following agent steps. Keep facts, IDs, errors, and paths if present.”

**Replace.** Retired steps become the new running summary. Last `k` stay raw.

**Compressor tokens.** Count the summariser call.

**Parent.** ReSum periodic summary, minus their specialised ReSumTool-30B.

---

## C3 — Token-threshold LLM summary

**Keep.** Same shape as C2: system + user task + running summary + last `k` raw.

**Trigger.** When estimated input tokens of the *next* agent call would exceed `T_hist` (default **4096** extra dynamic tokens, ACON-like). Not every N.

**Summariser.** Same generic prompt as C2.

**Parent.** ACON history threshold; Anthropic production compaction; ReSum window-full (they fire at 32k; we fire earlier so student traces actually compact).

**Difference from C2.** Same *how*, different *when*. This is the production-like fixed trigger.

---

## What C0–C3 are not

- Not ACON UT/CO  
- Not AgentDiet reflection  
- Not a compact *tool* the agent may call  
- Not LLMLingua  

Those are C4 / C5 / C6 / rivals.
