"""Find the class average"""

from _checks import attempt, crashed, fn, no_return, shown

from course.testing import expect, fail

SEE = "lesson.md#adding-up-sum-min-and-max"
LOOP = "lesson.md#building-a-list-in-a-loop"


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def close(got, expected):
    return is_number(got) and abs(got - expected) < 1e-9


def checked_loop(average):
    """Catch the loop mistakes first, so every check below reports the same problem.

    Only learners who add up with a loop can make these. For [60, 90, 90] (mean 80):
    a return inside the loop divides only the first score (60 / 3 = 20); a total = 0
    inside the loop keeps only the last one (90 / 3 = 30); no division at all gives 240.
    """
    got, exc = attempt(average, [60, 90, 90])
    if exc is not None or not is_number(got):
        return
    expect(
        not close(got, 20),
        "average([60, 90, 90]) returned 20, which is 60 / 3: only the FIRST score was added "
        "up, so the function stopped after one pass of the loop. Is your return indented "
        "inside the loop? It belongs after the loop, lined up with for. (Or use sum(scores), "
        "which adds up the whole list for you.)",
        see=LOOP,
    )
    expect(
        not close(got, 30),
        "average([60, 90, 90]) returned 30, which is 90 / 3: only the LAST score was kept. Is "
        "total = 0 indented inside the loop? Then the total starts again at 0 for every score. "
        "Move it above the for, lined up with it. (Or use sum(scores), which adds up the whole "
        "list for you.)",
        see=LOOP,
    )
    expect(
        not close(got, 240),
        "average([60, 90, 90]) returned 240: that's the total. Divide it by how many scores "
        "there are: sum(scores) / len(scores).",
        see=SEE,
    )


ROUNDED_DOWN = (
    "{call} returned {got!r}, but the exact answer is {expected!r}: your answer was rounded down "
    "to a whole number. // (and int()) throw away what's after the decimal point. Divide with a "
    "single /."
)
ROUNDED = (
    "{call} returned {got!r}, but the exact answer is {expected!r}. Don't round the average: "
    "return exactly what sum(scores) / len(scores) gives."
)


def checked_rounding(average):
    """[90, 85] tells rounding mistakes apart: // or int() give 87, round() gives 88."""
    got, exc = attempt(average, [90, 85])
    if exc is not None or not is_number(got):
        return
    words = dict(call=shown(average, ([90, 85],)), got=got, expected=87.5)
    expect(not close(got, 87), ROUNDED_DOWN.format(**words), see=SEE)
    expect(not close(got, 88), ROUNDED.format(**words), see=SEE)


def check_mean(average, scores, expected):
    """average(scores) should be `expected`; explain rounding before a plain mismatch."""
    got, exc = attempt(average, list(scores))
    if exc is not None:
        crashed(average, (scores,))
    if got is None:
        no_return(average, (scores,))
    if is_number(got) and not close(got, expected):
        expect(
            not any(close(got, round(expected, digits)) for digits in (0, 1, 2))
            and got != int(expected),
            ROUNDED.format(call=shown(average, (scores,)), got=got, expected=expected)
            + " (// and int() round too: divide with a single /.)",
            see=SEE,
        )
    expect(
        close(got, expected),
        f"{shown(average, (scores,))} should return {expected!r}, but it returned {got!r}.",
        see=SEE,
    )


def checked_average(average):
    """Every check starts here, so they all report the same problem first."""
    checked_loop(average)
    checked_rounding(average)


def test_average_uses_every_score():
    """average() adds up every score"""
    average = fn("average")
    checked_average(average)
    check_mean(average, [60, 90, 90], 80)
    check_mean(average, [72, 91, 98, 60, 85], 81.2)


def test_average_is_exact():
    """average() gives the exact answer, not a rounded one"""
    average = fn("average")
    checked_average(average)
    check_mean(average, [90, 85], 87.5)
    check_mean(average, [70, 80, 91], 241 / 3)
    check_mean(average, [72], 72)


def test_average_of_empty_class():
    """average([]) is 0"""
    average = fn("average")
    checked_loop(average)  # total = 0 inside the loop crashes on [] (total never set)
    got, exc = attempt(average, [])
    if isinstance(exc, ZeroDivisionError):
        fail(
            "average([]) crashed with ZeroDivisionError: an empty list has len() 0, and Python "
            "can't divide by 0. Before dividing, check for an empty list and return 0: "
            "if len(scores) == 0: return 0",
            see=SEE,
        )
    if isinstance(exc, ValueError) and ("max" in str(exc) or "min" in str(exc)):
        fail(
            f"average([]) crashed with ValueError: {exc}. An empty class has no scores at all, "
            "so check for an empty list first and return 0: if len(scores) == 0: return 0",
            see=SEE,
        )
    if exc is not None:
        crashed(average, ([],))
    expect(
        got is not None,
        "average([]) gave back None. An empty class has an average of 0, so write return 0 "
        "(not just return) for an empty list.",
        see=SEE,
    )
    expect(
        is_number(got) and got == 0,
        f"average([]) should return 0, but it returned {got!r}.",
        see=SEE,
    )
