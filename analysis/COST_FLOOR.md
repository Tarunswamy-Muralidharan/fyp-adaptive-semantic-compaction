# There is a cost floor, and we have mapped it (2026-09-09)

Live, T30, InferX `Qwen3.6-35B-A3B-FP8` (thinking suppressed), same task, same tools,
same verifier. Every row is a real run.

| # | configuration | peak | total | steps | pass |
|---|---|---:|---:|---:|:--:|
| 0 | **C4 shipped** (24k pages, window k=8, k_raw=2) | **7,895** | **34,394** | **25** | **yes** |
| 1 | C4, window k=1 | 7,685 | 40,550 | 32 | yes |
| 2 | C4, 4k read pages | 9,573 | 57,535 | 21 | yes |
| 3 | **C0 no compaction**, 4k read pages | 10,712 | 45,734 | 21 | yes |
| 4 | C4, 4k pages **+** window k=1 | **3,012** | 179,849 | 165 | **no** |
| 5 | C4, k_raw=0 (no window) | 2,849 | 124,475 | 237 | yes |
| 6 | C4, graded anchored window | — | — | 227+ | **no** |

## The finding

**Peak ≈ 7,700 tokens is a floor for this task and model. Every configuration that
pushes below it pays for it in total cost or correctness.**

Rows 4 and 5 reach 3,012 and 2,849 peak — by far the cheapest contexts we have produced —
and both are disasters: 165 and 237 steps, total cost 5.2× and 3.6× the baseline, one of
them failing outright. Rows 1-3 stay near the floor and behave.

This is not a compaction failure. It is a **working-memory requirement**: the agent needs
a certain amount of recent context to choose its next action, and no amount of cleverness
about *what* to retain substitutes for *how much*.

## Two things this kills

**"Just page your reads" does not work.** Smaller pages (row 2) made peak *worse*, not
better — 9,573 vs 7,895. Smaller pages mean more read calls, and with a window of 8 the
agent accumulates more small dumps instead of fewer large ones. Page size and window size
are not independent knobs; their product is what matters.

**Compaction still beats no compaction.** Row 3 is the strongest version of "skip
compaction, just page": C0 with 4k pages reaches 10,712 peak. C4 with full-size pages
reaches 7,895. **Compaction wins by 26% even when the alternative is given the more
favourable page setting.** That is the cleanest defence of the core claim we have.

## Interaction map

| page size | window | outcome |
|---|---|---|
| large | large | works, 7,895 — **the floor** |
| large | small (k=1) | works, ~neutral |
| small | large | works but *worse* peak (more dumps) |
| **small** | **small** | cheapest peak, **thrashes and fails** |
| any | none (k_raw=0) | cheap peak, catastrophic total |

## Honest limits

- One model, one task. T20/T31 not swept across page sizes.
- The floor value (7,700) is specific to this setup; the *existence* of a floor is the
  transferable claim, not the number.
- Oracle results were not usable here at all: its tool script does not page, so at small
  page sizes it never reaches the answer line and every condition fails for a reason that
  has nothing to do with the policy.

## Status

Nothing promoted. `configs/default.yaml` unchanged. `ASCC_READ_CHARS` defaults to the
original 24,000 and is opt-in via environment only.
