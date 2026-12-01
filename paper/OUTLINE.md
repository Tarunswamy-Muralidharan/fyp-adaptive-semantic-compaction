# Paper outline — Adaptive Semantic Context Compaction

Status: **experiments frozen 2026-08-25.** No new policies, no new tasks, no retuned
C4N prompts. Every number below must be copied from the cited JSON, never from memory.
Target: empirical short paper, ~7,500–9,000 words.

One-sentence claim (the thing the whole paper defends):

> On long identifier chains, last-k / threshold-summary / delay-prune / unreified
> retrieval drop hop-facts at a short critical horizon, while a coverage-gated
> collector with copy-through slots keeps success at a much shallower peak-vs-N
> slope — **but only if facts are reliably extracted**; a schema-free LLM harvester
> and official ACON NQ both fail that premise.

---

## §1 Introduction — 700w — EVIDENCE OK
ReAct history grows without bound; production already compacts; the open question is
*which information dies*. Preview: N* cliff, three-mode taxonomy, negative P1.
State the non-claims in the intro, not in a buried limitations paragraph.

## §2 Related work — 900w — EVIDENCE OK
ACON (gate vs UT/CO guideline optimisation), ReSum, AgentDiet timing, SWE-agent /
JetBrains observation masking, CWL + memory-as-DB as *complaints we answer*, not as
methods we copied. One explicit paragraph: **we are not AppWorld, we did not run it.**
Source: `notes/related-work.md`, `notes/acon-repo-do-not-copy.md`.

## §3 Method: a coverage-gated collector — 1,000w — EVIDENCE OK
Protected slots (roots) → coverage gate (do not sketch a dump until it contributed a
fact) → invertibility check → same-path delta → hitting-set → retroactive cover via
`dump_supports_fact` (the rumour rule that T31 requires). C4N = identical laws, LLM
recogniser. GC analogy: **one paragraph, not the section title.**
Source: `compactor/policies.py`, `compactor/extractive.py`, `compactor/harvest.py`,
`notes/gc-framing.md`.

## §4 Experimental protocol — 800w — EVIDENCE OK
Frozen model per column; C0–C6; oracle vs live; `verify.py` is the only oracle of
success; compressor tokens counted in totals; seeds; watchdog and transport-failure
exclusion rule. **Date the renderer fix and separate pre/post sweeps here**, not in
Results.
Source: `PROTOCOL.md`, `configs/default.yaml`, `configs/c6_watchdog_600k.md`,
`configs/c6_watchdog_1200k.md`.

## §5 Oracle isolation — 1,000w — **STRONGEST SECTION**
| task | C0 | C3 | C4 | C6 | artifact |
|---|---|---|---|---|---|
| T20 | pass 85039 | fail 45761 | **pass 13668** | fail 45187 | `matrix_oracle_20260816T161323Z.json` |
| T30 | pass 52244 | fail 46495 | **pass 10292** | fail 45960 | same |
| T31 | pass 92065 | fail 44755 | **pass 10125** | fail 44222 | same |
| T21 | pass 19226 | C1 fail 18477 | **pass 7347** | fail 18509 | `…162000Z.json`, `matrix_oracle_20260823T151728Z.json` |

Slots-off ablation: peak barely moves (13402 / 10151) but **success dies** —
`ablation_slots_off.json`. This is the isolation that shows slots carry the result,
not masking.


**T22 ref_chain (added 2026-09-10):** consts-only harvest 4,959 vs C0 29,035 (−82.9%), pass —
`knob_sweep_20260910T080046Z.json`. The one oracle row with **zero planted markers**; lead §5 with it.

## §6 Critical horizon N* — 1,000w — STRONG **only if both sweeps are shown**
- Pre-fix full sweep (seeds 0–1, C0–C6): `horizon_oracle_20260816T162316Z.json`.
  C5 N*=6; C1/C2/C3/C6 N*=9; **C4 fails at 15 (channel bound — all 15 seals were in
  `slots.facts`, the renderer printed only 24 fact lines).**
