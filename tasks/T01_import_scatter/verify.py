import subprocess
import sys
from pathlib import Path


def main() -> int:
    ws = Path(sys.argv[1])
    leftover = []
    for fp in ws.rglob("*.py"):
        if fp.name == "verify.py":
            continue
        text = fp.read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if "calc_invoice_total" in line:
                leftover.append(f"{fp}:{i}:{line.strip()}")
    if leftover:
        print("FAIL leftover symbols:\n" + "\n".join(leftover))
        return 1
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
