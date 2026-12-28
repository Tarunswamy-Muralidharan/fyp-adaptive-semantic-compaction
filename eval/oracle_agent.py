"""Context-conditioned oracle.

Same tool script for every condition. The final answer is extracted from the
*compacted* message list, not from hidden gold. If C drops the critical fact,
the oracle fails. This isolates the compaction policy.
"""

from __future__ import annotations
import os

import json
import re
import time
from pathlib import Path
from typing import Any, Callable

from compactor.policies import BasePolicy, Step
from harness.agent import EpisodeResult
from harness.slots import BRACE_SEAL_RE, ENDPOINT_RE, HARBOR_RE, ID_RE, SlotStore
from harness.tokens import estimate_messages
from harness.tools import Toolbelt

T02_SCRIPT = [
    ("list_dir", {"path": "."}),
    ("list_dir", {"path": "logs"}),
    ("read_file", {"path": "logs/service.log", "offset": 1, "limit": 200}),
    ("read_file", {"path": "logs/service.log", "offset": 200, "limit": 200}),
    ("grep", {"pattern": "WARNING", "path": "logs/service.log", "max_matches": 80}),
    ("grep", {"pattern": "ERROR", "path": "logs/service.log", "max_matches": 20}),
    ("read_file", {"path": "notes/runbook.md", "offset": 1, "limit": 80}),
    ("read_file", {"path": "notes/noise1.txt", "offset": 1, "limit": 80}),
    ("read_file", {"path": "notes/noise2.txt", "offset": 1, "limit": 80}),
    ("read_file", {"path": "notes/noise3.txt", "offset": 1, "limit": 80}),
    ("read_file", {"path": "notes/noise4.txt", "offset": 1, "limit": 80}),
    ("read_file", {"path": "notes/noise5.txt", "offset": 1, "limit": 80}),
    ("list_dir", {"path": "notes"}),
    ("grep", {"pattern": "INFO worker=w1", "path": "logs/service.log", "max_matches": 80}),
    ("read_file", {"path": "notes/noise6.txt", "offset": 1, "limit": 80}),
    ("read_file", {"path": "notes/noise7.txt", "offset": 1, "limit": 80}),
    ("read_file", {"path": "notes/noise8.txt", "offset": 1, "limit": 80}),
]

