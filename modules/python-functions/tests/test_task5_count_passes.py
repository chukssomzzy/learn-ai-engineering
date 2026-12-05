"""Count the passes"""

from pathlib import Path

from _checks import check

from course.testing import call, expect, fail, get_function, load_solution

SEE = "lesson.md#repeating-for-loops"
STARTER_FUNCTIONS = {"greet", "grade", "initials", "report_line", "best_score"}


def count_passes_function():
    module = load_solution("solution.py")
    source = Path(module.__file__).read_text()
    if not hasattr(module, "count_passes") and "def count_passes(" not in source:
        found = {n for n, v in vars(module).items() if callable(v) and not n.startswith("_")}
        if found <= STARTER_FUNCTIONS:
            fail(
                "count_passes() isn't written yet. This one has no def line: write the whole "
                "function yourself under its comment in solution.py, starting with "
                "def count_passes(scores): at the very left edge of the line.",
                see="lesson.md#task-5-count-the-passes",
            )
    return get_function(module, "count_passes")  # explains misspelled or indented defs


def test_count_passes_counts_every_score():
    """count_passes() looks at every score"""
    count_passes = count_passes_function()
    got = call(count_passes, [80, 80, 80])
    expect(
        got != 1,
        "count_passes([80, 80, 80]) returned 1: only the first score was counted. "
        "Is your return indented inside the loop? It belongs after the loop, lined up with for.",
        see="lesson.md#return-ends-the-function",
    )
    check(count_passes, ([80, 80, 80],), 3, SEE)
    check(count_passes, ([95, 40, 72],), 2, SEE)
    check(count_passes, ([100, 90, 50, 0, 85],), 3, SEE)


def test_count_passes_pass_mark():
    """count_passes() counts 70 as a pass and 69 as a fail"""
    count_passes = count_passes_function()
    got = call(count_passes, [70])
    expect(
        got != 0,
        "count_passes([70]) returned 0, but 70 is a pass (it's a C). "
        "Use score >= 70, not score > 70.",
        see="lesson.md#making-decisions-if",
    )
    check(count_passes, ([70],), 1, SEE)
    got = call(count_passes, [69])
    expect(
        got != 1,
        "count_passes([69]) returned 1, but 69 is a fail (it's an F). A pass is 70 or more.",
        see="lesson.md#making-decisions-if",
    )
    check(count_passes, ([69],), 0, SEE)


def test_count_passes_empty_list():
    """count_passes([]) is 0"""
    count_passes = count_passes_function()
    check(count_passes, ([],), 0, SEE)
