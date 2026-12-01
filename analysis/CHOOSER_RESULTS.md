# Chooser (C7) results — Codestral, prompt v2 + tool shim, 2026-09-15

Every number from a knob_sweep/matrix JSON named in the row. C0 medians: T31 88,596; T21 3,273 (matrix seeds 0-2).

| task | arm | pass | peaks | totals | steps | artifacts |
|---|---|:--:|---|---|---|---|
| T31 | A0_baseline (k_raw=2, matrix seeds) | 2/3 | 6,943, 7,350, 6,943 | — | — | matrix_llm_20260915T045920Z/052220Z/052412Z |
| T31 | K4_shipped_kraw4 | 3/3 | 17,590, 17,590, 17,590 | 37,810, 37,810, 37,810 | 13/13/13 | 20260915T053347Z, 20260915T053429Z, 20260915T053505Z |
| T31 | V1_shipped_visited | 1/3 | 7,456, 7,290, 7,456 | 575,297, 68,593, 575,297 | 93/25/93 | 20260915T052844Z, 20260915T052937Z, 20260915T053210Z |
| T31 | C7_undo_only | 1/3 | 23,237, 23,277, 23,300 | 501,787, 610,119, 610,119 | 40/45/45 | 20260915T062209Z, 20260915T062352Z, 20260915T062505Z |
| T31 | C7_safe_narrow | 2/3 | 23,532, 6,921, 6,921 | 610,487, 17,766, 17,766 | 43/12/12 | 20260915T062853Z, 20260915T062906Z, 20260915T062919Z |
| T21 | K4_shipped_kraw4 | 2/3 | 3,900, 3,914, 3,232 | 40,178, 50,815, 32,447 | 15/20/16 | 20260915T053347Z, 20260915T053429Z, 20260915T053505Z |
| T21 | V1_shipped_visited | 1/3 | 9,592, 4,345, 5,200 | 470,340, 49,679, 56,763 | 80/18/17 | 20260915T052844Z, 20260915T052937Z, 20260915T053210Z |
| T21 | C7_undo_only | 3/3 | 4,652, 4,651, 3,146 | 51,823, 51,821, 31,876 | 17/17/14 | 20260915T062209Z, 20260915T062352Z, 20260915T062505Z |
| T31 | C7_loopbreak | 2/3 | 6,921, 6,921, 22,065 | 17,766, 17,766, 77,675 | 12/12/19 | 20260915T063602Z, 20260915T063613Z, 20260915T063631Z |

## Window paths (compact_events) — every C7 run that looped
| run | arm | pass | first miss step | k_obs path | misses | ratio vs OPT(k) | ratio vs LRU(k) |
|---|---|:--:|---:|---|---:|---:|---:|
| 20260915T062046Z | C7_undo_only | ✅ | 12 | 3→4→5→6→6→6… | 27 | 3.0 | 1.0 |
| 20260915T062213Z | C7_undo_only | ❌ | 12 | 3→4→5→6→6→6… | 34 | 2.83 | 1.0 |
| 20260915T062356Z | C7_undo_only | ❌ | 12 | 3→4→5→6→6→6… | 34 | 2.83 | 1.0 |
| 20260915T062748Z | C7_safe_narrow | ❌ | 12 | 5→6→6→6→6→6… | 32 | 2.67 | 1.0 |

## Reading so far
- P2 confirmed: on T21 the controller lifts completion from 1/3 (k_raw=2) to 3/3 at 3.1–4.7k peak.
- P1 falsified: on T31 the controller widened to k_max=6 within four steps of the first miss and the loop continued; the fixed k_raw=4 arm passed 3/3 without ever looping. Once entered, the loop is not ended by any window we tried.
- Safe-narrow (start at 4) gave the cheapest T31 passes on record (6,921 peak, 17.8k total, −92% vs C0) in 2/3 runs; the third entered the loop at the same decision step. Rates across all T31 arms are consistent with a ~1/3 per-episode chance of entering the loop at one step.
- Measured competitive ratio on the looping runs: controller misses = LRU(6) misses exactly (ratio 1.00), 2.7–3.0× Belady OPT(6), against the theorem's bound of 6.
- The loop is a model decision, not a cache-size effect: its signature is a miss storm whose working set (≥ 9 pages) exceeds any window we allow. This is the A2 violation named in PAGING_THEORY.md, observed directly.

## P3 — prose (ACON nq_multi_8, 8 items, Codestral v2 + shim), `acon_nq_20260915T064003Z.json`

| cond | mean EM | mean F1 | mean peak | mean total |
|---|---:|---:|---:|---:|
| C0 | 0.156 | 0.250 | 9,405 | 101,035 |
| C4 | 0.219 | 0.322 | 5,530 | 54,387 |
| C7 | 0.156 | 0.234 | 3,822 | 44,769 |

P3 met on its pre-registered criterion (C7 EM = C0 EM, total −56%, peak −59%). Codestral is weak on this task in every condition (C0 EM 0.156; Qwen's C0 was 0.406 on 2026-09-09), n=8, so accuracy differences are noise; claim only 'no accuracy loss vs full history at −59% peak'.

## Probe (Phase C4) — falsified
`window_probe_20260915T063926Z.json`: Codestral acted 3/3 at every k including 0 when all eight notes were present; k*_probe = 0 vs live working set 3–4. The probe measured the wrong decision point (acting on complete notes, not continuing to read). Demo dropped as pre-registered.

## Divergence probe — the loop is a window-dependent decision (`divergence_probe_20260915T064822Z.json`)
Exact prompt at the decision step (after evidence/e08.md) of a captured T31 run, 10 samples per variant, Codestral:

| window at the decision step | prompt tokens | wrote answers.json | re-read an already-read page | read an unread page |
|---|---:|---:|---:|---:|
| as recorded (2 raw pages), two batches | 6,933 | 17/20 | 3/20 (clues/c01.md) | 0/20 |
| rebuilt, last 3 raw | 16,454 | 10/10 | 0/10 | 0/10 |
| rebuilt, last 4 raw | 21,379 | 10/10 | 0/10 | 0/10 |
| rebuilt, last 6 raw | 31,231 | 10/10 | 0/10 | 0/10 |
| rebuilt, all 10 raw | 46,298 | 0/10 | 0/10 | 10/10 (evidence/e07.md) |

Reading: p(loop entry) = 0.15 at the live window (3/20; first batch 3/10, second 0/10), 0/30 at windows 3-6 (one-sided Fisher p = 0.058: suggestive, not decisive at this n). With everything raw the model does not act at all: it continues reading evidence, which is what full history does (17 reads, passes). The raw window selects the agent's plan: too small -> occasional loop back to a diary-listed page; 4 -> act on the notes; everything -> keep reading. This is the quantitative form of assumption A2's failure in PAGING_THEORY.md.
