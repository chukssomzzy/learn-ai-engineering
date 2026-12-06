"""Test the edge cases"""

from _checks import catches


def test_checks_the_empty_cart():
    """Your tests check that an empty cart costs 0"""
    catches("empty_cart_crash")


def test_checks_a_zero_discount():
    """Your tests check that a 0% discount is allowed"""
    catches("rejects_zero")


def test_checks_a_full_discount():
    """Your tests check that a 100% discount is allowed"""
    catches("rejects_hundred")
