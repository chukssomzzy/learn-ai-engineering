"""Test the discount and the cart"""

from _checks import catches


def test_checks_the_discount_is_taken_off():
    """Your tests check that apply_discount() takes the percent off the price"""
    catches("discount_amount")


def test_checks_the_quantity_counts():
    """Your tests check that cart_total() multiplies each price by its quantity"""
    catches("ignores_quantity")


def test_checks_every_item_counts():
    """Your tests check that cart_total() adds up every item"""
    catches("last_item_only")
