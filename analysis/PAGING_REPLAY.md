# Hindsight paging replay — 20260915T063310Z

96 trajectories with parsed read logs. Pages = read_file observations (path, offset); sizes from the run's own workspace (chars/4).
k* = smallest LRU cache (counted by observation) with only compulsory misses = the working set of the recorded sequence.
C4 rule = what actually ran: raw iff read within the last k_raw STEPS of any kind (write acks included).

| task | arm | model | n | pass | reads (med) | distinct | re-reads (med) | k* (med) | LRU(2) miss | OPT(2) miss | C4-rule(2) miss | LRU(4) | OPT(4) | C4-rule(4) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ACONNQ | C0 | codestral | 1 | 0 | 9 | 9 | 0 | 1 | 9 | 9 | 9 | 9 | 9 | 9 |
| ACONNQ | C4 | codestral | 1 | 0 | 9 | 9 | 0 | 1 | 9 | 9 | 9 | 9 | 9 | 9 |
| T20 | A0_baseline | codestral | 2 | 0 | 7.0 | 6.0 | 1.0 | 1.0 | 6.0 | 6.0 | 6.0 | 6.0 | 6.0 | 6.0 |
| T20 | C0 | codestral | 2 | 0 | 6.0 | 6.0 | 0.0 | 1.0 | 6.0 | 6.0 | 6.0 | 6.0 | 6.0 | 6.0 |
| T20 | C4 | codestral | 2 | 0 | 10.0 | 10.0 | 0.0 | 1.0 | 10.0 | 10.0 | 10.0 | 10.0 | 10.0 | 10.0 |
| T20 | V1_shipped_visited | codestral | 1 | 0 | 11 | 11 | 0 | 1 | 11 | 11 | 11 | 11 | 11 | 11 |
| T20 | V2_shipped_hint | codestral | 1 | 0 | 11 | 11 | 0 | 1 | 11 | 11 | 11 | 11 | 11 | 11 |
| T20 | V3_shipped_hint_vis | codestral | 1 | 0 | 11 | 11 | 0 | 1 | 11 | 11 | 11 | 11 | 11 | 11 |
| T20 | V4_shipped_noconcat | codestral | 1 | 0 | 13 | 12 | 1 | 1 | 12 | 12 | 12 | 12 | 12 | 12 |
| T20 | V5_hint_noconcat | codestral | 1 | 0 | 12 | 12 | 0 | 1 | 12 | 12 | 12 | 12 | 12 | 12 |
| T20 | V6_shipped_obsraw | codestral | 2 | 0 | 6.5 | 6.5 | 0.0 | 1.0 | 6.5 | 6.5 | 6.5 | 6.5 | 6.5 | 6.5 |
| T20 | V7_obsraw_noconcat | codestral | 2 | 0 | 10.0 | 10.0 | 0.0 | 1.0 | 10.0 | 10.0 | 10.0 | 10.0 | 10.0 | 10.0 |
| T21 | A0_baseline | codestral | 2 | 2 | 6.0 | 6.0 | 0.0 | 1.0 | 6.0 | 6.0 | 6.0 | 6.0 | 6.0 | 6.0 |
| T21 | C0 | codestral | 4 | 4 | 6.0 | 6.0 | 0.0 | 1.0 | 6.0 | 6.0 | 6.0 | 6.0 | 6.0 | 6.0 |
| T21 | C4 | codestral | 4 | 1 | 5.5 | 5.5 | 0.0 | 1.0 | 5.5 | 5.5 | 5.5 | 5.5 | 5.5 | 5.5 |
| T21 | C7_undo_only | codestral | 3 | 3 | 6 | 6 | 0 | 1 | 6 | 6 | 6 | 6 | 6 | 6 |
| T21 | K4_shipped_kraw4 | codestral | 3 | 2 | 3 | 3 | 0 | 1 | 3 | 3 | 3 | 3 | 3 | 3 |
| T21 | V1_shipped_visited | codestral | 4 | 1 | 3.0 | 3.0 | 0.0 | 1.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 | 3.0 |
| T21 | A0_baseline | nvidia/nemot | 1 | 0 | 8 | 7 | 1 | 2 | 7 | 7 | 8 | 7 | 7 | 8 |
| T22 | A0_baseline | codestral | 3 | 3 | 11 | 11 | 0 | 1 | 11 | 11 | 11 | 11 | 11 | 11 |
| T22 | C0 | codestral | 2 | 2 | 10.5 | 10.5 | 0.0 | 1.0 | 10.5 | 10.5 | 10.5 | 10.5 | 10.5 | 10.5 |
| T22 | C2_consts_only | codestral | 1 | 0 | 52 | 10 | 42 | 9 | 42 | 38 | 50 | 42 | 30 | 43 |
| T22 | C4_consts_visited | codestral | 15 | 10 | 9 | 9 | 0 | 1 | 9 | 9 | 9 | 9 | 9 | 9 |
| T22 | C5_consts_vis_kraw4 | codestral | 1 | 0 | 9 | 9 | 0 | 1 | 9 | 9 | 9 | 9 | 9 | 9 |
| T22 | C6_consts_vis_kraw8 | codestral | 1 | 1 | 10 | 10 | 0 | 1 | 10 | 10 | 10 | 10 | 10 | 10 |
| T22 | C2_consts_only | cohere/north | 2 | 0 | 33.0 | 7.5 | 25.5 | 4.5 | 15.0 | 11.5 | 18.0 | 10.0 | 8.5 | 12.0 |
| T22 | A0_baseline | deepseek | 2 | 1 | 9.0 | 9.0 | 0.0 | 1.0 | 9.0 | 9.0 | 9.0 | 9.0 | 9.0 | 9.0 |
| T22 | C2_consts_only | deepseek | 1 | 0 | 4 | 4 | 0 | 1 | 4 | 4 | 4 | 4 | 4 | 4 |
| T22 | A0_baseline | qwen | 1 | 1 | 11 | 11 | 0 | 1 | 11 | 11 | 11 | 11 | 11 | 11 |
| T22 | C2_consts_only | qwen | 1 | 1 | 11 | 11 | 0 | 1 | 11 | 11 | 11 | 11 | 11 | 11 |
| T30 | C0 | codestral | 4 | 4 | 9.0 | 9.0 | 0.0 | 1.0 | 9.0 | 9.0 | 9.0 | 9.0 | 9.0 | 9.0 |
| T30 | C4 | codestral | 4 | 3 | 10.0 | 9.0 | 1.0 | 8.0 | 10.0 | 9.0 | 10.0 | 10.0 | 9.0 | 10.0 |
| T31 | C0 | codestral | 4 | 4 | 17.0 | 17.0 | 0.0 | 1.0 | 17.0 | 17.0 | 17.0 | 17.0 | 17.0 | 17.0 |
| T31 | C4 | codestral | 4 | 3 | 10.0 | 10.0 | 0.0 | 1.0 | 10.0 | 10.0 | 10.0 | 10.0 | 10.0 | 10.0 |
| T31 | C7_safe_narrow | codestral | 3 | 2 | 10 | 10 | 0 | 1 | 10 | 10 | 10 | 10 | 10 | 10 |
| T31 | C7_undo_only | codestral | 3 | 1 | 44 | 10 | 34 | 9 | 44 | 39 | 44 | 44 | 30 | 44 |
| T31 | K4_shipped_kraw4 | codestral | 3 | 3 | 11 | 11 | 0 | 1 | 11 | 11 | 11 | 11 | 11 | 11 |
| T31 | V1_shipped_visited | codestral | 3 | 1 | 92 | 11 | 81 | 9 | 19 | 17 | 19 | 19 | 15 | 19 |
