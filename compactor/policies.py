"""C0–C6 compaction policies.

C0 full history
C1 last-k FIFO (no summary)
C2 every-N LLM summary
C3 token-threshold LLM summary
C4 adaptive semantic: protected slots + budget/progress + mild/strong
C4N C4 + schema-free LLM harvest
C5 AgentDiet-style delayed prune
C6 retrieval / externalise (disk stubs + last-k)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from compactor.extractive import (
    dump_supports_fact,
    extractive_keep,
    invertibility_ok,
    redundant_cover_stub,
    sketch,
    unique_cover_indices,
)
from harness.slots import PATH_RE, SlotStore
from compactor.router import ACK as _R_ACK, PROSE as _R_PROSE, classify as _classify
import os as _os
_PIN_PATHS = [s.strip() for s in _os.environ.get("ASCC_PIN_PATHS", "").split(",") if s.strip()]
from harness.tokens import estimate_messages, estimate_tokens


class Summariser(Protocol):
    def summarise(self, text: str) -> tuple[str, int, int]:
        """Return (summary, prompt_tokens, completion_tokens)."""


GENERIC_SUMMARY_PROMPT = (
    "Summarise the following agent steps for a coding agent that will continue the task. "
    "Keep facts, file paths, identifiers, error messages, test names, and what was already tried. "
    "Do not invent files or IDs. Be compact."
)


def stub_tool_result(text: str, exit_code: int = 0) -> str:
    n = len(text or "")
    head = (text or "").strip().splitlines()[:1]
    first = head[0][:120] if head else ""
    return f"<tool_result truncated: exit={exit_code}, {n} chars, first={first!r}>"


# Source files a coding agent must keep raw. Region tables are not in this set.
_PROTECTED_EDIT_ENDS = (
    "pipeline/config.py",
    "pipeline/skus.py",
    "pipeline/vat.py",
    "pipeline/emit.py",
    "pipeline/orders.py",
)
_PROTECTED_EDIT_BASENAMES = frozenset(
    {"config.py", "skus.py", "vat.py", "emit.py", "orders.py"}
)


def _norm_path(path: str) -> str:
    return (path or "").replace("\\", "/").strip().lstrip("./")


def _is_region_table(path: str) -> bool:
    p = _norm_path(path)
    return p.startswith("pipeline/regions/") or "/pipeline/regions/" in p


def _is_tests_path(path: str) -> bool:
    p = _norm_path(path)
    return p == "tests" or p.startswith("tests/") or "/tests/" in f"/{p}/"


def _is_harvest_slot_token(token: str) -> bool:
    """True for harvest keys / ids — not write_file paths."""
    p = _norm_path(token)
    if not p or p.startswith("req-") or p.startswith("/"):
        return True
    if p.endswith(".next"):
        return True
    base = p.split("/")[-1]
    if len(base) >= 2 and base[0] in "Qq" and base[1:].isdigit():
        return True
    if len(base) == 6 and base[0] in "Pp" and base[1:3].isdigit() and base.endswith(".md"):
        return True
    return False


def _named_task_file_paths(slots: SlotStore | None) -> list[str]:
    if slots is None:
        return []
    blob = f"{slots.goal or ''}\n{slots.acceptance or ''}"
    return [_norm_path(m.group(0)) for m in PATH_RE.finditer(blob)]


@dataclass
class Step:
    role_assistant: str
    tool_name: str
    tool_args: dict[str, Any]
    tool_output: str
    tool_exit: int
    tool_call_id: str
    kind: str = ""  # 'user_nudge' renders as assistant text + user message
    compacted: bool = False
    covered: bool = False  # True once slots harvested a fact from this dump
    fact_keys: list[str] = field(default_factory=list)
    raw_backup: str = ""


@dataclass
class PolicyState:
    condition: str
    system: str
    user_task: str
    steps: list[Step] = field(default_factory=list)
    running_summary: str = ""
    slots: SlotStore = field(default_factory=SlotStore)
    k: int = 8
    every_n: int = 6
    t_hist: int = 4096
    b_mild: int = 3000
    b_strong: int = 5000
    theta: int = 500
    progress_events: bool = True
    slots_enabled: bool = True
    compressor_prompt_tokens: int = 0
    compressor_completion_tokens: int = 0
    compact_events: list[dict[str, Any]] = field(default_factory=list)

    def dynamic_messages_preview(self, extra: list[dict] | None = None) -> list[dict]:
        return extra or []


class BasePolicy:
    name = "C?"

    def __init__(self, cfg: dict, summariser: Summariser | None = None):
        self.cfg = cfg
        self.summariser = summariser
        window = cfg.get("window") or {}
        schedule = cfg.get("schedule") or {}
        threshold = cfg.get("threshold") or {}
        adaptive = cfg.get("adaptive") or {}
        self.k = int(window.get("k", 8))
        self.every_n = int(schedule.get("every_n_turns", 6))
        self.t_hist = int(threshold.get("T_hist", 4096))
        self.b_mild = int(adaptive.get("B_mild", 3000))
        self.b_strong = int(adaptive.get("B_strong", 5000))
        self.theta = int(adaptive.get("theta", 500))
        self.progress_events = bool(adaptive.get("progress_events", True))
        self.slots_enabled = bool(adaptive.get("slots_enabled", True))
        self.ingest_clip = bool(adaptive.get("ingest_clip", True))
        self.ingest_chars = int(adaptive.get("ingest_chars", 1600))
        self.k_raw = int(adaptive.get("k_raw", 2))
        self.raw_tail_obs_only = bool(adaptive.get("raw_tail_obs_only", False))
        self.last_extract_chars = int(adaptive.get("last_extract_chars", 0))
        self.recency_extract = list(adaptive.get("recency_extract") or [])
        self.plain_extract = bool(adaptive.get("plain_extract", False))
        self.llm_strong = bool(adaptive.get("llm_strong", False))
        # Opt-in (2026-10-21): certify a free against the rendered notes alone, which is what the
        # model sees. The default checks the sketch together with the notes, and the sketch itself
        # lists the page's first 16 facts, so it cannot refuse a page credited with 16 or fewer
        # (paper/journal/main.tex, sec:guarantee). Off by default: every recorded run is unchanged.
        self.certify_notes_only = bool(adaptive.get("certify_notes_only", False))
        self.harvest_mode = "regex"
        self.harvester = None

    def init_state(self, system: str, user_task: str, slots: SlotStore) -> PolicyState:
        return PolicyState(
            condition=self.name,
            system=system,
            user_task=user_task,
            slots=slots,
            k=self.k,
            every_n=self.every_n,
            t_hist=self.t_hist,
            b_mild=self.b_mild,
            b_strong=self.b_strong,
            theta=self.theta,
            progress_events=self.progress_events,
            slots_enabled=self.slots_enabled,
        )

    def after_step(self, state: PolicyState, progressed: bool) -> None:
        return

    def build_messages(self, state: PolicyState) -> list[dict]:
        raise NotImplementedError

    def _call_summariser(self, state: PolicyState, payload: str) -> str:
        if not self.summariser:
            # Extractive fallback so C2/C3 still run if the LLM is down.
            lines = [ln for ln in payload.splitlines() if ln.strip()]
            kept = lines[:8] + lines[-12:]
            text = "[extractive fallback]\n" + "\n".join(kept)
            return text[:2500]
        summary, pt, ct = self.summariser.summarise(payload)
        state.compressor_prompt_tokens += pt
        state.compressor_completion_tokens += ct
        return summary

    def _retire_prefix(self, state: PolicyState, reason: str) -> str:
        if len(state.steps) <= state.k:
            return ""
        retire = [s for s in state.steps[:-state.k] if not s.compacted]
        if not retire:
            return ""
        blob_parts = []
        if state.running_summary:
            blob_parts.append("PREVIOUS_SUMMARY:\n" + state.running_summary)
        for i, step in enumerate(retire):
            blob_parts.append(
                f"STEP tool={step.tool_name} exit={step.tool_exit}\n"
                f"ASSISTANT: {step.role_assistant[:800]}\n"
                f"OUT: {step.tool_output[:4000]}"
            )
        payload = "\n\n".join(blob_parts)
        summary = self._call_summariser(state, payload)
        state.running_summary = summary
        for step in retire:
            step.compacted = True
        state.compact_events.append(
            {"reason": reason, "retired": len(retire), "summary_chars": len(summary)}
        )
        return summary

    def _history_messages(self, steps: list[Step]) -> list[dict]:
        msgs: list[dict] = []
        for step in steps:
            if getattr(step, "kind", "") == "user_nudge":
                msgs.append({"role": "assistant", "content": step.role_assistant or "(no tool call)"})
                msgs.append({"role": "user", "content": step.tool_output})
                continue
            assistant: dict[str, Any] = {"role": "assistant", "content": step.role_assistant or None}
            if step.tool_call_id:
                assistant["tool_calls"] = [
                    {
                        "id": step.tool_call_id,
                        "type": "function",
                        "function": {
                            "name": step.tool_name,
                            "arguments": _args_json(step.tool_args),
                        },
                    }
                ]
            msgs.append(assistant)
            msgs.append(
                {
                    "role": "tool",
                    "tool_call_id": step.tool_call_id or "call_x",
                    "content": step.tool_output,
                }
            )
        return msgs

    def _base(self, state: PolicyState, extra_system: str = "") -> list[dict]:
        system = state.system
        if extra_system:
            system = system + "\n\n" + extra_system
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": state.user_task},
        ]


def _args_json(args: dict) -> str:
    import json

    return json.dumps(args or {}, ensure_ascii=False)


class C0Full(BasePolicy):
    name = "C0"

    def build_messages(self, state: PolicyState) -> list[dict]:
        return self._base(state) + self._history_messages(state.steps)


class C1LastK(BasePolicy):
    name = "C1"

    def build_messages(self, state: PolicyState) -> list[dict]:
        if self.raw_tail_obs_only and self.k:
            # obs-only window (2026-09-19, arm C1_k8_obs): the last k observation steps and everything
            # after them; write/edit steps do not consume the window. Off by default => unchanged C1.
            cut = 0
            seen = 0
            for i in range(len(state.steps) - 1, -1, -1):
                if state.steps[i].tool_name in C4Adaptive._OBS_TOOLS:
                    seen += 1
                    if seen == self.k:
                        cut = i
                        break
            tail = state.steps[cut:]
        else:
            tail = state.steps[-self.k :] if self.k else []
        return self._base(state) + self._history_messages(tail)


class C2EveryN(BasePolicy):
    name = "C2"

    def after_step(self, state: PolicyState, progressed: bool) -> None:
        if len(state.steps) >= self.k and len(state.steps) % self.every_n == 0:
            self._retire_prefix(state, "every_n")

    def build_messages(self, state: PolicyState) -> list[dict]:
        extra = ""
        if state.running_summary:
            extra = "RUNNING_SUMMARY:\n" + state.running_summary
        tail = [s for s in state.steps if not s.compacted][-self.k :]
        msgs = self._base(state)
        if extra:
            msgs.append({"role": "user", "content": extra})
        return msgs + self._history_messages(tail)


class C3Threshold(BasePolicy):
    name = "C3"

    def after_step(self, state: PolicyState, progressed: bool) -> None:
        preview = self.build_messages(state)
        if estimate_messages(preview) >= self.t_hist:
            self._retire_prefix(state, "token_threshold")

    def build_messages(self, state: PolicyState) -> list[dict]:
        extra = ""
        if state.running_summary:
            extra = "RUNNING_SUMMARY:\n" + state.running_summary
        tail = [s for s in state.steps if not s.compacted][-self.k :]
        msgs = self._base(state)
        if extra:
            msgs.append({"role": "user", "content": extra})
        return msgs + self._history_messages(tail)


class C4Adaptive(BasePolicy):
    """Slots + coverage-gated sketches + unique-cover stubs + same-path deltas.

    Compact a dump only after it added a FACT, or after a later harvest
    links that dump as evidence for a slotted fact (retroactive cover).
    Replace it with a sketch (path + facts). If two covered dumps share a
    fact cover, keep one sketch and stub the rest. If the sketch would drop
    a fact token, restore. Later reads of the same path+offset supersede
    earlier uncovered ones.

    Never mask/sketch/stub edit targets (pipeline/{config,skus,vat,emit,orders}.py,
    tests/*, goal/acceptance file paths, write_file/edit_file paths). Region
    tables under pipeline/regions/ stay compactable without harvesting
    code constants.
    """

    name = "C4"

    def after_step(self, state: PolicyState, progressed: bool) -> None:
        if self.harvest_mode == "neural":
            progressed = self._neural_harvest_last(state) or progressed
        self._retroactive_cover(state)
        self._strict_const_attribution(state)
        self._delta_same_path(state)
        if self.ingest_clip:
            self._mask_observations(state)
        preview = self.build_messages(state)
        tokens_now = estimate_messages(preview)
        if tokens_now >= self.b_strong:
            self._strong(state, "strong_budget")
            self._second_pass(state, "second_pass")
            self._collapse_redundant_cover(state)
            return
        if tokens_now >= self.b_mild:
            self._mild(state, "mild_budget")
            self._collapse_redundant_cover(state)
            return
        if self.progress_events and progressed:
            if self._oldest_fat(state):
                self._mild(state, "progress_waste")
        self._collapse_redundant_cover(state)

    def _neural_harvest_last(self, state: PolicyState) -> bool:
        """Schema-free LLM extract on the newest dump. Tokens → compressor."""
        if not state.steps or self.harvester is None:
            return False
        step = state.steps[-1]
        if step.tool_name not in {"read_file", "grep", "write_file"}:
            return False
        blob = step.tool_output or ""
        if step.tool_name == "write_file":
            blob = str((step.tool_args or {}).get("content") or "") + "\n" + blob
        path = self._path_of(step)
        try:
            facts, pt, ct = self.harvester.extract(step.tool_name, path, blob)
        except Exception as exc:  # noqa: BLE001 — transport is not a policy result
            state.compact_events.append(
                {"reason": "neural_harvest_error", "error": f"{type(exc).__name__}:{exc}"[:200]}
            )
            return False
        state.compressor_prompt_tokens += int(pt or 0)
        state.compressor_completion_tokens += int(ct or 0)
        gained = False
        for key, val in facts:
            if state.slots._add_fact(key, val):
                gained = True
        if gained:
            step.covered = True
            step.fact_keys = list(dict.fromkeys(list(step.fact_keys) + list(state.slots.just_added)))
            state.compact_events.append(
                {"reason": "neural_harvest", "n": len(state.slots.just_added), "path": path}
            )
        return gained

    _OBS_TOOLS = frozenset({"read_file", "grep", "shell", "list_dir"})

    def _raw_cut(self, state: PolicyState, k: int | None = None) -> int:
        """Index where the raw tail starts. Default: last k steps (k = k_raw). With
        raw_tail_obs_only: last k observation steps and everything after them."""
        k = self.k_raw if k is None else k
        n = len(state.steps)
        if not k:
            return n
        if not self.raw_tail_obs_only:
            return max(0, n - k)
        seen = 0
        for i in range(n - 1, -1, -1):
            if state.steps[i].tool_name in self._OBS_TOOLS:
                seen += 1
                if seen == k:
                    return i
        return 0

    def _oldest_fat(self, state: PolicyState) -> bool:
        body = state.steps[: self._raw_cut(state)]
        return any((not s.compacted) and len(s.tool_output) > self.theta for s in body)

    def _path_of(self, step: Step) -> str:
        args = step.tool_args or {}
        return str(args.get("path") or "")

    def _written_paths(self, state: PolicyState | None) -> set[str]:
        """Paths the agent already write_file/edit_file'd (also in slots.paths_ids)."""
        out: set[str] = set()
        if state is None:
            return out
        for step in state.steps:
            if step.tool_name in {"write_file", "edit_file"}:
                p = _norm_path(self._path_of(step))
                if p:
                    out.add(p)
        slots = state.slots
        if slots is None:
            return out
        for token in slots.paths_ids:
            p = _norm_path(token)
            if not p or _is_harvest_slot_token(p):
                continue
            if PATH_RE.search(p):
                out.add(p)
        return out

    def _is_protected_edit_path(self, path: str, state: PolicyState | None) -> bool:

        # Hypothesis (b) test: ASCC_PIN_PATHS=<path,...> keeps named reads in the raw

        # window regardless of k. Opt-in; default unset = no change.

        if path and any(str(path).replace(chr(92), "/").endswith(_pp) for _pp in _PIN_PATHS):

            return True
        """True for files the agent must keep raw (edit targets, tests, writes)."""
        p = _norm_path(path)
        if not p:
            return False
        written = self._written_paths(state)
        if _is_region_table(p):
            return any(
                p == w or p.endswith("/" + w) or w.endswith("/" + p) for w in written
            )
        for end in _PROTECTED_EDIT_ENDS:
            if p == end or p.endswith("/" + end):
                return True
        base = p.split("/")[-1]
        if base in _PROTECTED_EDIT_BASENAMES and not _is_region_table(p):
            return True
        if _is_tests_path(p):
            return True
        slots = state.slots if state is not None else None
        for named in _named_task_file_paths(slots):
            if not named or _is_region_table(named):
                continue
            if p == named or p.endswith("/" + named):
                return True
        for w in written:
            if not w or _is_region_table(w):
                continue
            if p == w or p.endswith("/" + w) or ("/" in w and w.endswith("/" + p)):
                return True
        return False

    def _sketch_eligible(self, step: Step, state: PolicyState) -> bool:
        path = self._path_of(step)
        if self._is_protected_edit_path(path, state):
            return False
        if getattr(step, "covered", False):
            return True
        return _is_region_table(path)

    def _read_key(self, step: Step) -> tuple:
        args = step.tool_args or {}
        return (step.tool_name, str(args.get("path") or ""), int(args.get("offset") or 1))

    def _strict_const_attribution(self, state: PolicyState) -> None:
        """Opt-in (code_harvest_full_read): the newest dump may claim a const fact
        only if it contains that `NAME = value` line. The deferred flush binds every
        constant seen across a file's pages when the LAST page arrives; without this
        check the last page is certified for constants that live on page 1 and the
        wrong dump gets freed (oracle: C3 paged 30,065 vs C2 20,446)."""
        if not (self.slots_enabled and state.steps):
            return
        if not getattr(state.slots, "code_harvest_full_read", False):
            return
        step = state.steps[-1]
        if step.tool_name != "read_file" or not step.fact_keys:
            return
        blob = step.raw_backup or step.tool_output or ""
        path = self._path_of(step)
        kept = [f for f in step.fact_keys if not f.startswith("const:") or dump_supports_fact(blob, f, path)]
        dropped = len(step.fact_keys) - len(kept)
        if dropped:
            step.fact_keys = kept
            if not kept:
                step.covered = False
            state.compact_events.append({"reason": "strict_const_attribution", "dropped": dropped})

    def _retroactive_cover(self, state: PolicyState) -> None:
        """Cover older evidence once the fact is already copy-through in slots.

        Wiki / clue dumps often have no ANSWER= line. They become safe to
        sketch only after the agent writes Qn=… into notes (or harvests a
        pointer). Cross-question rumours are ignored by dump_supports_fact.
        """
        if not self.slots_enabled:
            return
        facts = list(state.slots.facts or [])
        if not facts:
            return
        linked = 0
        for step in state.steps:
            if step.tool_name not in {"read_file", "grep"}:
                continue
            blob = step.raw_backup or step.tool_output or ""
            path = self._path_of(step)
            gained = False
            for fact in facts:
                if not dump_supports_fact(blob, fact, path):
                    continue
                if fact not in step.fact_keys:
                    step.fact_keys.append(fact)
                    linked += 1
                gained = True
            if gained:
                step.covered = True
        if linked:
            state.compact_events.append({"reason": "retroactive_cover", "linked": linked})

    def _delta_same_path(self, state: PolicyState) -> None:
        """Older identical read_file (path+offset) is superseded."""
        seen: dict[tuple, int] = {}
        n = 0
        for i, step in enumerate(state.steps):
            if step.tool_name != "read_file":
                continue
            key = self._read_key(step)
            if key in seen:
                older = state.steps[seen[key]]
                if (
                    (not older.compacted)
                    and (not older.covered)
                    and not self._is_protected_edit_path(self._path_of(older), state)
                ):
                    older.raw_backup = older.raw_backup or older.tool_output
                    older.tool_output = (
                        f"<delta superseded by later {key[0]} {key[1]} offset={key[2]}>"
                    )
                    older.compacted = True
                    n += 1
            seen[key] = i
        if n:
            state.compact_events.append({"reason": "same_path_delta", "stubbed": n})

    def _apply_sketch(self, step: Step, slots: SlotStore | None, state: PolicyState | None = None) -> bool:
        if state is not None and self._is_protected_edit_path(self._path_of(step), state):
            return False
        if state is None and self._is_protected_edit_path(self._path_of(step), None):
            return False
        facts = list(getattr(step, "fact_keys", None) or [])
        path = self._path_of(step)
        raw = step.tool_output
        if not step.raw_backup:
            step.raw_backup = raw
        sketched = sketch(path, step.tool_exit, len(raw), facts)
        depth = None
        if state is not None and state.steps:
            for d, s in enumerate(reversed(state.steps)):
                if s is step:
                    depth = d
                    break
        if self.recency_extract and depth is not None and depth < len(self.recency_extract):
            # GRADED RECENCY WINDOW.
            # C4's peak is dominated by k_raw raw dumps (~8k tokens each); slots and
            # sketches are a few hundred. k_raw=0 removes the cost but breaks action
            # feedback (T31: 0 evidence reads). So keep the window, compress it:
            # decreasing extract budgets by recency instead of full raw text.
            budget = int(self.recency_extract[depth])
            if budget > 0:
                sketched = sketched + "\n" + extractive_keep(raw, step.tool_exit, budget, anchors=list(getattr(step, "fact_keys", None) or []), plain=self.plain_extract)
        elif (
            self.last_extract_chars
            and state is not None
            and state.steps
            and step is state.steps[-1]
        ):
            # The newest observation is the agent's only action-feedback channel.
            # A bare sketch carries no source text, so under k_raw=0 the agent acts
            # blind and re-reads forever (T31: 497 reads, 0 evidence files,
            # knob_sweep_20260901T095513Z.json). Give the newest step a small
            # extractive keep so it can decide what to do next.
            sketched = sketched + "\n" + extractive_keep(
                raw, step.tool_exit, self.last_extract_chars, anchors=list(getattr(step, "fact_keys", None) or []), plain=self.plain_extract
            )
        check = sketched
        if slots is not None:
            check = sketched + "\n" + slots.render()
        if self.certify_notes_only:
            check = slots.render() if slots is not None else ""
        if facts and not invertibility_ok(check, facts):
            return False
        step.tool_output = sketched
        step.compacted = True
        return True

    def _apply_redundant_stub(self, step: Step, slots: SlotStore | None, state: PolicyState | None = None) -> bool:
        if state is not None and self._is_protected_edit_path(self._path_of(step), state):
            return False
        if state is None and self._is_protected_edit_path(self._path_of(step), None):
            return False
        facts = list(getattr(step, "fact_keys", None) or [])
        raw = step.tool_output
        if not step.raw_backup:
            step.raw_backup = raw
        stub = redundant_cover_stub(facts)
        check = stub
        if slots is not None:
            check = stub + "\n" + slots.render()
        if self.certify_notes_only:
            check = slots.render() if slots is not None else ""
        if facts and not invertibility_ok(check, facts):
            return False
        step.tool_output = stub
        step.compacted = True
        return True

    def _collapse_redundant_cover(self, state: PolicyState) -> None:
        """Sketch only a unique cover of harvested facts; stub the rest."""
        indexed: list[tuple[int, Step]] = []
        for i, step in enumerate(state.steps):
            if not getattr(step, "covered", False):
                continue
            facts = [f for f in (getattr(step, "fact_keys", None) or []) if f]
            if not facts:
                continue
            indexed.append((i, step))
        if len(indexed) < 2:
            return
        keep = set(unique_cover_indices([frozenset(s.fact_keys) for _, s in indexed]))
        cutoff = self._raw_cut(state)
        slots = state.slots if self.slots_enabled else None
        n = 0
        for j, (i, step) in enumerate(indexed):
            if j in keep:
                continue
            if i >= cutoff and not step.compacted:
                continue
            if "<redundant cover of" in (step.tool_output or ""):
                continue
            if self._is_protected_edit_path(self._path_of(step), state):
                continue
            if self._apply_redundant_stub(step, slots, state):
                n += 1
        if n:
            state.compact_events.append({"reason": "redundant_cover", "stubbed": n})

    def _mask_observations(self, state: PolicyState) -> None:
        n = 0
        maskable = {"read_file", "grep", "list_dir"}
        cutoff = self._raw_cut(state)
        for step in state.steps[:cutoff]:
            if step.compacted:
                continue
            if step.tool_name not in maskable:
                continue
            if len(step.tool_output) <= self.theta:
                continue
            if not self._sketch_eligible(step, state):
                continue
            if self._apply_sketch(step, state.slots if self.slots_enabled else None, state):
                n += 1
        if n:
            state.compact_events.append(
                {"reason": "obs_mask", "aggression": "sketch", "masked": n}
            )
        self._refresh_diary(state)

    def _refresh_diary(self, state: PolicyState) -> None:
        lines = []
        for step in state.steps[: self._raw_cut(state)]:
            args = step.tool_args or {}
            hint = str(args.get("path") or args.get("pattern") or args.get("command") or "")
            lines.append(f"{step.tool_name} {hint} exit={step.tool_exit}".strip())
        if lines:
            state.running_summary = "MASK_DIARY (oldest first):\n" + "\n".join(lines[-40:])

    def _mild(self, state: PolicyState, reason: str) -> None:
        n = 0
        body = state.steps[: self._raw_cut(state)] if self.k_raw else []
        for step in body:
            if step.compacted:
                continue
            if not self._sketch_eligible(step, state):
                continue
            if len(step.tool_output) > self.theta:
                if self._apply_sketch(step, state.slots if self.slots_enabled else None, state):
                    n += 1
            elif estimate_tokens(step.role_assistant) > self.theta:
                step.role_assistant = step.role_assistant[:200] + "…"
        if n:
            state.compact_events.append({"reason": reason, "aggression": "sketch", "stubbed": n})
        self._refresh_diary(state)

    def _second_pass(self, state: PolicyState, reason: str) -> None:
        """If still over budget, sketch every covered dump except the last one."""
        n = 0
        keep_last = max(1, self.k_raw - 1)
        body = state.steps[: self._raw_cut(state, keep_last)]
        for step in body:
            if not self._sketch_eligible(step, state):
                continue
            if "<sketch" in (step.tool_output or ""):
                continue
            if self._apply_sketch(step, state.slots if self.slots_enabled else None, state):
                n += 1
        if n:
            state.compact_events.append({"reason": reason, "aggression": "sketch", "masked": n})

    def _strong(self, state: PolicyState, reason: str) -> None:
        self._mild(state, reason + "+mild")
        if self.llm_strong:
            self._retire_prefix(state, reason)

    def build_messages(self, state: PolicyState) -> list[dict]:
        parts = []
        if self.slots_enabled:
            parts.append(state.slots.render())
        if state.running_summary:
            parts.append("RUNNING_SUMMARY:\n" + state.running_summary)
        extra = "\n\n".join(parts)
        uncompacted = [s for s in state.steps if not s.compacted]
        pinned = [s for s in uncompacted if self._is_protected_edit_path(self._path_of(s), state)]
        rest = [s for s in uncompacted if s not in pinned]
        tail = rest[-self.k :] if self.k else rest
        keep_ids = {id(s) for s in pinned} | {id(s) for s in tail}
        raw_tail = [s for s in state.steps if id(s) in keep_ids]
        if not raw_tail:
            raw_tail = state.steps[-self.k_raw :] if self.k_raw else state.steps[-self.k :]
        msgs = self._base(state)
        if extra:
            msgs.append({"role": "user", "content": extra})
        hist = self._history_messages(raw_tail)
        if self.recency_extract:
            hist = self._grade_recency(state, raw_tail, hist)
        return msgs + hist

    def _grade_recency(self, state, raw_tail, hist):
        """Re-render the newest steps at decreasing extract budgets.

        Grading must happen at RENDER time, not compaction time: a step is sketched
        once and then never revisited, so compaction-time grading degenerates to
        "newest step only". raw_backup is kept by _apply_sketch precisely so the
        original can be re-derived here at whatever budget its current depth deserves.
        """
        by_depth = {}
        for d, s in enumerate(reversed(raw_tail)):
            if d < len(self.recency_extract):
                by_depth[id(s)] = int(self.recency_extract[d])
        out, idx = list(hist), 0
        for s in raw_tail:
            budget = by_depth.get(id(s))
            tool_msg = idx * 2 + 1
            if budget and tool_msg < len(out) and s.raw_backup:
                out[tool_msg] = dict(out[tool_msg])
                out[tool_msg]["content"] = extractive_keep(
                    s.raw_backup, s.tool_exit, budget,
                    anchors=list(getattr(s, "fact_keys", None) or []), plain=self.plain_extract,
                )
            idx += 1
        return out


class C4Neural(C4Adaptive):
    """C4 control laws + schema-free LLM harvest. Same gate / invertibility."""

    name = "C4N"

    def __init__(self, cfg: dict, summariser: Summariser | None = None):
        super().__init__(cfg, summariser=summariser)
        self.harvest_mode = "neural"



class C7Chooser(C4Adaptive):
    """C4 plus a paging-style window controller (analysis/BREAKTHROUGH_PLAN.md, Phase B).

    Raw window = cache of k_obs observations. A re-read of a page that had left the raw
    window is a MISS: the fresh dump is pinned raw for w steps and k_obs grows by one
    (fetch-on-miss). A text-only turn also widens. After w consecutive miss-free acting
    steps (write/edit/finish) k_obs shrinks by one, never below the configured k_raw.
    Every change is a compact_events entry so the window's path is visible per trajectory.
    With c7_undo=False this class is C4 exactly.
    """

    name = "C7"

    def __init__(self, cfg: dict, summariser: Summariser | None):
        super().__init__(cfg, summariser)
        adaptive = cfg.get("adaptive") or {}
        self.undo = bool(adaptive.get("c7_undo", False))
        self.k_max = int(adaptive.get("c7_k_max", 6))
        self.w = int(adaptive.get("c7_w", 4))
        self.k_start = max(self.k_raw, int(adaptive.get("c7_k_start", self.k_raw)))
        self.k_obs = self.k_start
        self.router = bool(adaptive.get("c7_router", False))
        self.loop_notice = bool(adaptive.get("c7_loop_notice", False))
        self.loop_notice_after = int(adaptive.get("c7_loop_notice_after", 3))
        self._miss_streak = 0
        self._notice_active = False
        self.stub_sentences = int(adaptive.get("c7_stub_sentences", 3))
        self.stub_chars = int(adaptive.get("c7_stub_chars", 600))
        self._pins: dict[int, int] = {}
        self._miss_free = 0
        self._seen_pages: dict[tuple, int] = {}

    def init_state(self, system: str, user_task: str, slots: SlotStore) -> PolicyState:
        st = super().init_state(system, user_task, slots)
        self.k_obs = self.k_start
        self._pins = {}
        self._miss_free = 0
        self._seen_pages = {}
        self._miss_streak = 0
        self._notice_active = False
        return st

    # --- window: k_obs replaces k_raw everywhere the raw tail is computed ---
    def _raw_cut(self, state: PolicyState, k: int | None = None) -> int:
        if k is None:
            k = self.k_obs if self.undo else self.k_raw
        return super()._raw_cut(state, k)

    def _sketch_eligible(self, step: Step, state: PolicyState) -> bool:
        if self.undo and self._pins.get(id(step), -1) > len(state.steps):
            return False
        if super()._sketch_eligible(step, state):
            return True
        if self.router and not self._is_protected_edit_path(self._path_of(step), state):
            return self._class_of(step) in {_R_PROSE, _R_ACK}
        return False

    # --- router (method table rows M2 / M4) ---
    def _class_of(self, step: Step) -> str:
        return _classify(step.tool_name, step.raw_backup or step.tool_output or "")

    @staticmethod
    def _strip_prefix(text: str) -> str:
        out = []
        for ln in (text or "").splitlines():
            i = 0
            while i < len(ln) and ln[i].isdigit():
                i += 1
            out.append(ln[i + 1:] if i and i < len(ln) and ln[i] == "|" else ln)
        return chr(10).join(out)

    def _top_sentences(self, text: str, query: str) -> list[str]:
        import re as _re
        stop = {"the", "a", "an", "of", "in", "on", "is", "was", "are", "were", "to", "and", "for",
                "what", "who", "which", "when", "where", "did", "does", "do", "by", "that", "this",
                "it", "as", "at", "from", "with", "how", "many", "name", "year"}
        qt = {w for w in _re.findall(r"[a-z0-9]+", (query or "").lower()) if w not in stop and len(w) > 2}
        body = self._strip_prefix(text)
        for ln in body.splitlines():
            if ln.startswith("QUERY="):
                qt = {w for w in _re.findall(r"[a-z0-9]+", ln[6:].lower()) if w not in stop and len(w) > 2} or qt
                break
        cands = []
        for sent in _re.split(r"(?<=[.!?])\s+|\n", body):
            st = sent.strip()
            if not (20 <= len(st) <= 400) or st.startswith(("QUERY=", "TITLE=")):
                continue
            words = set(_re.findall(r"[a-z0-9]+", st.lower()))
            score = len(qt & words) if qt else 0
            cands.append((score, -len(st), st))
        cands.sort(reverse=True)
        kept, used = [], 0
        for score, _, st in cands:
            if len(kept) >= self.stub_sentences or used + len(st) > self.stub_chars:
                break
            if st in body:  # certificate: verbatim substring of the page
                kept.append(st)
                used += len(st)
        return kept

    def _apply_sketch(self, step: Step, slots: SlotStore | None, state: PolicyState | None = None) -> bool:
        if self.router and state is not None and not step.covered:
            cls = self._class_of(step)
            if cls == _R_ACK:
                if not step.raw_backup:
                    step.raw_backup = step.tool_output
                step.tool_output = f"<ack {step.tool_name} {self._path_of(step)}>"
                step.compacted = True
                state.compact_events.append({"reason": "router_drop_ack", "path": self._path_of(step)})
                return True
            if cls == _R_PROSE:
                raw = step.raw_backup or step.tool_output
                if not step.raw_backup:
                    step.raw_backup = raw
                query = (state.slots.pending_query if state.slots is not None else "") or state.slots.goal or ""
                kept = self._top_sentences(raw, query)
                head = sketch(self._path_of(step), step.tool_exit, len(raw), list(step.fact_keys or []))
                step.tool_output = head + (chr(10) + chr(10).join(kept) if kept else "")
                step.compacted = True
                state.compact_events.append({"reason": "router_prose_stub", "path": self._path_of(step), "kept": len(kept)})
                return True
        return super()._apply_sketch(step, slots, state)

    # --- controller ---
    def _page_of(self, step: Step) -> tuple | None:
        if step.tool_name != "read_file":
            return None
        args = step.tool_args or {}
        return (str(args.get("path") or "").replace(chr(92), "/"), int(args.get("offset") or 1))

    def _cut_before_last(self, state: PolicyState) -> int:
        """Raw-tail start computed over steps[:-1] with the current k_obs."""
        k = self.k_obs
        n = len(state.steps) - 1
        if not k:
            return n
        if not self.raw_tail_obs_only:
            return max(0, n - k)
        seen = 0
        for i in range(n - 1, -1, -1):
            if state.steps[i].tool_name in self._OBS_TOOLS:
                seen += 1
                if seen == k:
                    return i
        return 0

    def _event(self, state: PolicyState, reason: str, **kw) -> None:
        e = {"reason": reason, "k_obs": self.k_obs, "step": len(state.steps)}
        e.update(kw)
        state.compact_events.append(e)

    def _controller_before(self, state: PolicyState) -> None:
        if not state.steps:
            return
        newest = state.steps[-1]
        n = len(state.steps)
        pg = self._page_of(newest)
        if pg is not None:
            prev = self._seen_pages.get(pg)
            if prev is not None:
                # was the previous copy still raw when this request arrived?
                # (judge the window as it stood before the newest step was appended)
                cut = self._cut_before_last(state)
                in_window = prev >= cut
                if not in_window:
                    self._miss_free = 0
                    self._miss_streak += 1
                    if self.loop_notice and self._miss_streak >= self.loop_notice_after and not self._notice_active:
                        self._notice_active = True
                        self._event(state, "loop_notice", streak=self._miss_streak)
                    self._pins[id(newest)] = n + self.w
                    if self.k_obs < self.k_max:
                        self.k_obs += 1
                    self._event(state, "miss_widen", path=pg[0], offset=pg[1])
                else:
                    self._miss_streak = 0
            self._seen_pages[pg] = n - 1
        elif getattr(newest, "kind", "") == "user_nudge" or newest.tool_name == "nudge" or (
            newest.tool_name == "list_dir" and str(newest.tool_output).startswith("No tool call parsed")
        ):
            self._miss_free = 0
            if self.k_obs < self.k_max:
                self.k_obs += 1
            self._event(state, "nudge_widen")

    def _controller_after(self, state: PolicyState) -> None:
        if not state.steps:
            return
        newest = state.steps[-1]
        if newest.tool_name in {"write_file", "edit_file", "finish"} and newest.tool_exit == 0:
            self._miss_streak = 0
            self._notice_active = False
            self._miss_free += 1
            if self._miss_free >= self.w and self.k_obs > self.k_raw:
                self.k_obs -= 1
                self._miss_free = 0
                self._event(state, "narrow")

    def build_messages(self, state: PolicyState) -> list[dict]:
        msgs = super().build_messages(state)
        if self.loop_notice and self._notice_active:
            msgs.append({
                "role": "user",
                "content": (
                    "LOOP NOTICE: you have re-read files you already read. Their facts are listed in "
                    "PROTECTED_SLOTS above. Do not read them again. Use those facts and write the "
                    "required output now, then call finish."
                ),
            })
        return msgs

    def after_step(self, state: PolicyState, progressed: bool) -> None:
        if self.undo:
            self._controller_before(state)
        super().after_step(state, progressed)
        if self.undo:
            self._controller_after(state)

class C5AgentDiet(BasePolicy):
    """AgentDiet-like delayed prune (Xiao et al. 2025).

    After `a` further steps, a fat tool dump is replaced by a one-line stub.
    No protected slots. This is the paper's *timing* idea, not their reflection LLM.
    Used as a published-method baseline, not as our proposed C.
    """

    name = "C5"

    def after_step(self, state: PolicyState, progressed: bool) -> None:
        delay_a = int((self.cfg.get("optional") or {}).get("agentdiet", {}).get("a", 2))
        if len(state.steps) <= delay_a:
            return
        step = state.steps[-(delay_a + 1)]
        if step.compacted or len(step.tool_output) <= self.theta:
            return
        step.tool_output = stub_tool_result(step.tool_output, step.tool_exit)
        step.compacted = True
        state.compact_events.append({"reason": "agentdiet_delay", "a": delay_a})

    def build_messages(self, state: PolicyState) -> list[dict]:
        return self._base(state) + self._history_messages(state.steps)


class C6Retrieval(BasePolicy):
    """Retrieval / externalise baseline.

    After each step, replace old fat tool dumps (everything but last window.k)
    with a one-line disk stub. No protected slots, no LLM summary, no harvest.
    Live agents can re-read; oracle finalizers cannot (isolation).
    """

    name = "C6"

    def after_step(self, state: PolicyState, progressed: bool) -> None:
        if len(state.steps) <= self.k:
            return
        n = 0
        for step in state.steps[: -self.k]:
            if step.compacted:
                continue
            raw = step.tool_output or ""
            if len(raw) <= self.theta:
                continue
            args = step.tool_args or {}
            path = str(args.get("path") or "") or "(no path)"
            if not step.raw_backup:
                step.raw_backup = raw
            step.tool_output = (
                f"<externalised {step.tool_name} {path}: file still on disk; "
                f"{len(raw)} chars dropped; re-read if needed>"
            )
            step.compacted = True
            n += 1
        if n:
            state.compact_events.append({"reason": "retrieval_externalise", "stubbed": n})

    def build_messages(self, state: PolicyState) -> list[dict]:
        reminder = (
            "Workspace files remain on disk. Use read_file/grep to re-read any "
            "path; dropped tool dumps are not gone from the workspace."
        )
        tail = state.steps[-self.k :] if self.k else []
        msgs = self._base(state)
        msgs.append({"role": "user", "content": reminder})
        return msgs + self._history_messages(tail)


POLICIES = {
    "C0": C0Full,
    "C1": C1LastK,
    "C2": C2EveryN,
    "C3": C3Threshold,
    "C4": C4Adaptive,
    "C4N": C4Neural,
    "C7": C7Chooser,
    "C5": C5AgentDiet,
    "C6": C6Retrieval,
}


def make_policy(
    name: str,
    cfg: dict,
    summariser: Summariser | None,
    harvester=None,
) -> BasePolicy:
    if name == "C8" and "C8" not in POLICIES:
        # ACON's released history compressor, ported in compactor/acon_port.py. Imported on demand so
        # that module's jinja2 / tiktoken dependencies never load for any other policy.
        from .acon_port import register as _register_acon

        _register_acon()
    cls = POLICIES[name]
    pol = cls(cfg, summariser=summariser)
    if harvester is not None:
        pol.harvester = harvester
    return pol
