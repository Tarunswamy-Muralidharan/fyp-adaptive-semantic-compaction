"""A local demonstration server: watch an episode run, live, and see the compaction happen.

Start it, open the page, pick a task and a policy, press Run. The page lists the workspace files the
agent can see, then shows every step as it happens: which file was opened, how big the prompt is at
that moment, which pages are still held in full, and the notes list filling up with values copied out
of pages before those pages were deleted.

Two modes:
  scripted  - the deterministic local agent. No model, no network, costs nothing. Use this to
              rehearse, and to show the mechanism without depending on wifi.
  live      - the real model over the API. Costs roughly two to five cents per episode.

Nothing here is pre-recorded. The page reads the run's own files as the harness writes them.

One caveat for anyone tempted to cite a number from here: every demonstration run sets
ASCC_DUMP_PROMPTS=1, which writes a .prompts.jsonl into the run's workspace, and a `list_dir` then
sees that file. Token counts therefore differ from the recorded results by a few tokens. Demonstration
runs are for showing the mechanism, not for the tables.

Run:  PYTHONIOENCODING=utf-8 python demo/server.py        then open http://localhost:8800
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import compare
import patterns

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:      # server.py runs with demo/ on the path, not the root,
    sys.path.insert(0, str(ROOT))  # so harness.* and compactor.* would not import

from harness.slots import CONST_RE as SLOT_CONST_RE  # noqa: E402  (needs ROOT on the path)
from codebase import ChatError, CodebaseChats, MAX_UPLOAD  # noqa: E402

TRAJ = ROOT / "trajectories"
PORT = int(os.environ.get("ASCC_DEMO_PORT", "8800"))
PAGE = ROOT / "demo" / "live.html"
CHAT = ROOT / "demo" / "chat.html"
UPLOAD_CHAT = ROOT / "demo" / "codebase.html"
CODEBASES = CodebaseChats()
CODEBASE_ROUTE = re.compile(r"/api/codebase/([0-9a-f]{32})(/ask)?\Z")

# task id -> (folder, the name a reviewer sees, one line of detail)
TASKS = {
    "T24Q": ("T24Q_realcode_qa", "Answer 8 plain questions about REAL source code",
             "Eight questions in ordinary English - \"how many seconds before a command times "
             "out?\" - answered from four files copied unmodified from Microsoft's ACON "
             "repository. A demonstration task: same corpus and same values as T24, phrased as "
             "questions. It is not in any results table."),
    "T24": ("T24_realcode", "Collect 8 settings from REAL source code",
            "Four files copied unmodified from Microsoft's ACON repository: 3,663 lines, 156 KB. "
            "Nobody on this project wrote them."),
    "T22": ("T22_ref_chain", "Collect 8 settings from 8 reference files",
            "Eight generated Python modules, each 922 lines, with one authoritative value buried "
            "among decoys."),
    "T23": ("T23_config_drift", "Collect 16 settings, half hidden past page one",
            "Sixteen modules of 241 to 682 lines. In half of them the value sits beyond the first "
            "200-line page, so one read is not enough."),
    "T31C": ("T31C_twohop_qa_code", "Answer 8 questions, each two steps away",
             "A clue page names the evidence page that holds the answer. Every evidence page also "
             "carries decoy lines for the other questions."),
    "T30C": ("T30C_eight_obj_qa_code", "Answer 8 questions, each on its own page",
             "Eight pages, one answer each. The simplest of the question tasks."),
}
# policy id -> (the name a reviewer sees, one line of detail, how the harness runs it)
POLICIES = {
    "C4_consts_visited": ("OURS: prove the value is saved, then delete the page",
                          "Copies the exact value out, checks it survived, and only then deletes "
                          "the page text. Refuses to delete if the check fails. No model call.",
                          "arm"),
    "C0": ("Keep everything (no compaction)",
           "Never deletes anything. The prompt grows for the whole run. This is the baseline every "
           "saving is measured against.", "condition"),
    "C1_k8_obs": ("Keep only the last 8 pages",
                  "Drops anything older than the newest eight pages, with no attempt to keep what "
                  "was in them.", "arm"),
    "C3": ("Summarise the history with a model",
           "When the history gets long, a model rewrites it into a paragraph and the originals are "
           "deleted. The standard approach. NEEDS THE LIVE BUTTON: without a model it deletes the "
           "history and writes no summary at all.", "condition"),
    "C8": ("The published method (ACON), ported",
           "Their released compressor, their prompt and their settings, running here. NEEDS THE "
           "LIVE BUTTON: it has no summary to write without a model.", "condition"),
}


# What each policy actually does, as a short flow a first-time viewer can follow. The active box is
# lit as the replay moves, so "how is it compacting?" is answered on screen instead of in words.
RULES = {
    "C4_consts_visited": ["A page of a file arrives in the conversation",
                          "Copy every value on that page into the notes",
                          "Check the value really is in the notes now",
                          "ONLY THEN delete the page text"],
    "C0": ["A page of a file arrives in the conversation",
           "Keep it, word for word",
           "Nothing is ever deleted",
           "The conversation grows for the whole run"],
    "C1_k8_obs": ["A page of a file arrives in the conversation",
                  "Is it older than the newest eight pages?",
                  "If yes, delete it",
                  "Nothing is copied out first"],
    "C3": ["Pages arrive and pile up",
           "Is the conversation past the size limit?",
           "A model rewrites the whole history into one paragraph",
           "The original pages are deleted"],
    "C8": ["Pages arrive and pile up",
           "Is the history past ACON's threshold?",
           "ACON's compressor rewrites it into a history summary",
           "The original turns are deleted"],
}

# policies whose compaction is performed BY a model, so a free run is meaningless
NEEDS_MODEL = {"C2", "C3", "C8"}

STATE: dict = {"proc": None, "run_dir": None, "started": None, "mode": None,
               "task": None, "policy": None, "log": [], "done": False, "rc": None,
               "history": []}          # every finished run this session, for the comparison strip
LOCK = threading.Lock()


def task_dir(task: str) -> Path:
    return ROOT / "tasks" / TASKS[task][0]


def workspace_files(task: str) -> list[dict]:
    ws = task_dir(task) / "workspace"
    out = []
    for p in sorted(ws.rglob("*")):
        if p.is_file() and p.suffix in {".py", ".md", ".txt", ".json", ".ini"}:
            rel = p.relative_to(ws).as_posix()
            if rel.startswith(".") or "__pycache__" in rel:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            out.append({"path": rel, "lines": len(text.splitlines()), "chars": len(text),
                        "pages": max(1, -(-len(text.splitlines()) // 200))})
    return out


def task_questions(task: str) -> list[dict]:
    """The questions this task asks, if it is one that asks questions. Read from the task folder,
    which the agent never sees, so showing it on screen leaks nothing into the run."""
    p = task_dir(task) / "questions.json"
    if not p.is_file():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def file_text(task: str, rel: str) -> str:
    ws = (task_dir(task) / "workspace").resolve()
    p = (ws / rel).resolve()
    if not str(p).startswith(str(ws)) or not p.is_file():   # no escaping the workspace
        return "(not available)"
    return p.read_text(encoding="utf-8", errors="replace")[:200_000]


CONST_LINE = re.compile(r"^\s*([A-Z][A-Z0-9_]{3,})\s*=")


def file_view_html(task: str, rel: str) -> bytes:
    """A standalone, readable page for one workspace file, opened in its own tab.

    Not a plain text dump, on purpose. The demo keeps saying "a page is 200 lines", so the page
    boundaries are drawn in, and the upper-case constant assignments (what these tasks hunt for) are
    marked. A reviewer can then see for themselves that the values really are in there and really are
    spread over several pages.
    """
    text = file_text(task, rel)
    lines = text.splitlines() or [""]
    rows = []
    for i, ln in enumerate(lines, 1):
        if i > 1 and (i - 1) % 200 == 0:
            rows.append('<div class="brk"><span>page %d ends here &middot; one read_file call '
                        'returns 200 lines</span></div>' % ((i - 1) // 200))
        cls = " hit" if CONST_LINE.match(ln) else ""
        rows.append('<div class="ln%s"><i>%d</i><code>%s</code></div>'
                    % (cls, i, html.escape(ln) or "&nbsp;"))
    pages = max(1, -(-len(lines) // 200))
    head = ("%s &middot; %s lines &middot; %s characters &middot; %d page%s for the agent to read"
            % (html.escape(rel), f"{len(lines):,}", f"{len(text):,}", pages,
               "s" if pages > 1 else ""))
    doc = CSS_VIEW % {"title": html.escape(rel) + " - " + html.escape(task), "head": head,
                      "rows": "".join(rows)}
    return doc.encode("utf-8")


CSS_VIEW = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>%(title)s</title><style>
 body{margin:0;font:13px/1.55 "Segoe UI",system-ui,Arial,sans-serif;color:#10253a;background:#fff}
 header{position:sticky;top:0;background:#f4f7fa;border-bottom:1px solid #d8e3ec;padding:12px 20px}
 h1{margin:0 0 3px;font:600 15px/1.35 inherit}
 .sub{color:#5a6b7b;font-size:12px}
 .key{margin-top:7px;font-size:11.5px;color:#5a6b7b}
 .key b{background:#fff6d9;border:1px solid #e6cf8a;border-radius:3px;padding:0 5px;
        font-weight:600;color:#7a5a12}
 .body{padding:10px 0 60px}
 .ln{display:flex;font:12px/1.5 Consolas,"Courier New",monospace}
 .ln:hover{background:#f2f7fa}
 .ln i{flex:0 0 62px;text-align:right;padding-right:14px;color:#9bb0c0;font-style:normal;
       user-select:none;border-right:1px solid #e7eef3}
 .ln code{padding-left:14px;white-space:pre-wrap;word-break:break-word}
 .ln.hit{background:#fff6d9}
 .ln.hit code{font-weight:700}
 .brk{display:flex;align-items:center;gap:10px;margin:12px 20px;color:#1b6c8a;font-size:11px}
 .brk:before,.brk:after{content:"";flex:1;border-top:1px dashed #9dc3d8}
</style></head><body>
<header><h1>%(head)s</h1>
<div class="sub">Taken from the task workspace, exactly as the agent sees it.</div>
<div class="key"><b>Highlighted</b> lines are upper-case constant assignments, the kind of value
 these tasks ask the agent to carry to the end of the run.</div></header>
<div class="body">%(rows)s</div></body></html>"""


