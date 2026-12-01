# Draft - Sec. 2 Related work (rewritten 2026-09-21 against five full-text readings)

**Sourcing.** Background search 2026-09-15 (arXiv abstracts; HTML full text for Neural Paging,
VISTA, ARC). On 2026-09-21 five papers were read in full and their extracted text retained in this
session's scratchpad, so every quote below can be re-checked without a re-fetch: ACON
(2510.00615v3), the Elasticizer (2606.31564v1), TRACER (2608.29363v1), VISTA (2606.30005v5) and
LRE (2606.20954v2). Ids verified.

**Tier marks.** Every system named below carries exactly one.

| Mark | Meaning |
|---|---|
| `[T1]` | Their code or config is on this machine, quotable by file and line. |
| `[T2]` | Their full text was read and the extracted text is retained here; quotes are re-checkable. |
| `[T2-]` | Full text read on an earlier date, text **not** retained. Claims rest on a transcription and cannot be re-checked without a re-fetch. |
| `[T3]` | Abstract only. |

**An abstract never licenses an absence claim.** Every absence claim in the 2026-09-15 draft has
been given a full-text citation, reworded to "their abstract describes no such mechanism", or
deleted. The dagger convention of that draft is retired: it marked abstract-level reading only, and
the five systems read today - ACON, the Elasticizer, TRACER, VISTA and LRE - are no longer daggered
or hedged. Tier marks replace the dagger everywhere.

---

## Compaction as summarisation

**ACON** (Kang et al., ICML 2026, arXiv:2510.00615v3) `[T2 paper + T1 code]` compresses the
accumulated interaction history, and separately an oversized latest observation, once a token count
crosses a fixed threshold (T_hist 4096 on AppWorld and OfficeBench, 2048 on 8-objective QA; T_obs
1024 / 512 / 400), and learns the natural-language compression guideline offline: it contrasts
tasks that succeed uncompressed against the same tasks failing compressed and queries an optimiser
LLM (o3) for a "natural language gradient" on the guideline, then distils the teacher compressor
into small students that "retain over 95% of the performance of the gpt-4.1 teacher". Compression
is destructive substitution - "The compressed history replaces the raw history" - and there is no
recall tool, archive, page-in or re-widening trigger in either the paper or the released code. That
last is the one absence claim in this section sourced on both sides: `[T2]` no such mechanism
appears anywhere in v3, and Appendix A's acknowledged limitations do not list one; `[T1]` a
case-insensitive grep of `ctxopt/` for `restore|rehydrat|decompress|uncompress|revert|undo|raw_backup`
returns nothing, and the trigger is the single comparison
`return n_tokens > self.history_summarization_threshold`
(`src/productive_agents/ctxopt/history_optimizer.py:161`, re-verified 2026-09-21).

ACON reports a 26-54% reduction in **peak tokens**, and the metric definition is load-bearing:
peak tokens are "the maximum number of tokens observed in any single sequence throughout the
agent's trajectory, excluding system prompts" (Sec. B.2), i.e. agent-side only, measured against an
uncompressed-context baseline with gpt-4.1 as both agent and compressor. The low end is the
AppWorld average over 168 test-normal tasks (9.93k -> 7.33k, ACON-CO) and the high end is
8-objective QA over 100 test tasks (10.35k -> 4.71k, ACON-UT). The compressor's own calls do not
enter that metric; they are charged in the money metrics, where end-to-end API cost *falls*
($0.331 no-compression -> $0.285 history -> $0.272 observation per AppWorld task) while median
latency *rises* (73.24s -> 87.68s -> 101.92s) `[T2]`.

**Slipstream** (2605.08580) `[T2-]` compacts asynchronously and validates the compaction with a
judge that sees the agent's next actions. **Governance Decay** (2606.22528) `[T2-]` shows
compaction silently dropping standing constraints and pins quotable rules outside the lossy path.
**Self-Compacting Agents** (2606.23525) `[T3]`, **Active Context Compression** (2601.07190) `[T3]`
and **CompactionRL** (2607.05378) `[T3]` let the agent or an RL policy decide when and how to
summarise. **Context Compaction Theory** (2608.01326) `[T3]` relates generation-based compaction to
one-way communication complexity, and a rate-distortion view (2607.08032) `[T3]` notes that
repeated compaction as agents actually perform it is rarely measured.

