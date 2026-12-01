# Step inflation (overnight note)

Source: [`analysis/step_inflation.json`](step_inflation.json) (`n_pairs=17`).  
Pairs are successful C0 vs C4 rows already on disk. This note does not add measurements.

## Claim

**Coverage gating induces re-derivation.** C4 may sketch a dump only after a FACT is harvested, so a live agent often writes notes or re-reads before the gate will fire. That shows up as extra tool steps, not as extra peak tokens.

Oracle scripts do not do that extra work: they follow a fixed tool list, so C0 and C4 step counts match.

## Oracle vs live

| Backend | What `step_inflation.json` shows |
| --- | --- |
| **Oracle** (`oracle-script`) | Every pair has `step_ratio` **1.0** |
| **Live** T30 / T31 | `step_ratio` **1.5–2.3** |
| Other live pairs | T02 and T20 stay at 1.0; T07 is 1.375; T21 is 1.062 |

The 1.5–2.3× band is the five live T30/T31 pairs in the JSON. It is not a summary of every live task.

## All pairs (copied from the JSON)

| Task | Backend | Seed | Model | C0 steps | C4 steps | ratio | C4 src |
| --- | --- | ---: | --- | ---: | ---: | ---: | --- |
| T01 | oracle | 0 | oracle-script | 11 | 11 | 1.0 | matrix_oracle_20260814T055335Z.json |
| T02 | llm | 0 | Qwen3.6-35B-A3B-fp8-no-thinking | 3 | 3 | 1.0 | matrix_llm_20260814T063335Z.json |
| T02 | oracle | 0 | oracle-script | 18 | 18 | 1.0 | matrix_oracle_20260814T055335Z.json |
| T07 | llm | 0 | Qwen3.6-35B-A3B-fp8-no-thinking | 16 | 22 | 1.375 | matrix_llm_20260814T063655Z.json |
| T07 | oracle | 0 | oracle-script | 8 | 8 | 1.0 | matrix_oracle_20260814T055335Z.json |
| T20 | llm | 0 | Qwen3.6-35B-A3B-fp8-no-thinking | 18 | 18 | 1.0 | matrix_llm_20260814T152638Z.json |
| T20 | llm | 1 | Qwen3.6-35B-A3B-fp8-no-thinking | 16 | 16 | 1.0 | matrix_llm_20260814T073511Z.json |
| T20 | oracle | 0 | oracle-script | 22 | 22 | 1.0 | matrix_oracle_20260816T150803Z.json |
| T21 | llm | 0 | Qwen3.6-35B-A3B-fp8-no-thinking | 16 | 17 | 1.062 | matrix_llm_20260814T070910Z.json |
| T21 | oracle | 0 | oracle-script | 15 | 15 | 1.0 | matrix_oracle_20260814T065318Z.json |
| T30 | llm | 0 | Qwen3.6-35B-A3B-fp8-no-thinking | 14 | 29 | 2.071 | matrix_llm_20260815T080135Z.json |
| T30 | llm | 0 | deepseek-v4-flash | 16 | 28 | 1.75 | matrix_llm_20260816T141411Z.json |
| T30 | llm | 1 | Qwen3.6-35B-A3B-fp8-no-thinking | 14 | 21 | 1.5 | matrix_llm_20260814T080227Z.json |
| T30 | oracle | 0 | oracle-script | 14 | 14 | 1.0 | matrix_oracle_20260816T145214Z.json |
| T31 | llm | 0 | Qwen3.6-35B-A3B-fp8-no-thinking | 20 | 46 | 2.3 | matrix_llm_20260815T134318Z.json |
| T31 | llm | 0 | deepseek-v4-flash | 18 | 28 | 1.556 | matrix_llm_20260816T152350Z.json |
| T31 | oracle | 0 | oracle-script | 22 | 22 | 1.0 | matrix_oracle_20260816T145214Z.json |

## Live T30 / T31 (the 1.5–2.3× set)

| Task | Model | C0 | C4 | ratio |
| --- | --- | ---: | ---: | ---: |
| T30 | Qwen3.6-35B-A3B-fp8-no-thinking seed 1 | 14 | 21 | 1.5 |
| T31 | deepseek-v4-flash | 18 | 28 | 1.556 |
| T30 | deepseek-v4-flash | 16 | 28 | 1.75 |
| T30 | Qwen3.6-35B-A3B-fp8-no-thinking seed 0 | 14 | 29 | 2.071 |
| T31 | Qwen3.6-35B-A3B-fp8-no-thinking | 20 | 46 | 2.3 |

Peak tokens still fall on these same pairs (e.g. DeepSeek T30 49241 → 7488; DeepSeek T31 88753 → 6618). Step count is a separate cost.

Oracle isolation does not show the cost: T20/T30/T31 oracle `step_ratio` is 1.0 in `matrix_oracle_20260816T145214Z.json` / `matrix_oracle_20260816T150803Z.json`.
