"""Turn a score into a grade"""

from _checks import check, fn

from course.testing import call, expect


def test_grade_order():
    """grade() checks the highest grade first"""
    grade = fn("grade")
    got = call(grade, 95)
    expect(
        got not in ("B", "C"),
        f"grade(95) returned {got!r}. Python runs the first condition that's True, so check the "
        "highest score first (score >= 90), then the next one down.",
        see="lesson.md#making-decisions-if",
    )


def test_grade_every_score():
    """grade() gives the right letter for every score"""
    grade = fn("grade")
    for score, expected in [(95, "A"), (100, "A"), (90, "A"), (89, "B"), (80, "B"), (75, "C"),
                            (70, "C"), (69, "F"), (42, "F"), (0, "F")]:
        check(grade, (score,), expected, "lesson.md#making-decisions-if")
