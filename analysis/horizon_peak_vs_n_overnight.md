# Peak vs N (overnight, post-fix C4)

Sources: `horizon_oracle_20260816T162358Z.json` (seed 0), `horizon_oracle_20260816T170238Z.json` (seed 1), `horizon_oracle_20260816T170340Z.json` (seed 2).  
Fit: `horizon_slopes_20260816T170551Z.json`.

| N | C0 peak (all seeds) | C0 ok | C4 peak (all seeds) | C4 ok |
| --- | ---: | --- | ---: | --- |
| 15 | 102923 | yes | 13503 | yes |
| 18 | 123754 | yes | 13587 | yes |
| 24 | 165417 | **no** `cap_exceeded` | 13771 | yes |
| 30 | 204352 | **no** `cap_exceeded` | 13910 | yes |

OLS (C0 includes fail peaks): C0 slope **6774.27** tok/hop, R² **0.99971**. C4 slope **27.46** tok/hop, R² **0.99617**. Ratio **246.67**.

Do not say “flat.” Say “~247× shallower slope.”
