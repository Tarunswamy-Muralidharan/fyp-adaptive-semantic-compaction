# Member C notes — foundations, memory, generic baselines

Mission: related-work structure, ACE risks, which generic compressor is a fair baseline.

---

## C1. ACE — Agentic Context Engineering

- **Abs:** https://arxiv.org/abs/2510.04618
- **PDF:** https://arxiv.org/pdf/2510.04618
- **Venue:** ICLR 2026
- **Relevance:** **main risk paper (collapse / brevity)**

**Problem.** Context adaptation via rewrite often (1) drops domain detail for short summaries (**brevity bias**) and (2) erodes facts over iterative rewrites (**context collapse**).

**Method.** Treat context as an evolving **playbook**. Modular generate → reflect → curate. Incremental structured updates, not one-shot rewrite. Works offline (system prompt) and online (agent memory). Can use execution feedback without labels.

**Tests.** Agent + finance benches: they report +10.6% / +8.6% vs strong baselines, lower adaptation latency. AppWorld: smaller open model matches a top production agent on average and beats it on the hard split.

**Copy.** RQ2 labels 7 (collapse) and the rule **do not rewrite protected slots**. Incremental slot updates (overwrite `last_error`, do not summarise it).

**Avoid.** Building ACE playbook evolution as our method. That is a different IV (cross-task memory).

---

## C2. MemGPT — Towards LLMs as Operating Systems

- **Abs:** https://arxiv.org/abs/2310.08560
- **PDF:** https://arxiv.org/pdf/2310.08560
- **Code:** https://github.com/cpacker/MemGPT (Letta ecosystem — verify current name)
- **Relevance:** **neighbor (external memory)**

**Problem.** Fixed windows block long documents and multi-session chat.

**Method.** Virtual memory: move data between main context and slower external store; interrupts for control flow.

**Tests.** Document analysis beyond the raw window; multi-session chat that remembers.

**Copy.** Related-work contrast: *paging out* vs *compacting in-window*.

**Avoid.** Implementing Letta as the FYP.

---

## C3. Memory for Autonomous LLM Agents (survey)

- **Abs:** https://arxiv.org/abs/2603.07670
- **PDF:** https://arxiv.org/pdf/2603.07670
- **Relevance:** **chapter structure**

**Claim.** Memory is write–manage–read coupled to perception and action. Three-axis taxonomy: temporal scope, representational substrate, control policy.

**Five families.** Context-resident compression; retrieval stores; reflective self-improvement; hierarchical virtual context; policy-learned management.

**Where we sit.** Context-resident compression + a **specified** (not learned) control policy. Retrieval / OS memory = MemGPT. Learned management = SWE-MeM / CompactionRL.

**Copy.** Use this outline in Chapter 2.

---

## C4. LLMLingua

- **Abs:** https://arxiv.org/abs/2310.05736
- **PDF:** https://arxiv.org/pdf/2310.05736
- **Code:** https://github.com/microsoft/LLMLingua
- **Relevance:** **generic baseline (weak on agents)**

Token-level prompt compression for faster inference. Not agent-specific.

**Copy.** Name it as the classic generic compressor.

---

## C5. LongLLMLingua

- **Abs:** https://arxiv.org/abs/2310.06839
- **PDF:** https://arxiv.org/pdf/2310.06839
- **Code:** same LLMLingua repo
- **Relevance:** long-context / RAG cousin

Question-aware compression for long documents. Still not trajectory-aware.

---

## C6. LLMLingua-2

- **Abs:** https://arxiv.org/abs/2403.12968
- **PDF:** https://arxiv.org/pdf/2403.12968
- **Code:** same repo
- **Relevance:** **easiest generic baseline if we add C6**

Distilled, faster, task-agnostic. AgentDiet’s case study: it **destroyed test names** while GPT-5 mini kept the failed test and dropped PASSED spam.

**Recommendation for C6:** **No for Phase 2.** Revisit in Phase 3+ only if C0–C4 are done and someone can run LLMLingua-2 locally in <1 day. If we add it, treat it as a *negative-control* baseline we expect to lose IDs.

---

## C7. ACC — Agent Cognitive Compressor

- **Abs:** https://arxiv.org/abs/2601.11653
- **PDF:** https://arxiv.org/pdf/2601.11653
- **Relevance:** **neighbor (replace transcript)**

**Problem.** Transcript replay and RAG memory grow without bound and can be poisoned.

**Method.** Bounded internal state updated each turn. Separates artifact recall from *state commitment*.

**Tests.** Live judge on IT / cyber / healthcare multi-turn scenarios; lower hallucination and drift vs replay/RAG. Different domain and eval style than our verifier-based suite.

**Copy.** Cite as “bounded state instead of replay.”

**Avoid.** Replacing our runner with ACC.

---

## Member C synthesis

### Four-bucket map (all packs)

| Bucket | Papers |
| --- | --- |
| History compression | ACON (hist), ReSum, SelfCompact, Focus, CompactionRL |
| Observation compression | ACON (obs), TACO, AgentDiet, Anthropic tool-clear |
| External / hierarchical memory | MemGPT, ACC (bounded state), ACE playbooks (cross-task) |
| Generic prompt compression | LLMLingua family |

### ACE risks we must measure

1. Brevity bias — summary too short to act  
2. Context collapse — iterative rewrite deletes IDs / constraints  
3. (plus CWL) compressor hallucination  

These are RQ2 labels 6 and 7, plus 1–3 if the lost fact is a goal, error, or path.

### Related-work section order (recommended)

1. Problem (unbounded ReAct context)  
2. History compressors (ACON, ReSum)  
3. Observation / waste (TACO, AgentDiet)  
4. Adaptive / learned (SelfCompact, SWE-MeM, PAACE)  
5. Structured eviction (CWL)  
6. External memory (MemGPT) and playbooks (ACE)  
7. Generic Lingua  
8. Our delta  

Full prose: `notes/related-work.md`.
