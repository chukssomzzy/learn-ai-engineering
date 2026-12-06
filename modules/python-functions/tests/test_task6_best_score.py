"""Find the best score"""

from _checks import check, fn

from course.testing import call, expect, fail

OPTIONAL = True
SEE = "lesson.md#repeating-for-loops"


def checked_loop(best_score):
    """Catch the loop mistakes first, so both checks report the same problem.

    [80, 95, 70] and [70, 95, 80] tell them apart: a return inside the loop gives the
    first score (80, 70); best = scores[0] inside the loop forgets 95 (80, 80); best
    replaced on every pass gives the last score (70, 80); a < comparison gives the
    lowest (70, 70).
    """
    got = call(best_score, [80, 95, 70])
    if got not in (70, 80):
        return
    other = call(best_score, [70, 95, 80])
    expect(
        (got, other) != (80, 70),
        "best_score([80, 95, 70]) returned 80, the first score: the function stopped after one "
        "pass of the loop. Is your return indented inside the loop? It belongs after the loop, "
        "lined up with for.",
        see="lesson.md#return-ends-the-function",
    )
    expect(
        (got, other) != (80, 80),
        "best_score([80, 95, 70]) returned 80: it found 95, then forgot it. Is best = scores[0] "
        "indented inside the loop? Then best goes back to the first score on every pass. Move "
        "it above the for, lined up with it, so it runs once.",
        see=SEE,
    )
    expect(
        (got, other) != (70, 80),
        "best_score([80, 95, 70]) returned 70, the LAST score: best is replaced on every pass of "
        "the loop. Check that best = scores[0] is above the for (not inside it), and that you only "
        "store a score when it's bigger than the best so far: if score > best:",
        see=SEE,
    )
    expect(
        (got, other) != (70, 70),
        "best_score([80, 95, 70]) returned 70, the LOWEST score. Your comparison is the wrong "
        "way round: keep a score when it's bigger (>) than the best so far.",
        see=SEE,
    )
    if got == 80:
        fail(
            "best_score([80, 95, 70]) returned 80, the first score: it never kept 95. Two lines "
            "must sit outside the loop, lined up with for: best = scores[0] before it, and "
            "return best after it.",
            see=SEE,
        )


def test_best_score_looks_at_every_score():
    """best_score() looks at every score"""
    best_score = fn("best_score")
    checked_loop(best_score)
    check(best_score, ([80, 95, 70],), 95, SEE)


def test_best_score_finds_the_highest():
    """best_score() finds the highest score"""
    best_score = fn("best_score")
    checked_loop(best_score)
    got = call(best_score, [88, 42, 60])
    expect(
        got != 42,
        "best_score([88, 42, 60]) returned 42, the LOWEST score. Your comparison is the wrong "
        "way round: keep a score when it's bigger (>) than the best so far.",
        see=SEE,
    )
    for scores, expected in [([88, 42, 60], 88), ([10, 20, 30], 30), ([55], 55), ([60, 60], 60), ([0, 0], 0)]:
        check(best_score, (scores,), expected, SEE)
