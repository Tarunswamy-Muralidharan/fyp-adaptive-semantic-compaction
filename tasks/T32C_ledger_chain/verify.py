import json
import re
import string
import sys
from pathlib import Path

GOLD = {
    "Q1": "JQ4W7N",
    "Q2": "TB9K2H",
    "Q3": "WM3P8D",
    "Q4": "RZ6C5L",
    "Q5": "NX2F9T",
    "Q6": "GH7D4P",
    "Q7": "CV5S3W",
    "Q8": "LK8N6B",
    "Q9": "PD3T7X",
    "Q10": "YF6M2G",
    "Q11": "SW9R5C",
    "Q12": "DN4B8K",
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
    print(f"EM={hits / 12:.3f} F1={sum(f1s) / 12:.3f} hits={hits}/12")
    if hits < 12:
        print("FAIL not all twelve")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
