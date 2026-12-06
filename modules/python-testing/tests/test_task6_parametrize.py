"""Test many prices at once"""

import re
from collections import Counter

from _checks import PARAMETRIZE, REL, catches, healthy, preflight

from course.testing import expect, fail

OPTIONAL = True


def test_has_a_parametrized_test():
    """test_shop.py has a parametrized test with at least 3 cases"""
    text = preflight()
    run = healthy()
    if "parametrize" not in text:
        fail(f"{REL} has no parametrized test yet. Put @pytest.mark.parametrize(...) on the line "
             "above a test, with a list of at least 3 (price, expected) pairs.", see=PARAMETRIZE)
    counts = Counter(m.group(1) for c in run.cases if (m := re.match(r"(\w+)\[", c.name)))
    if not counts:
        fail("Your @pytest.mark.parametrize line didn't make any cases. Check it's directly above "
             "the def, spelled parametrize, with a list of pairs after the names.", see=PARAMETRIZE)
    name, most = counts.most_common(1)[0]
    expect(most >= 3,
           f"Your parametrized test {name} runs {most} case{'s' if most != 1 else ''}. Give its "
           "list at least 3 (price, expected) pairs.", see=PARAMETRIZE)


def test_checks_rounding():
    """Your tests check that price_with_tax() rounds to the nearest penny"""
    catches("truncates")
