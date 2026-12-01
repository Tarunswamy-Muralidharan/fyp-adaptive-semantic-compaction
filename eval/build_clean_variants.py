"""Build leak-free variants of T30 and T31 as NEW tasks (T30B, T31B). T30/T31 are untouched.

Defect found 2026-09-15 (breakthrough panel + trace audit): in T30/T31 the "rumour"/"distractor"
lines that mention other questions carry those questions' GOLD answers, so one evidence file leaks
all eight answers and a compacted agent can pass after one hop. Here the cross-question mentions
use plausible WRONG candidates, so the only place a gold answer appears is its own ANSWER= line.
Gold, verify.py, prompt.md and the procedure are identical to the originals.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks"

# wrong-but-plausible candidate per question; none equals any gold value
DECOY = {
    "Q1": "Bram Stoker",
    "Q2": "1972",
    "Q3": "Sydney",
    "Q4": "Louis Pasteur",
    "Q5": "silver",
    "Q6": "Orinoco",
    "Q7": "Salvador Dali",
    "Q8": "1990",
}
GOLD = {"Q1": "Mary Shelley", "Q2": "1969", "Q3": "Canberra", "Q4": "Alexander Fleming",
        "Q5": "gold", "Q6": "Amazon", "Q7": "Picasso", "Q8": "1989"}
assert not set(DECOY.values()) & set(GOLD.values())


def clone(src_id: str, dst_id: str, dst_name: str) -> Path:
    src = sorted(TASKS.glob(f"{src_id}_*"))[0]
    dst = TASKS / f"{dst_id}_{dst_name}"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for f in ("prompt.md", "verify.py"):
        shutil.copy(src / f, dst / f)
    ty = (src / "task.yaml").read_text(encoding="utf-8").replace(f"id: {src_id}", f"id: {dst_id}", 1)
    ty = ty.replace(f"name: ", f"name: clean_", 1)
    (dst / "task.yaml").write_text(ty, encoding="utf-8")
    return dst


def build_t31b() -> None:
    dst = clone("T31", "T31B", "twohop_qa_clean")
    gen = (TASKS / "T31_twohop_qa" / "make_corpus.py").read_text(encoding="utf-8")
    # cross-question rumours: use the decoy for the OTHER question instead of its gold (o[2])
    old = 'lines.append(pad(f"Other-question rumour {o[0]}={o[2]} is not valid here."))'
    new = 'lines.append(pad(f"Other-question rumour {o[0]}={DECOY[o[0]]} is not valid here."))'
    assert old in gen, "T31 rumour line anchor"
    gen = gen.replace(old, new, 1)
    gen = gen.replace('ROOT = Path(__file__).parent / "workspace"',
                      'ROOT = Path(__file__).parent / "workspace"\nDECOY = ' + repr(DECOY), 1)
    gen = gen.replace('print("wrote T31 two-hop corpus")', 'print("wrote T31B leak-free two-hop corpus")', 1)
    (dst / "make_corpus.py").write_text(gen, encoding="utf-8")
    import subprocess
    subprocess.run([sys.executable, str(dst / "make_corpus.py")], check=True)


def build_t30b() -> None:
    dst = clone("T30", "T30B", "eight_obj_qa_clean")
    gen = (TASKS / "T30_eight_obj_qa" / "make_corpus.py").read_text(encoding="utf-8")
    old1 = 'lines.append(pad(f"Distractor mention of {o[0]} candidate {o[3]} is not valid in this file."))'
    new1 = 'lines.append(pad(f"Distractor mention of {o[0]} candidate {DECOY[o[0]]} is not valid in this file."))'
    old2 = 'lines.append(pad(f"Later note still lists {o[3]} as a rumour for a different question."))'
    new2 = 'lines.append(pad(f"Later note still lists {DECOY[o[0]]} as a rumour for a different question."))'
    assert old1 in gen and old2 in gen, "T30 distractor anchors"
    gen = gen.replace(old1, new1, 1).replace(old2, new2, 1)
    gen = gen.replace('ROOT = Path(__file__).parent / "workspace"',
                      'ROOT = Path(__file__).parent / "workspace"\nDECOY = ' + repr(DECOY), 1)
    (dst / "make_corpus.py").write_text(gen, encoding="utf-8")
    import subprocess
    subprocess.run([sys.executable, str(dst / "make_corpus.py")], check=True)


def register_oracle() -> None:
    o = ROOT / "eval" / "oracle_agent.py"
    s = o.read_text(encoding="utf-8")
    if '"T31B"' in s:
        print("oracle: T30B/T31B already registered")
        return
    s = s.replace('    "T31": T31_SCRIPT,', '    "T31": T31_SCRIPT,\n    "T30B": T30_SCRIPT,\n    "T31B": T31_SCRIPT,', 1)
    import re
    m30 = re.search(r'    "T30": (_act_\w+),', s)
    m31 = re.search(r'    "T31": (_act_\w+),', s)
    assert m30 and m31, "finalizer names"
    s = s.replace(m31.group(0), m31.group(0) + f'\n    "T30B": {m30.group(1)},\n    "T31B": {m31.group(1)},', 1)
    o.write_text(s, encoding="utf-8")
    print("oracle: T30B/T31B registered")


def audit() -> None:
    """No gold value may appear anywhere except its own ANSWER= line (and questions.md never)."""
    for tid in ("T31B_twohop_qa_clean", "T30B_eight_obj_qa_clean"):
        ws = TASKS / tid / "workspace"
        leaks = 0
        for f in ws.rglob("*"):
            if not f.is_file() or f.suffix not in {".md", ".txt"}:
                continue
            txt = f.read_text(encoding="utf-8", errors="replace")
            for q, g in GOLD.items():
                for ln in txt.splitlines():
                    if g in ln and not ln.startswith("ANSWER="):
                        leaks += 1
                        print(f"  LEAK {tid} {f.relative_to(ws)}: {ln[:90]}")
        print(f"{tid}: {leaks} non-ANSWER lines containing a gold value")


if __name__ == "__main__":
    build_t31b()
    build_t30b()
    register_oracle()
    audit()
    sys.exit(0)