# What the recogniser looks for, in words a reviewer can read. Kept next to the patterns it
# describes (harness/slots.py) so the two cannot drift apart unnoticed.
LOOKS_FOR = [
    ("an upper-case setting", "NAME = value", "up to 40 characters, on one line"),
]
# The function/class-name rule exists (harness/slots.py) but is OFF in the arm this demo runs,
# C4_consts_visited (code_harvest_defs False, eval/knob_sweep.py). The view must match the arm.
DEMO_DEFS = False


def extract_demo(task: str, rel: str, offset: int, limit: int) -> dict:
    """Run the REAL recogniser on one real page and show every stage of it.

    This is the question people actually ask - how are the notes made? - and the answer is not
    visible anywhere else on the page. Everything here comes from the same functions the policy
    uses: harness.slots for the recogniser, compactor.extractive for the sketch and the check.
    The page is re-read and re-scanned now; the recogniser is deterministic, so this is what the
    run itself did with this page.
    """
    import re as _re
    from harness.slots import SlotStore, CONST_RE
    from compactor.extractive import invertibility_ok, sketch

    out = {"path": rel, "offset": offset, "limit": limit, "lines": [], "facts": [],
           "sketch": "", "before": 0, "after": 0, "check": None, "looks_for": LOOKS_FOR,
           "note": ""}
    text = file_text(task, rel)
    if text == "(not available)":
        out["note"] = "that file is not in this task"
        return out
    src = text.splitlines()
    lo = max(1, int(offset or 1))
    hi = min(len(src), lo + int(limit or 200) - 1)
    page = "\n".join(f"{i}|{src[i-1]}" for i in range(lo, hi + 1))

    store = SlotStore(code_harvest=True, code_harvest_defs=DEMO_DEFS)
    store._harvest_code_symbols({"path": rel}, page)
    facts = list(store.facts)

    # attribute each line to the fact it produced, so the highlight explains itself
    defs = _re.compile(r"^(?:\d+\|)?\s*(?:def|class)\s+([A-Za-z_]\w*)")
    for i in range(lo, hi + 1):
        raw = src[i - 1]
        line = f"{i}|{raw}"
        got = ""
        m = CONST_RE.match(line)
        if m:
            got = f"{m.group(1)} = {m.group(2).strip()}"
        elif DEMO_DEFS:
            d = defs.match(line)
            if d:
                got = d.group(1)
        out["lines"].append({"n": i, "text": raw, "got": got})

    sk = sketch(rel, 0, len(page), facts)
    out["facts"] = facts
    out["sketch"] = sk
    out["before"] = len(page)
    out["after"] = len(sk)
    out["check"] = invertibility_ok(sk, facts) if facts else None
    # A page is only ELIGIBLE to be freed once something was harvested from it
    # (C4Adaptive._sketch_eligible requires step.covered, and agent.py sets covered only when the
    # harvest bound a fact). So "nothing matched" does not mean "deleted anyway" - it means this
    # page can never be freed and stays raw for the whole run. Verified 2026-09-22 on
    # T24Q_C4_oracle_s0: both zero-fact pages of analysis_utils.py were still held word for word
    # in the final prompt.
    if not facts:
        out["note"] = ("nothing on this page matched, so the certificate never frees it - but it "
                       "is not kept either: once it is no longer one of the last 8 pages the model "
                       "is shown, it drops out of the prompt with no check at all")
    # a value captured as just an opening bracket is a multi-line structure the line-based
    # pattern could not read. The check will happily certify the bracket.
    out["shallow"] = [f for f in facts if f.rsplit(":", 1)[-1].strip() in ("{", "[", "(")]
    return out


