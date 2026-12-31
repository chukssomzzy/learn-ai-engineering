"""The bad day"""

import re

from _checks import (
    COST_LABEL, FALLBACK_COST_LABEL, TASK7, money_after, require, require_sections,
    section_starting_with,
)

from course.testing import expect, fail

OPTIONAL = True

SECTIONS = ("Fallback design", "Fallback cost", "What degrades")


def bad_day_doc():
    return require("bad_day.md", TASK7)


def chosen_alternative_cost() -> float | None:
    """The cost tradeoff.md's Decision section names, from whichever alternative it picked."""
    text = require("tradeoff.md", TASK7)
    canon = require_sections(text, ("Decision",), "tradeoff.md", TASK7)
    body = "\n".join(canon["Decision"]).lower()
    letter = "A" if "alternative a" in body else "B" if "alternative b" in body else None
    if letter is None:
        return None
    _, lines = section_starting_with(text, f"Alternative {letter}")
    return money_after("\n".join(lines or []), COST_LABEL)


def test_bad_day_has_its_three_sections():
    """bad_day.md has Fallback design, Fallback cost and What degrades"""
    require_sections(bad_day_doc(), SECTIONS, "bad_day.md", TASK7)


def test_fallback_cost_is_a_real_number_different_from_the_main_design():
    """Fallback cost states a number, different from tradeoff.md's chosen design's own cost"""
    canon = require_sections(bad_day_doc(), SECTIONS, "bad_day.md", TASK7)
    fallback = money_after("\n".join(canon["Fallback cost"]), FALLBACK_COST_LABEL)
    if fallback is None:
        fail(f"bad_day.md's Fallback cost section has no {FALLBACK_COST_LABEL} line. Compute "
             "it from estimates.py, for your fallback's own numbers.", see=TASK7)
    main = chosen_alternative_cost()
    expect(main is None or abs(fallback - main) > 0.001,
           f"bad_day.md's fallback cost (${fallback}) is the same as tradeoff.md's main design "
           f"(${main}). A fallback (a cheaper model, say, or no retrieval) should cost something "
           "different -- recompute it from estimates.py with your fallback's own numbers.",
           see=TASK7)


def test_what_degrades_lists_at_least_two_things():
    """What degrades names at least 2 concrete things a user notices"""
    canon = require_sections(bad_day_doc(), SECTIONS, "bad_day.md", TASK7)
    lines = [l for l in canon["What degrades"] if re.match(r"^\s*([-*]|\d+[.)])\s*\S", l)]
    expect(len(lines) >= 2,
           "bad_day.md's What degrades section lists fewer than 2 things. Add bullet points "
           "(- or *), each naming something concrete a user would notice.", see=TASK7)
