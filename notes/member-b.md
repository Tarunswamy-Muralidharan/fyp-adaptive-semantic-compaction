# Member B notes — adaptive / active / structured compaction

Mission: what “adaptive” already means. What is left for protected slots + budget/progress.

---

## B1. SelfCompact — Self-Compacting Language Model Agents

- **Abs:** https://arxiv.org/abs/2606.23525
- **PDF:** https://arxiv.org/pdf/2606.23525
- **Code:** check abstract / HF (not required to run)
- **Authors:** Li, Zhang, Jurayj, Wang, Jin, Farajtabar, Nalisnick, Khashabi
- **Relevance:** **closest rival to the word “Adaptive”**

**Problem.** Fixed-interval / token-threshold compaction ignores trajectory structure and can wipe a mid-search derivation.

**Method.** Inference-time only, no fine-tune:

1. A **compact tool** the model may call
2. A **rubric**: fire when a sub-task resolved or the trajectory is converging; suppress mid-derivation or when stuck

Tool alone is used at the wrong time (or never). Rubric alone cannot act. Together they get adaptive compaction.

**Tests.** Six benches (competitive math + agentic search), seven models. Up to **+18.1 pp** on math vs no-summary; **+5–9 pp** on search; **30–70%** lower per-question cost than fixed-interval summary.

**Copy.** Progress events (sub-task done) as a *harness* trigger, not a model tool.

**Avoid.** Making “the model decides when to compact” our core claim. Write the differentiation page (`notes/adaptive-vs-rivals.md`).

---

## B2. Focus — Active Context Compression

- **Abs:** https://arxiv.org/abs/2601.07190
- **PDF:** https://arxiv.org/pdf/2601.07190
- **Relevance:** **knowledge-block pattern; tiny eval**

**Problem.** “Context bloat” on SWE-style loops; passive external summarisers the agent cannot control.

**Method.** Agent-centric: consolidate into a persistent **Knowledge** block, then prune raw history. Prompted to compress often.

**Tests.** **N=5** SWE-bench Lite, Claude Haiku 4.5. Tokens 14.9M → 11.5M (−22.7%), accuracy 3/5 both. ~6 compressions/task; up to 57% on one instance.

**Copy.** Knowledge block ≈ our critical-state slot.

**Avoid.** Citing N=5 as if it were a protocol. Do not claim we replicate Focus.

---

## B3. CWL — Beyond Compaction: Structured Context Eviction

- **Abs:** https://arxiv.org/abs/2606.11213
- **PDF:** https://arxiv.org/pdf/2606.11213
- **Relevance:** **failure modes + alternative “how”**

**Problem.** Summarisation is lossy, destroys causal structure, costs a blocking LLM call, and can hallucinate.

**Method.** Agent tags typed, dependency-linked **episodes**. A deterministic, **LLM-free** policy evicts by priority when over budget. Keeps user turns and the active exploratory context. Drops action episodes whose effects are already in the environment.

**Tests.** They report one agent session of **89 sequential tasks / 80M tokens** with no measured accuracy drop vs isolated per-task sessions. Treat as a systems anecdote, not our bench.

**Copy.** Four summary-failure types → RQ2 labels 6 and structural siblings.

**Avoid.** Building an episode graph in Phase 0–2.

---

## B4. CompactionRL

- **Abs:** https://arxiv.org/abs/2607.05378
- **PDF:** https://arxiv.org/pdf/2607.05378
- **Relevance:** **training-time cousin; out of scope**

**Method.** RL with compaction inside rollouts; token-level loss norm + cross-trajectory GAE. Train the *same* model to act *and* summarise.

**Tests.** GLM-4.5-Air 66.8% SWE-Verified / 24.5% TB2.0 (+7.0 / +3.1). GLM-4.7-Flash 56.0 / 20.2. Used in GLM-5.2 training.

**Copy.** Nothing for implementation.

**Avoid.** Any RL training plan.

---

## B5. PAACE — Plan-Aware Automated Agent Context Engineering

- **Abs:** https://arxiv.org/abs/2512.16970
- **PDF:** https://arxiv.org/pdf/2512.16970
- **Relevance:** **plan-conditioned importance (close to “semantic”)**

**Method.** Next-k-task relevance, plan-structure analysis, instruction co-refinement, function-preserving compression. PAACE-Syn (synthetic traces) + PAACE-FT (distilled compressor, ~97% of teacher, much cheaper).

**Tests.** AppWorld, OfficeBench, 8-objective QA (same world as ACON). Higher accuracy, lower peak context / dependency.

**Copy.** Score a blob higher if it overlaps the *current plan step* (keyword / path overlap is enough for students).

**Avoid.** PAACE-Syn/FT pipeline.

---

## B6. SWE-MeM — Learning Adaptive Memory Management

- **Abs:** https://arxiv.org/abs/2606.28434
- **PDF:** https://arxiv.org/pdf/2606.28434
- **Relevance:** **learned adaptive rival**

**Problem.** Static compression workflows freeze *when* and *how coarse* to compress.

**Method.** A memory tool: the agent chooses when / what / how from state, progress, and remaining budget. Trained with synthetic proactive traces + Memory-aware GRPO.

**Tests.** SWE-Bench Verified: 43.4% (4B) and 60.2% (30B), better and cheaper than their memory baselines.

**Copy.** The *inputs* they condition on (state, progress, remaining budget) — those are exactly C4’s trigger features, except we specify the rule instead of learning it.

**Avoid.** Claiming we “learn adaptive memory.”

---

## Member B synthesis questions

### When-to-compact rules seen

1. Token / window threshold  
2. Every N  
3. Last-k  
4. Delayed sliding prune (`a,b,θ`)  
5. Model compact-tool + rubric  
6. Knowledge-block then wipe  
7. Plan next-k relevance  
8. Learned memory tool  
9. Dependency eviction  
10. **Ours:** budget + progress + waste, harness-side, slots frozen  

### LLM summary vs drop

- Summary: ACON, ReSum, SelfCompact, CompactionRL, Anthropic  
- Drop / prune: AgentDiet, TACO, CWL, Anthropic tool-result clearing  
- We do **both**: mild = drop/shrink dumps; strong = summarise completed cycles  

### Failure modes when adaptive is wrong

- Compact mid-derivation (SelfCompact)  
- Collapse / brevity (ACE)  
- Hallucinated summary (CWL)  
- Lost IDs / errors (AgentDiet LLMLingua case)  
- Extra compressor $ (ACON)  

### Student-scale adaptive rules we will implement (C4)

See `notes/trigger-spec.md`. Two rules only:

- Fire **mild** at budget `B_mild` or when a subtask completes and a dump > `θ`  
- Fire **strong** at budget `B_strong`  

Do not add a compact tool in the core matrix.