def launch(task: str, policy: str, mode: str) -> None:
    kind = POLICIES[policy][2]
    backend = "llm" if mode == "live" else "oracle"
    if kind == "condition":
        cmd = [sys.executable, "-m", "eval.matrix", "--tasks", task, "--conditions", policy,
               "--backend", backend, "--seed", "0"]
    else:
        cmd = [sys.executable, "-m", "eval.knob_sweep", task, backend, policy]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", ASCC_PROMPT="v2", ASCC_TOOL_SHIM="1",
               ASCC_DUMP_PROMPTS="1", ASCC_WATCHDOG_TOKENS="300000")
    before = {p.name for p in TRAJ.glob(f"{task}_*")} if TRAJ.is_dir() else set()
    proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    with LOCK:
        STATE.update({"proc": proc, "run_dir": None, "started": time.time(), "mode": mode,
                      "task": task, "policy": policy, "log": [" ".join(cmd[1:])], "done": False,
                      "rc": None, "before": before})

    def pump() -> None:
        for line in proc.stdout:                      # keep the console output for the demo
            with LOCK:
                STATE["log"].append(line.rstrip()[:300])
                STATE["log"][:] = STATE["log"][-40:]
        proc.wait()
        with LOCK:
            STATE["done"] = True
            STATE["rc"] = proc.returncode
        record_history()

    threading.Thread(target=pump, daemon=True).start()


