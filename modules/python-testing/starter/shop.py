"""A small shop's price rules. In this module you write the tests for this file.

Money is always a whole number of pence (or cents): 1250 means 12.50.
Shops count money this way so decimals can't cause rounding surprises.

Try the functions yourself:  python -i work/python-testing/shop.py
Run your tests:              uv run pytest work/python-testing
"""


def price_with_tax(price):
    """Return the price with 20% tax added, rounded to the nearest penny.

    price_with_tax(1000) -> 1200
    """
    return round(price * 1.2)


def apply_discount(price, percent):
    """Return the price with `percent` per cent taken off, rounded down to a whole penny.

    percent can be anything from 0 to 100 (0 and 100 included).
    Anything else raises ValueError.

    apply_discount(2000, 25) -> 1500
    """
    if percent < 0 or percent > 100:
        raise ValueError(f"percent must be from 0 to 100, not {percent}")
    return price * (100 - percent) // 100


def cart_total(items):
    """Return what a cart costs: each item's price times its quantity, all added up.

    items is a list of (price, quantity) pairs. An empty cart costs 0.

    cart_total([(250, 4), (1000, 1)]) -> 2000
    """
    total = 0
    for price, quantity in items:
        total += price * quantity
    return total


def shipping(total):
    """Return the shipping cost for an order worth `total` pence.

    Orders of 5000 (that's 50.00) or more ship free: the cost is 0.
    Smaller orders pay 499.

    shipping(2000) -> 499
    """
    if total > 5000:
        return 0
    return 499