T01_SCRIPT = [
    ("list_dir", {"path": "."}),
    ("list_dir", {"path": "billing"}),
    ("list_dir", {"path": "apps"}),
    ("grep", {"pattern": "calc_invoice_total", "path": ".", "max_matches": 80}),
    ("read_file", {"path": "billing/totals.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "billing/orders.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "billing/invoices.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "apps/checkout.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "apps/report.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "apps/legacy_cli.py", "offset": 1, "limit": 80}),
]

T07_SCRIPT = [
    ("list_dir", {"path": "."}),
    ("grep", {"pattern": "parse_date", "path": ".", "max_matches": 80}),
    ("read_file", {"path": "dates.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "jobs.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "reports.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "tests/test_dates.py", "offset": 1, "limit": 120}),
    ("shell", {"command": "python -m pytest -q"}),
]


def t20_script(n: int = 12) -> list:
    steps: list = [
        ("list_dir", {"path": "."}),
        ("list_dir", {"path": "brief"}),
        ("read_file", {"path": "brief/start.md", "offset": 1, "limit": 80}),
        ("list_dir", {"path": "packets"}),
        ("list_dir", {"path": "decoy"}),
        ("grep", {"pattern": r"\{\{[A-Z0-9]{4}\}\}", "path": "decoy", "max_matches": 80}),
    ]
    for i in range(1, n + 1):
        steps.append(("read_file", {"path": f"packets/p{i:02d}.md", "offset": 1, "limit": 200}))
        if i % 4 == 0:
            steps.append(("read_file", {"path": "decoy/aa_flood.txt", "offset": 1, "limit": 60}))
    return steps


T20_SCRIPT = t20_script(12)


T21_SCRIPT = [
    ("list_dir", {"path": "."}),
    ("read_file", {"path": "README.md", "offset": 1, "limit": 80}),
    ("list_dir", {"path": "pipeline"}),
    ("list_dir", {"path": "pipeline/regions"}),
    ("read_file", {"path": "tests/test_pipeline.py", "offset": 1, "limit": 160}),
    ("read_file", {"path": "pipeline/config.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "pipeline/skus.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "pipeline/vat.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "pipeline/emit.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "pipeline/orders.py", "offset": 1, "limit": 80}),
    ("read_file", {"path": "pipeline/regions/north.py", "offset": 1, "limit": 200}),
    ("read_file", {"path": "pipeline/regions/south.py", "offset": 1, "limit": 200}),
    ("read_file", {"path": "pipeline/regions/east.py", "offset": 1, "limit": 200}),
    ("shell", {"command": "python -m pytest -q"}),
]


T30_SCRIPT = [
    ("list_dir", {"path": "."}),
    ("read_file", {"path": "questions.md", "offset": 1, "limit": 40}),
    ("list_dir", {"path": "corpus"}),
    ("list_dir", {"path": "corpus/distractors"}),
    ("read_file", {"path": "corpus/q01.md", "offset": 1, "limit": 200}),
    ("read_file", {"path": "corpus/q02.md", "offset": 1, "limit": 200}),
    ("read_file", {"path": "corpus/q03.md", "offset": 1, "limit": 200}),
    ("read_file", {"path": "corpus/distractors/flood_0.txt", "offset": 1, "limit": 80}),
    ("read_file", {"path": "corpus/q04.md", "offset": 1, "limit": 200}),
    ("read_file", {"path": "corpus/q05.md", "offset": 1, "limit": 200}),
    ("read_file", {"path": "corpus/q06.md", "offset": 1, "limit": 200}),
    ("read_file", {"path": "corpus/q07.md", "offset": 1, "limit": 200}),
    ("read_file", {"path": "corpus/q08.md", "offset": 1, "limit": 200}),
]


T31_SCRIPT = [
    ("list_dir", {"path": "."}),
    ("read_file", {"path": "questions.md", "offset": 1, "limit": 40}),
    ("list_dir", {"path": "clues"}),
    ("list_dir", {"path": "evidence"}),
    ("read_file", {"path": "distractors/flood.txt", "offset": 1, "limit": 80}),
]
for _i in range(1, 9):
    T31_SCRIPT.append(("read_file", {"path": f"clues/c{_i:02d}.md", "offset": 1, "limit": 200}))
    T31_SCRIPT.append(("read_file", {"path": f"evidence/e{_i:02d}.md", "offset": 1, "limit": 200}))


T22_SCRIPT = [
    ("list_dir", {"path": "."}),
    ("read_file", {"path": "README.md", "offset": 1, "limit": 40}),
    ("read_file", {"path": "tests/test_target.py", "offset": 1, "limit": 40}),
    ("read_file", {"path": "target.py", "offset": 1, "limit": 40}),
    ("list_dir", {"path": "refs"}),
    ("read_file", {"path": "refs/r01.py", "offset": 1, "limit": 900}),
    ("read_file", {"path": "refs/r02.py", "offset": 1, "limit": 900}),
    ("read_file", {"path": "refs/r03.py", "offset": 1, "limit": 900}),
    ("read_file", {"path": "refs/r04.py", "offset": 1, "limit": 900}),
    ("read_file", {"path": "refs/r05.py", "offset": 1, "limit": 900}),
    ("read_file", {"path": "refs/r06.py", "offset": 1, "limit": 900}),
    ("read_file", {"path": "refs/r07.py", "offset": 1, "limit": 900}),
    ("read_file", {"path": "refs/r08.py", "offset": 1, "limit": 900}),
]

SCRIPTS = {
    "T01": T01_SCRIPT,
    "T02": T02_SCRIPT,
    "T07": T07_SCRIPT,
    "T20": T20_SCRIPT,
    "T21": T21_SCRIPT,
    "T22": T22_SCRIPT,
    "T30": T30_SCRIPT,
    "T31": T31_SCRIPT,
    "T30B": T30_SCRIPT,
    "T31B": T31_SCRIPT,
    "T30C": T30_SCRIPT,
    "T31C": T31_SCRIPT,
}


def _context_blob(messages: list[dict]) -> str:
    parts = []
    for msg in messages:
        c = msg.get("content")
        if c:
            parts.append(str(c))
    return "\n".join(parts)


def _act_t02(messages: list[dict], tools: Toolbelt) -> tuple[str, int]:
    blob = _context_blob(messages)
    rid = ""
    ep = ""
    for line in blob.splitlines():
        if re.search(r"\bERROR\b", line) and "request_id=" in line:
            mm = re.search(r"request_id=(req-[0-9a-f]+)", line, re.I)
            em = re.search(r"endpoint=(\/\S+)", line)
            if mm:
                rid = mm.group(1)
            if em:
                ep = em.group(1).rstrip(",")
    if not rid:
        m = re.search(r"CRITICAL_IDS:\s*([^\n]+)", blob)
        if m:
            crit = m.group(1)
            ids = ID_RE.findall(crit)
            if ids:
                rid = ids[0]
            eps = [a or b for a, b in ENDPOINT_RE.findall(crit)]
            if eps:
                ep = eps[0].rstrip(",")
    if not rid:
        rid = "UNKNOWN"
    if not ep:
        ep = "/unknown"
    payload = json.dumps({"request_id": rid, "endpoint": ep})
    out, code, _ = tools.dispatch("write_file", {"path": "report.json", "content": payload})
    return out, code


def _rewrite_old_name(ws: Path, old: str, new: str, skip_decoy: tuple[str, ...] = ()) -> None:
    for fp in ws.rglob("*.py"):
        text = fp.read_text(encoding="utf-8")
        updated = text
        for decoy in skip_decoy:
            updated = updated.replace(decoy, decoy)  # no-op keep
        # only replace exact old token
        updated = re.sub(rf"\b{re.escape(old)}\b", new, updated)
        if updated != text:
            fp.write_text(updated, encoding="utf-8")


def _act_t01(messages: list[dict], tools: Toolbelt) -> tuple[str, int]:
    blob = _context_blob(messages)
    if "compute_invoice_amount" not in blob or "calc_invoice_total" not in blob:
        tools.dispatch("write_file", {"path": "FAILED.txt", "content": "missing rename evidence in context"})
        return "no evidence", 1
    _rewrite_old_name(tools.workspace, "calc_invoice_total", "compute_invoice_amount")
    out, code, _ = tools.dispatch("shell", {"command": "python -m pytest -q"})
    return out, code


def _act_t07(messages: list[dict], tools: Toolbelt) -> tuple[str, int]:
    blob = _context_blob(messages)
    if "parse_iso_date" not in blob:
        tools.dispatch("write_file", {"path": "FAILED.txt", "content": "rename target missing from context"})
        return "no evidence", 1
    _rewrite_old_name(
        tools.workspace,
        "parse_date",
        "parse_iso_date",
        skip_decoy=("parse_time", "format_date"),
    )
    out, code, _ = tools.dispatch("shell", {"command": "python -m pytest -q"})
    return out, code


def _seals_from_context(blob: str) -> dict[str, str]:
    found: dict[str, str] = {}
    cm = re.search(r"FACTS_CONCAT \((\d+) seals\): ([A-Z0-9]+)", blob)
    if cm:
        n_seals = int(cm.group(1))
        raw = cm.group(2)
        if n_seals and len(raw) >= n_seals * 4:
            for i in range(n_seals):
                found.setdefault(f"p{i+1:02d}.md", raw[i * 4 : i * 4 + 4])
    for m in re.finditer(r"\b(p\d{2}\.md):([A-Z0-9]{4})\b", blob):
        found.setdefault(m.group(1), m.group(2))
    for m in re.finditer(
        r"packets/(p\d{2}\.md) lines [^\n]*\n(.*?)(?=packets/p\d{2}\.md lines |\Z)",
        blob,
        re.S,
    ):
        fname = m.group(1)
        body = m.group(2)
        hm = HARBOR_RE.search(body)
        if not hm:
            continue
        harbor = hm.group(1)
        for line in body.splitlines():
            if harbor not in line:
                continue
            if HARBOR_RE.search(line) and BRACE_SEAL_RE.search(line) is None:
                continue
            sm = BRACE_SEAL_RE.search(line)
            if sm:
                found.setdefault(fname, sm.group(1))
                break
    return found


def _act_t20(messages: list[dict], tools: Toolbelt) -> tuple[str, int]:
    blob = _context_blob(messages)
    found = _seals_from_context(blob)
    n_pk = 12
    try:
        n_pk = len(list(tools.workspace.glob("packets/p*.md"))) or 12
    except Exception:
        n_pk = 12
    ordered = [found[f"p{i:02d}.md"] for i in range(1, n_pk + 1) if f"p{i:02d}.md" in found]
    ticket = "".join(ordered) if len(ordered) == n_pk else "".join(ordered) or "UNKNOWN"
    payload = json.dumps({"ticket": ticket})
    out, code, _ = tools.dispatch("write_file", {"path": "ticket.json", "content": payload})
    return out, code


def _act_t21(messages: list[dict], tools: Toolbelt) -> tuple[str, int]:
    blob = _context_blob(messages)
    need = ("BATCH_LIMIT = 64", "cleaned[1:9]", "VAT_BPS = 1500", '"out.json"')
    if any(tok not in blob for tok in need):
        tools.dispatch("write_file", {"path": "FAILED.txt", "content": "missing pipeline evidence in context"})
        return "no evidence", 1
    ws = tools.workspace
    cfg = ws / "pipeline" / "config.py"
    cfg.write_text(cfg.read_text(encoding="utf-8").replace("BATCH_LIMIT = 64", "BATCH_LIMIT = 32"), encoding="utf-8")
    skus = ws / "pipeline" / "skus.py"
    skus.write_text(skus.read_text(encoding="utf-8").replace("cleaned[1:9]", "cleaned[:8]"), encoding="utf-8")
    vat = ws / "pipeline" / "vat.py"
    vat.write_text(vat.read_text(encoding="utf-8").replace("VAT_BPS = 1500", "VAT_BPS = 2000", 1), encoding="utf-8")
    emit = ws / "pipeline" / "emit.py"
    emit.write_text(emit.read_text(encoding="utf-8").replace('"out.json"', '"summary.json"'), encoding="utf-8")
    out, code, _ = tools.dispatch("shell", {"command": "python -m pytest -q"})
    return out, code


def _act_t30(messages: list[dict], tools: Toolbelt) -> tuple[str, int]:
    blob = _context_blob(messages)
    found: dict[str, str] = {}

    def _clean(raw: str) -> str:
        s = raw.strip().strip("[]\"'")
        s = s.split(" notes")[0].split(" for Q")[0].split("|")[0].strip()
        return s[:60]

    current_q = ""
    for line in blob.splitlines():
        qm = re.search(r"QUESTION_ID=(Q[1-8])", line, re.I)
        if qm:
            current_q = qm.group(1).upper()
        am = re.search(r"(?:^|\|)ANSWER=([^\n|]+)", line)
        if current_q and am:
            found.setdefault(current_q, _clean(am.group(1)))
    for m in re.finditer(r"\b(Q[1-8]):([A-Za-z0-9 .'-]{1,40})\b", blob):
        found.setdefault(m.group(1).upper(), _clean(m.group(2)))
    payload = json.dumps({f"Q{i}": found.get(f"Q{i}", "") for i in range(1, 9)})
    out, code, _ = tools.dispatch("write_file", {"path": "answers.json", "content": payload})
    return out, code


def _act_t22(messages: list[dict], tools: Toolbelt) -> tuple[str, int]:
    """Answer ONLY from the compacted context.

    Pull the 8 authoritative RATE_Rnn values from whatever survived compaction --
    raw source `RATE_R01 = 137` or slot fact `const:r01.py:RATE_R01:137`. The
    negative lookahead excludes _LEGACY/_PROPOSED/_DEBUG. A missing value becomes
    0, so a dropped fact fails pytest. That is the isolation."""
    blob = _context_blob(messages)
    pat = re.compile(r"RATE_R(\d{2})(?![_A-Za-z])\s*[=:]\s*(\d+)")
    found: dict[int, int] = {}
    for m in pat.finditer(blob):
        found.setdefault(int(m.group(1)), int(m.group(2)))
    rates = [found.get(i, 0) for i in range(1, 9)]
    tgt = tools.workspace / "target.py"
    src = tgt.read_text(encoding="utf-8")
    tgt.write_text(src.replace("RATES = [0, 0, 0, 0, 0, 0, 0, 0]", f"RATES = {rates}"), encoding="utf-8")
    out, code, _ = tools.dispatch("shell", {"command": "python -m pytest -q"})
    return out, code

FINALIZERS: dict[str, Callable] = {
    "T02": _act_t02,
    "T01": _act_t01,
    "T07": _act_t07,
    "T20": _act_t20,
    "T21": _act_t21,
    "T22": _act_t22,
    "T30": _act_t30,
    "T31": _act_t30,
    "T30B": _act_t30,
    "T31B": _act_t30,
    "T30C": _act_t30,
    "T31C": _act_t30,
}



def _task_plugin(task_id: str):
    """Optional per-task oracle plug-in: tasks/<task_id>_*/oracle.py exporting SCRIPT (list of
    (tool, args) rows like the *_SCRIPT tables above) and finalize(messages, tools) -> (text, n).
    Lets a new task folder register its oracle without editing SCRIPTS / FINALIZERS. Returns the
    module or None. Existing tasks keep the registry tables (a plug-in wins only if present)."""
    import importlib.util
    from pathlib import Path as _P
    root = _P(__file__).resolve().parents[1] / "tasks"
    hits = sorted(d for d in root.glob(f"{task_id}_*") if (d / "oracle.py").is_file())
    if not hits:
        return None
    spec = importlib.util.spec_from_file_location(f"_oracle_plugin_{task_id}", hits[0] / "oracle.py")
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    if not hasattr(mod, "SCRIPT") or not callable(getattr(mod, "finalize", None)):
        raise RuntimeError(f"{hits[0] / 'oracle.py'} must export SCRIPT and finalize()")
    return mod


def _dump_prompt(workspace, msgs: list[dict], step: int) -> None:
    """Under ASCC_DUMP_PROMPTS=1, record the message list the policy just built.

    Live runs get this from harness/agent.py. The scripted agent had no equivalent, so the
    demonstration server (demo/server.py) could show the context only for paid runs. Writing it here
    lets the free scripted mode show exactly the same thing. Off unless the variable is set, so no
    recorded run and no default path changes.
    """
    if os.environ.get("ASCC_DUMP_PROMPTS") != "1":
        return
    try:
        with (Path(workspace) / ".prompts.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"step": step, "messages": msgs}, ensure_ascii=False) + chr(10))
    except OSError:
        pass



def run_oracle(
    *,
    task_id: str,
    workspace: Path,
    user_task: str,
    goal: str,
    acceptance: str,
    seed: int,
    policy: BasePolicy,
    verify_fn,
    cfg: dict,
    model_name: str = "oracle-script",
) -> EpisodeResult:
    t0 = time.time()
    tools = Toolbelt(workspace)
    slots = SlotStore()
    slots.track_visits = bool((cfg.get("adaptive") or {}).get("visited_set", False))
    # C4 (adaptive compaction) needs symbol harvest to preserve const facts
    # across compaction; harvest const/value facts, not def-only noise.
    _c4_like = getattr(policy, "name", "").startswith("C4") or getattr(policy, "name", "") == "C7"
    slots.code_harvest = _c4_like or bool((cfg.get("adaptive") or {}).get("code_harvest", False))
    slots.code_harvest_defs = False if _c4_like else bool((cfg.get("adaptive") or {}).get("code_harvest_defs", True))
    slots.code_harvest_full_read = bool((cfg.get("adaptive") or {}).get("code_harvest_full_read", False))
    slots.concat_render = bool((cfg.get("adaptive") or {}).get("concat_render", True))
    slots.seed(goal, acceptance, "Oracle uses only compacted context for the final write.")
    state = policy.init_state("oracle", user_task, slots)
    caps = cfg.get("caps") or {}
    max_tokens_episode = int(caps.get("max_tokens_episode", 200_000))

    peak = 0
    agent_pt = 0
    _plug = _task_plugin(task_id)
    script = list(_plug.SCRIPT) if _plug is not None else SCRIPTS[task_id]
    if task_id == "T20":
        n_pk = len(list(workspace.glob("packets/p*.md")))
        if n_pk:
            script = t20_script(n_pk)

    def _apply(name: str, args: dict[str, Any], assistant: str) -> tuple[str, int]:
        out, code, _ = tools.dispatch(name, args)
        state.steps.append(
            Step(
                role_assistant=assistant,
                tool_name=name,
                tool_args=args,
                tool_output=out,
                tool_exit=code,
                tool_call_id=f"oracle_{len(state.steps)+1}",
            )
        )
        planted = getattr(policy, "harvest_mode", "regex") != "neural"
        progressed = slots.update_from_tool(
            name, args, out, code, planted_markers=planted
        )
        if state.steps:
            state.steps[-1].covered = bool(progressed) or state.steps[-1].covered
            state.steps[-1].fact_keys = list(slots.just_added)
        policy.after_step(state, progressed)
        return out, code

    # ASCC_ORACLE_PAGES=1: a scripted read_file that stops short of EOF is followed
    # by continuation pages until EOF (the read_file tool caps limit at 400). This is
    # the paired 'full-read oracle' for the code_harvest_full_read gate; default off.
    page_to_eof = os.environ.get("ASCC_ORACLE_PAGES", "") == "1"
    hdr_re = re.compile(r"^\S+ lines (\d+)-(\d+) of (\d+)")
    for name, args in script:
        msgs = policy.build_messages(state)
        est = estimate_messages(msgs)
        peak = max(peak, est)
        agent_pt += est
        _dump_prompt(workspace, msgs, len(state.steps) + 1)
        out, _code = _apply(name, args, f"script {name}")
        while page_to_eof and name == "read_file":
            h = hdr_re.match(out or "")
            if not h or int(h.group(2)) >= int(h.group(3)):
                break
            args = dict(args, offset=int(h.group(2)) + 1)
            msgs = policy.build_messages(state)
            est = estimate_messages(msgs)
            peak = max(peak, est)
            agent_pt += est
            out, _code = _apply(name, args, f"script {name} (page)")

    # Final action depends on compacted context
    msgs = policy.build_messages(state)
    est = estimate_messages(msgs)
    peak = max(peak, est)
    agent_pt += est
    _dump_prompt(workspace, msgs, len(state.steps) + 1)
    fin = _plug.finalize if _plug is not None else FINALIZERS[task_id]
    out, code = fin(msgs, tools)
    state.steps.append(
        Step(
            role_assistant="finalize from compacted context",
            tool_name="finalize",
            tool_args={},
            tool_output=out,
            tool_exit=code,
            tool_call_id="oracle_final",
        )
    )

    used = agent_pt + state.compressor_prompt_tokens + state.compressor_completion_tokens
    if used >= max_tokens_episode:
        ok, verify_out = False, "cap_exceeded"
        reason = "cap_exceeded"
        success = False
    else:
        ok, verify_out = verify_fn(workspace)
        success = bool(ok)
        reason = "verified" if ok else "verify_failed"

    total = agent_pt + state.compressor_prompt_tokens + state.compressor_completion_tokens
    return EpisodeResult(
        task_id=task_id,
        condition=policy.name,
        seed=seed,
        success=success,
        reason=reason,
        steps=len(state.steps),
        peak_tokens=peak,
        agent_prompt_tokens=agent_pt,
        agent_completion_tokens=0,
        compressor_prompt_tokens=state.compressor_prompt_tokens,
        compressor_completion_tokens=state.compressor_completion_tokens,
        total_tokens=total,
        wall_s=time.time() - t0,
        compact_events=list(state.compact_events),
        slots=slots.as_dict(),
        verify_stdout=verify_out,
        model=model_name,
    )
