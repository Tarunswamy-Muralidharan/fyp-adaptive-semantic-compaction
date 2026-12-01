import subprocess
import sys
from pathlib import Path


def main() -> int:
    ws = Path(sys.argv[1])
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=str(ws),
        capture_output=True,
        text=True,
        timeout=30,
    )
    print(proc.stdout)
    print(proc.stderr)
    if proc.returncode != 0:
        print("FAIL pytest")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
