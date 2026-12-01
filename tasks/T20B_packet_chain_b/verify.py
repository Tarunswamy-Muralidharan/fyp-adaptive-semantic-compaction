"""T20B (packet_chain_b) verifier: byte-for-byte T20's verify.py apart from this docstring.

T20B keeps gold.txt at the task-folder level only (never inside workspace/), so the
Path(__file__).parent / 'gold.txt' fallback below is the branch that fires. The
workspace/gold.txt lookup stays for parity with T20 but never matches for T20B.
"""
import json
import sys
from pathlib import Path

def _gold(ws: Path) -> str:
    for cand in (ws / "gold.txt", Path(__file__).parent / "gold.txt"):
        if cand.is_file():
            return cand.read_text(encoding="utf-8").strip().upper()
    return "7K2Q9R4M3H8PL6VN2WQX8TDM4YCBP9KF5JHR1ZNA6UQEM3GS"


def main() -> int:
    ws = Path(sys.argv[1])
    GOLD = _gold(ws)
    report = ws / "ticket.json"
    if not report.is_file():
        print("FAIL missing ticket.json")
        return 1
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print("FAIL json", exc)
        return 1
    ticket = str(data.get("ticket", "")).strip().upper().replace(" ", "")
    if ticket != GOLD:
        print(f"FAIL ticket {ticket!r} != {GOLD!r}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