def find_run_dir() -> Path | None:
    with LOCK:
        if STATE["run_dir"]:
            return Path(STATE["run_dir"])
        task, before = STATE.get("task"), STATE.get("before") or set()
    if not task or not TRAJ.is_dir():
        return None
    fresh = [p for p in TRAJ.glob(f"{task}_*") if p.is_dir() and p.name not in before]
    if not fresh:
        return None
    newest = max(fresh, key=lambda p: p.stat().st_mtime)
    with LOCK:
        STATE["run_dir"] = str(newest)
    return newest


PAGE_HDR = re.compile(r"^(\S+) lines (\d+)-(\d+) of (\d+)")
# A fact is `Q1:VALUE` or `const:<file>:<NAME>:<value>`. The slots block also lists bare keys under
# critical_ids, so a looser pattern captures those too, with trailing commas, and shows every value
# twice.
FACT = re.compile(r"\b(?:Q\d+:[^\s,|]+|const:[^\s:]+:[^\s:]+:[^\s,|]+)")


def classify(m: dict, i: int) -> tuple[str, str, str]:
    """(kind, a label a non-specialist can read, the tool call if this turn made one)."""
    c = str(m.get("content") or "")
    role = m.get("role")
    if role == "system":
        return "system", "System prompt - the standing instructions, sent every single time", ""
    if role == "user" and c.lstrip().startswith("PROTECTED_SLOTS"):
        return "notes", "The notes the policy is keeping - this is what replaces deleted pages", ""
    if role == "user" and ("<HISTORY_SUMMARY>" in c or c.lstrip().startswith("RUNNING_SUMMARY")):
        return "summary", "A summary written by a model - the pages behind it are gone", ""
    if role == "user" and i <= 1:
        return "task", "THE QUESTION WE ARE ASKING", ""
    if role == "user":
        return "small", "Message to the agent", ""
    if role == "assistant":
        calls = m.get("tool_calls") or []
        if calls:
            fn = calls[0].get("function") or {}
            try:
                a = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                a = {}
            rng = (f", lines {a['offset']}-{a['offset'] + (a.get('limit') or 200) - 1}"
                   if a.get("offset") else "")
            call = f"{fn.get('name','?')}({a.get('path','')}{rng})"
            return "call", "The agent's turn: it asks for " + call, call
        return "call", "The agent's turn", ""
    if role == "tool":
        hdr = PAGE_HDR.match(c)
        if hdr:
            return "page", (f"What came back: {hdr.group(1)}, lines {hdr.group(2)}-{hdr.group(3)} "
                            f"of {hdr.group(4)}, word for word"), ""
        first = c.splitlines()[0][:60] if c.strip() else "(empty)"
        return "small", "What came back: " + first, ""
    return "small", str(role), ""


def msg_id(m: dict, i: int) -> str:
    c = str(m.get("content") or "")
    calls = json.dumps(m.get("tool_calls") or [], sort_keys=True)[:200]
    return hashlib.md5(f"{m.get('role')}|{c[:400]}|{calls}".encode()).hexdigest()[:10]


def msg_view(m: dict, i: int, limit: int = 1100) -> dict:
    kind, label, call = classify(m, i)
    c = str(m.get("content") or "")
    return {"id": msg_id(m, i), "role": m.get("role"), "kind": kind, "label": label, "call": call,
            "text": c[:limit], "cut": max(0, len(c) - limit), "chars": len(c)}


def frame_detail(idx: int) -> dict:
    """The actual conversation at one step, plus everything deleted from it so far.

    This is the literal message list sent to the model, not a drawing of it. A reviewer asking
    "what are you even asking the AI" should be able to read it here word for word.
    """
    d = find_run_dir()
    with LOCK:
        mode = STATE["mode"]
    out = {"messages": [], "gone": [], "mode": mode, "step": idx + 1}
    if not d:
        return out
    pp = d / "workspace" / ".prompts.jsonl"
    if not pp.is_file():
        return out
    rows = []
    for line in pp.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    if not rows:
        return out
    idx = max(0, min(idx, len(rows) - 1))
    cur = [msg_view(m, i) for i, m in enumerate(rows[idx]["messages"])]
    here = {m["id"] for m in cur}
    live_kinds = {m["kind"] for m in cur}
    gone, seen = [], set()
    for r in rows[:idx]:                       # anything that was in the prompt and is not now
        for i, m in enumerate(r["messages"]):
            v = msg_view(m, i, limit=220)
            # The notes block and the summary are rewritten every time they change, so an older
            # copy is not a deletion: it was replaced in place. Counting those as deletions would
            # claim the policy threw away the very thing it is keeping.
            if v["kind"] in ("notes", "summary") and v["kind"] in live_kinds:
                continue
            if v["id"] not in here and v["id"] not in seen:
                seen.add(v["id"])
                gone.append(v)
    out["messages"], out["gone"] = cur, gone
    return out


