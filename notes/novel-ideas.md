# Ideas that exist as complaints, not as shipped harness policies

Searched 2025–2026 blogs/papers. We do **not** claim these are unpublished physics. We claim most agent stacks still compact by **threshold + summary/mask**, and skip the following control laws.

## The gap

- CWL (Semenov & Dorofeev, 2026): eviction should be typed and dependency-linked; summaries destroy causality. Almost nobody ships this in a student harness.
- “Is Agent Memory a Database?” (2026): overwriting facts **destroys the evidence chain**. No DBMS-style invertibility test before delete.
- Chris Lema / “make context loss impossible”: compact only after state is copied out.
- jxnl: compaction is a **decision**, not a token tripwire.

## What we implemented (C4 coverage gate)

**Developed-negative / coverage-gated masking:** a bulky `read_file`/`grep` may be extractive-masked only after that dump **added a protected FACT**. If harvest found nothing, the raw dump stays. Film is not shredded before the negative exists.

This is not CWL’s episode graph and not ACON’s LLM guideline. It is a one-line invertibility rule.

## Shipped in C4 (this round)

1. **Sketch** — covered dumps become `<sketch path=… facts=…>` not a 1600-char extractive block.
2. **Invertibility** — if a fact token would vanish from sketch+slots, do not replace.
3. **Same-path delta** — a later `read_file` of the same path+offset supersedes an earlier uncovered read.
4. **Second pass** — if still over `B_strong`, sketch remaining covered dumps except the last one.
5. **Coverage gate** — still: never sketch unharvested evidence.

## Shipped this round

6. **Retroactive cover** — an older dump becomes covered only after a later harvest, and only if `dump_supports_fact` says the dump is *about* that fact (QUESTION_ID / ANSWER= / CLUE_FOR / packet path). Rumours of other questions do not count. This is the NQ / two-hop law: do not shred the extract until the answer is copy-through in slots.
7. **Clue pointers** — `CLUE_FOR` + `NEXT` are slotted so bulky pointer files can be sketched immediately.

## Still future

1. Full verify dry-run rollback (we only check fact tokens, not the official verifier, before sketch).
2. Async post-episode cleanup.
3. Recompute dependent facts when one slot changes.
4. Official ACON nq_multi_8 still not beaten (preserve-success + large peak cut together).
