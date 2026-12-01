"""ReAct tool loop with pluggable compaction policy."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from compactor.policies import BasePolicy, PolicyState, Step
from harness.llm import LLMClient
from harness.slots import SlotStore
from harness.tokens import estimate_messages
from harness.tools import TOOL_SCHEMAS, Toolbelt, parse_args

SYSTEM_PROMPT = """You are a coding agent working in a local workspace.
Use tools to inspect files, edit them, and run tests. Prefer small reads of large files.
When you finish, call finish with a short reason.

Rules:
- Stay inside the workspace.
- Do not invent file paths or IDs you have not seen.
- If you find a request id, error, or path, remember it; it is required for the answer.
- If PROTECTED_SLOTS lists FACTS_CONCAT, copy that string into ticket.json when the seal count is 12.
- You may write a line like: PROGRESS: found-request-id
- Write required output files (for example report.json) BEFORE calling finish.
- Call finish only when the acceptance criteria are already true on disk.
- Once ticket.json or answers.json already meets acceptance, do not rewrite it.
"""

# v2 (2026-09-15): identical rules, but no literal examples borrowed from other tasks
# (ticket.json / answers.json / report.json / "PROGRESS: found-request-id"). Under
# compaction Codestral parroted those strings as fake tool output. Opt-in: ASCC_PROMPT=v2.
SYSTEM_PROMPT_V2 = """You are a coding agent working in a local workspace.
Use tools to inspect files, edit them, and run tests. Prefer small reads of large files.
When you finish, call finish with a short reason.

Rules:
- Stay inside the workspace.
- Do not invent file paths or IDs you have not seen.
- If you find a request id, error, or path, remember it; it is required for the answer.
- If PROTECTED_SLOTS lists FACTS_CONCAT, copy that string into the required output file when the seal count is complete.
- You may report progress with a line of the form: PROGRESS: <short status>
- Write any required output file BEFORE calling finish.
- Call finish only when the acceptance criteria are already true on disk.
- Once a required output file already meets acceptance, do not rewrite it.
- Every reply must be a tool call. Never write tool output yourself.
"""

# v2a ablation: v2 minus the added "every reply must be a tool call" rule.
SYSTEM_PROMPT_V2A = SYSTEM_PROMPT_V2.replace(
    "- Every reply must be a tool call. Never write tool output yourself.\n", ""
)

USER_NUDGE = (
    "Your previous reply contained no tool call. You DO have tools: read_file, write_file, "
    "edit_file, list_dir, grep, shell, finish. Reply with exactly one tool call now."
)

XML_TOOL = (
    "If you cannot use native function calls, output exactly one block:\n"
    "<tool name=\"TOOL_NAME\">{\"arg\": \"value\"}</tool>\n"
)


@dataclass
class EpisodeResult:
    task_id: str
    condition: str
    seed: int
    success: bool
    reason: str
    steps: int
    peak_tokens: int
    agent_prompt_tokens: int
    agent_completion_tokens: int
    compressor_prompt_tokens: int
    compressor_completion_tokens: int
    total_tokens: int
    wall_s: float
    compact_events: list[dict[str, Any]] = field(default_factory=list)
    slots: dict[str, Any] = field(default_factory=dict)
    verify_stdout: str = ""
    model: str = ""
    tool_trace: list[str] = field(default_factory=list)
    # Usage-logging fields (2026-09-18). peak_tokens keeps its historical meaning
    # (max over agent calls of max(local estimate, API prompt_tokens)); peak_api is
    # the max provider prompt_tokens alone (0 when usage was never returned) and
    # peak_est the max local estimate alone, so the two can be cited separately.
    peak_api: int = 0
    peak_est: int = 0
    cost_usd_total: float | None = None
    cached_tokens_total: int = 0
    reasoning_tokens_total: int = 0
    provider: str = ""
    usage_calls: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "condition": self.condition,
            "seed": self.seed,
            "success": self.success,
            "reason": self.reason,
            "steps": self.steps,
            "peak_tokens": self.peak_tokens,
            "agent_prompt_tokens": self.agent_prompt_tokens,
            "agent_completion_tokens": self.agent_completion_tokens,
            "compressor_prompt_tokens": self.compressor_prompt_tokens,
            "compressor_completion_tokens": self.compressor_completion_tokens,
            "total_tokens": self.total_tokens,
            "wall_s": round(self.wall_s, 2),
            "compact_events": self.compact_events,
            "slots": self.slots,
            "verify_stdout": self.verify_stdout[-4000:],
            "model": self.model,
            "tool_trace": self.tool_trace[-80:],
            "peak_api": self.peak_api,
            "peak_est": self.peak_est,
            "cost_usd_total": self.cost_usd_total,
            "cached_tokens_total": self.cached_tokens_total,
            "reasoning_tokens_total": self.reasoning_tokens_total,
            "provider": self.provider,
            "usage_calls": self.usage_calls,
        }


def _ledger_snapshot(llm: Any) -> dict[str, Any] | None:
    """Copy of the client's running usage ledger, or None for fakes without one."""
    led = getattr(llm, "usage_ledger", None)
    return dict(led) if isinstance(led, dict) else None