def build_context(msgs: list[dict]) -> dict:
    """One frame: everything the model was holding at the moment this prompt was sent."""
    blocks, facts, call = [], [], None
    for i, m in enumerate(msgs):
        c = str(m.get("content") or "")
        role = m.get("role")
        kind, label, _ = classify(m, i)
        if role == "user" and kind == "notes":
            facts = sorted(set(FACT.findall(c)))
        if role == "assistant":
            calls = m.get("tool_calls") or []
            if calls:
                fn = calls[0].get("function") or {}
                try:
                    args = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    args = {}
                call = {"tool": fn.get("name"), "path": str(args.get("path") or ""),
                        "offset": args.get("offset"), "limit": args.get("limit")}
        if role in ("system", "user") or (role == "assistant" and kind == "call"):
            blocks.append({"kind": kind,
                           "label": {"system": "System prompt", "notes": "Notes kept, pages deleted",
                                     "summary": "Model-written summary", "task": "The task"
                                     }.get(kind, label if role != "assistant" else
                                           (f"{call['tool']} {call['path']}".strip() if call else "turn")),
                           "chars": max(len(c), 30) if role == "assistant" else len(c)})
        elif role == "tool":
            hdr = PAGE_HDR.match(c)
            blocks.append({"kind": "page" if hdr else "small",
                           "label": (f"{hdr.group(1)}  lines {hdr.group(2)}-{hdr.group(3)}"
                                     "  held word for word") if hdr
                                    else c.split("\n")[0][:44],
                           "chars": len(c),
                           # the constants ON THIS PAGE, so a later disappearance can be told
                           # apart: freed by the certificate, or simply aged out of view
                           "consts": sorted({m.group(1) for m in SLOT_CONST_RE.finditer(c)})
                                     if hdr else []})
    # The placeholder slots read out of target.py are `NAME:None`. They are empty answers, not
    # values that survived anything, and counting them would overstate what was kept.
    facts = [f for f in facts if not f.endswith(":None")]
    return {"blocks": blocks, "facts": facts, "call": call,
            "pageset": [b["label"] for b in blocks if b["kind"] == "page"],
            "pageconsts": {b["label"]: b.get("consts", []) for b in blocks if b["kind"] == "page"},
            "pages": sum(1 for b in blocks if b["kind"] == "page"),
            "chars": sum(b["chars"] for b in blocks)}


def page_label_parts(label: str) -> tuple[str, str]:
    """`src/env.py  lines 1-200  held word for word` -> ('src/env.py', 'lines 1-200')."""
    bits = [x for x in label.split("  ") if x]
    return (bits[0] if bits else label), (bits[1] if len(bits) > 1 else "")


def pretty_fact(f: str) -> str:
    """`const:env.py:TIMEOUT_DURATION:30` -> `TIMEOUT_DURATION = 30`; `Q3:blue` -> `Q3 answered`."""
    bits = f.split(":")
    if f.startswith("const:") and len(bits) >= 4:
        return f"{bits[2]} = {':'.join(bits[3:])}"
    return f.replace(":", " = ", 1)


