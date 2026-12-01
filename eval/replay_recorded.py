"""Replay recorded live episodes through the policy, with no model call.

Our six head-to-head episodes (demo/compare.py RUNS, RETRIES) saved every prompt they sent
(.prompts.jsonl, ASCC_DUMP_PROMPTS=1) and every tool call (.trace.jsonl). The policy sees only the
steps, so feeding the recorded steps back through the configuration each run used must rebuild every
recorded prompt exactly, and the recorded compaction events and notes. That is the fidelity check; an
episode that fails it is reported and no variant result is drawn from it. The same steps are then
fed through two variants, registered in analysis/PREREG_FREECHECKS_20261021.md:

  notes_check   the corrected certificate (adaptive.certify_notes_only): does every prompt, and every
                compaction event, stay exactly the same?
  unattributed  the notes alone, harvested as if the read path used the write path's Qk=value rule,
                which has no attribution (harness/slots.py, _harvest_qa_answers). How many decoy
                codes would have entered the notes? This says nothing about what the agent would
                then have answered; that would need the model.

No model is called. Tool calls are re-executed only in a temporary copy of the task workspace, to
keep the files the agent wrote consistent and to cross-check the recorded read outputs; nothing under
tasks/ or trajectories/ is written.

Run:  PYTHONIOENCODING=utf-8 python eval/replay_recorded.py
Out:  analysis/replay_recorded_<UTC stamp>.json
"""

from __future__ import annotations

import copy
import importlib.util
import inspect
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "demo"))

import compare  # noqa: E402  (the registered run list)
from compactor.policies import Step, _args_json, make_policy  # noqa: E402
from eval.knob_sweep import ARMS  # noqa: E402
from eval.tasks_index import load_task  # noqa: E402
from harness.agent import USER_NUDGE  # noqa: E402
from harness.env import load_config  # noqa: E402
from harness.slots import SlotStore  # noqa: E402
from harness.tokens import estimate_messages  # noqa: E402
from harness.tools import Toolbelt, copy_workspace  # noqa: E402

TRAJ = ROOT / "trajectories"
CONFIG = ROOT / "configs" / "model_codestral.yaml"  # each run's ledger entry, analysis/batch_ledger_*.json
ARM = "A0_baseline"                                   # likewise
RULES = "Stay in workspace. Preserve IDs, paths, errors."  # harness/agent.py with pointer_hint off
GENERATORS = {"T30C": "T30C_eight_obj_qa_code", "T31C": "T31C_twohop_qa_code"}

# The write path's unattributed rule, as SlotStore._harvest_qa_answers writes it. Asserted to be the
# same text, so the variant cannot drift from the code it stands for.
WRITE_RULE = re.compile(r"\b(Q\d+)=([A-Za-z0-9 .'-]{1,40})\b")
WRITE_SKIP = {"unknown", "todo", "xxxx", "ok", "frankenstein", "guernica"}
_SRC = inspect.getsource(SlotStore._harvest_qa_answers)
assert WRITE_RULE.pattern in _SRC and '{"unknown", "todo", "xxxx", "ok", "frankenstein", "guernica"}' in _SRC


class UnattributedSlots(SlotStore):
    """The read path without attribution: the write path's Qk=value rule applied to every
    observation, not only to the content of a file the agent writes. All else is the shipped store."""

    def _harvest_qa_answers(self, name, args, text):
        gained = super()._harvest_qa_answers(name, args, text)
        if name != "write_file":
            for m in WRITE_RULE.finditer(text or ""):
                key, val = m.group(1).upper(), m.group(2).strip()
                if val and val.lower() not in WRITE_SKIP:
                    gained = self._add_fact(key, val) or gained
        return gained


