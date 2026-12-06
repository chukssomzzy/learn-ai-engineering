"""Shared helpers for this module's task checks (not a test file itself)."""

from course.testing import call, expect, get_function, load_solution


def fn(name):
    """Load solution.py fresh and fetch one function from it."""
    return get_function(load_solution("solution.py"), name)


def check(func, args, expected, see):
    """Call func(*args) and compare with expected, explaining a missing return first."""
    got = call(func, *args)
    shown = ", ".join(repr(a) for a in args)
    if got is None and expected is not None:
        expect(
            False,
            f"{func.__name__}({shown}) gave back None, which means no `return` line ran for this "
            "input. Check that every path through your function ends in a return (did you forget "
            "an else?), and that you used return, not print().",
            see="lesson.md#return-vs-print",
        )
    expect(
        got == expected,
        f"{func.__name__}({shown}) should return {expected!r}, but it returned {got!r}.",
        see=see,
    )
    return got