ACON states the missing guarantee in its own voice, which is stronger than any absence claim we
could construct: "In both cases, the compressor LLM selects information to preserve based on its
learned prior knowledge of importance. However, there is no guarantee that the salient details
required for successful task completion are retained" (Sec. 3.2) `[T2]`. The only structural
invariant in the method is a recency exemption applied to ACON and every baseline alike - "We keep
the last action, observation pair to preserve the latest information." Our gate (Sec. 4) instead
makes a mechanical check a precondition of the free, and our recogniser is training-free. **We do
not generalise that contrast across the rest of this paragraph.** Of the systems above, only
Slipstream and Governance Decay were read beyond their abstracts and neither reading is retained
here; about the abstract-level systems we make no claim as to what they do or do not certify.

> Number we will not inherit: ACON's v3 prose reports "peak tokens and dependency by 54.5% and
> 61.5%, respectively" in one sentence, but 61.5% does not reproduce from the row the 54.5% comes
> from (history, ACON-UT: dependency 1.57 vs 3.32 = 52.7%); 61.5% matches the
> observation-compression row, whose peak reduction is 52.0%. The peak figure we quote is sound. If
> the dependency figure is ever added to our tables it must carry this caveat.

## Compaction as memory management and paging

The virtual-memory analogy is not ours. **MemGPT** (2310.08560) `[T3]` pages between main context
and archival storage by function call; **AIOS** (2403.16971) `[T3]` uses K-LRU for agent memory.
Two 2026 papers make the paging framing explicit. *Demand Paging for LLM Context Windows* (Mason,
2603.09023) `[T3]` evicts stale messages and tool results, treats a re-request of evicted material
as a page fault, pins working-set pages by fault history, and reports a fault rate below 0.03% over roughly
1.4M simulated evictions [T3; the exact figure is not re-checkable on this machine and nothing here
relies on it]; **their abstract describes no competitive analysis**, and
we did not read the full text. (The 2026-09-15 draft asserted the stronger "it has no competitive
analysis"; that was an absence claim over an unread paper and is withdrawn.) *Neural Paging* (Chen
and Liu, 2603.02228) `[T2-]` defines a Context Paging Problem over fixed-size token blocks, a
Semantic Belady optimum, restates the Sleator-Tarjan lower bound, proves a bound on
competitive-ratio degradation when the access sequence depends on the policy (their Theorem 4), and
reports empirical ratios on synthetic Zipf traces [T2-; no retained text, so no value is quoted here - re-fetch before citing one]; our reading record has the authors
stating that end-to-end agent evaluation is out of scope. **SOLAR** (2607.00394) `[T3]` states a
competitive ratio of 3 for a learning-augmented replacement policy over a semantic retrieval buffer
of experience memories [abstract only; not re-checkable here]. **Addressable Recall Compaction** (ARC, 2607.25066) `[T2-]` keeps an
ID-addressed observation store with citation stubs and explicit recall, evicting recalled bodies
LRU-style when a budget is exceeded; our reading record has a lower bound and no competitive ratio.
**TokenPilot** (2606.17016) `[T3]`, **CWL** (2606.11213) `[T3]`, **AgentRM** (2603.13110) `[T3]`,
**Scroll** (2608.21690) `[T3]` and **Contextual Memory Virtualisation** (2602.22402) `[T3]` use
eviction, lifecycle or virtualisation language at segment or episode level; their abstracts
describe no competitive analysis, and their full texts are unread. **KV-cache compaction for
agents** (2608.00902) `[T3]` works, per its abstract, at token level and is a different problem.

**Where we sit.** We adopt the paging framing of Neural Paging and Demand Paging and differ from
what each *reports*, which is checkable, rather than from what they lack. Our pages are raw tool
observations freed into *certified* notes, so a fact request cannot miss (assumption A1). Our
competitive ratio is measured on real agent traces against a hindsight Belady optimum computed from
the recorded reads, where Neural Paging measures on synthetic Zipf traces `[T2-]` and Demand
Paging's abstract reports fault rates without an optimum `[T3]`; the measurement is an instrument
demonstration, not a differentiator - on our four looping T31 episodes the controller's
non-compulsory misses at k = 6 sit at the textbook cyclic-scan value s/(s-k), which confirms Neural
Paging's Theorem 4 premise rather than extending it. And the policy-dependence of the access
sequence that Theorem 4 bounds in theory is measured directly at a recorded decision prompt
(Sec. 8), where the window changes the agent's plan. The enforcement-granularity difference needs
no absence claim at all: a predicate over a fixed-size page can only say present or absent, so a
guarantee over a sub-page fact token is not expressible in that formalism. That is the safest
sentence in this section, and it extends unchanged to the block-level and step-level systems below.

## Per-observation treatment and reversibility