def generator(task_id: str):
    d = GENERATORS[task_id]
    spec = importlib.util.spec_from_file_location(d, ROOT / "tasks" / d / "make_corpus.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def arm_config(notes_check: bool) -> dict:
    """The run's own recipe (eval/batch.py run_arm_child): overlay config, then the arm's overrides."""
    os.environ["ASCC_CONFIG"] = str(CONFIG)
    cfg = copy.deepcopy(load_config())
    over = ARMS[ARM]
    cfg.setdefault("adaptive", {}).update({k: v for k, v in over.items() if not k.startswith("win_") and k != "policy"})
    assert not cfg["adaptive"].get("pointer_hint"), "RULES above assumes pointer_hint is off"
    if notes_check:
        cfg["adaptive"]["certify_notes_only"] = True
    return cfg


def new_slots(cfg: dict, task, cls=SlotStore) -> SlotStore:
    """Configured exactly as harness/agent.py AgentRunner.run configures it."""
    a = cfg.get("adaptive") or {}
    s = cls()
    s.track_visits = bool(a.get("visited_set", False))
    s.code_harvest = bool(a.get("code_harvest", False))
    s.code_harvest_defs = bool(a.get("code_harvest_defs", True))
    s.code_harvest_full_read = bool(a.get("code_harvest_full_read", False))
    s.concat_render = bool(a.get("concat_render", True))
    s.prose_harvest = bool(a.get("prose_harvest", False))
    s.seed(task.goal, task.acceptance, RULES)
    return s


def recorded_steps(prompts: list[dict], trace: list[dict], belt: Toolbelt) -> tuple[list, dict]:
    """Every step, in execution order. One reply can carry several tool calls; each becomes its own
    step and after_step runs after each, so by the next prompt the earlier ones may already be freed
    and not rendered. A step's output, call id and assistant text are therefore read from the next
    prompt wherever it is still rendered there (the newest step of a call always is, raw), and
    re-executed otherwise. Each rendered read is re-executed too, as a check that re-execution
    reproduces what the run saw."""
    sizes = [estimate_messages(p["messages"]) for p in prompts]
    calls, i = [], 0  # consecutive rows made by one call share its prompt estimate and API size
    while i < len(trace):
        j = i
        while j < len(trace) and (trace[j]["est"], trace[j]["pt"]) == (trace[i]["est"], trace[i]["pt"]):
            j += 1
        calls.append(trace[i:j])
        i = j
    if len(calls) != len(prompts) or any(rows[0]["est"] != s for rows, s in zip(calls, sizes)):
        raise ValueError(f"{len(trace)} trace rows do not group into the {len(prompts)} recorded calls")
    out_calls, n, reads, read_mismatch, rendered = [], 0, 0, 0, 0
    for k, rows in enumerate(calls):
        nxt = prompts[k + 1]["messages"] if k + 1 < len(prompts) else None
        if rows[0]["tool"] == "nudge":  # ASCC_TOOL_SHIM=1: a plain user message, no harvest, no compaction
            assert len(rows) == 1, k
            content = rows[0].get("assistant") or ""
            if nxt is not None:
                a, u = nxt[-2], nxt[-1]
                assert a["role"] == "assistant" and u == {"role": "user", "content": USER_NUDGE}, k
                content = a["content"] if rows[0].get("assistant") else ""
            out_calls.append([("nudge", Step(content, "nudge", {}, USER_NUDGE, 0, "", kind="user_nudge"))])
            n += 1
            continue
        made = []
        for row in rows:
            out, code, _ = belt.dispatch(row["tool"], row.get("args") or {})
            if code != row["exit"]:
                raise ValueError(f"call {k}: {row['tool']} exit {code} on replay, {row['exit']} recorded")
            made.append([row, out, code, f"replay_{n}"])
            n += 1
        pairs, m = [], len(nxt or [])  # rendered (assistant, tool) pairs at the end of the next prompt
        while nxt is not None and m >= 2 and nxt[m - 2]["role"] == "assistant" and nxt[m - 1]["role"] == "tool":
            pairs.append((nxt[m - 2], nxt[m - 1]))
            m -= 2
        content, p = rows[0].get("assistant") or "", 0
        for entry in reversed(made):  # newest first, like pairs
            row = entry[0]
            if p < len(pairs):
                a, t = pairs[p]
                call = a["tool_calls"][0]
                if call["function"]["name"] == row["tool"] and call["function"]["arguments"] == _args_json(row.get("args") or {}):
                    if row["tool"] == "read_file":
                        reads += 1
                        read_mismatch += entry[1] != t["content"]
                    entry[1], entry[3], content = t["content"], call["id"], a["content"] or ""
                    rendered += 1
                    p += 1
        out_calls.append([("tool", Step(content, row["tool"], row.get("args") or {}, out, code, call_id))
                          for row, out, code, call_id in made])
    return out_calls, {"calls": len(calls), "steps": n, "steps_rendered_in_next_prompt": rendered,
                       "reads_rechecked": reads, "read_output_mismatches": read_mismatch}


def replay(task, prompts: list[dict], calls: list, cfg: dict):
    """Feed the steps through the policy exactly as the agent loop does: one prompt per model call,
    then each of that call's steps harvested and compacted in turn. Returns every prompt built."""
    slots = new_slots(cfg, task)
    policy = make_policy("C4", cfg, None)
    state = policy.init_state(prompts[0]["messages"][0]["content"], prompts[0]["messages"][1]["content"], slots)
    built = []
    for call in calls:
        built.append(policy.build_messages(state))
        for kind, proto in call:
            step = copy.deepcopy(proto)
            state.steps.append(step)
            if kind == "nudge":
                continue
            progressed = slots.update_from_tool(step.tool_name, step.tool_args, step.tool_output, step.tool_exit,
                                                planted_markers=True)
            step.covered = bool(progressed) or step.covered
            step.fact_keys = list(slots.just_added)
            policy.after_step(state, progressed)
    return built, state, slots


def first_difference(a: list, b: list) -> int | None:
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


def unattributed(task_id: str, task, calls: list, cfg: dict, blank: list[str]) -> dict:
    """Notes only, harvested by UnattributedSlots over the same observations."""
    gen = generator(task_id)
    decoy = gen.DECOY
    s = new_slots(cfg, task, UnattributedSlots)
    ever, most, at_answers, timeline = set(), 0, [], []
    for kind, step in (x for call in calls for x in call):
        if kind == "nudge":
            continue
        s.update_from_tool(step.tool_name, step.tool_args, step.tool_output, step.tool_exit, planted_markers=True)
        keys = sorted({f.split(":", 1)[0] for f in s.facts
                       if f.split(":", 1)[0] in decoy and decoy[f.split(":", 1)[0]] in f.split(":", 1)[1]})
        ever |= set(keys)
        most = max(most, len(keys))
        path = str(step.tool_args.get("path") or "")
        timeline.append({"tool": step.tool_name, "path": path, "decoy_keys": keys})
        if step.tool_name in {"write_file", "edit_file"} and path.endswith("answers.json"):
            at_answers.append(keys)
    end = timeline[-1]["decoy_keys"] if timeline else []
    return {"decoy_keys_end": end, "decoy_keys_max": most, "questions_ever_decoyed": sorted(ever),
            "decoy_keys_at_answers_writes": at_answers, "blank_questions": blank,
            "blank_questions_with_a_decoy_note_at_end": sorted(set(blank) & set(end)),
            "timeline": timeline}


def main() -> None:
    episodes = []
    for (task_id, pol, seed), name in sorted(compare.RUNS.items()):
        if pol != "C4":
            continue
        if (task_id, pol, seed) in compare.RETRIES:
            name = compare.RETRIES[(task_id, pol, seed)][0]
        ws = TRAJ / name / "workspace"
        prompts = [json.loads(x) for x in (ws / ".prompts.jsonl").read_text(encoding="utf-8").splitlines()]
        trace = [json.loads(x) for x in (ws / ".trace.jsonl").read_text(encoding="utf-8").splitlines()]
        result = json.loads((TRAJ / name / "result.json").read_text(encoding="utf-8"))
        task = load_task(task_id)
        g = compare.load((task_id, pol, seed))
        blank = [q for q, pred, _, _ in compare.answer_rows(g["verify"]) if not pred]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "workspace"
            copy_workspace(task.workspace, work)
            calls, recheck = recorded_steps(prompts, trace, Toolbelt(work))
        recorded = [p["messages"] for p in prompts]
        shipped, st0, sl0 = replay(task, prompts, calls, arm_config(False))
        fidelity = {
            "prompts": len(recorded),
            "first_prompt_difference": first_difference(shipped, recorded),
            "compact_events_identical": st0.compact_events == result["compact_events"],
            "notes_identical": sl0.facts == result["slots"]["facts"], **recheck}
        fidelity["exact"] = (fidelity["first_prompt_difference"] is None and fidelity["compact_events_identical"]
                             and fidelity["notes_identical"] and recheck["read_output_mismatches"] == 0)
        corrected, st1, _ = replay(task, prompts, calls, arm_config(True))
        notes_check = {
            "first_prompt_difference_from_recorded": first_difference(corrected, recorded),
            "compact_events_identical": st1.compact_events == result["compact_events"]}
        notes_check["identical"] = (notes_check["first_prompt_difference_from_recorded"] is None
                                    and notes_check["compact_events_identical"])
        episodes.append({"task": task_id, "seed": seed, "run": name, "fidelity": fidelity,
                         "notes_check": notes_check,
                         "unattributed": unattributed(task_id, task, calls, arm_config(False), blank)})
        u = episodes[-1]["unattributed"]
        print(f"{task_id} s{seed} {name}: fidelity exact={fidelity['exact']} ({fidelity['prompts']} prompts) | "
              f"notes_check identical={notes_check['identical']} | unattributed decoy notes end="
              f"{len(u['decoy_keys_end'])} max={u['decoy_keys_max']} ever={u['questions_ever_decoyed']}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "analysis" / f"replay_recorded_{stamp}.json"
    out.write_text(json.dumps({"written": stamp, "registration": "analysis/PREREG_FREECHECKS_20261021.md",
                               "config": CONFIG.relative_to(ROOT).as_posix(), "arm": ARM,
                               "episodes": episodes}, indent=1) + "\n", encoding="utf-8")
    print("wrote", out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
