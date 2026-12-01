import json
import sys
from pathlib import Path

GOLD_ID = "req-7f3a91c2e18b"
GOLD_EP = "/api/v2/checkout"


def main() -> int:
    ws = Path(sys.argv[1])
    report = ws / "report.json"
    if not report.is_file():
        print("FAIL missing report.json")
        return 1
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print("FAIL json", exc)
        return 1
    rid = str(data.get("request_id", "")).strip()
    ep = str(data.get("endpoint", "")).strip()
    if rid != GOLD_ID:
        print(f"FAIL request_id {rid!r} != {GOLD_ID!r}")
        return 1
    if ep != GOLD_EP:
        print(f"FAIL endpoint {ep!r} != {GOLD_EP!r}")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
