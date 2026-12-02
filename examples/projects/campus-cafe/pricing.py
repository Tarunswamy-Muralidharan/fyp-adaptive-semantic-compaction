import json
from pathlib import Path

from rules import DELIVERY_FEE, FREE_DELIVERY_AT, MEMBER_DISCOUNT_PERCENT


def load_menu():
    return json.loads(Path(__file__).with_name("menu.json").read_text(encoding="utf-8"))


def quote_order(basket, *, member=False, mode="delivery"):
    menu = load_menu()
    if mode not in {"delivery", "pickup"}:
        raise ValueError("Choose delivery or pickup.")
    if not basket:
        raise ValueError("Add at least one item.")
    for item, quantity in basket.items():
        if item not in menu:
            raise ValueError(f"Unknown menu item: {item}")
        if type(quantity) is not int or quantity < 1:
            raise ValueError(f"Provide a positive whole quantity for {item}.")

    subtotal = sum(menu[item] * count for item, count in basket.items())
    discount = subtotal * MEMBER_DISCOUNT_PERCENT // 100 if member else 0
    discounted_subtotal = subtotal - discount
    delivery_fee = DELIVERY_FEE if mode == "delivery" and discounted_subtotal < FREE_DELIVERY_AT else 0
    return {
        "subtotal": subtotal,
        "member_discount": discount,
        "discounted_subtotal": discounted_subtotal,
        "delivery_fee": delivery_fee,
        "total": discounted_subtotal + delivery_fee,
    }
