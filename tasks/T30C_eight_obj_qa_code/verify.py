import json
import re
import string
import sys
from pathlib import Path

GOLD = {
    "Q1": "KX7R4M",
    "Q2": "PV2Q9L",
    "Q3": "HN5T8C",
    "Q4": "ZW3G6D",
    "Q5": "BQ8J1S",
    "Q6": "MT4V7E",
    "Q7": "RD9K2N",
    "Q8": "FL6H3P",
}


def normalize(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    s = s.translate(str.maketrans("", "", string.punctuation))
    return " ".join(s.split())


def em(a: str, b: str) -> bool:
    return normalize(a) == normalize(b)


def f1(a: str, b: str) -> float:
    ta, tb = normalize(a).split(), normalize(b).split()
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    common = 0
    used = list(tb)
    for t in ta:
        if t in used:
            used.remove(t)
            common += 1
    if not common:
        return 0.0
    p, r = common / len(ta), common / len(tb)
    return 2 * p * r / (p + r)


def main() -> int:
    ws = Path(sys.argv[1])
    fp = ws / "answers.json"
    if not fp.is_file():
        print("FAIL missing answers.json")
        return 1
    try:
        data = json.loads(fp.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print("FAIL json", exc)
        return 1
    hits = 0
    f1s = []
    for k, gold in GOLD.items():
        pred = str(data.get(k) or data.get(k.lower()) or "")
        ok = em(pred, gold)
        hits += int(ok)
        f1s.append(f1(pred, gold))
        print(f"{k} pred={pred!r} gold={gold!r} em={ok}")
    em_score = hits / 8
    f1_score = sum(f1s) / 8
    print(f"EM={em_score:.3f} F1={f1_score:.3f} hits={hits}/8")
    if hits < 8:
        print("FAIL not all eight")
        return 1
    trace = ws / ".trace.jsonl"
    if trace.is_file():
        text = trace.read_text(encoding="utf-8")
        missing = [f"q0{i}.md" for i in range(1, 9) if f"q0{i}.md" not in text]
        if missing:
            print("FAIL live agent must read_file each corpus/q0N.md, missing", missing)
            return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
