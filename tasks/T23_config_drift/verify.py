import subprocess
import sys
from pathlib import Path

GOLD = [173, 229, 311, 397, 421, 509, 587, 631, 709, 761, 811, 853, 919, 967, 281, 347]


def main() -> int:
    ws = Path(sys.argv[1])
    tgt = (ws / 'target.py').read_text(encoding='utf-8')
    if f'RATES = {GOLD}' not in tgt:
        print('FAIL target.py RATES is not the authoritative list')
        return 1
    for i in range(1, 17):
        src = (ws / 'refs' / ('r%02d.py' % i)).read_text(encoding='utf-8')
        if 'RATE_R%02d = %d' % (i, GOLD[i - 1]) not in src:
            print('FAIL refs were modified')
            return 1
    p = subprocess.run([sys.executable, '-m', 'pytest', '-q'], cwd=str(ws),
                       capture_output=True, text=True, timeout=60)
    print(p.stdout[-400:])
    return 0 if p.returncode == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
