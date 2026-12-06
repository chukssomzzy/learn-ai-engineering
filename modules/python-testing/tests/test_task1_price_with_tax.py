"""Test the price with tax"""

from _checks import catches, healthy


def test_your_tests_pass_on_a_correct_shop():
    """Your tests run and pass on a correct shop.py"""
    healthy()


def test_checks_the_tax_is_added():
    """Your tests check that price_with_tax() adds 20% tax"""
    catches("no_tax")
