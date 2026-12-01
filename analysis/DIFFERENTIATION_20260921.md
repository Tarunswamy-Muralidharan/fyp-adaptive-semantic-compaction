# What is actually different (2026-09-21)

Judge pass over our own mechanism plus four comparator reports. Every claim below carries the tier
that licenses it. Absence claims ("system X does not do Y") appear only where the source was read;
where it was not, the claim is killed and a supportable replacement is given in section 3.

Tiers: TIER 1 = their code or config on disk, quotable by file and line. TIER 2 = full paper text
read. TIER 3 = abstract only; **an abstract cannot support an absence claim**. TIER 4 = neither.

`paper/DRAFT_related.md` is a record of what we read, not evidence about the systems it describes.

---

## 1. What our rule does

1. Masking runs only when `ingest_clip` is on and only over steps before the raw cut, so the last
   `k_raw` observations are never touched (`compactor/policies.py:362`; cut computed at
   `compactor/policies.py:414-429`; `k_raw: 2` at `configs/default.yaml:51`).
2. Removing a tool observation is a seven-clause conjunction, all seven of which must hold in the
   same `after_step` pass: pre-cut, not already compacted, tool in `{read_file, grep, list_dir}`,
   dump longer than `theta`, `_sketch_eligible` passes, and `_apply_sketch` itself returns True
   (`compactor/policies.py:688-702`; `theta: 500` at `configs/default.yaml:46`).
3. `_sketch_eligible` is a veto plus a disjunction: the path must not be a protected edit path, and
   the step must either be `covered` or be a region table (`compactor/policies.py:499-505`).
4. "Traced back" is `dump_supports_fact`, a per-key-type aboutness test that asks whether this dump
   is evidence for that fact and never whether the fact's characters occur in it; it falls through to
   `return False`, so an unrecognised key type can never certify a free
   (`compactor/extractive.py:145-202`).
5. The last clause is the certificate: `_apply_sketch` builds the replacement, then refuses the swap
   unless every harvested fact value is still a literal substring of sketch text plus the protected
   slot render (`compactor/policies.py:630-637`; `compactor/extractive.py:205-212`).
6. When the certificate fails the policy fails closed and silently - `_apply_sketch` returns before
   touching `tool_output` or `compacted`, so the dump stays raw - and what the model actually sees is
   governed by the `compacted` flag, since `build_messages` renders only uncompacted steps
   (`compactor/policies.py:633-634`, `compactor/policies.py:762`).

---

## 2. What is different, ranked by how well it survives

