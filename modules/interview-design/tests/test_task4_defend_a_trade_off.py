"""Defend a trade-off"""

from _checks import (
    COST_LABEL, TASK4, baseline_cost_per_1000, estimates_module, first_number, money_after,
    require, require_sections, section_starting_with,
)

from course.testing import expect, fail


def tradeoff_doc():
    return require("tradeoff.md", TASK4)


def alternative(text, letter):
    heading, lines = section_starting_with(text, f"Alternative {letter}")
    if heading is None:
        fail(f"tradeoff.md has no \"## Alternative {letter}: ...\" section. Name two real "
             "alternatives for one decision in your design.", see=TASK4)
    return heading, lines


def test_two_alternatives_each_state_a_cost_per_1000_requests():
    """tradeoff.md names Alternative A and Alternative B, each with a cost per 1,000 requests"""
    text = tradeoff_doc()
    for letter in "AB":
        heading, lines = alternative(text, letter)
        cost = money_after("\n".join(lines), COST_LABEL)
        if cost is None:
            fail(f"\"## {heading}\" has no {COST_LABEL} line. Add one, with a dollar figure "
                 "computed from your estimates.py.", see=TASK4)


def test_one_alternatives_cost_matches_estimates_py():
    """one alternative's cost per 1,000 requests matches your own estimates.py, not a guess"""
    text = tradeoff_doc()
    costs = []
    for letter in "AB":
        _, lines = alternative(text, letter)
        costs.append(money_after("\n".join(lines), COST_LABEL))
    expected = baseline_cost_per_1000(estimates_module())
    expect(any(c is not None and abs(c - expected) < 0.02 for c in costs),
           f"Neither alternative's {COST_LABEL} (${costs[0]}, ${costs[1]}) matches what your own "
           f"estimates.py computes for your design (${expected:.2f} per 1,000 requests). At "
           "least one of the two should be your design's own number, not invented.", see=TASK4)


def test_decision_names_an_alternative():
    """Decision names Alternative A or Alternative B"""
    text = tradeoff_doc()
    canon = require_sections(text, ("Decision", "Flip condition"), "tradeoff.md", TASK4)
    body = "\n".join(canon["Decision"]).lower()
    expect("alternative a" in body or "alternative b" in body,
           "tradeoff.md's Decision section doesn't name which alternative you'd ship. Say "
           "\"Alternative A\" or \"Alternative B\".", see=TASK4)


def test_flip_condition_names_a_number():
    """Flip condition states, with a number, what would change the decision"""
    text = tradeoff_doc()
    canon = require_sections(text, ("Decision", "Flip condition"), "tradeoff.md", TASK4)
    body = "\n".join(canon["Flip condition"])
    expect(first_number(body) is not None,
           "tradeoff.md's Flip condition section has no number in it. State a concrete "
           "threshold, like \"if traffic passed 100,000 requests a day\".", see=TASK4)