def _ledger_delta(before: dict[str, Any] | None, after: dict[str, Any] | None) -> dict[str, Any] | None:
    if before is None or after is None:
        return None
    out: dict[str, Any] = {}
    for k in ("calls", "prompt_tokens", "completion_tokens", "cached_tokens", "reasoning_tokens"):
        out[k] = int(after.get(k) or 0) - int(before.get(k) or 0)
    a_cost, b_cost = after.get("cost_usd"), before.get("cost_usd")
    out["cost_usd"] = None if a_cost is None else float(a_cost) - float(b_cost or 0.0)
    return out


_ACCEPT_FILES = {"ticket.json", "answers.json", "report.json"}


def is_accept_write(name: str, args: dict) -> bool:
    """True when this tool write is an acceptance artifact we can verify early."""
    if name not in {"write_file", "edit_file"}:
        return False
    path = str((args or {}).get("path") or "").replace("\\", "/")
    base = path.rsplit("/", 1)[-1].lower()
    return base in _ACCEPT_FILES


def _parse_xml_tool(text: str) -> tuple[str, dict] | None:
    import re

    m = re.search(r'<tool\s+name="([a-zA-Z0-9_]+)">\s*(\{.*?\})\s*</tool>', text, re.S)
    if not m:
        return None
    try:
        args = json.loads(m.group(2))
    except json.JSONDecodeError:
        return None
    if not isinstance(args, dict):
        return None
    return m.group(1), args


_KNOWN_TOOLS = ("read_file", "write_file", "edit_file", "list_dir", "grep", "shell", "finish")


def _sanitize_tool_name(name: str) -> str:
    """Codestral sometimes returns a function name polluted with echoed tool output,
    e.g. 'wrote notes/answers.txt (11 chars)##PROGRESS: ...##write_file'. Keep the last
    known tool token; otherwise return the name unchanged (unknown -> ToolError as before)."""
    if name in _KNOWN_TOOLS:
        return name
    import re

    found = [m.group(1) for m in re.finditer(r"([a-z_]+)", name or "") if m.group(1) in _KNOWN_TOOLS]
    return found[-1] if found else name


def _parse_text_tool(text: str) -> tuple[str, dict] | None:
    """Fallback for a plain-text call like  read_file{"path": "packets/p02.md", "offset": 1}
    (Codestral emits this instead of a native call on some turns). First match wins."""
    import re

    m = re.search(r"\b(read_file|write_file|edit_file|list_dir|grep|shell|finish)\s*\(?\s*(\{.*?\})", text or "", re.S)
    if not m:
        return None
    try:
        args = json.loads(m.group(2))
    except json.JSONDecodeError:
        return None
    return (m.group(1), args) if isinstance(args, dict) else None


