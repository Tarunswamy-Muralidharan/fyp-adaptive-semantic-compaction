# Peak vs N slopes (overnight OLS)

Oracle packet-chain only. No live LLM. Unique `(N, peak)` pairs. Seeds 0/1/2 that share a peak are listed once.

Machine-readable twin: `analysis/horizon_slopes_overnight.json`.

## Sources

| File | What it is |
| --- | --- |
| `analysis/horizon_oracle_20260816T162316Z.json` | Pre-fix full sweep, seeds 0 and 1, C0–C6 |
| `analysis/horizon_oracle_20260816T162358Z.json` | Post-fix C0/C4, seed 0, N=15,18,24,30 |
| `analysis/horizon_oracle_20260816T170238Z.json` | Post-fix remesure, seed 1 (tonight) |
| `analysis/horizon_oracle_20260816T170340Z.json` | Post-fix remesure, seed 2 (tonight) |

No later `horizon_oracle_20260816T17*` file existed at write time. Post-fix peaks are **identical** across seeds 0, 1, and 2.

Do not collapse pre-fix and post-fix C4. Cite `analysis/horizon_READ_ME.md`.

## Primary fits (success rows only)

OLS: \(\mathrm{peak} = a + b\,N\). Slope in tokens per hop.

| Series | n | N used | slope (tok/hop) | intercept | \(R^2\) |
| --- | --- | --- | --- | --- | --- |
| **C0 success** | 5 | 6, 9, 12, 15, 18 | **6671.033** | 3675.6 | **0.999443** |
| **C4 success, post-fix** | 4 | 15, 18, 24, 30 | **27.463** | 13095.424 | **0.996174** |

Slope ratio C0 / C4 = **242.9**.

### Points

| N | C0 peak (success?) | C4 peak post-fix (success?) |
| --- | --- | --- |
| 6 | 43156 yes (`162316Z`) | — (not in post-fix remesure) |
| 9 | 63988 yes (`162316Z`) | — |
| 12 | 84819 yes (`162316Z`) | — |
| 15 | 102923 yes | **13503 yes** (`162358Z` / `170238Z` / `170340Z`) |
| 18 | 123754 yes | **13587 yes** |
| 24 | 165417 **no** `cap_exceeded` total 2672391 | **13771 yes** |
| 30 | 204352 **no** `cap_exceeded` total 3990754 | **13910 yes** |

C0 N=24 and N=30 are **not** in the primary C0 fit.

## Claim

**Dead:** “C4 peak is flat / does not grow with N.”

Post-fix C4 is strictly monotonic: 13503 → 13587 → 13771 → 13910.

**True, and what the numbers support:** C4 peak grows \(O(N)\) slowly at **27.463 tok/hop** (\(R^2=0.996174\)) against C0 success **6671.033 tok/hop** (\(R^2=0.999443\)), about **243×** shallower. That is why C4 still verifies at N=30 where C0 dies on the episode cap.

Not claimed: C4 unbounded. Not an ACON comparison. Oracle only.

## Why earlier slope files are a different specification

| File | C0 rows | C0 slope | Problem vs this brief |
| --- | --- | --- | --- |
| `horizon_slopes_20260816T170519Z.json` | N=15,18 success only | 6943.67, \(R^2=1\) | Two points. \(R^2=1\) is tautological. Drops 162316 C0 successes at N=6,9,12. |
| `horizon_slopes_20260816T170551Z.json` | N=15,18,24,30 including `cap_exceeded` | 6774.27, \(R^2=0.99971\) | Mixes fail rows into the C0 “success” slope. |

The informal “~6.7k / hop” is the all-N C0 peak series **including** cap-exceeded rows (N=6…30): slope **6717.851**, intercept 3224.85, \(R^2=0.999815\). Close to 6.7k, but it is not a success-only fit.

Pre-fix C4 successes only (N=6,9,12 in `162316Z`): slope **44.0** tok/hop, intercept 12896.33, \(R^2=0.970\). Different renderer; not mixed into the primary C4 line.

This is a constructed identifier chain, not AppWorld / official NQ.
