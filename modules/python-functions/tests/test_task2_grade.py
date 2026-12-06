"""Turn a score into a grade"""

import ast
import inspect
import textwrap

from _checks import check, fn

from course.testing import call, expect

SEE = "lesson.md#making-decisions-if"


def uses_separate_ifs(func):
    """True if the function's conditions are separate `if` lines that set a value.

    Each separate `if` runs, so a later one (score >= 70) overwrites the letter an earlier
    one (score >= 90) set. Separate ifs that `return` straight away are fine.
    """
    try:
        tree = ast.parse(textwrap.dedent(inspect.getsource(func)))
    except (OSError, TypeError, SyntaxError):
        return False
    body = tree.body[0].body if tree.body and isinstance(tree.body[0], ast.FunctionDef) else []
    ifs = [s for s in body if isinstance(s, ast.If)]
    returns_now = [any(isinstance(n, ast.Return) for s in i.body for n in ast.walk(s)) for i in ifs]
    return len(ifs) >= 2 and not all(returns_now[:-1])


def checked_order(grade):
    """Explain a wrong grade(95) first, so both checks report the same problem."""
    got = call(grade, 95)
    if got in ("B", "C"):
        expect(
            not uses_separate_ifs(grade),
            f"grade(95) returned {got!r}. Your conditions are separate if lines, and Python runs "
            "every one of them: score >= 90 sets the letter, then a later if (score >= 80 or "
            "score >= 70) is also True and overwrites it. Use elif for every condition after the "
            "first, so Python stops at the first one that's True.",
            see=SEE,
        )
    expect(
        got not in ("B", "C"),
        f"grade(95) returned {got!r}. Python runs the first condition that's True, so check the "
        "highest score first (score >= 90), then the next one down.",
        see=SEE,
    )


def test_grade_order():
    """grade() checks the highest grade first"""
    checked_order(fn("grade"))


def test_grade_every_score():
    """grade() gives the right letter for every score"""
    grade = fn("grade")
    checked_order(grade)
    for score, expected in [(95, "A"), (100, "A"), (90, "A"), (89, "B"), (80, "B"), (75, "C"),
                            (70, "C"), (69, "F"), (42, "F"), (0, "F")]:
        check(grade, (score,), expected, SEE)
