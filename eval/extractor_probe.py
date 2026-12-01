"""How much of the recogniser gap does a model-free parser close? Measured on the real corpus.

Written 2026-09-24 while assessing TypeSafe's Jev for the shredder. The question a model-based
extractor has to answer first is not "is it better than the regex" but "is it better than the free,
deterministic alternative". This measures that alternative.

Three extractors over the four unmodified Microsoft files in tasks/T24_realcode/workspace/src:

  regex      harness.slots.CONST_RE, exactly as the shredder uses it today
  file_ast   Python's parser over the WHOLE file - the ground truth for what the constants are
  page_stmt  the parser over single 200-line PAGES, one statement at a time: from each column-0
             `NAME [: annotation] =` line, grow the snippet one line at a time until ast.parse
             accepts it. The parser, not bracket counting, decides where the statement ends, so
             brackets inside strings or comments cannot fool it. A statement still unfinished at
             the page edge is reported as cut, never guessed.

The shredder only ever sees pages, so page_stmt is the one that could actually replace the regex.
file_ast is not a candidate: parsing the whole file would put content the agent has not read yet
into the notes, which is the same class of leak as the T30/T31 task leak.

CAVEAT, stated where the numbers are: the regex was frozen on 2026-09-15, before this corpus
existed, so for the regex this corpus is held out. page_stmt was written on 2026-09-24 AFTER seeing
these files. For page_stmt this is an existence proof on one corpus, not a held-out result.

Run:  PYTHONIOENCODING=utf-8 python eval/extractor_probe.py
Out:  analysis/extractor_probe_<UTC stamp>.json
"""

from __future__ import annotations

import ast
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.slots import CONST_RE  # noqa: E402

SRC = ROOT / "tasks" / "T24_realcode" / "workspace" / "src"
PAGE = 200
HEAD = re.compile(r"^([A-Z_][A-Z0-9_]{2,})\s*(?::[^=]+)?=")


def norm(s: str | None) -> str:
    return " ".join((s or "").split())


def is_const(name: str) -> bool:
    return name.isupper() and len(name) >= 3


def file_ast(text: str) -> dict[str, str]:
    """Module-level upper-case constants and their whole value source. Ground truth."""
    out = {}
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
            names = [node.target.id]
        else:
            continue
        for n in names:
            if is_const(n):
                out[n] = ast.get_source_segment(text, node.value) or ""
    return out


def regex(text: str) -> dict[str, str]:
    numbered = "\n".join(f"{i}|{l}" for i, l in enumerate(text.splitlines(), 1))
    out = {}
    for m in CONST_RE.finditer(numbered):
        out.setdefault(m.group(1), m.group(2).strip())
    return out


def page_stmt(lines: list[str]) -> dict[str, tuple[str, str | None]]:
    """(status, value) per constant whose statement STARTS on this page."""
    out: dict[str, tuple[str, str | None]] = {}
    i = 0
    while i < len(lines):
        m = HEAD.match(lines[i])
        if not m or not is_const(m.group(1)):
            i += 1
            continue
        name, done = m.group(1), False
        for j in range(i + 1, len(lines) + 1):
            snippet = "\n".join(lines[i:j])
            try:
                node = ast.parse(snippet).body[0]
            except SyntaxError:
                continue                      # not finished yet: take one more line
            value = getattr(node, "value", None)
            out[name] = ("whole", ast.get_source_segment(snippet, value) if value else None)
            i, done = j, True
            break
        if not done:
            out[name] = ("cut_by_page_edge", None)
            i += 1
    return out


def measure(files: list[Path]) -> tuple[list[dict], int, int]:
    """One row per ground-truth constant, plus pages read and pages that parse on their own.
    Shared with eval/extractor_heldout.py, so the held-out test measures exactly as this probe."""
    rows = []
    pages_total = pages_parse_alone = 0
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        truth = file_ast(text)
        rx = regex(text)
        ps: dict[str, tuple[str, str | None]] = {}
        for off in range(0, len(lines), PAGE):
            page = lines[off:off + PAGE]
            pages_total += 1
            try:
                ast.parse("\n".join(page))
                pages_parse_alone += 1
            except SyntaxError:
                pass
            for k, v in page_stmt(page).items():
                ps.setdefault(k, v)
        for name, want in truth.items():
            r = rx.get(name)
            p_status, p_val = ps.get(name, ("missed", None))
            rows.append({
                "file": f.name, "name": name,
                "multiline": "\n" in want, "value_chars": len(want),
                "regex": ("missed" if r is None else
                          "whole" if norm(r) == norm(want) else "partial"),
                "regex_value": r,
                "page_stmt": (p_status if p_status != "whole" or norm(p_val) == norm(want)
                              else "wrong"),
            })
    return rows, pages_total, pages_parse_alone


def summarise(rows: list[dict], pages_total: int, pages_parse_alone: int) -> dict:
    def count(col, val):
        return sum(1 for r in rows if r[col] == val)

    return {
        "constants": len(rows),
        "multiline": sum(1 for r in rows if r["multiline"]),
        "regex_whole": count("regex", "whole"),
        "regex_partial": count("regex", "partial"),
        "regex_missed": count("regex", "missed"),
        "page_stmt_whole": count("page_stmt", "whole"),
        "page_stmt_cut_by_page_edge": count("page_stmt", "cut_by_page_edge"),
        "page_stmt_missed": count("page_stmt", "missed"),
        "page_stmt_wrong": count("page_stmt", "wrong"),
        "pages": pages_total,
        "pages_that_parse_on_their_own": pages_parse_alone,
    }


def main() -> None:
    files = sorted(SRC.glob("*.py"))
    rows, pages_total, pages_parse_alone = measure(files)
    summary = summarise(rows, pages_total, pages_parse_alone)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "analysis" / f"extractor_probe_{stamp}.json"
    out.write_text(json.dumps({
        "written": stamp,
        "corpus": [f.relative_to(ROOT).as_posix() for f in files],
        "caveat": ("regex frozen 2026-09-15, before this corpus existed (held out for the regex). "
                   "page_stmt written 2026-09-24 after seeing these files (NOT held out)."),
        "summary": summary, "rows": rows}, indent=1) + "\n", encoding="utf-8")

    s = summary
    print(f"constants (whole-file parse)          {s['constants']}  ({s['multiline']} span lines)")
    print(f"regex      whole / partial / missed   {s['regex_whole']} / {s['regex_partial']} / {s['regex_missed']}")
    print(f"page_stmt  whole / cut / missed / wrong {s['page_stmt_whole']} / {s['page_stmt_cut_by_page_edge']}"
          f" / {s['page_stmt_missed']} / {s['page_stmt_wrong']}")
    print(f"pages that parse on their own         {s['pages_that_parse_on_their_own']} of {s['pages']}")
    print("wrote", out.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