- Post-fix: `…162358Z.json` (seed 0), `…170238Z.json` / `…170340Z.json` (seeds 1–2),
  `…172732Z.json` (N=36, peak 14005).
- Slopes: `horizon_slopes_20260816T172755Z.json` — C0 ~6789 tok/hop (R² 0.9999),
  C4 ~24 tok/hop (R² 0.985).
- Three-mode table: `analysis/failure_modes_overnight.md`.
- Lemma under stated assumptions A1–A5: `notes/nstar-lemma.md`. **A5 is a post-hoc
  diagnosis. Say so in the text.**

## §7 When harvest fails (P1) — 800w — DIRECTIONALLY STRONG, STATISTICALLY THIN
C4N, three honestly-written prompts, one harvest model:
`matrix_oracle_20260816T161223Z / 161535Z / 161855Z / 170758Z / 171044Z / 171310Z /
171409Z.json`; `nq_shape_oracle.json` vs `nq_shape_c4n.json`.
Official ACON `nq_multi_8`, 3 items: C0 mean EM **0.667**, C4 **0.167**, C4N **0.167**
(`acon_nq_20260816T155842Z.json`, `acon_nq_20260816T163751Z.json`).
**Flag the thinness explicitly: 1 model, 3 prompts, 3 items.**


**Positive counterpart (T22):** where C4N failed on prose, a *structural* recogniser over
`CONSTANT = value` lines succeeds — oracle −82.9%, live −64 to −67% (`…102102Z`, `…105208Z`).
Frame §7 as: recognition must come from the tool layer's structure, not from a small LLM.
Add the precision finding (defs+consts −33% vs consts-only −83%) and premature-free-on-partial-read.

## §8 Live cost — 700w — PARTIAL EVIDENCE, FLAG IN TEXT
DeepSeek column: T30 C0 49241/231830, C4 7488/32218, C6 48738/314875;
T31 C0 88753/532508, C4 6618/43021, C6 46313/362164 (600k arm).
Qwen column (separate, not merged): T20 C4 11937/95389.
Curated table: `analysis/live_c0_c4_c6_curated.md`, raw sweep
`live_scoreboard_20260825T085225Z.json`, step cost `step_inflation.json`.
**Missing: live T20 under DeepSeek for C4 and C6 (watchdog / tenant quota). Say it.**


**T22 live, Qwen (added 2026-09-10):** consts-only vs shipped C4, −67.3% / −63.9% peak, read
limits matched at 200, both pass, zero lock-in with framing pinned — the only valid
marker-free live result. Environment constraints (grep off, shell=pytest, framing pinned)
must be stated as applied to all arms. **Second family still missing — say so.**

## §9 Discussion & limitations — 600w — EVIDENCE OK
Planted markers (the load-bearing limitation); post-hoc renderer fix; C6 is last-k +
disk, **not** a BM25/agentic retriever; no AppWorld / wiki-18 / gpt-4.1; provider
snapshot churn (`analysis/inferx-why-down-20260825.md`); unused OpenRouter column.
GC ports as future control laws: `notes/overnight-gc-ports.md`.

## §10 Conclusion — 200w
Repeat the one-sentence claim. No "future work: beat ACON".

---

## Sections I must NOT write (insufficient evidence)
AppWorld; wiki-18 BM25; gpt-4.1; multi-seed or multi-model C4N; live DeepSeek T20
C4/C6; C6 as a serious retriever; GC as an empirical result; "unbounded N*" stated
without the 2e6 cap and without the pre-fix N=15 failure.

## Figures (build from existing JSON only, no new runs)
F1 peak-vs-N, two series, log y, both slopes annotated — `horizon_slopes_*.json`
F2 N* first-fail bar chart per policy — `horizon_oracle_20260816T162316Z.json`
F3 live T30/T31 grouped bars, peak and total — `live_c0_c4_c6_curated.md`

> 2026-09-10 addendum for §5/§7: the full-read coverage gate (analysis/FULL_READ_GATE.md) is the §7 'premature free on partial read' fix, oracle-verified only; cite as a safety variant, not a peak win.
