import argparse
import json

from booking import reserve


def main():
    parser = argparse.ArgumentParser(description="Quote a campus shuttle booking in rupees.")
    parser.add_argument("route", nargs="?", default="BLUE")
    parser.add_argument("--party", type=int, default=1)
    parser.add_argument("--taken", type=int, default=0)
    parser.add_argument("--student", action="store_true")
    parser.add_argument("--weekend", action="store_true")
    args = parser.parse_args()
    result = reserve(args.route, args.party, args.taken, student=args.student, weekend=args.weekend)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
