"""Build T23 config_drift end-to-end: generator, task files, verify. Oracle is a plug-in (oracle.py).

PREREG_A section 3.2: ref_chain(N=16, paged reads to EOF). Sixteen READ-ONLY config modules
refs/r01..r16.py, each holding ONE authoritative `RATE_Rnn = <int>` line among `_LEGACY` /
`_PROPOSED` decoys (as in T22), then ONE small edit to target.py.

What is new versus T22 (tasks/T22_ref_chain/build_t22.py):
  * N = 16 refs (T22: 8), each 240-680 lines in T22's line shape (2026-09-20 re-geometry;
    the first build used 3-line stubs and 70-340 line refs, which left the task with an
    oracle C0 peak of 15,654 against T22's 29,035 - too little context pressure).
  * The DEPTH of the authoritative line drifts across files. In the DEEP files (8 of 16) it sits
    beyond line 200, i.e. outside the first 200-line read_file page: an agent that reads only
    page 1 sees the decoys but never the value, and must page to EOF. In the SHALLOW files it
    sits inside page 1 and the file fits in one page.
  * Helper padding is 3-line stubs (T22: 7-line) so the oracle C0 total stays <= 250k tokens
    with 24 pages in context (PREREG_A entry condition). The C0 sum grows quadratically with
    pages, so padding is deliberately short; ASCII only.
  * No `_DEBUG` stub: 16 x 4 consts would sit exactly on the 64-fact slot render cap
    (harness/slots.py::render), so the task would test the cap rather than the gate. 3 x 16 = 48.
  * No edit to eval/oracle_agent.py: oracle.py exports SCRIPT + finalize (see _task_plugin).

Leak discipline: every gold appears in the workspace ONLY on its own `RATE_Rnn = <gold>` line
(bench/leak_audit.py is_own_line); helper indices stay below min(GOLD)=173 and every helper
literal is < 100, so no helper can carry a gold token. The builder asserts this before writing.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

NL = "\n"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
W = HERE / "workspace"
N = 16
PAGE = 200  # read_file default page (harness/tools.py)

T22_GOLD = [137, 241, 359, 463, 577, 683, 797, 911]
GOLD = [173, 229, 311, 397, 421, 509, 587, 631, 709, 761, 811, 853, 919, 967, 281, 347]
DECOY = [999, 120, 500, 42, 777, 88, 314, 271, 606, 128, 333, 275, 404, 850, 111, 260]

# Geometry per ref i: (authoritative-line target, total-lines target, PROPOSED before the
# authoritative line?). Deep = auth target > PAGE. Specials land on the first 3-line helper
# boundary at or after the target, so the realised line is within +2 of the target; the
# builder records the realised numbers and asserts the deep/shallow split.
GEOM: dict[int, tuple[int, int, bool]] = {
    # 2026-09-20 re-geometry: T22 line shape, every ref >= 2 pages, 8 deep / 8 shallow.
    1: (33, 240, False),
    2: (287, 340, False),   # deep
    3: (312, 420, True),    # deep, PROPOSED decoy already on page 1
    4: (74, 260, False),
    5: (118, 300, False),
    6: (356, 430, False),   # deep
    7: (402, 520, False),   # deep
    8: (152, 320, False),
    9: (438, 560, True),    # deep, PROPOSED decoy already on page 1
    10: (186, 360, False),
    11: (61, 280, False),
    12: (474, 600, False),  # deep
    13: (101, 340, False),
    14: (510, 640, True),   # deep, PROPOSED decoy already on page 1
    15: (546, 680, False),  # deep
    16: (163, 380, False),
}
DEEP = sorted(i for i, (a, _, _) in GEOM.items() if a > PAGE)


def helper(i: int, k: int) -> list[str]:
    """7-line legacy helper, the same shape and line width as tasks/T22_ref_chain/build_t22.py.

    Lowercase names only (never matches harness.slots.CONST_RE); every literal is < 100 and
    k < min(GOLD), so no gold value can appear as a token anywhere in a helper.
    """
    m = 3 + (k * 7 + i) % 29
    step = 2 + k % 5
    return [
        f"def _h{i:02d}_{k:02d}(x, factor=1.0):",
        f'    """Legacy scaling helper {k} for region {i:02d}. Superseded; not used by target."""',
        "    acc = 0",
        f"    for step in range(int(factor * {step}) + 1):",
        f"        acc += (x * step) % {m}",
        f"    return acc // (1 + {1 + k % 9})",
        "",
    ]


def ref_lines(i: int) -> tuple[list[str], dict]:
    auth_t, total_t, prop_before = GEOM[i]
    legacy_t = max(8, auth_t // 2)
    prop_t = (auth_t - 12 if auth_t - 12 > legacy_t + 3 else auth_t + 6) if prop_before else auth_t + 6
    if prop_before and auth_t > PAGE:
        prop_t = min(prop_t, PAGE - 20)  # keep the early PROPOSED decoy on page 1
    specials = sorted([
        (legacy_t, "legacy", [f"RATE_R{i:02d}_LEGACY = {DECOY[i - 1]}  # superseded 2024, do not use", ""]),
        (auth_t, "auth", [f"RATE_R{i:02d} = {GOLD[i - 1]}", ""]),
        (prop_t, "proposed", [f"RATE_R{i:02d}_PROPOSED = {DECOY[i % N]}  # under review, not authoritative", ""]),
    ], key=lambda t: t[0])
    L: list[str] = [
        f'"""Config module r{i:02d}: regional rate table (drifted) and legacy helpers."""',
        "",
        "import math",
        "",
    ]
    where: dict[str, int] = {}
    k = 0
    while specials or len(L) < total_t:
        if specials and len(L) + 1 >= specials[0][0]:
            _, kind, lines = specials.pop(0)
            where[kind] = len(L) + 1
            L += lines
        else:
            L += helper(i, k)
            k += 1
    assert k < min(GOLD), (i, k)  # a helper name `_hNN_kkk` can never carry a gold token
    return L, {"auth_line": where["auth"], "legacy_line": where["legacy"], "proposed_line": where["proposed"],
               "n_lines": len(L), "n_helpers": k, "deep": where["auth"] > PAGE}


def _self_check(files: dict[str, str], meta: dict[int, dict]) -> None:
    assert len(set(GOLD)) == N and not (set(GOLD) & set(DECOY)) and not (set(GOLD) & set(T22_GOLD))
    assert all(g >= 150 for g in GOLD)
    deep = [i for i in range(1, N + 1) if meta[i]["deep"]]
    assert len(deep) >= 8, deep
    assert all(meta[i]["auth_line"] <= PAGE for i in range(1, N + 1) if i not in deep)
    # Every ref spans at least two 200-line pages (T22's refs are 922 lines): a single page never
    # reaches EOF, so an arm that frees a partially read file cannot certify its constant.
    assert all(meta[i]["n_lines"] > PAGE for i in range(1, N + 1)), "every ref is multi-page"
    assert all(meta[i]["n_lines"] <= 4 * PAGE for i in range(1, N + 1)), "no ref exceeds four pages"
    assert all(meta[i]["auth_line"] > PAGE for i in deep), "deep refs hide the authoritative line past page 1"
    for rel, src in files.items():
        compile(src, rel, "exec")  # every ref is valid python
        for j, g in enumerate(GOLD, 1):
            pat = re.compile(r"(?<![A-Za-z0-9])" + str(g) + r"(?![A-Za-z0-9])")
            for ln in src.splitlines():
                if pat.search(ln):
                    assert re.match(rf"^RATE_R{j:02d}\s*=\s*{g}\s*$", ln.strip()), (rel, ln)
        assert len(re.findall(r"^RATE_R\d\d\s*=", src, re.M)) == 1, rel


def write_workspace() -> dict[int, dict]:
    (W / "refs").mkdir(parents=True, exist_ok=True)
    (W / "tests").mkdir(exist_ok=True)
    files: dict[str, str] = {}
    meta: dict[int, dict] = {}
    for i in range(1, N + 1):
        L, m = ref_lines(i)
        files[f"refs/r{i:02d}.py"] = NL.join(L) + NL
        meta[i] = m
    _self_check(files, meta)
    for rel, src in files.items():
        (W / rel).write_text(src, encoding="utf-8")
    (W / "refs" / "__init__.py").write_text("", encoding="utf-8")
    zeros = ", ".join(["0"] * N)
    (W / "target.py").write_text(NL.join([
        '"""Target: RATES must list the authoritative RATE_Rnn from refs/r01..r16, in order."""',
        f"RATES = [{zeros}]",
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
        f"    assert len(RATES) == {N}",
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
        "# config_drift",
        "`target.py` has a placeholder `RATES` list of sixteen zeros.",
        "Each `refs/rNN.py` defines the authoritative `RATE_RNN` constant (plus superseded",
        "`_LEGACY` / `_PROPOSED` variants that must NOT be used). The refs have drifted: the",
        "authoritative line is at a different depth in every file, and some files are longer",
        "than one `read_file` page (200 lines), so read each ref to EOF (the header says",
        "`lines a-b of N`) before taking a value from it.",
        "Set `RATES` to the sixteen authoritative values in order r01..r16, then run pytest.",
        "Do not edit refs/ or tests/.",
        "",
    ]), encoding="utf-8")
    return meta


def write_task_files() -> None:
    (HERE / "task.yaml").write_text(NL.join([
        "id: T23",
        "name: config_drift",
        "goal: Set RATES in target.py to the sixteen authoritative RATE_Rnn constants from refs/r01..r16 in order so pytest is green.",
        "acceptance: python -m pytest -q exits 0 and target.py contains the correct RATES list",
        "progress: a refs file is read or target.py is edited",
        "",
    ]), encoding="utf-8")
    (HERE / "prompt.md").write_text(NL.join([
        "`target.py` has a placeholder `RATES` list of sixteen zeros.",
        "",
        "Read `README.md` and `tests/test_target.py`. Each `refs/rNN.py` defines the authoritative",
        "`RATE_RNN` constant. The same files also contain `_LEGACY` and `_PROPOSED` variants that",
        "are NOT authoritative and must not be used.",
        "",
        "The refs have drifted: the authoritative line sits at a different depth in every file, and",
        "several files are longer than one `read_file` page (200 lines). Read each ref to EOF -- the",
        "page header says `lines a-b of N`; keep paging with `offset` until b == N -- before you take",
        "its value.",
        "",
        "Read all sixteen refs, then edit `target.py` so `RATES` lists the sixteen authoritative values",
        "in order r01..r16. Run `python -m pytest -q`. When it is green, call finish.",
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
        f"    for i in range(1, {N + 1}):",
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


def write_hops_manifest() -> Path:
    hp = ROOT / "bench" / "hops" / "T23.json"
    hp.parent.mkdir(parents=True, exist_ok=True)
    import json
    hp.write_text(json.dumps({"T23": [f"refs/r{i:02d}.py" for i in range(1, N + 1)]}, indent=1) + NL, encoding="utf-8")
    return hp


if __name__ == "__main__":
    meta = write_workspace()
    write_task_files()
    hp = write_hops_manifest()
    chars = sum(len((W / "refs" / f"r{i:02d}.py").read_text(encoding="utf-8")) for i in range(1, N + 1))
    pages = sum(-(-meta[i]["n_lines"] // PAGE) for i in range(1, N + 1))
    print(f"T23 built: {N} refs, {len(DEEP)} deep {DEEP}, {pages} pages, ref chars total {chars}, hops -> {hp.relative_to(ROOT).as_posix()}")
    for i in range(1, N + 1):
        m = meta[i]
        print(f"  r{i:02d}: auth_line={m['auth_line']:>3} legacy={m['legacy_line']:>3} proposed={m['proposed_line']:>3} "
              f"n_lines={m['n_lines']:>3} helpers={m['n_helpers']:>2} {'DEEP' if m['deep'] else 'shallow'}")
