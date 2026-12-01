"""Build T22 ref_chain end-to-end: generator, task files, verify, oracle registration.

Direction C task. Eight READ-ONLY reference modules, each holding one authoritative
RATE_Rnn constant among decoy variants, then ONE small edit to target.py. The refs are
neither edit-targets (so not pinned) nor the newest observation (read before the edit),
so the coverage gate can free them ONLY by recognising ordinary `CONSTANT = value`
lines -- structure present in any coding trace. Zero planted markers.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

NL = "\n"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
W = HERE / "workspace"
GOLD = [137, 241, 359, 463, 577, 683, 797, 911]
DECOY = [999, 123, 500, 42, 777, 88, 314, 271]


def helper(i: int, k: int) -> list[str]:
    return [
        f"def _scale_{i:02d}_{k}(x, factor=1.0):",
        f'    """Legacy scaling helper {k} for region {i:02d}. Not used by target."""',
        "    acc = 0",
        "    for step in range(int(factor * 4) + 1):",
        f"        acc += (x * step) % (7 + {k})",
        f"    return acc // (1 + {k})",
        "",
    ]


def ref(i: int) -> str:
    L = [f'"""Reference module r{i:02d}: regional rate tables and legacy helpers."""', "", "import math", ""]
    L += [f"_RATE_R{i:02d}_DEBUG = 0  # debug stub, ignore", ""]
    for k in range(12):
        L += helper(i, k)
    L += [f"RATE_R{i:02d}_LEGACY = {DECOY[i - 1]}  # superseded 2024, do not use", ""]
    for k in range(12, 24):
        L += helper(i, k)
    L += [f"RATE_R{i:02d} = {GOLD[i - 1]}", ""]  # authoritative, buried ~line 100
    for k in range(24, 36):
        L += helper(i, k)
    L += [f"RATE_R{i:02d}_PROPOSED = {DECOY[i % 8]}  # under review, not authoritative", ""]
    for k in range(36, 130):
        L += helper(i, k)
    return NL.join(L) + NL


def write_workspace() -> None:
    (W / "refs").mkdir(parents=True, exist_ok=True)
    (W / "tests").mkdir(exist_ok=True)
    for i in range(1, 9):
        (W / "refs" / f"r{i:02d}.py").write_text(ref(i), encoding="utf-8")
    (W / "refs" / "__init__.py").write_text("", encoding="utf-8")
    (W / "target.py").write_text(NL.join([
        '"""Target: RATES must list the authoritative RATE_Rnn from refs/r01..r08, in order."""',
        "RATES = [0, 0, 0, 0, 0, 0, 0, 0]",
        "",
        "",
        "def compute():",
        "    return sum(RATES)",
        "",
    ]), encoding="utf-8")
    (W / "tests" / "test_target.py").write_text(NL.join([
        "from target import RATES, compute",
        "",
        "",
        "import hashlib",
        "",
        "",
        "def test_rates_exact():",
        "    # opaque: the expected list must NOT appear in this file (it is the answer)",
        f"    assert len(RATES) == 8",
        f"    assert hashlib.sha256(repr(RATES).encode()).hexdigest() == {hashlib.sha256(repr(GOLD).encode()).hexdigest()!r}",
        "",
        "",
        "def test_sum():",
        f"    assert compute() == {sum(GOLD)}",
        "",
    ]), encoding="utf-8")
    (W / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (W / "pytest.ini").write_text("[pytest]" + NL + "pythonpath = ." + NL, encoding="utf-8")
    (W / "README.md").write_text(NL.join([
        "# ref_chain",
        "`target.py` has a placeholder `RATES` list.",
        "Each `refs/rNN.py` defines the authoritative `RATE_RNN` constant (plus superseded",
        "`_LEGACY` / `_PROPOSED` / `_DEBUG` variants that must NOT be used).",
        "Set `RATES` to the eight authoritative values in order r01..r08, then run pytest.",
        "Do not edit refs/ or tests/.",
        "",
    ]), encoding="utf-8")


def write_task_files() -> None:
    (HERE / "task.yaml").write_text(NL.join([
        "id: T22",
        "name: ref_chain",
        "goal: Set RATES in target.py to the eight authoritative RATE_Rnn constants from refs/r01..r08 in order so pytest is green.",
        "acceptance: python -m pytest -q exits 0 and target.py contains the correct RATES list",
        "progress: a refs file is read or target.py is edited",
        "",
    ]), encoding="utf-8")
    (HERE / "prompt.md").write_text(NL.join([
        "`target.py` has a placeholder `RATES` list of eight zeros.",
        "",
        "Read `README.md` and `tests/test_target.py`. Each `refs/rNN.py` defines the authoritative",
        "`RATE_RNN` constant. The same files also contain `_LEGACY`, `_PROPOSED` and `_DEBUG`",
        "variants that are NOT authoritative and must not be used.",
        "",
        "Read all eight refs, then edit `target.py` so `RATES` lists the eight authoritative values",
        "in order r01..r08. Run `python -m pytest -q`. When it is green, call finish.",
        "",
        "Rules: do not edit `refs/` or `tests/`.",
        "",
    ]), encoding="utf-8")
    (HERE / "verify.py").write_text(NL.join([
        "import subprocess",
        "import sys",
        "from pathlib import Path",
        "",
        f"GOLD = {GOLD}",
        "",
        "",
        "def main() -> int:",
        "    ws = Path(sys.argv[1])",
        "    tgt = (ws / 'target.py').read_text(encoding='utf-8')",
        "    if f'RATES = {GOLD}' not in tgt:",
        "        print('FAIL target.py RATES is not the authoritative list')",
        "        return 1",
        "    for i in range(1, 9):",
        "        src = (ws / 'refs' / ('r%02d.py' % i)).read_text(encoding='utf-8')",
        "        if 'RATE_R%02d = %d' % (i, GOLD[i - 1]) not in src:",
        "            print('FAIL refs were modified')",
        "            return 1",
        "    p = subprocess.run([sys.executable, '-m', 'pytest', '-q'], cwd=str(ws),",
        "                       capture_output=True, text=True, timeout=60)",
        "    print(p.stdout[-400:])",
        "    return 0 if p.returncode == 0 else 1",
        "",
        "",
        "if __name__ == '__main__':",
        "    sys.exit(main())",
        "",
    ]), encoding="utf-8")


def register_oracle() -> None:
    o = ROOT / "eval" / "oracle_agent.py"
    s = o.read_text(encoding="utf-8")
    if "T22_SCRIPT" in s:
        print("oracle: T22 already registered")
        return
    script_lines = [
        "T22_SCRIPT = [",
        '    ("list_dir", {"path": "."}),',
        '    ("read_file", {"path": "README.md", "offset": 1, "limit": 40}),',
        '    ("read_file", {"path": "tests/test_target.py", "offset": 1, "limit": 40}),',
        '    ("read_file", {"path": "target.py", "offset": 1, "limit": 40}),',
        '    ("list_dir", {"path": "refs"}),',
    ]
    for i in range(1, 9):
        script_lines.append(f'    ("read_file", {{"path": "refs/r{i:02d}.py", "offset": 1, "limit": 900}}),')
    script_lines += ["]", "", ""]
    s = s.replace("SCRIPTS = {", NL.join(script_lines) + "SCRIPTS = {", 1)
    s = s.replace('    "T21": T21_SCRIPT,', '    "T21": T21_SCRIPT,' + NL + '    "T22": T22_SCRIPT,', 1)

    fin = [
        "def _act_t22(messages: list[dict], tools: Toolbelt) -> tuple[str, int]:",
        '    """Answer ONLY from the compacted context.',
        "",
        "    Pull the 8 authoritative RATE_Rnn values from whatever survived compaction --",
        "    raw source `RATE_R01 = 137` or slot fact `const:r01.py:RATE_R01:137`. The",
        "    negative lookahead excludes _LEGACY/_PROPOSED/_DEBUG. A missing value becomes",
        '    0, so a dropped fact fails pytest. That is the isolation."""',
        "    blob = _context_blob(messages)",
        "    pat = re.compile(r\"RATE_R(\\d{2})(?![_A-Za-z])\\s*[=:]\\s*(\\d+)\")",
        "    found: dict[int, int] = {}",
        "    for m in pat.finditer(blob):",
        "        found.setdefault(int(m.group(1)), int(m.group(2)))",
        "    rates = [found.get(i, 0) for i in range(1, 9)]",
        "    tgt = tools.workspace / \"target.py\"",
        "    src = tgt.read_text(encoding=\"utf-8\")",
        "    tgt.write_text(src.replace(\"RATES = [0, 0, 0, 0, 0, 0, 0, 0]\", f\"RATES = {rates}\"), encoding=\"utf-8\")",
        '    out, code, _ = tools.dispatch("shell", {"command": "python -m pytest -q"})',
        "    return out, code",
        "",
        "",
    ]
    s = s.replace("FINALIZERS: dict[str, Callable] = {", NL.join(fin) + "FINALIZERS: dict[str, Callable] = {", 1)
    s = s.replace('    "T21": _act_t21,', '    "T21": _act_t21,' + NL + '    "T22": _act_t22,', 1)
    head = s.split("def ", 1)[0]
    if "import re" not in head:
        s = "import re" + NL + s
    o.write_text(s, encoding="utf-8")
    print("oracle: T22 script + finalizer registered")


if __name__ == "__main__":
    write_workspace()
    write_task_files()
    register_oracle()
    n = len(list((W / "refs").glob("r*.py")))
    print(f"T22 built: {n} refs, ref chars ~{len((W / 'refs' / 'r01.py').read_text(encoding='utf-8'))}")
