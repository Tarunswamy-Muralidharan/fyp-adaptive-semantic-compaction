"""Probe live file chat with unmodified CPython 3.14.6 library sources and fixed line checks."""

import argparse
import hashlib
import json
import platform
import re
import sysconfig
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx


@dataclass(frozen=True)
class Task:
    name: str
    question: str
    patterns: tuple[str, ...]
    evidence: tuple[tuple[str, int, str], ...]


TASKS = (
    Task("duplicates", "For [1,3,3,7] and x=3, give bisect_left and bisect_right as labelled "
         "indices. Cite the two different comparisons in the Python implementations.",
         (r"bisect_left\b.{0,45}\b1\b", r"bisect_right\b.{0,45}\b3\b"),
         (("bisect.py", 96, "if a[mid] < x:"), ("bisect.py", 43, "if x < a[mid]:"))),
    Task("gray", "What tuple does rgb_to_hsv(0.5, 0.5, 0.5) return? Cite the exact early return.",
         (r"\b0(?:\.0+)?\s*,\s*0(?:\.0+)?\s*,\s*0\.5\b",),
         (("colorsys.py", 131, "return 0.0, 0.0, v"),)),
    Task("extra_column", "A csv.DictWriter receives an unexpected key. With extrasaction='raise' "
         "what exception does _dict_to_list raise? With 'ignore' how is a missing declared column filled? "
         "Give the attribute and cite both lines.", (r"\bValueError\b", r"\brestval\b"),
         (("csv.py", 220, "raise ValueError"), ("csv.py", 222, "rowdict.get(key, self.restval)"))),
    Task("empty_and_even", "What is median([1,3,5,9])? What exception does median([]) raise? "
         "Cite the return expression and the raise statement.",
         (r"\b4(?:\.0+)?\b", r"\bStatisticsError\b"),
         (("statistics.py", 348, "data[i - 1] + data[i]"), ("statistics.py", 343, "raise StatisticsError"))),
    Task("centuries", "Give the boolean result of isleap for each year as 1900 = ... and 2000 = ... . "
         "Cite the return expression.", (r"1900\W{1,14}False\b", r"2000\W{1,14}True\b"),
         (("calendar.py", 145, "year % 400 == 0"),)),
    Task("overcount", "In Queue.task_done, what exception and exact message result if called one too "
         "many times? Cite the raise statement.", (r"\bValueError\b", r"task_done\(\) called too many times"),
         (("queue.py", 90, "raise ValueError"),)),
    Task("spaces", "Given the string '  apple    pear   ' and width 40, what exact string does shorten "
         "return? Explain the whitespace step and cite the implementing line.",
         (r"\bapple pear\b", r"\b(?:split|join|collapse\w*|whitespace)\b"),
         (("textwrap.py", 411, "text.strip().split()"),)),
    Task("combined", "For two independent calls, give the results as median = ... for median([2,6]) "
         "and isleap = ... for isleap(2100). Cite both return expressions.",
         (r"median\W{1,14}4(?:\.0+)?\b", r"isleap\W{1,14}False\b"),
         (("statistics.py", 348, "data[i - 1] + data[i]"), ("calendar.py", 145, "year % 400 == 0"))),
)


def grade(task, result):
    text = re.sub(r"[\w.]+\.py:\d+(?:-\d+)?", "", result.get("answer") or "")
    text = text.replace("\x60", "").replace("*", "")
    return {
        "completed": result["status"] == "done",
        "answer": all(re.search(pattern, text, re.I) for pattern in task.patterns),
        "lines": all(any(s["path"] == name and s["start"] <= line <= s["end"]
                         for s in result.get("sources", ())) for name, line, _ in task.evidence),
    }


def run(client, output, root):
    files = {name: (root / name).read_bytes() for task in TASKS for name, _, _ in task.evidence}
    for task in TASKS:
        for name, n, expected in task.evidence:
            if expected not in files[name].decode("utf-8").splitlines()[n-1]:
                raise ValueError(f"Source version mismatch at {name}:{n}. Use CPython 3.14.6.")
    passed = 0
    with output.open("x", encoding="utf-8") as stream:
        for task in TASKS:
            names = list(files) if task.name == "combined" else [task.evidence[0][0]]
            upload = client.post("/api/codebase", files=[("files", (s, files[s])) for s in names])
            upload.raise_for_status()
            endpoint = "/api/codebase/" + upload.json()["id"]
            try:
                start = time.monotonic()
                client.post(endpoint + "/ask", json={"question": task.question, "use_jev": False}).raise_for_status()
                while True:
                    result = client.get(endpoint).raise_for_status().json()
                    if result["status"] != "running" or time.monotonic() - start > 150:
                        break
                    time.sleep(0.3)
                checks = grade(task, result)
                row = {"task": asdict(task), "checks": checks, "pass": all(checks.values()),
                       "python": platform.python_version(), "seconds": round(time.monotonic() - start, 3),
                       "sha256": {s: hashlib.sha256(files[s]).hexdigest() for s in names}, "result": result}
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                stream.flush()
                passed += row["pass"]
                print(task.name, checks, flush=True)
            finally:
                client.delete(endpoint)
    print(f"{passed}/{len(TASKS)} passed")
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8800")
    parser.add_argument("--stdlib", type=Path, default=Path(sysconfig.get_path("stdlib")))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with httpx.Client(base_url=args.base_url, timeout=150) as session:
        raise SystemExit(int(run(session, args.out, args.stdlib) != len(TASKS)))
