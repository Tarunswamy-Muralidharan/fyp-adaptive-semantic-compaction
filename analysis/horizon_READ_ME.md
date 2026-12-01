# Which horizon JSON to cite

There are **two** honest artifacts. Do not collapse them.

1. **`horizon_oracle.json`** / **`horizon_oracle_20260816T162316Z.json`** (98 rows, seeds 0 and 1, C0–C6).  
   C4 **fails at N=15**. All 15 seals were in `slots.facts`. `slots.render()` printed `facts[:24]`, so `.next` pointers hid p13+. That is assumption **A5** in `notes/nstar-lemma.md` — a renderer bound, not a coverage-gate bound.

2. **`horizon_oracle_20260816T162358Z.json`** (8 rows, seed 0, C0/C4 only, **after** rendering all `pNN.md:SEAL` and parsing `FACTS_CONCAT`).  
   C4 **passes N=15, 18, 24, 30** (peaks 13503, 13587, 13771, 13910). C0 still **N\*=24** (`cap_exceeded`).

Cite (1) for C1/C2/C3/C5/C6 \(N^*\) and for the A5 diagnosis.  
Cite (2) for C4 after the renderer fix.  
Do not write “C4 is unbounded” from (1), and do not hide (1)’s fail.

3. **Overnight seeds 1 and 2, post-fix C0/C4 only** (do not replace (1) or (2)):
   - `horizon_oracle_20260816T170238Z.json` seed 1
   - `horizon_oracle_20260816T170340Z.json` seed 2  
   C4 pass N=15/18/24/30, same peaks as (2). C0 N*=24 `cap_exceeded`.  
   Slopes: `horizon_slopes_20260816T170551Z.json`.
