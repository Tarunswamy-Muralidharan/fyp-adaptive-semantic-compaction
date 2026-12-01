# Draft — §1 Introduction, §10 Discussion, §11 Conclusion (2026-09-15)

## §1 Introduction

A tool-using agent reads far more than it needs. Over a long task it carries every file it opened,
every log it grepped and every test it ran in its context window, so the cost of each step grows with
the length of the task and the agent eventually runs out of room or money. Context compaction is the
name for throwing some of that away. The methods in the recent literature (ACON, VISTA, Slipstream,
addressable-recall compaction) ask a model to summarise the history and then measure whether the
final answer survived. They report memory reductions between roughly a quarter and a half, and when
the answer does not survive they cannot say which sentence of the summary lost it.

This paper asks a different question: what is *safe* to throw away, and what happens to the agent
when you do? Our policy frees a tool observation only after a verifiable fact has been pulled out of
it and traced back to it by a mechanical check; the note left behind is the fact and the path, never
a paraphrase. On structured work, which is most of what an agent reads, this frees two to three times
more than summarisation methods report, with the task's own tests passing, on two model families.
In every failed run we recorded, the note still held every fact. The failures were somewhere else.

That "somewhere else" is the paper's centre. With the outgoing prompt logged at every step, we can
show that compaction fails through the agent's behaviour: it cycles back through files it has already
read, it finishes early on the compacted view, or it echoes the system prompt's own example strings as
if they were tool output. None of these is an information-loss event. We then take the paging framing that recent work already gives context management (MemGPT, Demand
Paging, Neural Paging) down to the level of raw tool observations: the raw window is a cache, a re-read
of a freed page is a miss, a loop is a miss storm, and because our notes are certified, a request for
a fact can never miss. We measure, for the first time on real agent traces, how far a live policy sits
from the hindsight optimum: 2.7 to 3.0 against a bound of 6. Finally we sample the model repeatedly at a single recorded decision prompt with the
raw window rebuilt at different sizes and find that the window selects the agent's plan: too small
and it sometimes loops, four pages and it acts, everything raw and it never acts but keeps reading.

Contributions. (1) A certificate-gated compaction policy with marker-free results on two families
(§4, §6). (2) Building on the paging framing of prior work, a certified-note model in which fact requests
cannot miss, and the first competitive ratios measured for a live agent compaction policy on real
traces (§5, §7). (3) A failure taxonomy
with prompt-level evidence, including a prompt-hygiene defect that only compaction exposes (§7).
(4) The divergence probe: the window-to-plan dependence measured at one prompt (§8). (5) An adaptive
chooser whose pre-registered successes and failures are both reported (§9). All numbers come from
JSON artifacts produced by runs that finished; the claim sheet lists what we do not claim.

## §10 Discussion and limitations

*Two free model families, small n.* Every live cell is n = 3, the divergence probe is n = 20 and 30,
and the prose slice is 8 items. The window-to-loop link is suggestive (Fisher p = 0.058); the plan
switch at full raw context is not. Qwen results were obtained under the default system prompt and
Codestral under prompt v2; we never compare the two families under one prompt.

*The theorem's assumption fails, and we measured how.* Paging theory needs a request sequence that
does not depend on the cache. Agents violate this: §8 shows the sequence changing with the window at
a single prompt, and §9 shows why a controller that reacts to misses cannot end a loop it did not
prevent. The theorem describes the paging skeleton for a fixed sequence; the controller's job is to
change which sequence the agent produces, which the theorem does not model. We think this is the right
next theory question and we do not answer it.

*Prose.* Our extractor needs shape. On plain prose the chooser matched full-history accuracy at 59%
less peak on one weak model; on a stronger model the shipped policy lost 12 points of exact match.
Compressing prose well needs a model, and the model's tokens count against the saving.

*T20 is outside the model.* Codestral stops the twelve-packet chain early under every arm with the
cue present, and full history cannot finish on budget. Nothing about paging explains a decision made
with the page in view.

*Total-token accounting.* Live totals before per-step logging undercounted by about 3.5×; peaks were
never affected. We cite totals only from runs with per-step logs.

*Harness fixes are part of the method.* Removing other-task example strings from the shared system
prompt, sanitising polluted function names and accepting text-form tool calls were each necessary
for one model and each is env-gated so every earlier number stays reproducible. We report them as
method notes because compaction is what exposed them.

*What we did not do.* Beat ACON on its benchmark; run AppWorld; train a learned chooser; test a third
family. The first two need compute we do not have; the third needs hundreds of episodes; the fourth
needs an endpoint.

## §11 Conclusion

Compaction that frees only what it has certified does not lose information; it changes what the agent
does next. The raw window is a cache, loops are miss storms, and the window size selects the plan at
the step where the loop begins. A policy can be provably competitive on the paging skeleton and still
fail through that plan change, which is why prevention beats recovery on our tasks and why the
per-model safe window is the number a practitioner needs. Future work is a chooser that learns that
number online, and a probe at recorded decision prompts as the instrument to measure it.