| # | Claim | What the comparator does instead | Tier | Objection a reviewer raises | Survives? |
|---|---|---|---|---|---|
| 1 | ACON's released context optimiser has no restore path and its trigger is a single token comparison; ours frees under a per-observation precondition and re-widens on a detected re-read. | `ctxopt/` is four files; a case-insensitive grep for `restore\|rehydrat\|decompress\|uncompress\|revert\|undo\|raw_backup` across it returns nothing. Trigger is `return n_tokens > self.history_summarization_threshold` (`history_optimizer.py:161`), threshold 2048 in the shipped config. | **TIER 1** both sides (verified this session) | "You compare against one system's GitHub code, not the field." | **SURVIVES**, scoped to ACON and to the released code, not the paper. This is the only sourced absence claim in the whole comparison. |
| 2 | ACON rebuilds the session, deleting the agent's own prior assistant turns; we mutate one tool message body in place and the call/result chain is never broken. | `start_new_session()`, `add_system_prompt`, `add_user_prompt`, then only `preserved_turns` replayed (`memory.py:480-497`). Ours: `step.tool_output = sketched` (`policies.py:635`). | **TIER 1** both sides | "Structural difference, not a quality difference." | **SURVIVES** as a mechanism claim. Do not attach a quality number to it. |
| 3 | Our compressor tokens are inside the same episode budget that stops the run; ACON's **peak** metric is agent-input-only and the optimizer's peak is never summed into it. | `harness/agent.py:263` sums compressor tokens into the watchdog. Theirs: `if len(input_token_ids) > peak_tokens` over agent messages only (`utils.py:197-199`); optimizer peak combined by `max(...)`, not `+` (`utils.py:915`). | **TIER 1** both sides | "You originally said they don't count compressor tokens at all - that is false." | **SURVIVES ONLY IN THE NARROW FORM.** The broad form is killed: see section 3. |
| 4 | The certificate is obtained with zero model calls; ACON's history path is always an LLM call or an LLMLingua server. | `self.harvest_mode = "regex"`, `self.harvester = None` (`policies.py:166`). Theirs: `llmlingua_compress_context(...)` or `self.llm.generate(...)` (`history_optimizer.py:112-120`); no rule-based path. | **TIER 1** both sides | "Zero-compressor eviction being cheaper is prior art (2606.20954, 2508.21433, 2605.26596)." | **SURVIVES ONLY AS**: the *certificate* costs no model call. The cost argument for zero-compressor eviction is not ours, and `analysis/FOUR_TRACK_PROGRAM_20260918.md:12` already concedes it. |
| 5 | Enforcement granularity: page-present/absent for the paging formalisms, literal containment of a sub-page fact token for us. | Neural Paging's unit is a fixed-size token block; Demand Paging's is a message or tool result. A predicate over a page can only say present or absent. | **TIER 2** (Neural Paging, per our own reading record; text not on disk now) | "This is a design point, not a theorem." | **SURVIVES** - and note it needs **no absence claim**: a guarantee over a sub-page object is not expressible in a formalism that does not name one. That is why it is the safest sentence in the section. |
| 6 | The rate at which the gate lets pages go, and what that buys, is not definitional. | Smallest verbatim window that answers T32C peaks at 132,394 against full history 133,768 (1% saving); the certified arm answers at 7,764 = 6%. T23 fails at every verbatim k <= 32 while certified arms pass at 12,136. | **TIER 1** (our artifact) | "Every row is an oracle run with no model in it." | **SURVIVES WITH ITS SCOPE PRINTED**: information-availability on four corpora, not a policy result. The file says so itself. |
| 7 | The certificate's honest role is an **experimental control**, not a safety property: information loss is excluded by construction, which is what licenses reading compacted failures as behavioural. | Proposition 3 in `analysis/PAGING_THEORY.md`. | **TIER 1** | "Then say so, and stop calling it safety." | **SURVIVES** - this is the strongest honest use. Scope limit: of 697 runs, all 27 INFORMATION and 40 of 44 CHANNEL labels are oracle runs; no Codestral run carries either. |
| 8 | "Certified before deletion" - our guarantee protects information. | ARC keeps an ID-addressed store with citation stubs and explicit recall; VISTA archives losslessly or deletes, recovering by explicit read. | TIER 2 (their side) / TIER 1 (ours) | **"Your own pages are re-readable files. `DROPPED` means not in the prompt, not gone. You are the same shape as ARC - address `(path, offset)`, recall by tool call. The archive is the file system."** | **KILLED.** Reframe as a step-cost guarantee. Against the archive family the certificate addresses a problem they do not have. |
| 9 | Our chooser differs from ACE and TRACER: miss-triggered restore rather than relevance judgment; qualitatively different methods rather than a retention ratio. | Unknown. | **TIER 3** | "You read two abstracts. `paper/DRAFT_related.md:73` admits their appendices were not read." | **KILLED.** Both halves are absence/exhaustiveness claims over unread papers. |
| 10 | "...which TRACER's re-invocation penalty and ACE's restoration both leave unexamined" (`paper/DRAFT_related.md:68-70`). | Unknown. | **TIER 3** | "You are claiming to know the full contents of two unread papers including appendices, nine lines before admitting you did not read them." | **KILLED.** The single most falsifiable sentence in the draft, and the one that converts our negative result into a gap in the incumbents. |
| 11 | Competitive ratio 2.7-3.0 against a bound of 6 as a differentiator. | Neural Paging bounds this in theory on synthetic Zipf traces. | TIER 1 (our artifact) | "Four rows out of 96, all T31, all C7. On a cyclic scan of s pages at window k any demand policy pays s/(s-k); at k=6 that is 3.00 at s=9, on a sequence your own policy generated." | **KILLED as a differentiator.** Report as an instrument demonstration. `analysis/paper_claim_sheet.md:454-466` already marks the quoted form FORBIDDEN. |
| 12 | We free 2-3x more than summarisation methods report / -75.8% against ACON's -54.5%. | - | **TIER 4** | "Where is their number from? No ACON paper text exists on this machine." | **KILLED.** Verified this session: the only ACON text on disk is `README.md`, which carries no results. |

