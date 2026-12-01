"""Build T24_realcode: the same reference-collection task, but over REAL third-party source files.

Why this task exists. T22 and T23 are genuine Python, but we generated them: the filler between the
constants is our own repetitive helper functions. The obvious objection is that the recogniser was
tuned to text we wrote. T24 removes that: the corpus is four unmodified files from Microsoft's
released ACON repository (MIT licence, already on this machine at C:/Users/tmswa/Projects/acon),
copied byte-for-byte. Nobody on this project wrote a line of them.

What they are:
  local_python_executor.py  1,640 lines / 62 KB  - a sandboxed interpreter, dense with classes,
                            dictionaries of builtins, regexes and long docstrings
  utils.py                  1,445 lines / 70 KB  - analysis helpers, pandas code, long functions
  env.py                      392 lines / 17 KB  - an environment wrapper
  main.py                     184 lines /  7 KB  - an evaluation entry point

The task: read them and write the eight named module-level constants into target.py. The gold values
are read out of the real files at build time, so nothing is planted and nothing is invented. Several
constants sit past the first 200-line page (MAX_OPERATIONS at line 76 is early; CACHE_SCHEMA_VERSION
at 44; but the files themselves are 8 pages long), and each file holds unrelated upper-case
assignments that are NOT asked for, which is the realistic distractor: real code is full of them.

Run:  PYTHONIOENCODING=utf-8 python tasks/T24_realcode/build_t24.py
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
W = HERE / "workspace"
ACON = Path(r"C:\Users\tmswa\Projects\acon")
NL = "\n"

# (source path in the ACON repo, destination name, constants wanted from it)
SOURCES = [
    ("src/productive_agents/env/officebench/apps/python_app/local_python_executor.py",
     "src/local_python_executor.py",
     ["MAX_LENGTH_TRUNCATE_CONTENT", "DEFAULT_MAX_LEN_OUTPUT", "MAX_OPERATIONS"]),
    ("experiments/analysis_tools/utils.py", "src/analysis_utils.py",
     ["CACHE_SCHEMA_VERSION"]),
    ("src/productive_agents/env/officebench/env.py", "src/env.py",
     ["TIMEOUT_DURATION", "ACTION_EXEC"]),
    ("experiments/officebench/evaluation/main.py", "src/eval_main.py",
     ["DEFAULT_MODEL", "DEFAULT_RESULT_DIR"]),
]
CONST = re.compile(r"^([A-Z][A-Z0-9_]{3,})\s*=\s*(.+?)\s*(?:#.*)?$", re.M)


VERIFY_TEMPLATE = r'''"""Pass iff target.py holds every constant's value and src/ is unmodified."""
import ast
import re
import sys
from pathlib import Path

{gold}
SOURCES = {sources}
WHERE = {where}


def same(got, want) -> bool:
    """Compare VALUES, not source text.

    The task says copy the value. Writing "x" where the source wrote 'x' is the same string, and
    marking it wrong would fail an agent that did the job. This was a real defect: on 2026-09-22 the
    full-history run recovered all eight values and was scored 6/8 purely on quote style. Anything
    that is not a Python literal falls back to an exact text match.
    """
    if got is None:
        return False
    try:
        return ast.literal_eval(got) == ast.literal_eval(want)
    except (ValueError, SyntaxError):
        return got == want