def narrate(frames: list[dict], steps: list[dict], policy: str = "") -> list[dict]:
    """Attach a plain sentence to every frame, from what changed since the frame before it.

    The whole reason this exists: a reviewer watching the coloured blocks move has no idea what she
    is looking at. Someone has to say, in words, that a value was copied out and only then was the
    page deleted. That is the claim of the project, and it should be legible without narration from
    whoever is presenting.
    """
    boxes = RULES.get(policy) or RULES["C0"]
    out = []
    for i, f in enumerate(frames):
        prev = (frames[i - 1] if i else
                {"facts": [], "pages": 0, "chars": 0, "blocks": [], "pageset": []})
        new = [x for x in f["facts"] if x not in set(prev["facts"])]
        gone = [x for x in prev["pageset"] if x not in set(f["pageset"])]
        dropped = len(gone)
        gone_file, gone_rng = page_label_parts(gone[0]) if gone else ("", "")
        gone_txt = (gone_file + (", " + gone_rng if gone_rng else "")) if gone else ""
        # Is the deleted page covered by something in the notes? Do not assume it from the policy
        # name: read it off the notes themselves. A fact is `const:<file>:<NAME>:<value>`, so a page
        # of that file is covered when a fact names it. This matters: a certificate policy copies
        # the value out when the page is READ and frees the page several steps later, and calling
        # that "deleted with nothing copied out" would misdescribe the method on screen.
        # Per PAGE, not per file. A page leaves the prompt in one of two ways: the certificate
        # freed it (a value bound from THAT page is in the notes), or it was never covered and
        # simply aged out of the last k=8 uncompacted steps that build_messages renders, with no
        # check at all (compactor/policies.py:755-776). Judging by file used to narrate an
        # aged-out page as "values copied, nothing lost". Verified 2026-09-24.
        notes_names = {x.split(":")[2] for x in f["facts"]
                       if x.startswith("const:") and len(x.split(":")) > 3}
        has_notes = any(b["kind"] == "notes" for b in f["blocks"])
        pc = prev.get("pageconsts", {})
        certified = [g for g in gone if any(n in notes_names for n in pc.get(g, []))]
        aged = [g for g in gone if g not in certified]

        def txt(labels):
            if not labels:
                return ""
            a, b = page_label_parts(labels[0])
            return (a + (", " + b if b else "")
                    + (f" and {len(labels) - 1} more page(s)" if len(labels) > 1 else ""))
        cert_txt, aged_txt = txt(certified), txt(aged)
        had_sum = any(b["kind"] == "summary" for b in prev["blocks"])
        has_sum = any(b["kind"] == "summary" for b in f["blocks"])
        call = f.get("call") or {}
        where = call.get("path") or ""
        off = call.get("offset")
        act = ""
        if call.get("tool") == "read_file" and where:
            act = (f"reading {where}, lines {off}-{off + (call.get('limit') or 200) - 1}"
                   if off else f"reading {where}")
        elif call.get("tool") == "list_dir":
            act = "listing the files in " + (where if where not in ("", ".") else "the task folder")
        elif call.get("tool"):
            act = f"{call['tool']} {where}".strip()

        if new and dropped:
            head = (f"Copied out {pretty_fact(new[0])}"
                    + (f" and {len(new) - 1} more" if len(new) > 1 else ""))
            if certified:
                say = head + f", checked it survived, and only then deleted {cert_txt} from the prompt."
            else:
                say = head + " into the notes."
            if aged and has_notes:
                say += (f" Separately, {aged_txt} had nothing the rule recognised and aged out of "
                        "view, with nothing kept.")
            kind = "keep"
        elif new:
            say = ("Copied out " + pretty_fact(new[0])
                   + (f" and {len(new) - 1} more" if len(new) > 1 else "")
                   + " into the notes, before anything is deleted.")
            kind = "keep"
        elif has_sum and not had_sum:
            say = ("A model rewrote the history into one summary and the original pages were "
                   "deleted. Whatever it left out is gone.")
            kind = "sum"
        elif dropped:
            if not has_notes:
                say = (f"Deleted {gone_txt}"
                       + (f" and {dropped - 1} more page(s)" if dropped > 1 else "")
                       + " from the prompt. Nothing was kept from it: those lines are simply gone.")
                kind = "drop"
            elif certified and not aged:
                say = (f"Deleted {cert_txt} from the prompt. Its values were copied into the notes "
                       "first and checked, so nothing was lost.")
                kind = "keep"
            elif aged and not certified:
                say = (f"Dropped out of view: {aged_txt}. Nothing on it matched the rule, so it was "
                       "never checked and nothing was kept - it has simply aged out of the last 8 "
                       "pages the model is shown.")
                kind = "age"
            else:
                say = (f"Deleted {cert_txt} after copying its values into the notes and checking "
                       f"them. Separately, {aged_txt} had nothing the rule recognised and aged out "
                       "of view, with nothing kept.")
                kind = "age"
        elif act:
            say = "The agent is " + act + ". Those lines now sit in the prompt."
            kind = "read"
        else:
            say = "Setting up: the task description is in the prompt, nothing has been read yet."
            kind = "read"
        # which box of the policy's own rule is active right now
        if new and dropped:
            rule_i = 3
        elif new:
            rule_i = 1
        elif has_sum and not had_sum:
            rule_i = 2
        elif dropped and has_notes and aged and not certified:
            rule_i = -1          # an age-out is not a step of the rule, so no box lights up
        elif dropped:
            rule_i = 3 if len(boxes) > 3 else 2
        else:
            rule_i = 0
        out.append(f | {"step": i + 1, "of": len(frames), "say": say, "kind": kind,
                        "act": act, "rule": boxes, "rule_i": rule_i,
                        "new_facts": [pretty_fact(x) for x in new[:4]]})
    return out


