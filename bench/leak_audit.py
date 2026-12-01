"""Leak audit for a task folder, generalised from eval/build_clean_variants.py::audit().

For every task folder: load GOLD (regex the GOLD dict/list out of verify.py, else task.yaml,
else gold.txt for the T20 ticket) and report every line in the workspace that contains a gold
value outside that value's OWN line:
  - QA tasks (T30*/T31*, ANSWER= evidence):  the line `ANSWER=<value>`
  - T22 (refs):                               the line `RATE_Rnn = <value>` for its own key
  - T20 (packets):                            a `{{<seal>}}` token in packets/pNN.md for seal NN;
                                              the 48-char ticket has no own line at all
Matching is token-bounded (no alphanumeric on either side), so `137` does not match `1370`,
and case-sensitive like verify.py's EM after normalisation would be case-insensitive: we use
case-insensitive matching to be conservative (a leak in any case is a leak).

Guessability flags per gold value (heuristic). HARD flags count towards `n_guessable`:
  year          four digits in 1000..2100
  proper_noun   in a small list of common encyclopaedic answers (capitals, famous people, ...)
SOFT flags are reported beside them (`n_soft_flags`) and do not fail anything:
  alphabetic    letters and spaces only (a dictionary word or name, not a code)
  short_number  an integer with <= 3 digits

Usage:
  python -m bench.leak_audit                 # all tasks/T*
  python -m bench.leak_audit tasks/T31_twohop_qa tasks/T31C_twohop_qa_code [--out path]
  -> prints a summary and writes analysis/leak_audit_<stamp>.json

Expected on the recorded tasks (claim sheet 2026-09-15 15:10Z): T30/T31 FAIL, T30B/T31B/T30C/T31C PASS.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

TEXT_SUFFIXES = {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".csv", ".cfg", ".ini", ".toml", ".rst", ""}
SKIP_DIRS = {"__pycache__", ".git", ".pytest_cache", "node_modules"}

COMMON_PROPER_NOUNS = {
    # capitals / cities
    "canberra", "sydney", "london", "paris", "berlin", "rome", "madrid", "tokyo", "beijing", "moscow",
    "washington", "ottawa", "wellington", "delhi", "new delhi", "cairo", "athens", "vienna", "dublin",
    "lisbon", "oslo", "stockholm", "helsinki", "copenhagen", "brasilia", "buenos aires", "mexico city",
    # people
    "mary shelley", "alexander fleming", "picasso", "pablo picasso", "einstein", "albert einstein",
    "newton", "isaac newton", "darwin", "charles darwin", "shakespeare", "william shakespeare",
    "bram stoker", "louis pasteur", "salvador dali", "marie curie", "galileo", "leonardo da vinci",
    "mozart", "beethoven", "napoleon", "lincoln", "abraham lincoln", "churchill", "gandhi",
    # rivers / geography
    "amazon", "nile", "orinoco", "mississippi", "danube", "thames", "everest", "sahara", "pacific",
    "atlantic", "australia", "africa", "europe", "asia", "antarctica",
    # elements / materials / colours
    "gold", "silver", "iron", "copper", "oxygen", "hydrogen", "carbon", "helium", "red", "blue", "green",
}


def _bounded(value: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])", re.IGNORECASE)


def gold_from_verify(text: str) -> dict[str, str] | None:
    """Regex the `GOLD = {...}` or `GOLD = [...]` literal out of verify.py source."""
    m = re.search(r"^GOLD\s*=\s*(\{.*?\}|\[.*?\])", text, re.S | re.M)
    if not m:
        return None
    try:
        lit = ast.literal_eval(m.group(1))
    except (ValueError, SyntaxError):
        return None
    if isinstance(lit, dict):
        return {str(k): str(v) for k, v in lit.items()}
    if isinstance(lit, list):
        return {f"R{i:02d}": str(v) for i, v in enumerate(lit, 1)}
    return None


def gold_from_task_yaml(text: str) -> dict[str, str] | None:
    try:
        import yaml
    except ImportError:
        return None
    try:
        data = yaml.safe_load(text) or {}
    except Exception:  # noqa: BLE001
        return None
    g = data.get("gold") if isinstance(data, dict) else None
    if isinstance(g, dict):
        return {str(k): str(v) for k, v in g.items()}
    if isinstance(g, list):
        return {f"G{i:02d}": str(v) for i, v in enumerate(g, 1)}
    if isinstance(g, (str, int)):
        return {"gold": str(g)}
    return None


def gold_from_ticket(text: str, seal_len: int = 4) -> dict[str, str]:
    ticket = text.strip().upper()
    out = {"ticket": ticket}
    if ticket and len(ticket) % seal_len == 0:
        for i in range(len(ticket) // seal_len):
            out[f"S{i + 1:02d}"] = ticket[i * seal_len:(i + 1) * seal_len]
    return out


def load_gold(task_dir: Path) -> tuple[dict[str, str], str]:
    """(gold map, source) with source in {verify.py, task.yaml, gold.txt, none}."""
    task_dir = Path(task_dir)
    vp = task_dir / "verify.py"
    if vp.is_file():
        g = gold_from_verify(vp.read_text(encoding="utf-8", errors="replace"))
        if g:
            return g, "verify.py"
    ty = task_dir / "task.yaml"
    if ty.is_file():
        g = gold_from_task_yaml(ty.read_text(encoding="utf-8", errors="replace"))
        if g:
            return g, "task.yaml"
    gt = task_dir / "gold.txt"
    if gt.is_file():
        g = gold_from_ticket(gt.read_text(encoding="utf-8", errors="replace"))
        if g.get("ticket"):
            return g, "gold.txt"
    return {}, "none"


def is_own_line(line: str, key: str, value: str, rel_path: str) -> bool:
    """The one place a gold value is allowed to appear."""
    s = line.strip()
    if s.lower() == f"answer={value}".lower():
        return True
    if re.match(r"^R\d\d$", key):
        if re.match(r"^RATE_" + re.escape(key) + r"\s*=\s*" + re.escape(value) + r"\s*(#.*)?$", s):
            return True
    m = re.match(r"^S(\d\d)$", key)
    if m:
        own_file = f"packets/p{m.group(1)}.md"
        if rel_path.replace("\\", "/") == own_file and ("{{" + value + "}}") in s:
            return True
    return False


HARD_FLAGS = {"year", "proper_noun"}


def guessability(value: str) -> list[str]:
    v = (value or "").strip()
    flags: list[str] = []
    if re.fullmatch(r"\d{4}", v) and 1000 <= int(v) <= 2100:
        flags.append("year")
    if v.lower() in COMMON_PROPER_NOUNS:
        flags.append("proper_noun")
    if re.fullmatch(r"[A-Za-z]+(?: [A-Za-z]+)*", v):
        flags.append("alphabetic")
    if re.fullmatch(r"\d{1,3}", v):
        flags.append("short_number")
    return flags


def iter_text_files(ws: Path):
    for f in sorted(ws.rglob("*")):
        if not f.is_file():
            continue
        if any(part in SKIP_DIRS for part in f.relative_to(ws).parts):
            continue
        if f.suffix.lower() not in TEXT_SUFFIXES:
            continue
        yield f


def audit_workspace(ws: Path, gold: dict[str, str]) -> list[dict[str, Any]]:
    """Every (file, line) carrying a gold value outside its own line."""
    leaks: list[dict[str, Any]] = []
    pats = {k: _bounded(v) for k, v in gold.items() if v}
    for f in iter_text_files(ws):
        rel = f.relative_to(ws).as_posix()
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for no, ln in enumerate(lines, 1):
            for k, pat in pats.items():
                if pat.search(ln) and not is_own_line(ln, k, gold[k], rel):
                    leaks.append({"file": rel, "line_no": no, "key": k, "value": gold[k], "line": ln[:160]})
    return leaks


def audit_task(task_dir: Path) -> dict[str, Any]:
    task_dir = Path(task_dir)
    gold, src = load_gold(task_dir)
    ws = task_dir / "workspace"
    row: dict[str, Any] = {
        "task_dir": task_dir.name,
        "task_id": task_dir.name.split("_", 1)[0],
        "gold_source": src,
        "gold": gold,
        "guessable": {k: guessability(v) for k, v in gold.items()},
    }
    if not gold:
        row.update({"status": "no_gold", "leaks": [], "n_leak_lines": 0, "pass": None})
        return row
    if not ws.is_dir():
        row.update({"status": "no_workspace", "leaks": [], "n_leak_lines": 0, "pass": None})
        return row
    leaks = audit_workspace(ws, gold)
    own_lines = {k: 0 for k in gold}
    for f in iter_text_files(ws):
        rel = f.relative_to(ws).as_posix()
        for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
            for k, v in gold.items():
                if v and is_own_line(ln, k, v, rel):
                    own_lines[k] += 1
    row.update({
        "status": "ok",
        "leaks": leaks,
        "n_leak_lines": len(leaks),
        "leaks_by_key": {k: sum(1 for l in leaks if l["key"] == k) for k in gold},
        "own_lines_by_key": own_lines,
        "n_guessable": sum(1 for f in row["guessable"].values() if HARD_FLAGS & set(f)),
        "n_soft_flags": sum(1 for f in row["guessable"].values() if f and not (HARD_FLAGS & set(f))),
        "pass": len(leaks) == 0,
    })
    return row


def format_summary(rows: list[dict]) -> str:
    out = []
    for r in rows:
        if r["status"] != "ok":
            out.append(f"{r['task_dir']:<28} {r['status']}")
            continue
        verdict = "PASS" if r["pass"] else "FAIL"
        out.append(f"{r['task_dir']:<28} {verdict} leak_lines={r['n_leak_lines']:<4} guessable={r['n_guessable']}/{len(r['gold'])} "
                   f"soft={r['n_soft_flags']} gold_from={r['gold_source']}")
        for l in r["leaks"][:5]:
            out.append(f"    LEAK {l['file']}:{l['line_no']} [{l['key']}={l['value']}] {l['line'][:80]}")
        if len(r["leaks"]) > 5:
            out.append(f"    ... {len(r['leaks']) - 5} more")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tasks", nargs="*", help="task folders (default: tasks/T*)")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    dirs = [Path(t) for t in args.tasks] if args.tasks else sorted(p for p in (ROOT / "tasks").glob("T*") if p.is_dir())
    rows = [audit_task(d) for d in dirs]
    print(format_summary(rows))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    outp = args.out or (ROOT / "analysis" / f"leak_audit_{stamp}.json")
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps({"stamp": stamp, "rows": rows}, indent=1), encoding="utf-8")
    print("wrote", outp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
