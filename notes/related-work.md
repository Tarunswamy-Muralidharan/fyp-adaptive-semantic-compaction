# Related-work note (Phase 0)

**Use:** thesis Chapter 2 spine.  
**Stance:** we sit in *context-resident compression* with a **specified control policy**. We do not invent compaction.

Du (2026) organises agent memory as a write–manage–read loop with five mechanism families: context-resident compression, retrieval-augmented stores, reflective self-improvement, hierarchical virtual context, and policy-learned management. Our `C` is the first family. MemGPT is the fourth. SWE-MeM / CompactionRL / ReSum-GRPO are the fifth. ACE is closer to reflective / playbook evolution across tasks.

---

## 1. Problem

ReAct-style agents append every thought, action, and observation. Over long horizons that causes:

- Unbounded token cost (transformer attention is quadratic; KV cache only hides part of it)
- Reliability drop from noise, stale errors, and “context rot” (Anthropic)
- Hard window limits that abort the task (ReSum’s BrowseComp analysis)

Production systems already compact near the window (Anthropic: summarise + restart, keep last files; optional tool-result clearing). The research question is **which policy** to use, and **what is lost**.

---

## 2. Four buckets

### 2.1 History / trajectory compression

**ACON** (Kang et al., 2025) compresses interaction history (and separately the latest observation) with an LLM once a length threshold is crossed. The distinctive piece is *guideline optimization* in natural language: contrast full-history successes with compressed failures (UT), then shorten successful compressions (CO). Distilled compressors keep most of the teacher. Benchmarks: AppWorld, OfficeBench, 8-objective QA. Peak tokens down 26–54%. FIFO, retrieval, LLMLingua, and naive prompting are weaker. Their own cost appendix: history compression can *raise* billed API cost because of compressor calls and KV-cache invalidation.

**ReSum** (Wu et al., 2025) periodically summarises a web-search ReAct loop and restarts from `(query, summary)`. Training-free already beats ReAct (~+4.5 pp average on GAIA / BrowseComp). ReSum-GRPO teaches the *agent* to reason from summaries. Their “Recent History” truncation baseline is weak. Trigger in the paper is window-full, not progress-aware.

**SelfCompact** (Li et al., 2026) lets the model call a compact tool, guided by a rubric (fire after a sub-task resolves; suppress mid-derivation). This is the closest published meaning of “adaptive.” Tool without rubric is used badly; rubric without tool cannot act.

**Focus** (Verma, 2026) writes a Knowledge block and prunes raw history. N=5 SWE-lite; token cut ~23% at matched 3/5 accuracy. Too small to copy as a protocol.

**CompactionRL** (Li et al., 2026) trains through compaction (SWE-bench Verified, Terminal-Bench 2.0). Out of our compute.

### 2.2 Observation / tool-dump compression

**ACON** also compresses oversized latest observations (`T_obs` ≈ 1024).

**TACO** (Ren et al., 2026) mines reusable rules that filter low-value terminal stdout. Training-free plug-in on TerminalBench / SWE-lite-style suites.

**AgentDiet** (Xiao et al., 2025) is inference-time *trajectory reduction* for coding agents. Waste types: useless, redundant, expired. A cheap reflection LLM rewrites one *delayed* step (`a=2, b=1, θ=500`). Agents given an `erase` tool did not use it reliably — so timing is harness-side, not self-initiated. Input tokens −40–60%; net cost −21–36% after compressor overhead; Pass% held. LLMLingua-2 mangled test names.

Anthropic’s lightest safe lever is **clearing old tool results**.

### 2.3 Structured eviction and bounded state

**CWL** (Semenov & Dorofeev, 2026) annotates typed, dependency-linked episodes and evicts with a deterministic, LLM-free policy. They list four summary failures: unpredictable loss, destroyed causality, blocking compressor cost, compression hallucination. Those four enter our RQ2 codebook.

**ACC** (Bousetouane, 2026) replaces transcript replay with a bounded internal state updated each turn. Different architecture; neighbor only.

### 2.4 External memory, playbooks, generic compressors

**MemGPT** (Packer et al., 2023) pages between a core window and external store (OS analogy). We compact *inside* the window; we do not build Letta.

**ACE** (Zhang et al., 2025/26) evolves playbooks with incremental updates. Two diseases of naive rewrite: **brevity bias** and **context collapse**. This is the main risk paper for any summariser, including ours. Protected slots exist to resist collapse.

**PAACE** (Yuksel, 2025) scores keep/drop by upcoming plan steps (next-k). Same ACON-style benches. We can steal the *signal* (overlap with current plan) without their synthetic teacher pipeline.

**SWE-MeM** (Gao et al., 2026) learns when/what/how to compress via a memory tool + Memory-aware GRPO. Learned-adaptive rival; not our IV.

**LLMLingua / LongLLMLingua / LLMLingua-2** (Jiang et al., 2023; Pan et al., 2024) drop tokens in generic prompts. Official Microsoft code. Both ACON and AgentDiet used them as baselines and found them weak on agent/code traces. Optional C6 only.

---

## 3. “When to compact” — published answers

| Rule | Who | Our use |
| --- | --- | --- |
| Token / window threshold | ACON, ReSum, Anthropic | Required baseline C3 |
| Every N turns | common production hack | Baseline C2 |
| Recency / last-k | FIFO, ReSum Recent History | Baseline C1 |
| Delayed per-step prune | AgentDiet `a=2` | Optional C5; last-k is sacred |
| Model-invoked compact tool + rubric | SelfCompact, Focus, SWE-MeM | Rival; not our core C |
| Next-k plan relevance | PAACE | Cheap importance signal |
| Dependency-graph eviction | CWL | Later optional |
| Budget + progress + waste (harness) | **this FYP** | C4 |

---

## 4. Positioning

| Paper | Relation |
| --- | --- |
| ACON | Closest systems paper. Cite as parent. We skip UT/CO + distill + AppWorld. |
| ReSum | Periodic-summary parent of C2/C3. We skip GRPO and live web. |
| AgentDiet | Waste types + honest cost + delayed rewrite. Optional C5. |
| SelfCompact / SWE-MeM / Focus | Rivals for the word “adaptive.” Ours is specified harness policy, not a model tool. |
| ACE / CWL | Failure science we must measure. |
| MemGPT / ACC | Neighbors (external memory / replace transcript). |
| LLMLingua | Weak generic baseline. |

**Delta we are allowed to claim:** protected-slot copy-through + dual trigger (budget and progress) + mild/strong aggression + matched-budget student protocol + labelled compaction failures.

**Delta we are not allowed to claim:** first agent compressor; better than ACON on AppWorld; a new foundation model; a product memory OS.

---

## 5. Design rules taken from the literature

1. Split streams: tool dumps ≠ goals ≠ last errors.
2. Token-threshold is the production default and a *baseline*, not a contribution.
3. “Adaptive” is already published. Define ours in operational terms.
4. Never rewrite protected text (ACE collapse).
5. Do not mutate the newest steps (AgentDiet `a`).
6. Count compressor tokens (AgentDiet, ACON).
7. Training-free first.
8. Tasks must be long by construction (ReSum dropped SimpleQA for this reason).

---

## 6. Must-cite set for the paper

ACON, ReSum, AgentDiet, SelfCompact, ACE, Anthropic note, MemGPT, LLMLingua-2.  
Secondary: TACO, Focus, CWL, PAACE, SWE-MeM, CompactionRL, memory survey, ACC.
