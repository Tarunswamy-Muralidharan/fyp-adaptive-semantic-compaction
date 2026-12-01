# Peak vs N (oracle packet-chain)

Source: `C:/Users/tmswa/Projects/fyp-adaptive-semantic-compaction/analysis/horizon_oracle.json`.
Every cell is copied from that JSON. Oracle only.

## N* (first N in the sweep where success is false)

| seed | condition | N* | fail reason | last success |
| --- | --- | --- | --- | --- |
| 0 | C0 | 24 | cap_exceeded | 18 |
| 0 | C1 | 9 | verify_failed | 6 |
| 0 | C2 | 9 | verify_failed | 6 |
| 0 | C3 | 9 | verify_failed | 6 |
| 0 | C4 | 15 | verify_failed | 12 |
| 0 | C5 | 6 | verify_failed | — |
| 0 | C6 | 9 | verify_failed | 6 |
| 1 | C0 | 24 | cap_exceeded | 18 |
| 1 | C1 | 9 | verify_failed | 6 |
| 1 | C2 | 9 | verify_failed | 6 |
| 1 | C3 | 9 | verify_failed | 6 |
| 1 | C4 | 15 | verify_failed | 12 |
| 1 | C5 | 6 | verify_failed | — |
| 1 | C6 | 9 | verify_failed | 6 |

## Peak tokens vs N (seed 0)

| N | C0 | C1 | C2 | C3 | C4 | C5 | C6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | 43156 | 42913 | 43051 | 43047 | 13147 | 12594 | 42944 |
| 9 | 63988 | 44936 | 45067 | 45541 | 13319 | 12700 | 44967 |
| 12 | 84819 | 44936 | 45496 | 45541 | 13411 | 12935 | 44967 |
| 15 | 102923 | 44936 | 45496 | 45541 | 13490 | 13128 | 44967 |
| 18 | 123754 | 44936 | 45496 | 45541 | 13536 | 13320 | 44967 |
| 24 | 165417 | 44936 | 45500 | 45541 | 13644 | 13525 | 44967 |
| 30 | 204352 | 44936 | 45500 | 45541 | 13745 | 13871 | 44967 |

## Success vs N (seed 0)

| N | C0 | C1 | C2 | C3 | C4 | C5 | C6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | pass | pass | pass | pass | pass | FAIL (verify_failed) | pass |
| 9 | pass | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | pass | FAIL (verify_failed) | FAIL (verify_failed) |
| 12 | pass | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | pass | FAIL (verify_failed) | FAIL (verify_failed) |
| 15 | pass | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) |
| 18 | pass | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) |
| 24 | FAIL (cap_exceeded) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) |
| 30 | FAIL (cap_exceeded) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) |

## C4 vs C0 peak (seed 0, both must succeed)

| N | C0 peak | C4 peak | save |
| --- | --- | --- | --- |
| 6 | 43156 | 13147 | 69.5% |
| 9 | 63988 | 13319 | 79.2% |
| 12 | 84819 | 13411 | 84.2% |
| 15 | — | — | — |
| 18 | — | — | — |
| 24 | — | — | — |
| 30 | — | — | — |

## Peak tokens vs N (seed 1)

| N | C0 | C1 | C2 | C3 | C4 | C5 | C6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | 43156 | 42913 | 43051 | 43047 | 13147 | 12594 | 42944 |
| 9 | 63988 | 44936 | 45067 | 45541 | 13319 | 12700 | 44967 |
| 12 | 84819 | 44936 | 45496 | 45541 | 13411 | 12935 | 44967 |
| 15 | 102923 | 44936 | 45496 | 45541 | 13490 | 13128 | 44967 |
| 18 | 123754 | 44936 | 45496 | 45541 | 13536 | 13320 | 44967 |
| 24 | 165417 | 44936 | 45500 | 45541 | 13644 | 13525 | 44967 |
| 30 | 204352 | 44936 | 45500 | 45541 | 13745 | 13871 | 44967 |

## Success vs N (seed 1)

| N | C0 | C1 | C2 | C3 | C4 | C5 | C6 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | pass | pass | pass | pass | pass | FAIL (verify_failed) | pass |
| 9 | pass | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | pass | FAIL (verify_failed) | FAIL (verify_failed) |
| 12 | pass | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | pass | FAIL (verify_failed) | FAIL (verify_failed) |
| 15 | pass | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) |
| 18 | pass | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) |
| 24 | FAIL (cap_exceeded) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) |
| 30 | FAIL (cap_exceeded) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) | FAIL (verify_failed) |

## C4 vs C0 peak (seed 1, both must succeed)

| N | C0 peak | C4 peak | save |
| --- | --- | --- | --- |
| 6 | 43156 | 13147 | 69.5% |
| 9 | 63988 | 13319 | 79.2% |
| 12 | 84819 | 13411 | 84.2% |
| 15 | — | — | — |
| 18 | — | — | — |
| 24 | — | — | — |
| 30 | — | — | — |

This is a constructed identifier chain, not AppWorld / official NQ.