**Killed outright: claims 8, 9, 10, 11, 12**, plus the broad form of claim 3 and the broad form of
claim 4. What is left is one sourced absence claim (ACON), three mechanism claims, one granularity
argument that needs no absence claim, and two honestly-scoped empirical claims.

---

## 3. What we cannot say

| Absence claim we are NOT entitled to | Tier that blocks it | Supportable replacement |
|---|---|---|
| "ACON does not count the compressor's own tokens." | **TIER 1 - and it is FALSE.** `utils.py:234-330` re-encodes every optimizer turn; `utils.py:924-935` forms `total_no_cache` = agent cost + optimizer cost. | "ACON's peak-token metric, the one the headline reduction is expressed in, is agent-input-only; the optimizer's peak is computed separately and combined by `max`, never summed (`utils.py:197-199`, `:915`). Their total cost *does* include the optimizer." **`paper/NOVELTY_STATEMENT.md` and `analysis/COMPARE_PUBLISHED.md` must be reworded.** |
| "ACON reports 26-54% peak-token reduction" / "-54.5% on 8-objective QA". | **TIER 4.** No ACON paper text on this machine; the checkout's README has no results. | Either read the paper, or drop the figures. Do not compare our -75.8% against a number we cannot open. This is exactly the failure in the `verify-numbers-before-repeating` memory note. |
| "TRACER's re-invocation penalty and ACE's restoration both leave [loop persistence] unexamined." | **TIER 3.** | "We report, with pre-registration, that on our tasks miss-triggered widening does not end a loop once entered. We state this about our policy and our tasks; we did not read the ACE or TRACER full texts and make no claim about whether they examine it." |
| "ACE restores when its own relevance judgment says so, not on a miss." | **TIER 3.** | "ACE's abstract describes assigning each step raw/abstract/drop with restoration; we read the abstract only and do not know from it what triggers that restoration." |
| "The per-observation choice is among qualitatively different methods *rather than* a retention ratio or a raw/abstract/drop state." | **TIER 3** - this asserts their action spaces are exhaustive. | "Our per-observation choice is among qualitatively different methods. The mechanisms their abstracts foreground are a three-state assignment (ACE) and a learned per-tool retention ratio (TRACER); we did not read the full texts and do not claim these are their only actions." |
| "Demand Paging has no competitive analysis" (`paper/DRAFT_related.md:28`). | **TIER 3** - our own file contradicts itself on whether it was read beyond the abstract. | "Their abstract describes no competitive analysis." |
| "The certificate remains distinct from LRE's learned relevance and from every archive system." | **TIER 3**, and LRE is described two ways nine lines apart ("verbatim extraction" at `:91`, "learned relevance" at `:101`). "Every archive system" is a universal absence claim over a set we never enumerate. | "Our certificate is a per-observation precondition on freeing. We did not find an equivalent stated in the systems we read, but we read most of them at abstract level, and cannot say they lack one." Also: pick one description of LRE and delete the other. |
| "LRE recovers 93% of full-history accuracy on AppWorld at about half the peak." | **TIER 3**, no dagger, no artifact to re-open. | Mark it abstract-level, or read the paper before quoting it to a supervisor again. |
| "MemGPT never drops content irrecoverably." | **TIER 3** - not in our full-text list. | "Its abstract and our note describe movement to an external store and describe no destructive step." |
| "VISTA is a lossless archive." | **TIER 2 and our own record contradicts it** - VISTA archives losslessly **or deletes**. | "VISTA exposes archive and delete; we did not record whether its delete is gated." This is the one system where our gate is on-topic, and the question is answerable by re-opening a paper we say we read. |
| "no harvested fact is lost" read as "no fact is lost". | **TIER 1 against ourselves.** `A1` in `analysis/PAGING_THEORY.md` quantifies over every fact the page supports; the code quantifies over `step.fact_keys`, i.e. what the recogniser happened to bind. | "No *harvested* fact is freed without its note." Nothing measures whether the harvest was complete. |
| "every free is certified". | **TIER 1 against ourselves.** `_sketch_eligible` falls through to `return _is_region_table(path)` (`policies.py:505`), and the guard is `if facts and not invertibility_ok(...)` (`policies.py:633`), skipped when `facts` is empty. | "Two actions are certified, and only when the step has at least one fact. Region tables, covered-with-zero-facts dumps, the C7 ACK/PROSE stubs, the same-path delta and the render-time graded clip run outside it." |

