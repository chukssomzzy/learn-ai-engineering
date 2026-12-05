"""Find the best score"""

from _checks import check, fn

from course.testing import call, expect

OPTIONAL = True
SEE = "lesson.md#repeating-for-loops"


def test_best_score_looks_at_every_score():
    """best_score() looks at every score"""
    best_score = fn("best_score")
    got = call(best_score, [80, 95, 70])
    expect(
        got != 80,
        "best_score([80, 95, 70]) returned 80, the first score: it never moved on. Check that "
        "your return is after the loop (not inside it), and that you store a bigger score when "
        "you find one.",
        see="lesson.md#return-ends-the-function",
    )
    check(best_score, ([80, 95, 70],), 95, SEE)


def test_best_score_finds_the_highest():
    """best_score() finds the highest score"""
    best_score = fn("best_score")
    got = call(best_score, [88, 42, 60])
    expect(
        got != 42,
        "best_score([88, 42, 60]) returned 42, the LOWEST score. Your comparison is the wrong "
        "way round: keep a score when it's bigger (>) than the best so far.",
        see=SEE,
    )
    for scores, expected in [([88, 42, 60], 88), ([10, 20, 30], 30), ([55], 55), ([60, 60], 60), ([0, 0], 0)]:
        check(best_score, (scores,), expected, SEE)
