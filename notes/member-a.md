# Member A notes — core agent context compression

Mission: closest papers + official ACON code. After reading: how ACON compresses, what they tested, which baselines we re-implement.

---

## A1. ACON — Optimizing Context Compression for Long-horizon LLM Agents

- **Abs:** https://arxiv.org/abs/2510.00615
- **PDF:** https://arxiv.org/pdf/2510.00615
- **Code:** https://github.com/microsoft/acon
- **Authors:** Kang, Chen, Han, Inan, Wutschitz, Chen, Sim, Rajmohan (KAIST / Microsoft)
- **Relevance:** **closest paper / must-cite parent**

**Problem.** Long-horizon agents accumulate actions and observations. Cost grows; long contexts also distract. Prior compression is mostly single-step QA or chat memory, not multi-step tool state.

**Method.** Two compressors, both LLM + natural-language *guideline*:

1. **History** if `|h| > T_hist` (they like ~4096)
2. **Latest observation** if `|o| > T_obs` (they like ~1024)

Guidelines are optimized without gradients:

- **UT (utility):** look at tasks where *full* history succeeds and *compressed* fails; rewrite the guideline so those facts survive
- **CO (compression):** on successes, ask what was actually used; shorten the guideline

Then distill the teacher compressor into Qwen-8B/14B / Phi-4 with LoRA.

**Tests.** AppWorld (~15+ steps, many apps), OfficeBench, 8-objective QA. Agent often GPT-4.1; also GPT-4.1-mini and Qwen-14B.

**Metrics.** Task score; steps; **peak input tokens**; “dependency” (how much generation leans on history). Peak tokens **−26–54%** while large-model accuracy is largely kept. Distilled compressor keeps **>95%** of teacher. Small agents *gain* a lot (they quote up to ~32 / 20 / 46% relative lifts) because long junk hurts them more.

**Code.** Yes. See `notes/acon-repo-do-not-copy.md`.

**Copy.** Two streams (history vs observation). Threshold trigger as **C3**. Their baseline list. Peak tokens + success. Honest cost caveat.

**Avoid.** UT/CO loop, o3-as-optimizer, 14B distill, AppWorld as our primary bench.

---

## A2. ReSum — Long-Horizon Search via Context Summarization

- **Abs:** https://arxiv.org/abs/2509.13313
- **PDF:** https://arxiv.org/pdf/2509.13313
- **Code:** not a single must-clone Microsoft-style repo; web-agent stack (WebSailor + ReSumTool-30B)
- **Relevance:** **baseline parent (C2/C3)**

**Problem.** Web ReAct hits 32k before hard BrowseComp items finish. Failed cases use more tool calls and more tokens.

**Method.** Same ReAct loop until a trigger; then a summary model writes a goal-oriented summary (evidence + gaps). History resets to `(original query, summary)`. Their implemented trigger is **window-full**. They mention agent-initiated summary as future work. Extra: ReSumTool-30B (SFT summariser) and ReSum-GRPO (broadcast trajectory advantage to segments).

**Tests.** GAIA text-only val (103), BrowseComp-en, BrowseComp-zh. WebSailor 3B/7B/30B. Tool budget 60. Scoring with Qwen2.5-72B judge (their domain; **we will not use LLM-as-judge as primary**).

**Headline numbers.** Training-free ReSum ~**+4.5 pp** vs ReAct. After ReSum-GRPO up to **+8.2 pp**. WebResummer-30B: 33.3% BrowseComp-zh, 18.3% BrowseComp-en Pass@1. “Recent History” (keep last 22k) is a weak baseline.

**Copy.** Periodic / window summary = C2 and C3. Strong compaction may reset to query + summary.

**Avoid.** Live Google/Jina tools, 30B summariser, GRPO, LLM-as-judge as our main metric.

---

## A3. AgentDiet — Trajectory Reduction for LLM Agents

