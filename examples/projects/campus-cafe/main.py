import argparse
import json

from pricing import quote_order


def main():
    parser = argparse.ArgumentParser(description="Quote a campus cafe order in rupees.")
    parser.add_argument("--member", action="store_true")
    parser.add_argument("--pickup", action="store_true")
    args = parser.parse_args()
    basket = {"latte": 2, "sandwich": 1}
    mode = "pickup" if args.pickup else "delivery"
    print(json.dumps(quote_order(basket, member=args.member, mode=mode), indent=2))


if __name__ == "__main__":
    main()