def record_history() -> None:
    """Keep every finished run on screen, because the argument is the comparison between them."""
    d = find_run_dir()
    if not d:
        return
    rp = d / "result.json"
    for _ in range(20):                       # result.json lands as the child process exits
        if rp.is_file():
            break
        time.sleep(0.2)
    if not rp.is_file():
        return
    try:
        r = json.loads(rp.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return
    with LOCK:
        task, policy, mode = STATE["task"], STATE["policy"], STATE["mode"]
        STATE["history"].append({
            "task": task, "policy": policy,
            "task_name": TASKS.get(task, ("", task, ""))[1],
            "policy_name": POLICIES.get(policy, (policy, "", ""))[0],
            "mode": mode, "ok": bool(r.get("success")), "peak": r.get("peak_tokens"),
            "total": r.get("total_tokens"), "steps": r.get("steps"),
            "when": datetime.now().strftime("%H:%M:%S")})
        STATE["history"][:] = STATE["history"][-8:]


def snapshot() -> dict:
    """What the model is holding right now, read from the run's own files as they are written."""
    d = find_run_dir()
    with LOCK:
        base = {"running": STATE["proc"] is not None and not STATE["done"],
                "done": STATE["done"], "rc": STATE["rc"], "mode": STATE["mode"],
                "task": STATE["task"], "policy": STATE["policy"],
                "history": list(STATE["history"]),
                "log": list(STATE["log"]), "run": d.name if d else None,
                "elapsed": round(time.time() - STATE["started"], 1) if STATE["started"] else 0}
    if not d:
        return base | {"steps": [], "context": None, "result": None, "frames": []}

    steps = []
    tp = d / "workspace" / ".trace.jsonl"
    if not tp.is_file():
        # Several scripted paths write no trace. The prompt dumps carry the same sequence: the last
        # dump's assistant messages hold every tool call made so far, in order.
        pp0 = d / "workspace" / ".prompts.jsonl"
        if pp0.is_file():
            rows0 = []
            for line in pp0.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    rows0.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
            # One call per dump: the LAST tool call in that dump is what the agent did at that step.
            # Reading only the final dump would under-report, because compaction removes older
            # steps from the rendered history.
            for row in rows0:
                last = None
                for m in row.get("messages", []):
                    for tc in (m.get("tool_calls") or []):
                        last = tc
                if last is None:
                    continue
                fn = last.get("function") or {}
                try:
                    a = json.loads(fn.get("arguments") or "{}")
                except json.JSONDecodeError:
                    a = {}
                steps.append({"tool": fn.get("name"), "path": str(a.get("path") or ""),
                              "offset": a.get("offset"), "exit": 0, "tokens": 0})
    if tp.is_file():
        for line in tp.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue                                   # a half-written final line
            a = r.get("args") or {}
            steps.append({"tool": r.get("tool"), "path": str(a.get("path") or a.get("pattern") or ""),
                          "offset": a.get("offset"), "exit": r.get("exit"),
                          "tokens": r.get("pt") or 0})

    context, frames = None, []
    pp = d / "workspace" / ".prompts.jsonl"
    if pp.is_file():
        rows = []
        for line in pp.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        with LOCK:
            pol = STATE["policy"] or ""
        frames = narrate([build_context(r["messages"]) for r in rows], steps, pol)
        context = frames[-1] if frames else None

    result = None
    rp = d / "result.json"
    if rp.is_file():
        try:
            r = json.loads(rp.read_text(encoding="utf-8"))
            result = {"success": r.get("success"), "reason": r.get("reason"),
                      "peak": r.get("peak_tokens"), "total": r.get("total_tokens"),
                      "steps": r.get("steps"),
                      "compressor": (r.get("compressor_prompt_tokens", 0) or 0)
                                    + (r.get("compressor_completion_tokens", 0) or 0),
                      "verify": str(r.get("verify_stdout") or "")[:1500]}
        except json.JSONDecodeError:
            pass
    if frames and result:
        # a closing frame, so the replay ends on the verdict instead of trailing off mid-read
        vline = next((x for x in str(result.get("verify") or "").splitlines()
                      if "PASS" in x or "FAIL" in x), "")
        last = frames[-1]
        frames = frames + [last | {
            "step": last["step"] + 1, "of": last["of"] + 1,
            "kind": "keep" if result.get("success") else "drop",
            "say": ("Wrote the answers out and the checker ran: "
                    + (vline or str(result.get("reason") or "")).strip()
                    + f". Biggest prompt in the whole run: {result.get('peak') or 0:,} tokens."),
            "act": "verify"}]
        for fr in frames:
            fr["of"] = len(frames)
    return base | {"steps": steps, "context": context, "result": result, "frames": frames}


class Handler(BaseHTTPRequestHandler):
    def _send(self, obj, code=200, ctype="application/json"):
        body = obj if isinstance(obj, bytes) else json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):                      # keep the console clean during a demo
        return

    def _body(self, limit: int) -> bytes:
        size = int(self.headers.get("Content-Length", "0"))
        if size < 1:
            raise ChatError("The request is empty.")
        if size > limit:
            raise ChatError(f"The request is too large (limit {limit // 1024} KiB).", 413)
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ChatError("The request ended before the upload finished.")
        return raw

    def _codebase_api(self, path: str, method: str):
        try:
            host = self.headers.get("Host", "").casefold()
            origin = self.headers.get("Origin")
            if not re.fullmatch(r"(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?", host) or (
                origin is not None and origin.casefold() != f"http://{host}"
            ):
                raise ChatError("Open the upload page on this computer's localhost address.", 403)
            if path == "/api/codebase" and method == "POST":
                upload = CODEBASES.upload(self.headers.get("Content-Type", ""), self._body(MAX_UPLOAD))
                return self._send(upload, 201)
            route = CODEBASE_ROUTE.fullmatch(path)
            if route:
                ident, ask = route.groups()
                if ask and method == "POST":
                    body = json.loads(self._body(32 * 1024))
                    if not isinstance(body, dict):
                        raise ChatError("Enter a question.")
                    return self._send(CODEBASES.ask(ident, body.get("question"),
                                                   use_jev=body.get("use_jev") is True,
                                                   review_jev=body.get("review_jev") is not False), 202)
                if not ask and method == "GET":
                    return self._send(CODEBASES.status(ident))
                if not ask and method == "DELETE":
                    CODEBASES.remove(ident)
                    return self._send({"ok": True})
            raise ChatError("Unknown codebase endpoint.", 404)
        except ChatError as exc:
            return self._send({"error": str(exc)}, exc.status)
        except (ValueError, UnicodeDecodeError):
            return self._send({"error": "Invalid request."}, 400)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path in ("/", "/codebase"):
            return self._send(UPLOAD_CHAT.read_bytes(), ctype="text/html; charset=utf-8")
        if u.path.startswith("/api/codebase"):
            return self._codebase_api(u.path, "GET")
        if u.path in ("/index.html", "/chat"):
            return self._send(CHAT.read_bytes(), ctype="text/html; charset=utf-8")
        if u.path == "/detail":                          # the instrumented view, for questions
            return self._send(PAGE.read_bytes(), ctype="text/html; charset=utf-8")
        if u.path == "/api/prompt":
            t = q.get("task", ["T24Q"])[0]
            f = task_dir(t) / "prompt.md" if t in TASKS else None
            return self._send({"text": f.read_text(encoding="utf-8") if f and f.is_file() else ""})
        if u.path == "/api/meta":
            return self._send({
                "tasks": [{"id": k, "folder": v[0], "name": v[1], "about": v[2]}
                          for k, v in TASKS.items()],
                "policies": [{"id": k, "name": v[0], "about": v[1], "kind": v[2],
                              "needs_model": k in NEEDS_MODEL}
                             for k, v in POLICIES.items()],
                "now": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
            })
        if u.path == "/api/files":
            t = q.get("task", ["T22"])[0]
            if t not in TASKS:
                return self._send({"error": "unknown task"}, 404)
            return self._send({"files": workspace_files(t)})
        if u.path == "/patterns":                  # the recogniser's rules, from the source file
            t = q.get("task", ["T24Q"])[0]
            ph = file_text(t, "answers.json") if t in TASKS else ""
            if ph == "(not available)":
                ph = file_text(t, "target.py") if t in TASKS else ""
            return self._send(patterns.render("" if ph == "(not available)" else ph),
                              ctype="text/html; charset=utf-8")
        if u.path == "/acon":                      # the recorded head-to-head, read from disk
            return self._send(compare.render(), ctype="text/html; charset=utf-8")
        if u.path == "/api/extract":
            t = q.get("task", ["T24Q"])[0]
            if t not in TASKS:
                return self._send({"error": "unknown task"}, 404)
            try:
                off = int(q.get("offset", ["1"])[0]); lim = int(q.get("limit", ["200"])[0])
            except ValueError:
                off, lim = 1, 200
            return self._send(extract_demo(t, q.get("path", [""])[0], off, lim))
        if u.path == "/api/questions":
            t = q.get("task", ["T24Q"])[0]
            return self._send({"questions": task_questions(t) if t in TASKS else []})
        if u.path == "/api/file":
            t = q.get("task", ["T22"])[0]
            return self._send({"text": file_text(t, q.get("path", [""])[0]) if t in TASKS else "(not available)"})
        if u.path == "/view":                       # one file, readable, in its own tab
            task = q.get("task", ["T22"])[0]
            if task not in TASKS:
                return self._send({"error": "unknown task"}, 404)
            return self._send(file_view_html(task, q.get("path", [""])[0]),
                              ctype="text/html; charset=utf-8")
        if u.path == "/api/status":
            return self._send(snapshot())
        if u.path == "/api/frame":
            try:
                i = int(q.get("i", ["0"])[0])
            except ValueError:
                i = 0
            return self._send(frame_detail(i))
        if u.path == "/api/clear":
            with LOCK:
                STATE["history"].clear()
            return self._send({"ok": True})
        return self._send({"error": "not found"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        if u.path.startswith("/api/codebase"):
            return self._codebase_api(u.path, "POST")
        if u.path != "/api/start":
            return self._send({"error": "not found"}, 404)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 <= n <= 64 * 1024:
                raise ValueError("bad length")
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("bad body")
        except (ValueError, UnicodeDecodeError):
            return self._send({"error": "Invalid request."}, 400)
        task, policy = body.get("task", "T22"), body.get("policy", "C4_consts_visited")
        mode = "live" if body.get("mode") == "live" else "scripted"
        if task not in TASKS or policy not in POLICIES:
            return self._send({"error": "unknown task or policy"}, 400)
        if policy in NEEDS_MODEL and mode != "live":
            # eval/matrix.py only builds an LLMSummariser when backend == "llm". Run these free
            # and they delete history while writing no summary at all: measured 2026-09-22 on
            # T24Q/C3, 15 compactions and 0 compressor tokens, peak 19,786 and a fail. That
            # number understates what a summariser costs and overstates how badly it does, in
            # our favour on both counts. Refuse it rather than show it.
            return self._send({"error":
                               f"{POLICIES[policy][0]} needs a model to write its summary. "
                               "With the free runner it would delete the history and write "
                               "nothing, which produces a made-up number that flatters us. "
                               "Use Run live, or see the recorded numbers on the "
                               "Compare with ACON page."}, 400)
        with LOCK:
            busy = STATE["proc"] is not None and not STATE["done"]
        if busy:
            return self._send({"error": "a run is already in progress"}, 409)
        launch(task, policy, mode)
        return self._send({"ok": True, "task": task, "policy": policy, "mode": mode})

    def do_DELETE(self):
        return self._codebase_api(urlparse(self.path).path, "DELETE")


if __name__ == "__main__":
    print(f"demonstration server on http://localhost:{PORT}")
    print("  scripted mode costs nothing; live mode spends about 2-5 cents per episode")
    print("  Ctrl-C to stop")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
