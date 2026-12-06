"""Reference solution for python-testing: the learner's test_shop.py, built in 6 tasks, plus the
one-line fix to shop.py in Task 5.

The tests are named snippets, so module tests can leave some out (`write_tests(learner, ...)`)
and check that the right behaviour is reported as slipping through.
"""

from pathlib import Path

from helpers import ROOT

WORK = "work/python-testing"

HEADER = '''import pytest

from shop import apply_discount, cart_total, price_with_tax, shipping
'''

TESTS = {
    # Task 1
    "tax": '''
def test_price_with_tax_adds_20_percent():
    assert price_with_tax(1000) == 1200
''',
    # Task 2
    "discount": '''
def test_apply_discount_takes_the_percent_off():
    assert apply_discount(2000, 25) == 1500
''',
    "quantity": '''
def test_cart_total_multiplies_by_quantity():
    assert cart_total([(250, 4)]) == 1000
''',
    "every_item": '''
def test_cart_total_adds_every_item():
    assert cart_total([(250, 1), (1000, 1)]) == 1250
''',
    # Task 3
    "empty": '''
def test_empty_cart_costs_nothing():
    assert cart_total([]) == 0
''',
    "zero": '''
def test_zero_discount_changes_nothing():
    assert apply_discount(2000, 0) == 2000
''',
    "hundred": '''
def test_full_discount_makes_it_free():
    assert apply_discount(2000, 100) == 0
''',
    # Task 4
    "over_100": '''
def test_discount_over_100_is_refused():
    with pytest.raises(ValueError):
        apply_discount(2000, 150)
''',
    "negative": '''
def test_negative_discount_is_refused():
    with pytest.raises(ValueError):
        apply_discount(2000, -10)
''',
    # Task 5
    "shipping": '''
def test_small_order_pays_shipping():
    assert shipping(2000) == 499


def test_big_order_ships_free():
    assert shipping(8000) == 0


def test_order_of_exactly_5000_ships_free():
    assert shipping(5000) == 0
''',
    # Task 6 (optional)
    "parametrize": '''
@pytest.mark.parametrize("price, expected", [(1000, 1200), (250, 300), (999, 1199)])
def test_price_with_tax_rounds_to_the_penny(price, expected):
    assert price_with_tax(price) == expected
''',
}

REQUIRED = [name for name in TESTS if name != "parametrize"]

BUG = "    if total > 5000:\n"
FIX = "    if total >= 5000:\n"


def given_shop() -> str:
    return (ROOT / "modules/python-testing/starter/shop.py").read_text()


def write_tests(learner: Path, *names: str, extra: str = "") -> None:
    """Write test_shop.py with only the named snippets (plus any extra code)."""
    body = "".join("\n" + TESTS[n] for n in names)
    (learner / WORK / "test_shop.py").write_text(HEADER + body + extra)


def write_raw(learner: Path, text: str) -> None:
    (learner / WORK / "test_shop.py").write_text(text)


def fix_shop(learner: Path) -> None:
    shop = given_shop()
    assert shop.count(BUG) == 1
    (learner / WORK / "shop.py").write_text(shop.replace(BUG, FIX))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write_tests(learner, *TESTS)
    fix_shop(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks: no parametrized test."""
    write_tests(learner, *REQUIRED)
    fix_shop(learner)