def main() -> int:
    ws = Path(sys.argv[1])
    tgt = (ws / "target.py").read_text(encoding="utf-8")
    bad = []
    for name, want in GOLD.items():
        m = re.search(rf"^{{name}}\s*=\s*(.+?)\s*(?:#.*)?$", tgt, re.M)
        got = m.group(1).strip() if m else None
        ok = same(got, want)
        print(f"{{name}} got={{got!r}} want={{want!r}} ok={{ok}}")
        if not ok:
            bad.append(name)
    for rel in SOURCES:
        if not (ws / rel).is_file():
            print("FAIL source file removed:", rel)
            return 1
    for name, rel in WHERE.items():
        src = (ws / rel).read_text(encoding="utf-8", errors="replace")
        if not re.search(rf"^{{name}}\s*=", src, re.M):
            print("FAIL source file was modified:", rel)
            return 1
    if bad:
        print("FAIL wrong or missing:", ", ".join(bad))
        return 1
    print("PASS all eight constants match their source")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def gold_from(text: str, names: list[str], path: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in CONST.finditer(text):
        if m.group(1) in names and m.group(1) not in out:
            out[m.group(1)] = m.group(2).strip()
    missing = [n for n in names if n not in out]
    assert not missing, f"{path}: constants not found: {missing}"
    return out


def main() -> None:
    assert ACON.is_dir(), f"ACON checkout not found at {ACON}"
    if W.exists():
        shutil.rmtree(W)
    (W / "src").mkdir(parents=True)

    gold: dict[str, str] = {}
    where: dict[str, str] = {}
    manifest: list[str] = []
    for src, dst, names in SOURCES:
        text = (ACON / src).read_text(encoding="utf-8", errors="replace")
        (W / dst).write_text(text, encoding="utf-8", newline="")   # byte-for-byte, unmodified
        got = gold_from(text, names, src)
        for k, v in got.items():
            gold[k] = v
            where[k] = dst
        manifest.append(dst)
        n = len(text.splitlines())
        print(f"  copied {dst:34s} {n:>5} lines  {len(text):>7,} chars  ->  " +
              ", ".join(f"{k}={v}" for k, v in got.items()))

    names = list(gold)
    (W / "target.py").write_text(NL.join([
        '"""Fill in every constant below with the value found in the files under src/.',
        "",
        "Each value is a module-level constant in one of those files. Copy the value exactly as it",
        'appears there. Do not modify anything under src/."""',
        "",
        *[f"{n} = None" for n in names],
        "",
        "",
        "def settings():",
        "    return {" + ", ".join(f'"{n}": {n}' for n in names) + "}",
        "",
    ]), encoding="utf-8")

    (W / "README.md").write_text(NL.join([
        "# Collect the configuration constants",
        "",
        "`src/` holds four source files taken unmodified from a real open-source project.",
        "Each one defines module-level constants. `target.py` lists the eight this task needs, each",
        "set to `None`.",
        "",
        "Read the files, find each constant's definition, and edit `target.py` so every one holds the",
        "value from its source file, copied exactly. Leave everything under `src/` untouched.",
        "",
        "The files are long. Read them in pages rather than all at once.",
        "",
        "| constant | file |",
        "|---|---|",
        *[f"| `{n}` | `{where[n]}` |" for n in names],
        "",
    ]), encoding="utf-8")

    (HERE / "task.yaml").write_text(NL.join([
        "id: T24",
        "name: realcode",
        "goal: Read the four real source files under src/ and set every constant in target.py to the "
        "value defined in its source file.",
        "acceptance: target.py assigns all eight constants their exact source values and src/ is "
        "unmodified",
        "progress: target.py edited with a constant value",
        "",
    ]), encoding="utf-8")

    (HERE / "prompt.md").write_text(NL.join([
        "Collect eight configuration constants from real source code.",
        "",
        "`src/` contains four files copied unmodified from an open-source project. They are ordinary",
        "production Python: long, with classes, imports, docstrings and many upper-case assignments",
        "that this task does NOT ask for.",
        "",
        "`target.py` lists the eight constants this task needs, each currently `None`. `README.md`",
        "says which file each one lives in.",
        "",
        "Read the files, find each definition, and edit `target.py` so every constant holds the exact",
        "value from its source. Do not edit anything under `src/`.",
        "",
        "The largest file is over 1,600 lines, so read in pages.",
        "",
    ]), encoding="utf-8")

    gold_src = "GOLD = {\n" + "".join(f"    {n!r}: {v!r},\n" for n, v in gold.items()) + "}"
    (HERE / "verify.py").write_text(VERIFY_TEMPLATE.format(
        gold=gold_src, sources=json.dumps(manifest), where=json.dumps(where)), encoding="utf-8")

    hops = ROOT / "bench" / "hops" / "T24.json"
    hops.parent.mkdir(parents=True, exist_ok=True)
    hops.write_text(json.dumps({"T24": manifest}, indent=1) + NL, encoding="utf-8")

    print(f"\ngold ({len(gold)} constants, read out of the real files): ")
    for n, v in gold.items():
        print(f"  {n:28s} = {v:<28} from {where[n]}")
    print(f"hops manifest -> {hops.relative_to(ROOT).as_posix()}")


if __name__ == "__main__":
    main()
