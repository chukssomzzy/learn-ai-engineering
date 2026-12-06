"""Number the top students"""

from _checks import (
    NAMES, RANKED, SCORES, TIED, attempt, check, crashed, fresh, needs, no_return, ranks_tricky_classes,
    shown,
)

from course.testing import call, expect, fail, get_function, load_solution

SLICING = "lesson.md#slicing-a-piece-of-a-list"
NUMBERING = "lesson.md#looping-with-positions-enumerate"
LOOP = "lesson.md#building-a-list-in-a-loop"
FUNCTIONS = "lesson.md#functions"
RANK_TASK = "lesson.md#task-3-rank-the-class"

CLASS = (NAMES, SCORES)


def name_part(line):
    """'1. Grace' -> 'Grace' (and 'Grace' -> 'Grace')."""
    return line.split(" ", 1)[-1] if isinstance(line, str) else line


def checked_top(top_n):
    """Explain the likely mistakes first, so every check below reports the same problem.

    The ranked class is Grace, Ada, Bo, Linus, Cy, so for n = 3 each slicing mistake picks
    different names: [:n-1] two, [:n+1] four, [1:n] or [1:n+1] skip Grace, [-n:] the
    bottom of the class, [n:] everybody after the top n. A return inside the loop keeps only '1. Grace'; lines = []
    inside the loop keeps only '3. Bo'.
    """
    args = (*CLASS, 3)
    got, exc = attempt(top_n, *fresh(args))
    if exc is not None:
        crashed(top_n, args)
    if got is None:
        no_return(top_n, args)
    if not isinstance(got, list) or not all(isinstance(line, str) for line in got):
        return
    expect(
        got != RANKED[:3],
        f"{shown(top_n, args)} returned {got!r}: the right students, but each line needs its "
        "place number too, like '1. Grace'. Loop with enumerate(..., start=1) and append "
        "f\"{place}. {name}\".",
        see=NUMBERING,
    )
    expect(
        not (got and got[0].startswith("0")),
        f"{shown(top_n, args)} returned {got!r}: the numbers start at 0. enumerate() counts "
        "from 0 unless you tell it otherwise: use enumerate(..., start=1).",
        see=NUMBERING,
    )
    expect(
        got != ["1. Grace"],
        f"{shown(top_n, args)} returned ['1. Grace']: only the first line, so the function "
        "stopped after one pass of the loop. Is your return indented inside the loop? It "
        "belongs after the loop, lined up with for.",
        see=LOOP,
    )
    expect(
        got != ["3. Bo"],
        f"{shown(top_n, args)} returned ['3. Bo']: only the LAST line was kept, because each "
        "pass of the loop throws away the lines from before. Is lines = [] indented inside the "
        "loop? Move it above the for, lined up with it, so it runs once.",
        see=LOOP,
    )
    names = [name_part(line) for line in got]
    slices = [
        (RANKED[:2], "only 2 students: one too few. [:n] already gives the first n items "
                     "(it stops just before position n), so don't subtract 1"),
        (RANKED[:4], "4 students: one too many. [:n] gives exactly the first n items, so "
                     "don't add 1"),
        (RANKED[1:3], "it skipped Grace, the top student. The first item is at position 0, "
                      "so slice from the front: [:n]"),
        (RANKED[1:4], "it skipped Grace, the top student. The first item is at position 0, "
                      "so slice from the front: [:n]"),
        (RANKED[-3:], "that's the bottom of the class: [-n:] takes the LAST n items. Take the "
                      "first n with [:n]"),
        (RANKED[3:], "that's everybody after the top 3: [n:] starts AT position n. Take the "
                     "first n with [:n]"),
    ]
    for wrong, why in slices:
        expect(names != wrong, f"{shown(top_n, args)} returned {got!r}: {why}.", see=SLICING)


def checked_function():
    module = load_solution("solution.py")
    needs(module, "top_n", "ranked", 3, CLASS, RANKED, RANK_TASK)
    if not ranks_tricky_classes(get_function(module, "ranked")):
        fail("top_n() uses ranked() from Task 3, which isn't working yet: it loses a student "
             "when two scores tie (or two students share a name). Get Task 3 passing first.",
             see=RANK_TASK)
    return module, get_function(module, "top_n")


def test_top_three():
    """top_n(names, scores, 3) gives the numbered top three"""
    _, top_n = checked_function()
    checked_top(top_n)
    check(top_n, (*CLASS, 3), ["1. Grace", "2. Ada", "3. Bo"], SLICING)


def test_top_n_any_n():
    """top_n() works for any n, even one bigger than the class"""
    _, top_n = checked_function()
    checked_top(top_n)
    check(top_n, (*CLASS, 1), ["1. Grace"], SLICING)
    check(top_n, (*CLASS, 2), ["1. Grace", "2. Ada"], SLICING)
    check(top_n, (*CLASS, 5), ["1. Grace", "2. Ada", "3. Bo", "4. Linus", "5. Cy"], SLICING)
    check(top_n, (*CLASS, 0), [], SLICING)
    too_many = (*CLASS, 10)
    got, exc = attempt(top_n, *fresh(too_many))
    if isinstance(exc, IndexError):
        fail(
            f"{shown(top_n, too_many)} crashed with IndexError: {exc}. The class has only 5 "
            "students, so there's no 10th one to look up. A slice never goes past the end of a "
            "list: ranked(names, scores)[:n] gives everybody when n is too big.",
            see=SLICING,
        )
    if exc is not None:
        crashed(top_n, too_many)
    check(top_n, too_many, ["1. Grace", "2. Ada", "3. Bo", "4. Linus", "5. Cy"], SLICING)
    tied = (*TIED, 3)
    got = call(top_n, *fresh(tied))
    right = (["1. Bo", "2. Ada", "3. Cy"], ["1. Bo", "2. Cy", "3. Ada"])
    expect(
        got in right,
        f"{shown(top_n, tied)} should return {right[0]!r} or {right[1]!r} (Ada and Cy tied, so "
        f"either order is fine), but it returned {got!r}.",
        see=NUMBERING,
    )


def test_top_n_uses_your_ranked():
    """top_n() calls your ranked()"""
    module, top_n = checked_function()
    checked_top(top_n)  # a wrong answer shows as "same problem as above"
    check(top_n, (*CLASS, 3), ["1. Grace", "2. Ada", "3. Bo"], SLICING)
    # Swap in a stand-in ranked(): if top_n() really calls it, its names show up.
    module.ranked = lambda names, scores: ["Xi", "Yu", "Zoe", "Wu"]
    got = call(top_n, *fresh((*CLASS, 2)))
    expect(
        got == ["1. Xi", "2. Yu"],
        "top_n() gets the right answer, but doesn't call your ranked() function. Start from "
        "ranked(names, scores) instead of sorting the class again.",
        see=FUNCTIONS,
    )