class AgentRunner:
    def __init__(self, llm: LLMClient, policy: BasePolicy, cfg: dict):
        self.llm = llm
        self.policy = policy
        self.cfg = cfg
        caps = cfg.get("caps") or {}
        self.max_steps = int(caps.get("max_steps", 40))
        self.max_tokens_episode = int(caps.get("max_tokens_episode", 200_000))

    def run(
        self,
        *,
        task_id: str,
        workspace: Path,
        user_task: str,
        goal: str,
        acceptance: str,
        seed: int,
        verify_fn,
    ) -> EpisodeResult:
        t0 = time.time()
        tools = Toolbelt(workspace)
        slots = SlotStore()
        slots.track_visits = bool((self.cfg.get("adaptive") or {}).get("visited_set", False))
        slots.code_harvest = bool((self.cfg.get("adaptive") or {}).get("code_harvest", False))
        slots.code_harvest_defs = bool((self.cfg.get("adaptive") or {}).get("code_harvest_defs", True))
        slots.code_harvest_full_read = bool((self.cfg.get("adaptive") or {}).get("code_harvest_full_read", False))
        slots.concat_render = bool((self.cfg.get("adaptive") or {}).get("concat_render", True))
        slots.prose_harvest = bool((self.cfg.get("adaptive") or {}).get("prose_harvest", False))
        _rules = "Stay in workspace. Preserve IDs, paths, errors."
        if bool((self.cfg.get("adaptive") or {}).get("pointer_hint", False)):
            _rules += ' If FACTS contains an entry like X.next:PATH, your next action must be to read PATH. Never re-read a file listed in ALREADY_DONE.'
        slots.seed(goal, acceptance, _rules)
        _pv = os.environ.get("ASCC_PROMPT", "")
        system = {"v2": SYSTEM_PROMPT_V2, "v2a": SYSTEM_PROMPT_V2A}.get(_pv, SYSTEM_PROMPT) + "\n" + XML_TOOL
        state: PolicyState = self.policy.init_state(system, user_task, slots)

        peak = 0
        agent_pt = 0
        agent_ct = 0
        finish_reason = ""
        success = False
        verify_out = ""
        stop = False
        tool_trace: list[str] = []
        # Usage logging (agent calls only; the client ledger below adds compressor calls).
        peak_api = 0
        peak_est = 0
        agent_cached = 0
        agent_reasoning = 0
        agent_cost: float | None = None
        provider_seen = str(getattr(self.llm, "provider", "") or "")
        ledger_before = _ledger_snapshot(self.llm)

        watchdog_tok = int(os.environ.get("ASCC_WATCHDOG_TOKENS") or "0")
        watchdog_s = int(os.environ.get("ASCC_WATCHDOG_SEC") or "0")

        for step_i in range(1, self.max_steps + 1):
            used = agent_pt + agent_ct + state.compressor_prompt_tokens + state.compressor_completion_tokens
            if watchdog_tok and used >= watchdog_tok:
                finish_reason = "watchdog_tokens"
                break
            if watchdog_s and (time.time() - t0) >= watchdog_s:
                finish_reason = "watchdog_time"
                break
            if used >= self.max_tokens_episode:
                finish_reason = "cap_exceeded"
                break

            messages = self.policy.build_messages(state)
            est = estimate_messages(messages)
            if os.environ.get("ASCC_DUMP_PROMPTS") == "1":
                try:
                    (workspace / ".prompts.jsonl").open("a", encoding="utf-8").write(
                        json.dumps({"step": step_i, "messages": messages}) + "\n"
                    )
                except OSError:
                    pass
            peak = max(peak, est)

            try:
                result = self.llm.complete(messages, tools=TOOL_SCHEMAS)
            except Exception as exc:  # noqa: BLE001
                finish_reason = f"llm_error:{type(exc).__name__}:{exc}"[:400]
                break

            agent_pt += result.prompt_tokens or est
            agent_ct += result.completion_tokens
            peak = max(peak, result.prompt_tokens or est)
            peak_api = max(peak_api, int(result.prompt_tokens or 0))
            peak_est = max(peak_est, int(est))
            _cached = int(getattr(result, "cached_tokens", 0) or 0)
            _reasoning = int(getattr(result, "reasoning_tokens", 0) or 0)
            _cost = getattr(result, "cost_usd", None)
            agent_cached += _cached
            agent_reasoning += _reasoning
            if _cost is not None:
                agent_cost = float(agent_cost or 0.0) + float(_cost)
            if not provider_seen:
                provider_seen = str(getattr(result, "provider", "") or "")
            usage_row = {"cached": _cached, "reasoning": _reasoning, "cost": _cost}
            try:  # last API prompt size, for policies/probes that want it (additive attribute)
                state.last_api_pt = int(result.prompt_tokens or 0)
            except Exception:  # noqa: BLE001 — slotted or frozen state objects
                pass

            calls = list(result.tool_calls)
            if not calls and result.content:
                parsed = _parse_xml_tool(result.content)
                if parsed is None and os.environ.get("ASCC_TOOL_SHIM") == "1":
                    parsed = _parse_text_tool(result.content)
                if parsed:
                    name, args = parsed
                    calls = [
                        {
                            "id": f"xml_{uuid.uuid4().hex[:8]}",
                            "type": "function",
                            "function": {"name": name, "arguments": json.dumps(args)},
                        }
                    ]

            if not calls:
                dummy_id = f"nudge_{step_i}"
                if os.environ.get("ASCC_TOOL_SHIM") == "1":
                    # Plain user message; no fake tool call in the thread.
                    state.steps.append(
                        Step(
                            role_assistant=result.content or "",
                            tool_name="nudge",
                            tool_args={},
                            tool_output=USER_NUDGE,
                            tool_exit=0,
                            tool_call_id="",
                            kind="user_nudge",
                        )
                    )
                else:
                    # Nudge once via a synthetic tool-less step the model can see.
                    state.steps.append(
                        Step(
                            role_assistant=result.content or "",
                            tool_name="list_dir",
                            tool_args={"path": "."},
                            tool_output="No tool call parsed. You must call a tool. Start with list_dir path=.",
                            tool_exit=1,
                            tool_call_id=dummy_id,
                        )
                    )
                tool_trace.append("nudge")
                try:  # diagnostic: what did the model say instead of acting?
                    (workspace / ".trace.jsonl").open("a", encoding="utf-8").write(
                        json.dumps({"tool": "nudge", "assistant": (result.content or "")[:800], "pt": int(result.prompt_tokens or 0), "est": int(est), **usage_row}) + "\n"
                    )
                except OSError:
                    pass
                continue

            for tc in calls:
                fn = tc.get("function") or {}
                name = fn.get("name") or ""
                if os.environ.get("ASCC_TOOL_SHIM") == "1":
                    name = _sanitize_tool_name(name)
                args = parse_args(fn.get("arguments") or "{}")
                call_id = tc.get("id") or f"call_{uuid.uuid4().hex[:8]}"
                output, exit_code, is_finish = tools.dispatch(name, args)
                arg_hint = ""
                if isinstance(args, dict):
                    arg_hint = str(args.get("path") or args.get("pattern") or args.get("command") or "")[:80]
                tool_trace.append(f"{name} {arg_hint}".strip())
                try:
                    (workspace / ".trace.jsonl").open("a", encoding="utf-8").write(
                        json.dumps({"tool": name, "hint": arg_hint, "exit": exit_code, "args": args, "assistant": (result.content or "")[:400], "pt": int(result.prompt_tokens or 0), "est": int(est), **usage_row}) + "\n"
                    )
                except OSError:
                    pass
                state.steps.append(
                    Step(
                        role_assistant=result.content or "",
                        tool_name=name,
                        tool_args=args,
                        tool_output=output,
                        tool_exit=exit_code,
                        tool_call_id=call_id,
                    )
                )
                planted = getattr(self.policy, "harvest_mode", "regex") != "neural"
                progressed = slots.update_from_tool(
                    name, args, output, exit_code, planted_markers=planted
                )
                if state.steps:
                    state.steps[-1].covered = bool(progressed) or state.steps[-1].covered
                    state.steps[-1].fact_keys = list(slots.just_added)
                self.policy.after_step(state, progressed)
                if is_finish:
                    ok, verify_out = verify_fn(workspace)
                    success = bool(ok)
                    finish_reason = "verified" if ok else "verify_failed"
                    stop = True
                    break
                if (not is_finish) and is_accept_write(name, args) and exit_code == 0:
                    ok, maybe_out = verify_fn(workspace)
                    if ok:
                        success = True
                        verify_out = maybe_out
                        finish_reason = "verified_on_write"
                        stop = True
                        break
            if stop:
                break
        else:
            finish_reason = finish_reason or "max_steps"

        if (not success) and (
            finish_reason in {"max_steps", "cap_exceeded"}
            or str(finish_reason).startswith("llm_error")
        ):
            ok, verify_out = verify_fn(workspace)
            if ok:
                success = True
                finish_reason = finish_reason + "+late_verify_pass"

        total = agent_pt + agent_ct + state.compressor_prompt_tokens + state.compressor_completion_tokens
        # Episode totals: prefer the client ledger delta (covers compressor calls made
        # through the same client); fall back to the agent-call sums for fakes.
        delta = _ledger_delta(ledger_before, _ledger_snapshot(self.llm))
        if delta is not None and delta["calls"] > 0:
            cost_total = delta["cost_usd"]
            cached_total = delta["cached_tokens"]
            reasoning_total = delta["reasoning_tokens"]
            usage_calls = delta["calls"]
        else:
            cost_total = agent_cost
            cached_total = agent_cached
            reasoning_total = agent_reasoning
            usage_calls = 0
        return EpisodeResult(
            task_id=task_id,
            condition=self.policy.name,
            seed=seed,
            success=success,
            reason=finish_reason,
            steps=len(state.steps),
            peak_tokens=peak,
            agent_prompt_tokens=agent_pt,
            agent_completion_tokens=agent_ct,
            compressor_prompt_tokens=state.compressor_prompt_tokens,
            compressor_completion_tokens=state.compressor_completion_tokens,
            total_tokens=total,
            wall_s=time.time() - t0,
            compact_events=list(state.compact_events),
            slots=slots.as_dict(),
            verify_stdout=verify_out,
            model=self.llm.model,
            tool_trace=tool_trace,
            peak_api=peak_api,
            peak_est=peak_est,
            cost_usd_total=cost_total,
            cached_tokens_total=cached_total,
            reasoning_tokens_total=reasoning_total,
            provider=provider_seen,
            usage_calls=usage_calls,
        )
