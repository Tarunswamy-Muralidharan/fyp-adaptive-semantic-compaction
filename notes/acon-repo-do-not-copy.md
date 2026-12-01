# microsoft/acon — what we will not copy

Repo: https://github.com/microsoft/acon

Skim only (Phase 0). Do not vendor their trainer.

## What is in the repo (map)

- `src/productive_agents/agents/memory.py` — when history is long enough, call a compressor and replace stored history  
- `src/productive_agents/ctxopt/history_optimizer.py` — history compressor + guideline  
- `src/productive_agents/ctxopt/obs_optimizer.py` — latest-observation compressor  
- `src/productive_agents/ctxopt/base.py` — shared compressor interface  
- Benchmarks wired for **AppWorld**, **OfficeBench**, **smolagents QA**  
- Default agents often **GPT-4.1 / mini**; optional **Qwen LoRA** distillation of the compressor  

## What we may *learn* from (not paste)

- Separate history vs observation  
- Threshold gate so the compressor is not called every turn  
- Log peak tokens  

## What we will not copy

1. Their **UT/CO** prompt-optimization loop and contrastive trajectory miner  
2. Their **distill / LoRA** training scripts  
3. AppWorld / OfficeBench runners as our primary eval  
4. Their compression guideline text as if it were our method  
5. Their default production model IDs as a requirement  

If we later read `memory.py` for a logging idea, cite the repo in a comment and keep our slot/trigger logic in our own files.
