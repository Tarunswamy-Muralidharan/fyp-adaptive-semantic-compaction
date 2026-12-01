"""The recogniser's patterns, shown as a page, read from the source file at request time.

"Where does the pattern matching come from?" has one answer: harness/slots.py. This page prints
that file's pattern block verbatim, with a plain-English column beside each one, so a reviewer can
see the actual rules rather than take a description of them on trust. Nothing here is typed by
hand; if the file changes, this page changes with it.

It also shows the placeholder answer file the task starts from, because that is the other half of
the question: the agent is given a file of blanks and has to fill them from what survived.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "harness" / "slots.py"

# name -> (what it catches, an example, does it fire on ordinary third-party code?)
PLAIN = {
    "CONST_RE": ("An upper-case setting assigned on one line. This is the one that does the work "
                 "on real code.", "MAX_OPERATIONS = 10000000", True),
    "PATH_RE": ("A file path with a known extension.", "src/env.py", True),
    "ERROR_LINE": ("A line that looks like a failure, so the agent does not forget what broke.",
                   "AssertionError / Traceback / status=500", True),
    "READ_HEADER_RE": ("The header our own read_file tool puts on every page, used to tell which "
                       "lines of a file this page was.", "env.py lines 1-200 of 393", True),
    "ID_RE": ("A request id.", "req-4f9a2b", False),
    "ENDPOINT_RE": ("An API endpoint.", "endpoint=/api/orders", False),
    "PROGRESS_RE": ("A progress line the harness writes.", "PROGRESS: wrote target.py", False),
    "HARBOR_RE": ("A marker planted in OUR OWN synthetic tasks. Does nothing on real code.",
                  "harbor: amber", False),
    "BRACE_SEAL_RE": ("A marker planted in OUR OWN synthetic tasks. Does nothing on real code.",
                      "{{A7K2}}", False),
    "PACKET_NAME_RE": ("A file-naming convention in OUR OWN synthetic tasks.", "p07.md", False),
}
DEFS_NOTE = ("There is one more, written inline in harness/slots.py rather than at the top: "
             "<code>^(?:\\d+\\|)?\\s*(?:def|class)\\s+([A-Za-z_]\\w*)</code>, which takes function "
             "and class names, at most 16 per page. It is switched OFF in the arm the demo "
             "runs (C4_consts_visited sets code_harvest_defs to False), and code_harvest itself "
             "is off by default and only ever runs on .py files.")


def pattern_lines() -> list[tuple[int, str, str]]:
    """(line number, the source line, the pattern name) for every compiled pattern in the file."""
    out = []
    for i, line in enumerate(SRC.read_text(encoding="utf-8").splitlines(), 1):
        m = re.match(r"^([A-Z][A-Z0-9_]*)\s*=\s*re\.compile", line)
        if m:
            out.append((i, line, m.group(1)))
    return out


def render(placeholder: str = "") -> bytes:
    rows = []
    for n, line, name in pattern_lines():
        what, example, real = PLAIN.get(name, ("", "", False))
        rows.append(
            f'<tr><td class="ln">{n}</td>'
            f'<td><code class="pat">{html.escape(line)}</code></td>'
            f'<td>{html.escape(what)}<div class="eg">{html.escape(example)}</div></td>'
            f'<td class="{"yes" if real else "no"}">{"yes" if real else "no"}</td></tr>')

    ph = ""
    if placeholder:
        ph = (f'<h2>The file the agent has to fill in</h2>'
              f'<p>The task starts with every answer blank. Whatever the agent can still see at the '
              f'end is what goes in here, and the checker compares it against the values read out '
              f'of the real source files at build time.</p>'
              f'<pre>{html.escape(placeholder)}</pre>')

    return (HTML.replace("{{ROWS}}", "".join(rows))
                .replace("{{FILE}}", html.escape(SRC.relative_to(ROOT).as_posix()))
                .replace("{{DEFS}}", DEFS_NOTE)
                .replace("{{PH}}", ph)).encode("utf-8")


HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>The patterns</title><style>
 body{margin:0;font:16px/1.65 "Segoe UI",system-ui,Arial,sans-serif;color:#14202b;background:#fff}
 .wrap{max-width:1100px;margin:0 auto;padding:26px 26px 80px}
 h1{font-size:26px;margin:0 0 6px}
 h2{font-size:18px;margin:34px 0 10px}
 p{margin:10px 0;max-width:820px}
 .lead{color:#5d6b78;font-size:15px}
 table{border-collapse:collapse;width:100%;margin:14px 0;font-size:14.5px}
 th{text-align:left;font-size:11.5px;text-transform:uppercase;letter-spacing:.05em;color:#5d6b78;
    padding:6px 14px 9px 0;border-bottom:1px solid #dde5ec}
 td{padding:11px 14px 11px 0;border-bottom:1px solid #eef3f7;vertical-align:top}
 td.ln{color:#a8b6c2;font-variant-numeric:tabular-nums;width:46px}
 code.pat{font:12.5px/1.5 Consolas,"Courier New",monospace;background:#f4f7fa;border:1px solid #dde5ec;
          border-radius:6px;padding:3px 7px;display:inline-block;word-break:break-all;max-width:430px}
 .eg{font:12.5px/1.5 Consolas,"Courier New",monospace;color:#177a4f;margin-top:5px}
 td.yes{color:#177a4f;font-weight:700}
 td.no{color:#8b969f;font-weight:700}
 pre{background:#0f1c26;color:#d7e6ef;padding:16px;border-radius:10px;overflow:auto;font-size:13px;
     line-height:1.6}
 .note{background:#fff6d9;border:1px solid #e6cf8a;border-radius:10px;padding:13px 16px;
       margin:18px 0;font-size:14.5px;color:#6b5312;line-height:1.65}
 .note code{background:#fff;border:1px solid #e6cf8a;border-radius:5px;padding:1px 5px;
            font-size:12.5px}
 a{color:#0f6f8f}
</style></head><body><div class="wrap">
<h1>Where the pattern matching comes from</h1>
<p class="lead">Every pattern the recogniser uses lives in one file, <b>{{FILE}}</b>. The lines
 below are printed from that file when this page loads, so they cannot drift from the code. There
 is no model involved in this step: it is plain regular expressions, which is why it costs nothing
 and why it can be checked exactly.</p>

<table>
<tr><th>line</th><th>the pattern, as written in the file</th><th>what it catches</th>
    <th>fires on ordinary third-party code?</th></tr>
{{ROWS}}
</table>

<div class="note">{{DEFS}}</div>

<div class="note"><b>Be straight about the last three.</b> <code>HARBOR_RE</code>,
 <code>BRACE_SEAL_RE</code> and <code>PACKET_NAME_RE</code> match markers we planted in our own
 synthetic test tasks. They do nothing at all on real source code. On the real-code task the work
 is done by <code>CONST_RE</code> alone: the def/class rule is switched off in that arm.</div>

{{PH}}

<p><a href="/detail">&larr; back to the working view</a> &nbsp;
   <a href="/">chat view</a></p>
</div></body></html>"""
