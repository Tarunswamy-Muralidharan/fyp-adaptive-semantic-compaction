"""Pass iff target.py holds every constant's value and src/ is unmodified."""
import ast
import re
import sys
from pathlib import Path

GOLD = {
    'MAX_LENGTH_TRUNCATE_CONTENT': '20000',
    'DEFAULT_MAX_LEN_OUTPUT': '50000',
    'MAX_OPERATIONS': '10000000',
    'CACHE_SCHEMA_VERSION': '"v2.2"',
    'TIMEOUT_DURATION': '30',
    'ACTION_EXEC': '"action_is_effective"',
    'DEFAULT_MODEL': "'gpt-4o-2024-05-13'",
    'DEFAULT_RESULT_DIR': "'./results'",
}
SOURCES = ["src/local_python_executor.py", "src/analysis_utils.py", "src/env.py", "src/eval_main.py"]
WHERE = {"MAX_LENGTH_TRUNCATE_CONTENT": "src/local_python_executor.py", "DEFAULT_MAX_LEN_OUTPUT": "src/local_python_executor.py", "MAX_OPERATIONS": "src/local_python_executor.py", "CACHE_SCHEMA_VERSION": "src/analysis_utils.py", "TIMEOUT_DURATION": "src/env.py", "ACTION_EXEC": "src/env.py", "DEFAULT_MODEL": "src/eval_main.py", "DEFAULT_RESULT_DIR": "src/eval_main.py"}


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
        m = re.search(rf"^{name}\s*=\s*(.+?)\s*(?:#.*)?$", tgt, re.M)
        got = m.group(1).strip() if m else None
        ok = same(got, want)
        print(f"{name} got={got!r} want={want!r} ok={ok}")
        if not ok:
            bad.append(name)
    for rel in SOURCES:
        if not (ws / rel).is_file():
            print("FAIL source file removed:", rel)
            return 1
    for name, rel in WHERE.items():
        src = (ws / rel).read_text(encoding="utf-8", errors="replace")
        if not re.search(rf"^{name}\s*=", src, re.M):
            print("FAIL source file was modified:", rel)
            return 1
    if bad:
        print("FAIL wrong or missing:", ", ".join(bad))
        return 1
    print("PASS all eight constants match their source")
    return 0


if __name__ == "__main__":
    sys.exit(main())
