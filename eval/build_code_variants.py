"""Build hop-enforcing variants of T30/T31 as NEW tasks (T30C, T31C).

Second defect found 2026-09-15: even with the rumour leak closed (T30B/T31B), the gold answers are
famous facts (Mary Shelley, 1969, Canberra, ...), so a compacted agent can skip evidence files and
answer from parametric knowledge; verify.py cannot tell. T31B K4 passed 3/3 having read 2-3 of 8
evidence files. Here every answer is an unguessable archive code and every question asks for that
code, so the ONLY way to answer is to read the ANSWER= line of the right file. Decoys are other codes.
Structure, page sizes, procedure, prompt shape and verify logic are otherwise identical.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks"

CODES = {"Q1": "KX7R4M", "Q2": "PV2Q9L", "Q3": "HN5T8C", "Q4": "ZW3G6D", "Q5": "BQ8J1S", "Q6": "MT4V7E", "Q7": "RD9K2N", "Q8": "FL6H3P"}
DECOY = {"Q1": "KX7R4W", "Q2": "PV2Q9X", "Q3": "HN5T8Y", "Q4": "ZW3G6Z", "Q5": "BQ8J1U", "Q6": "MT4V7A", "Q7": "RD9K2B", "Q8": "FL6H3Q"}
assert not set(CODES.values()) & set(DECOY.values())
QUESTION = {q: f"What is the archive code recorded for record {q}? (copy it exactly)" for q in CODES}


def clone(src_id: str, dst_id: str, dst_name: str) -> Path:
    src = sorted(TASKS.glob(f"{src_id}_*"))[0]
    dst = TASKS / f"{dst_id}_{dst_name}"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    shutil.copy(src / "prompt.md", dst / "prompt.md")
    ty = (src / "task.yaml").read_text(encoding="utf-8").replace(f"id: {src_id}", f"id: {dst_id}", 1).replace("name: ", "name: code_", 1)
    (dst / "task.yaml").write_text(ty, encoding="utf-8")
    v = (src / "verify.py").read_text(encoding="utf-8")
    m = re.search(r"GOLD = \{.*?\n\}", v, re.S)
    assert m, "GOLD block in verify.py"
    gold_src = "GOLD = {\n" + "".join(f'    "{q}": "{c}",\n' for q, c in CODES.items()) + "}"
    v = v[: m.start()] + gold_src + v[m.end():]
    (dst / "verify.py").write_text(v, encoding="utf-8")
    return dst


def rewrite_items(gen: str) -> str:
    """Replace the ITEMS tuples' question and answer fields with code questions/answers."""
    def repl(m: re.Match) -> str:
        q = m.group(1)
        rest = m.group(2)
        # tuple shape: ("Q1", <maybe name>, question, answer) or ("Q1", question, answer)
        parts = re.findall(r'"([^"]*)"', rest)
        if len(parts) == 3:
            return f'("{q}", "{parts[0]}", "{QUESTION[q]}", "{CODES[q]}"),'
        return f'("{q}", "{QUESTION[q]}", "{CODES[q]}"),'
    out, n = re.subn(r'\("(Q\d)",\s*(.*?)\),\s*$', repl, gen, flags=re.M)
    assert n == 8, f"expected 8 ITEMS rows, rewrote {n}"
    return out


def build(src_id: str, dst_id: str, dst_name: str, rumour_old: list[str], rumour_new: list[str]) -> None:
    dst = clone(src_id, dst_id, dst_name)
    gen = (TASKS / sorted(TASKS.glob(f"{src_id}_*"))[0].name / "make_corpus.py").read_text(encoding="utf-8")
    gen = rewrite_items(gen)
    for o, n in zip(rumour_old, rumour_new):
        assert o in gen, o
        gen = gen.replace(o, n, 1)
    gen = gen.replace('ROOT = Path(__file__).parent / "workspace"', 'ROOT = Path(__file__).parent / "workspace"\nDECOY = ' + repr(DECOY), 1)
    (dst / "make_corpus.py").write_text(gen, encoding="utf-8")
    subprocess.run([sys.executable, str(dst / "make_corpus.py")], check=True)


def register_oracle() -> None:
    o = ROOT / "eval" / "oracle_agent.py"
    s = o.read_text(encoding="utf-8")
    if '"T31C"' in s:
        print("oracle: T30C/T31C already registered")
        return
    s = s.replace('    "T31B": T31_SCRIPT,', '    "T31B": T31_SCRIPT,\n    "T30C": T30_SCRIPT,\n    "T31C": T31_SCRIPT,', 1)
    m30 = re.search(r'    "T30B": (_act_\w+),', s)
    m31 = re.search(r'    "T31B": (_act_\w+),', s)
    assert m30 and m31
    s = s.replace(m31.group(0), m31.group(0) + f'\n    "T30C": {m30.group(1)},\n    "T31C": {m31.group(1)},', 1)
    o.write_text(s, encoding="utf-8")
    print("oracle: T30C/T31C registered")


def audit() -> None:
    for tid in ("T31C_twohop_qa_code", "T30C_eight_obj_qa_code"):
        ws = TASKS / tid / "workspace"
        leaks = 0
        for f in ws.rglob("*"):
            if f.is_file() and f.suffix in {".md", ".txt"}:
                for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
                    if any(c in ln for c in CODES.values()) and not ln.startswith("ANSWER="):
                        leaks += 1
                        print(f"  LEAK {tid} {f.relative_to(ws)}: {ln[:90]}")
        print(f"{tid}: {leaks} non-ANSWER lines containing a gold code")


if __name__ == "__main__":
    build("T31", "T31C", "twohop_qa_code",
          ['lines.append(pad(f"Other-question rumour {o[0]}={o[2]} is not valid here."))'],
          ['lines.append(pad(f"Other-question rumour {o[0]}={DECOY[o[0]]} is not valid here."))'])
    build("T30", "T30C", "eight_obj_qa_code",
          ['lines.append(pad(f"Distractor mention of {o[0]} candidate {o[3]} is not valid in this file."))',
           'lines.append(pad(f"Later note still lists {o[3]} as a rumour for a different question."))'],
          ['lines.append(pad(f"Distractor mention of {o[0]} candidate {DECOY[o[0]]} is not valid in this file."))',
           'lines.append(pad(f"Later note still lists {DECOY[o[0]]} as a rumour for a different question."))'])
    register_oracle()
    audit()