- **Abs:** https://arxiv.org/abs/2509.23586
- **PDF:** https://arxiv.org/pdf/2509.23586
- **Code:** check authors / artifact (integrated in Trae Agent in the paper)
- **Relevance:** **waste taxonomy + honest cost + optional C5**

**Problem.** Coding-agent cost is almost all *input* tokens that snowball. Industry often summarises only when the window is full (robustness, not efficiency).

**Waste types.**

- **Useless:** pycache listings, make “Entering directory”, passed-test spam
- **Redundant:** `str_replace` args repeating file contents already in context
- **Expired:** files read during search that are irrelevant after the fault is found

**Method.** Separate cheap **reflection** LLM. At step `s`, rewrite step `s-a` using a window of `b` steps before and the newer steps after. Skip if the target is shorter than `θ`. Chosen: **a=2, b=1, θ=500**, reflect = GPT-5 mini, agent = Claude 4 Sonnet / Gemini 2.5 Pro. They tried giving the *agent* an `erase` tool; even Claude 4 often ignored it.

**Tests.** SWE-bench Verified (held-out 200 after 100 for hparam search), Multi-SWE-bench Flash (7 languages). Trae Agent.

**Metrics.** Keep%; normalised input tokens; $ agent vs $ reflect; Pass%; steps. Input **−39.9–59.7%**; net $ **−21.1–35.9%**; Pass% about the same (−1 to +2 pp). LLMLingua-2 corrupted test names. Delete-all still ~58% because `a` and `θ` stop the reflector from wiping the live tail.

**Copy.** Three waste labels. Delay `a=2`. Always subtract compressor $. Optional C5.

**Avoid.** $2k SWE-scale Trae runs as our main experiment.

---

## A4. TACO — Terminal Agent Compression

- **Abs:** https://arxiv.org/abs/2604.19572
- **PDF:** https://arxiv.org/pdf/2604.19572
- **Code:** https://github.com/multimodal-art-projection/TACO
- **Relevance:** **observation-side neighbor**

**Problem.** Terminal traces saturate on *noisy stdout*, not only on raw window size. Fixed heuristics do not transfer across repos.

**Method.** Training-free, plug-in. Discovers / refines structured compression *rules* from trajectories and reuses them. Filters low-value terminal output; keeps task-relevant observations.

**Tests.** TerminalBench 1.0/2.0, SWE-Bench Lite, CompileBench, DevEval, CRUST-Bench. About +1–4 pp accuracy; ~2–3 pp under a matched token budget; token use down on extra benches.

**Copy.** Tool stdout is the first thing C4 should crush (mild aggression).

**Avoid.** Their rule-evolution loop in Phase 0–2.

---

## A5. Anthropic — Effective context engineering for AI agents

- **URL:** https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- **Type:** engineering note (Sep 2025), not a peer-reviewed experiment
- **Relevance:** **motivation + production compaction**

**Problem.** Context is a finite attention budget. “Context rot”: recall gets worse as the window fills. Good context = smallest high-signal token set.

**Levers they name for long horizon.**

1. **Compaction** — summarise near the limit, restart, keep critical decisions / bugs / last files. Lightest form: drop old tool results.
2. **Structured notes** outside the window (`NOTES.md`, todos)
3. **Sub-agents** that return a short summary

**Copy.** Motivation for faculty. Tool-result clearing as a cheap C variant. “Last files + decisions + bugs” ≈ our protected slots.

**Avoid.** Treating the blog as a numbered experimental baseline.

---

## Member A synthesis (for the group)

| Question | Answer |
| --- | --- |
| How does ACON compress? | LLM summary of history and/or latest obs, threshold-gated, guideline-optimised |
| What should we re-implement? | C0 full, C1 FIFO/last-k, C2 every-N summary, C3 token-threshold summary |
| What must we not clone? | UT/CO, distill, AppWorld, their full `ctxopt` trainer |
| Honest cost? | Yes — ACON and AgentDiet both warn compressor $ can eat the win |

Baseline algorithms: `notes/baseline-spec.md`.  
ACON repo: `notes/acon-repo-do-not-copy.md`.