**Two internal contradictions to fix before this reaches a reader.**
`paper/DRAFT_intro_discussion.md:8-11` and `paper/OUTLINE_v2.md:40-41` call VISTA and
addressable-recall compaction summarisation methods that "ask a model to summarise the history",
while `paper/NOVELTY_STATEMENT.md:26-27` and `analysis/LOSSLESS_LANDSCAPE.md` classify them as
lossless archives. Both cannot hold; the archive reading is the one our full-text record supports,
so the Introduction is currently wrong **in the direction that flatters us**. Separately, "ACE"
names two different papers across `paper/DRAFT_related.md:52` (Elasticizer, 2606.31564) and
`notes/related-work.md` section 2.4 (Zhang et al., playbook evolution - the source of the "context
collapse" justification for protected slots). Disambiguate before the thesis spine is merged.

---

## 4. The single sentence

> Against ACON, whose released code frees history on a token threshold with no restore path, we free
> an observation only when a mechanical check confirms every harvested fact survives in the prompt -
> a step-cost guarantee, not information safety.

38 words. Every qualifier in it is load-bearing: **"Against ACON"** because that is the only system
we hold code for; **"released code"** because we never read their paper; **"harvested"** because the
quantifier is the recogniser's output, not the page's content; **"step-cost, not information
safety"** because in a file-backed workspace nothing we free is destroyed.

---

## 5. What would raise the tier

| Claim now at TIER 3/4 | Reading or run that upgrades it | Cost |
|---|---|---|
| ACE (2606.31564) and TRACER (2608.29363) differentiation - rows 9 and 10, the chooser's entire novelty paragraph | Read both full texts. Four unsupportable claims collapse to supportable ones or to nothing. | Two papers. **Cheapest high-value action on this list** - the chooser paragraph currently has nothing else holding it up. |
| VISTA's delete: is it gated? | Re-open VISTA (2606.30005), one targeted question. | One paper we already say we read in full. Decides whether the certificate is novel against the one archive system that deletes. |
| "Demand Paging has no competitive analysis" | Read 2603.09023 full text. Also repairs our own record, which contradicts itself about whether it was read. | One paper. |
| LRE (2606.20954): 93% / half-peak, and verbatim-extraction vs learned-relevance | Read 2606.20954. It is quoted to a supervisor as a reason our work does not move the field. | One paper. |
| ACON's 26-54% / -54.5% | Read 2510.00615. Until then the comparison in `analysis/COMPARE_PUBLISHED.md` is unsourced. | One paper. Note the code alone can never supply it - the checkout contains no reported result. |
| 2508.21433 and 2605.26596 | Read both, or cite by title only. `analysis/LOSSLESS_LANDSCAPE.md:56-69` records 2605.26596 as unread, and `analysis/PREREG_ZEROCOST_CODESTRAL_20260919.md:729` makes P14's kill criterion depend on a reading of three papers, none of them read. | Two papers - or an amendment recording that P14 rests on a second-hand reading. |
| The certificate's behavioural evidence (no Codestral run carries CHANNEL or INFORMATION) | Run the pre-registered live cells P13/P14. | Live model spend, currently blocked. Not a reading. |
| Neural Paging at TIER 2 with the text not on disk | Re-fetch and retain the HTML so claims can be re-checked rather than resting on a transcription. | One fetch. Not permitted in this run. |

---

**Process.** Read-only judgment pass. No model or API call, no live eval, no web fetch, no `.env`
read, no git. Nothing under `tasks/`, `configs/`, `harness/`, `compactor/`, `eval/`, `bench/`,
`tests/`, `trajectories/` or any existing `analysis/*.json` was modified. This file is the only one
written. Every TIER 1 row above was re-opened and quoted from disk in this session, including the
ACON `ctxopt/` grep, the `memory.py` rebuild path, `utils.py` optimizer pricing, and the absence of
any ACON paper text on this machine.
