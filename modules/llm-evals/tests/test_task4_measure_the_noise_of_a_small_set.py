"""Measure the noise of a small set"""

import math

from _checks import FLIPS, SE, TASK4, close, run, solution

from course.testing import expect, fail


def test_standard_error():
    """standard_error(p, n) is the square root of p * (1 - p) / n"""
    s = solution()
    got = run(s, "standard_error", 0.5, 100, task="Task 4", see=TASK4)
    if close(got, 0.0025):
        fail("standard_error(0.5, 100) gave 0.0025: that's p * (1 - p) / n before the square root. "
             "Take its square root: math.sqrt(p * (1 - p) / n).", see=SE)
    if close(got, 0.005):
        fail("standard_error(0.5, 100) gave 0.005: the square root goes over the WHOLE fraction, "
             "math.sqrt(p * (1 - p) / n), not math.sqrt(p * (1 - p)) / n.", see=SE)
    expect(close(got, 0.05),
           f"standard_error(0.5, 100) gave {got!r}, but it should be 0.05: math.sqrt(0.5 * 0.5 / 100).",
           see=SE)
    want = math.sqrt(11 / 13 * 2 / 13 / 13)
    got = run(s, "standard_error", 11 / 13, 13, task="Task 4", see=TASK4)
    expect(close(got, want),
           f"standard_error(11 / 13, 13) gave {got!r}, but it should be {want:.4f}. Use both "
           "parameters, p and n.", see=SE)
    got = run(s, "standard_error", 1.0, 13, task="Task 4", see=TASK4)
    expect(close(got, 0.0),
           f"standard_error(1.0, 13) gave {got!r}, but the formula gives 0 when every case passed.",
           see=SE)


def test_flips():
    """flips() lists the fixed and the broken cases, sorted"""
    s = solution()
    before = {"q30": True, "q12": False, "q07": True, "q17": False, "q06": True, "q20": False}
    after = {"q30": True, "q12": True, "q07": False, "q17": True, "q06": False, "q20": False}
    got = run(s, "flips", before, after, task="Task 4", see=TASK4)
    if not (isinstance(got, (tuple, list)) and len(got) == 2):
        fail(f"flips(before, after) should give back two values, the fixed list and the broken "
             f"list, so that `fixed, broken = flips(before, after)` works, but it gave back "
             f"{got!r:.120}. End with `return sorted(fixed), sorted(broken)`.", see=FLIPS)
    fixed, broken = got
    if not (isinstance(fixed, list) and isinstance(broken, list)):
        fail(f"flips() gave back {type(fixed).__name__} and {type(broken).__name__}: give back two "
             "lists, made with sorted(...), so the ids come out in a fixed order.", see=FLIPS)
    if (fixed, broken) == (["q06", "q07"], ["q12", "q17"]):
        fail("flips() gave the broken cases first. Give back (fixed, broken): fixed is False "
             "before and True after.", see=FLIPS)
    expect(sorted(fixed) == ["q12", "q17"],
           f"flips() said the fixed cases are {fixed}, but they're q12 and q17: False before, "
           "True after. A case that's True both times (q30) or False both times (q20) didn't "
           "flip.", see=FLIPS)
    expect(sorted(broken) == ["q06", "q07"],
           f"flips() said the broken cases are {broken}, but they're q06 and q07: True before, "
           "False after.", see=FLIPS)
    expect(fixed == ["q12", "q17"] and broken == ["q06", "q07"],
           f"flips() gave {fixed} and {broken}: the right cases, but not sorted. Use sorted(...), "
           "so the same results always print the same way.", see=FLIPS)
    same = run(s, "flips", before, before, task="Task 4", see=TASK4)
    expect(tuple(same) == ([], []),
           f"flips(before, before) gave {same!r}, but nothing flips between a result and itself: "
           "([], []).", see=FLIPS)
