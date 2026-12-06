"""Check that bad discounts raise an error"""

from _checks import catches


def test_checks_over_100_is_refused():
    """Your tests check that a discount over 100% raises ValueError"""
    catches("accepts_over_100")


def test_checks_negative_is_refused():
    """Your tests check that a negative discount raises ValueError"""
    catches("accepts_negative")
