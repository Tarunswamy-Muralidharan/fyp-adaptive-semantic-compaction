# Lossless context reduction — what already exists (searched 2026-08-30)

Written because the breakthrough hunt did NOT search this. Its six scouts were aimed at
"what can we claim from data we already have"; none was asked "what are new ways to
shrink context with zero information loss". That was a prompt-writing error.

**Headline: this is a crowded, fast-moving area, and several of our stated
contributions are now partially claimed by work published May–July 2026.**

## The four lossless mechanisms, and who owns them

| Mechanism | Owner | Status for us |
|---|---|---|
| **Archive + stable handle + exact-byte recovery** | **VISTA / "LLM Agents Are Latent Context Managers"** [2606.30005](https://arxiv.org/abs/2606.30005); Hermes LCM; Addressable Recall Compaction [2607.25066](https://arxiv.org/html/2607.25066) | **TAKEN, with theory.** VISTA's Proposition 1 uses **Fano's inequality** to prove lossless recovery is *necessary* under budget pressure. |
| **Clear + re-call the tool** (recompute instead of store) | Anthropic context-engineering cookbook, stated as practice: *"If your context bloat is mostly re-fetchable tool output, clearing is cheaper and lossless — the agent can just call the tool again."* | **TAKEN as practice.** Not a novel idea. |
| **Lossless re-encode / dedup at the tool boundary** | RTK-style CLI proxies reporting 60–90% token savings by filtering, grouping, deduplicating | **TAKEN, and it is engineering, not research.** |
| **Validate that a compaction was safe** | **Slipstream** [2605.08580](https://arxiv.org/pdf/2605.08580) — *trajectory-grounded* losslessness: can the agent still execute its pre-computed action sequence after compaction? SWE-bench. | **NEAR-MISS on our invertibility check.** Theirs is behavioural; ours is token-level. |

## The one that hurts most

**Governance Decay: How Context Compaction Silently Erases Safety Constraints in
Long-Horizon LLM Agents** — [2606.22528](https://arxiv.org/abs/2606.22528)

- Constraint violation rises **0% → 30%** after compaction, **59%** on some models.
- Their fix is **"Constraint Pinning"**; they also cite **SafeContext**, which "pins
  control state".
- **Pinning content so compaction cannot erase it is our protected-slots mechanism.**
  They pin *safety constraints*; we pin *task-critical identifiers*. Same family.
- Their framing — "compaction silently erases X" — also pre-empts part of the framing
  I used for the poisoning result.

We cannot present protected slots as an unclaimed idea. We can present them applied to
task evidence rather than governance policy, and we must cite this paper.

## What still looks unclaimed (LOW CONFIDENCE — not yet adversarially checked)

1. **Critical horizon / breaking depth.** None of the above reports the depth at which
   a policy first fails. VISTA reports task scores; Governance Decay reports violation
   rates. Our \(N^*\) still looks distinct.
2. **Adversarial capture of the decider.** Every one of these systems has something that
   chooses what to archive/clear/pin. Governance Decay is about silent erasure *by
   design*, not about an adversary *capturing the recogniser*. Our
   `analysis/POISON_AUDIT.md` result still looks distinct — **but the security scout that
   was supposed to verify this was blocked, so this remains unverified.**
3. **Re-derivability as a PRECONDITION of freeing** (check recoverability *before*
   eviction) rather than validating *after* (Slipstream) or guaranteeing bytes by
   storing them (VISTA). I did not find this. Given how wrong the novelty guesses have
   already been this session, treat as "not found", not "novel".

## URGENT CONSEQUENCE: §2 Related Work is STALE

`notes/related-work.md` was built from 2025 / early-2026 work (ACON, ReSum, AgentDiet,
ACE, MemGPT, LLMLingua, SWE-agent masking). The following directly-relevant papers are
**not cited anywhere in this repo** and an examiner searching the topic will find them
in one query:

- VISTA / Latent Context Managers — [2606.30005](https://arxiv.org/abs/2606.30005)
- Governance Decay / Constraint Pinning — [2606.22528](https://arxiv.org/abs/2606.22528)
- Slipstream — [2605.08580](https://arxiv.org/pdf/2605.08580)
- Addressable Recall Compaction — [2607.25066](https://arxiv.org/html/2607.25066)
- ACE: Pluggable Adaptive Context Elasticizer — [2606.31564](https://arxiv.org/pdf/2606.31564)
- AGORA (inference-free prompt compression) — [2605.26596](https://arxiv.org/pdf/2605.26596)
- Decision-Aware Memory Cards — [2606.08151](https://arxiv.org/pdf/2606.08151)
- Tool-Schema Compression under context budgets — [2605.26165](https://arxiv.org/pdf/2605.26165)
- *Context Compression for LLM Agents: A Survey* (EMNLP 2026)
- Hermes LCM — https://github.com/stephenschoettler/hermes-lcm
- Awesome-Agent-Context-Compression — https://github.com/YerbaPage/Awesome-Agent-Context-Compression

Reading and citing these is now **load-bearing**, ahead of any new experiment.
