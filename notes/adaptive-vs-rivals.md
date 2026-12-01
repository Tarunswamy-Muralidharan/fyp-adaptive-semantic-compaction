# How our “adaptive” is not SelfCompact / SWE-MeM / Focus

One page for the team and for mam if she asks “isn’t this already published?”

## Their adaptive

| System | Who decides | When | How |
| --- | --- | --- | --- |
| SelfCompact | The **agent model** via a compact tool | Rubric: sub-task done / converging; not mid-proof | LLM summary of context |
| Focus | The **agent model** | When it chooses to write Knowledge and prune | Knowledge block + delete raw |
| SWE-MeM | The **trained** agent via a memory tool | Learned from RL + remaining budget | Learned summarise / compress |
| ACON / ReSum / Anthropic | The **harness**, fixed rule | Token or window threshold | LLM summary |

## Ours

The **harness** decides, with **written if-then rules** (see `trigger-spec.md`):

- **What is sacred:** protected slots, copy-through, never rewritten  
- **When:** remaining budget *or* a detected progress event plus a fat tool dump  
- **How hard:** mild (crush dumps) vs strong (summarise completed cycles)  

The agent cannot refuse to compact. The agent cannot compact mid-step by calling a tool. We can ablate “budget only” vs “progress only” vs “slots off” because the policy is code, not a prompt the model might ignore.

AgentDiet is the closest *engineering* cousin (harness-timed reflection). They do not have protected slots or progress triggers. We cite them; we do not claim their prune algorithm.

## Sentence to use in the paper

> Unlike SelfCompact and SWE-MeM, which treat compaction timing as a model or RL decision, we evaluate a deterministic harness policy whose triggers and protected fields are specified a priori and therefore ablatable.