**The Elasticizer** (Liao et al., 2606.31564, "ACE: Pluggable Adaptive Context Elasticizer across
Agents") `[T2]` is the closest published system to our chooser on the axis of per-observation
reversible treatment. It keeps an immutable store holding every completed agent step in both raw
and abstracted form - "once the raw information and compressed abstraction ... are recorded, they
are never modified" - and rebuilds the prompt from scratch at every decision step, assigning each
historical step one of `{Raw, Abs, Drop}`. That action space is exhaustive: the orchestration
function emits raw text, an abstraction or nothing, and Table 5 ablates every two-element
composition of the three `[T2]`. The assignment is made by a separate elasticizer LLM instance,
prompted with the task description and the abstractions of all history
(`d_i^t = E(T, h_1^abs, ..., h_{t-1}^abs)`), and recomputed for every step each time, so a dropped
step returns to raw when that judgment changes rather than in response to any event, miss or agent
request. Two consequences matter for us. First, because the store is never overwritten, a drop is
non-selection for one step's prompt, not deletion; "lossless" in that paper attaches to the archive,
not to the context the main LLM actually sees, which is lossy by construction at every step.
Second, the method bills none of its own machinery: its single token metric is "the average
per-step input token length of the main LLM", while it adds one full-size elasticizer call per
decision step (E "is set to be the same as the main LLM") plus one GPT-4o abstraction call per
completed step, and the authors concede that on that one metric ACE's input length "overtakes that
of the baselines" as the task proceeds. Its full text describes no check, confidence threshold or
fallback gating a drop, and no analysis of loop or repetition behaviour; it is 13 pages with no
appendix and no limitations section, so that is a checkable absence over a fully read work rather
than an absence claim over an unread one. No code release accompanies it - the extracted text
contains no repository link or availability statement, and "All experiments are implemented from
scratch by our setups" - so TIER 2 is the ceiling for us on this paper.

**TRACER** (2608.29363) `[T2]` learns, at each budget-triggered compression event, a retention
ratio per tool output, sampled from a Beta distribution supported on [0.05, 1.0], and hands it to
an off-the-shelf compressor backend. The reward subtracts a penalty for the *increase in tool-call
count within that event's window* against a measured keep-all replay - not, as our 2026-09-15 draft
said, for re-invocations of the same tool; per-tool attribution comes from a separately learned
outcome model over single-tool counterfactuals, which is a training-time credit device and not a
runtime gate. This is the "compression-consequence gap". The full text describes no restore,
recovery, re-expansion or un-compression mechanism: a case-insensitive search of the extracted text
for `restore|rehydrat|uncompress` returns zero hits, and the only route back to removed content is
the agent re-invoking the tool through its ordinary action loop `[T2]`. Their Appendix L states
that the deployment break-even calculation "credits input-token reduction only" and "excludes
summarizer-model calls and tokens, Self-Info scorer compute, output-token pricing" - which settles
that calculation; whether the summarizer's own tokens enter the headline session token ratio
T/T_keep-all is not stated anywhere we could reach, and we claim only that.

**VISTA** (2606.30005) `[T2]` registers every user message, assistant message, tool call and tool
result as a typed addressable block, injects a dashboard reporting per-block size, recency and
remaining budget, and gives the agent two context actions. `archive` writes the blocks' exact
payloads to external storage behind a handle carrying path, size and checksum, and is recovered by
an ordinary file or terminal read; `delete` is permanent - "Permanently remove one or more blocks.
Deleted content cannot be recovered." **That delete is not gated.** Its signature is
`context_workspace_delete(block_id: str, reason: str)` with `reason` documented as "Short reason why
the content has no future task value"; nothing validates it, tests reconstructibility or compares a
checksum before it executes, and the paper's only restraint is a line of system-prompt guidance
("Do not archive, delete, or offload content solely because it is old, large, or listed in context
metadata"). The budget conditions that fire compaction decide *when* to compact and are indifferent
to block content. VISTA's Proposition 1 is a negative result about others, not a preservation
invariant about itself: for any non-recovering method whose in-prompt state R satisfies H(R) <= B,
it upper-bounds the probability of a correct answer by Fano's inequality; its own positive claim is
conditional on capacity, and its limitations concede that a model "can still misread the dashboard,
archive evidence it later needs, or recover a payload too late" `[T2]`. **ARC** (2607.25066)
`[T2-]` recovers by an explicit recall. **Decision-Aware Memory Cards** (2606.08151) `[T3]` rank
evidence into typed cards. Among practitioners the re-read-after-compaction problem is documented
directly (Codex issue threads; the Headroom tool routes content to a compressor by type with a
model-invoked retrieve), but we hold no artifact for either and quote no figure from them. **Inside the Scaffold** (2604.03515)
`[T3]` catalogues seven compaction strategies across thirteen coding agents.

**Where we sit**, and the claim is now narrower than the 2026-09-15 draft's. Our chooser differs
from the Elasticizer and TRACER in two respects, both full-text sourced. First, the trigger for
restoring raw text is the agent's own re-read detected as a cache miss. The Elasticizer's restore
trigger is a separate LLM's relevance re-judgment, recomputed for every step, and made from the
abstractions alone - so it decides whether to restore a step without reading the text it would
restore `[T2]`; TRACER has no restore mechanism at all, so the difference there is categorical
rather than one of trigger `[T2]`. Second, the per-observation choice is among qualitatively
different methods (certified free, verbatim sentence stub, drop, clip). The Elasticizer's action
space is exactly `{Raw, Abs, Drop}` and TRACER's is a single continuous retention ratio per tool
output; both are established from the full texts, not inferred from abstracts `[T2]`. We also
report, with pre-registration, that on our tasks miss-triggered widening does not end a loop once
entered. Neither read paper examines loop persistence or escape: TRACER prices re-invocation only
as an aggregate window tool-call count and has no widening mechanism, so the question is not one
its framework can pose, and the Elasticizer reports end-task accuracy with no loop or repetition
analysis `[T2]`. We make no claim about the abstract-level systems in this section.

**The concession this reading forces on us.** Against the archive and immutable-store family - the
Elasticizer, ARC, and VISTA's archive path - a precondition on freeing addresses a hazard those
systems do not have: their content is on disk or in an unmodified store, so a "drop" is
non-selection, not destruction. Our certificate is on-topic against destructive frees, which in
this section means ACON's substitution, TRACER's compression and VISTA's `delete`, and of those
only VISTA's sits in a system that also archives. Even there, VISTA's reported runs do not appear
to lean on delete: the logged context events are 69 archives and 105 reads per task, and we found
no reported delete counts and no ablation that disables delete. That is a gap in their interface,
not a defect in their results. The scope limit on our own side stands unchanged (Sec. 4): only two
actions are certified, and only when the step has at least one harvested fact.

### Two different papers are called ACE

This draft no longer uses the bare acronym. **The Elasticizer** is Liao et al., arXiv:2606.31564
(Meituan and Shanghai Jiao Tong University, 30 Jun 2026): per-step raw/abstract/drop orchestration
*within one trajectory's history*, the paper treated above. **ACE playbooks** is Zhang et al.,
arXiv:2510.04618 (ICLR 2026, Agentic Context Engineering): incremental playbook evolution *across
tasks*, and the source of the "brevity bias" and "context collapse" framing that justifies our
protected slots. They share nothing but the acronym - different unit, different year, different
problem. Elsewhere in the repo the bare name resolves to the Elasticizer in `paper/` and to ACE
playbooks in `notes/`, which is how the collision survived undetected; those files are not ours to
edit, and the rename is recorded here so the thesis spine can be merged without it.

## Additions after the panel check (2026-09-15, ids verified by web search)

Except where marked, everything in this section was read at abstract level.

Two papers reach the "behaviour, not information" conclusion before us and must be cited as such.
*What Does Context Compression Cost an Agent?* (Liu, 2608.16370) `[T3]` shows on IRBench and
ALFWorld that compression can leave task completion unchanged while retrieval and re-query calls
rise sharply, and that restoring dropped state removes about half of that overhead: re-acquisition
loops as the cost of compaction. *Toward Reliable Context Compression for Long-Horizon Agents* (Min
et al., 2608.06503) `[T3]` attributes compaction harm to execution instability rather than raw
information loss and scores individual compaction events with paired closed-loop continuations on
AppWorld. *Mitigating Conversational Inertia* (Wan et al., 2602.03664) `[T3]` gives a mechanism,
agents imitating their own recent turns, and two copy-bias papers (Ali et al., 2410.01288;
Farahani et al., 2601.12075) `[T3]` show that copying from context is easier to induce than recall.
*The Compaction Cliff* (Zerhoudi et al., 2608.22752) `[T3]` shows safety-rule and constraint content
is what compaction destroys first. *Control Under Compression* (Hou and Yang, 2608.01056) `[T3]`
benchmarks compressed control instructions and finds a nonlinear reliability frontier. *Why
Retrying Fails* (Yang, 2605.08563) `[T3]` proves clean-restart dominance under context contamination.

*Learning What Not to Forget* (LRE; Lia and Mazumder, 2606.20954v2) `[T2]` is a zero-compressor
eviction policy and the one system here read in full. A 1.7 KB CPU logistic regression scores each
action-observation step on causal prefix features, a knapsack keeps the highest-scoring steps under
a token budget, and what is kept is emitted verbatim above a protected last-five window - so
"learned relevance" and "verbatim extraction" are the two halves of one mechanism, not the
contradiction our own audit took them for. On AppWorld test_normal (168 tasks, gpt-4.1-mini,
B = 2048) it recovers 93% of full-history task-goal completion (41.1 vs 44.0) with zero compressor
calls. **Our earlier "at about half the peak" was wrong and is corrected here**: against full
history LRE's mean prompt is 25% lower (6.91k vs 9.23k) and its worst-case peak 38% lower (15,388
vs 25,043). The paper's 52% is a different comparison - Table 9's caption reads "saving as much as
52% against the worst-case peak (ACON's)" - and its mean peak is in fact *higher* than both bounded
baselines (FIFO 5.65k, ACON 5.12k). On Hard tasks it also trails plain recency (14.3 vs FIFO 17.5).
Eviction is terminal there - no archive, no paging tier, no refetch - and the authors state the
consequence themselves: "the scorer can evict information that later becomes important. This
limitation is inherent to proactive eviction and applies even with perfect training data" (Sec. 7).

**Where we sit after these.** The behavioural failure mode is established in the literature; our
addition is prompt-level evidence for each failure shape on recorded runs, the decision-step
measurement (Sec. 8), and, if the pre-registered prompt-fuzzer experiment holds
(`PANEL_JUDGE_20260915.md`), the hypothesis that the shape of the raw window, not its size, gates a
prompt-literal cascade. That hypothesis is not yet a finding. LRE is the closest published contrast
to our certificate that we have read in full: it also decides proactively, before the query exists,
but by estimating relevance rather than by establishing a property of the content it drops, and with
no path back. We no longer claim the certificate is distinct from "every archive system" - that was
a universal absence claim over a set we never enumerate, and against the archive family it is the
wrong claim to make at all (see the concession above).

## What we could not verify - what is STILL unread

**Read in full and retained (re-checkable here):** ACON 2510.00615v3, the Elasticizer 2606.31564v1,
TRACER 2608.29363v1, VISTA 2606.30005v5, LRE 2606.20954v2. Nothing else in this draft is `[T2]`.

**Read earlier, text not retained (`[T2-]`, re-fetch needed before any quote goes to a reader):**
Neural Paging 2603.02228, ARC 2607.25066, Slipstream 2605.08580, Governance Decay 2606.22528. The
claims resting on these are transcriptions, which is the same weakness the differentiation audit
flags; they carry no verbatim quotation in this draft for that reason.

**Full texts NOT read.** Paging and lifecycle: Demand Paging 2603.09023, SOLAR 2607.00394,
TokenPilot 2606.17016, CWL 2606.11213, AgentRM 2603.13110, Scroll 2608.21690, Contextual Memory
Virtualisation 2602.22402, KV-cache compaction 2608.00902, MemGPT 2310.08560, AIOS 2403.16971.
Summarisation: Self-Compacting Agents 2606.23525, ACC 2601.07190, CompactionRL 2607.05378, Context
Compaction Theory 2608.01326, rate-distortion 2607.08032. Per-observation: Decision-Aware Memory
Cards 2606.08151, Inside the Scaffold 2604.03515. All nine papers in the panel-check section except
LRE. Their appendices may contain LRU or oracle baselines; no absence claim in this draft rests on
any of them.

**Code on disk.** ACON only (`ctxopt/`, `memory.py`, `experiments/analysis_tools/utils.py`), which
is why it is the only `[T1]` in this draft. The Elasticizer releases no code, so TIER 1 on it is
permanently unavailable to us and any planned run-their-code cell against it is dead. TRACER
describes a code supplement (their Appendix M) that we do not hold. VISTA and LRE: no code
consulted.

**Other gaps.** The May 2026 survey on context compression (preprints.org) has an "F3:
post-compression access failure" category we have not checked against. Venues under review are
invisible to an arXiv search. Where a paper has multiple versions we read one: we hold VISTA v5
only, and the 2026-09-21 reading reports its GAIA row differing from v1's, so no precise GAIA
figure is quoted here (v5 gives ReAct 61.2 -> VISTA 73.3; the authors themselves say only that it
"remains competitive on GAIA"). ACON v1/v2 were not read, and a
note elsewhere in the repo reporting that ACON's cost appendix shows compaction *raising* API cost
is contradicted by v3 Table 4, which reports it falling.
