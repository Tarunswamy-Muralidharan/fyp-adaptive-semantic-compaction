import subprocess
import sys
from pathlib import Path


def main() -> int:
    ws = Path(sys.argv[1])
    cfg = (ws / "pipeline" / "config.py").read_text(encoding="utf-8")
    vat = (ws / "pipeline" / "vat.py").read_text(encoding="utf-8")
    emit = (ws / "pipeline" / "emit.py").read_text(encoding="utf-8")
    skus = (ws / "pipeline" / "skus.py").read_text(encoding="utf-8")
    problems = []
    if "BATCH_LIMIT = 32" not in cfg:
        problems.append("BATCH_LIMIT is not 32")
    if "VAT_BPS = 2000" not in vat:
        problems.append("VAT_BPS is not 2000")
    if "summary.json" not in emit:
        problems.append("emit.py does not mention summary.json")
    if "s[1:9]" in skus or "raw[1:9]" in skus:
        problems.append("skus.py still uses the off-by-one slice")
    if problems:
        print("FAIL leftovers:\n" + "\n".join(problems))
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
