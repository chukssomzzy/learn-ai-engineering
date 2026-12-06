"""Rank the class"""

from _checks import (
    NAMES, RANKED, SCORES, TIED, TRICKY_CLASSES, attempt, check, crashed, fn, fresh, no_return, shown,
    source,
)

from course.testing import expect, fail

SEE = "lesson.md#lists-inside-lists"
SORTING = "lesson.md#sort-vs-sorted"
CHANGING = "lesson.md#changing-a-list-changes-it-everywhere"
LOOP = "lesson.md#building-a-list-in-a-loop"
METHODS = "lesson.md#list-methods"

CLASS = (NAMES, SCORES)
OTHER = (("Di", "Eve", "Al"), (55, 99, 70))

SORT_NONE = (
    "{call} {what}. .sort() sorts a list in place and gives back None, so storing or returning "
    "its result (x = x.sort() or return x.sort()) loses your list. Use sorted(pairs, "
    "reverse=True) instead: it gives back a new sorted list you can store."
)


def unchanged(ranked, cls):
    """Call ranked() on copies of cls and fail if it changed them. Returns (result, error)."""
    names, scores = fresh(cls)
    got, exc = attempt(ranked, names, scores)
    for label, before, after in (("names", cls[0], names), ("scores", cls[1], scores)):
        expect(
            list(before) == after,
            f"ranked() changed the {label} list it was given: before the call it was "
            f"{list(before)!r}, afterwards it was {after!r}. A function gets the caller's own "
            "list, not a copy, so .sort(), .reverse(), .pop() or .remove() on it changes the "
            "teacher's class list too. Build your own list of [score, name] pairs and sort that "
            "with sorted(pairs, reverse=True).",
            see=CHANGING,
        )
    return got, exc


def checked_ranked(ranked):
    """Explain the likely mistakes first, so every check below reports the same problem.

    For the sample class, each mistake gives a different answer: lowest first, sorted by
    name (A to Z or Z to A), not sorted at all, pairs or scores instead of names, and one
    name only: the first (Linus or Grace: a return inside a loop) or the last (Bo or Cy:
    a start value inside a loop).
    """
    got, exc = unchanged(ranked, CLASS)
    src = source(ranked)
    if exc is not None and "NoneType" in str(exc) and (".sort(" in src or ".reverse(" in src):
        fail(SORT_NONE.format(call=shown(ranked, CLASS),
                              what=f"crashed with {type(exc).__name__}: {exc}"), see=SORTING)
    if exc is not None:
        crashed(ranked, CLASS)
    if got is None and (".sort(" in src or ".reverse(" in src):
        fail(SORT_NONE.format(call=shown(ranked, CLASS), what="gave back None"), see=SORTING)
    if got is None:
        no_return(ranked, CLASS)
    if not isinstance(got, list) or not got:
        return
    if isinstance(got[0], list):
        fail(
            f"{shown(ranked, CLASS)} returned {got!r}: those are the sorted pairs, in the right "
            "order. Now return just the names: item 1 of each pair, e.g. "
            "[pair[1] for pair in in_order].",
            see=SEE,
        )
    if all(isinstance(x, (int, float)) for x in got):
        fail(
            f"{shown(ranked, CLASS)} returned {got!r}: those are scores, but the teacher wants "
            "the names. Sort [score, name] pairs so each name stays with its score, then take "
            "the names out.",
            see=SEE,
        )
    expect(
        got != RANKED[::-1],
        f"{shown(ranked, CLASS)} returned {got!r}: that's lowest first. Sort with "
        "reverse=True for the highest score first.",
        see=SORTING,
    )
    expect(
        got not in (sorted(NAMES), sorted(NAMES, reverse=True)),
        f"{shown(ranked, CLASS)} returned {got!r}: that's sorted by NAME, not by score. Lists "
        "sort by their first item, so make each pair [score, name], with the score first.",
        see=SEE,
    )
    expect(
        got != list(NAMES),
        f"{shown(ranked, CLASS)} returned the names in class order: nothing was sorted. "
        "sorted() gives back a NEW list and doesn't change the one you give it, so store its "
        "answer and use that: in_order = sorted(pairs, reverse=True).",
        see=SORTING,
    )
    if len(got) == 1 and got[0] in ("Linus", "Grace"):
        fail(
            f"{shown(ranked, CLASS)} returned {got!r}: only one name, the first one, so a loop "
            "stopped after its first pass. Is a return indented inside a loop? It belongs after "
            "the loop, lined up with for.",
            see=LOOP,
        )
    if len(got) == 1 and got[0] in ("Bo", "Cy"):
        fail(
            f"{shown(ranked, CLASS)} returned {got!r}: only one name, the LAST one, because each "
            "pass of a loop throws away what came before. Is pairs = [] (or your names list) "
            "indented inside the loop? Move it above the for, lined up with it, so it runs once.",
            see=LOOP,
        )


def test_ranked_leaves_the_lists_alone():
    """ranked() doesn't change the lists it's given"""
    ranked = fn("ranked")
    checked_ranked(ranked)
    unchanged(ranked, OTHER)


def test_ranked_highest_first():
    """ranked() puts the highest score first"""
    ranked = fn("ranked")
    checked_ranked(ranked)
    check(ranked, CLASS, RANKED, SEE)


def test_ranked_any_class():
    """ranked() works for any class"""
    ranked = fn("ranked")
    checked_ranked(ranked)
    check(ranked, OTHER, ["Eve", "Al", "Di"], SEE)
    check(ranked, (["Ada"], [80]), ["Ada"], SEE)
    check(ranked, ([], []), [], SEE)


def counted(items):
    """['Bo', 'Ada', 'Ada'] -> {'Bo': 1, 'Ada': 2}, keeping first-seen order."""
    return {x: items.count(x) for x in items}


def test_ranked_tied_scores():
    """ranked() keeps every student when scores tie"""
    ranked = fn("ranked")
    checked_ranked(ranked)
    for cls, right in TRICKY_CLASSES:
        got, exc = unchanged(ranked, cls)
        if exc is not None:
            crashed(ranked, cls)
        if got is None:
            no_return(ranked, cls)
        names = list(cls[0])
        if not isinstance(got, list) or not all(isinstance(x, str) for x in got):
            fail(f"{shown(ranked, cls)} should return {right[0]!r}, but it returned {got!r}.",
                 see=SEE)
        want, have = counted(names), counted(got)
        repeated = [n for n in have if have[n] > want.get(n, 0)]
        missing = [n for n in want if have.get(n, 0) < want[n]]
        if cls == TIED and len(got) == len(names) and repeated and missing:
            fail(
                f"{shown(ranked, cls)} returned {got!r}: {' and '.join(repeated)} more than once "
                f"and {' and '.join(missing)} not at all. Ada and Cy both scored 80, and "
                "scores.index(80) always finds the FIRST 80 (Ada's, at position 0), so looking "
                "each name up with .index() gives Ada for both 80s. Build [score, name] pairs "
                "instead, so each name travels with its own score, then sort the pairs.",
                see=METHODS,
            )
        if repeated or missing:
            two_adas = " (this class has two different students called Ada)" if cls != TIED else ""
            fail(
                f"{shown(ranked, cls)} returned {got!r}, but every student must come back exactly "
                f"once{two_adas}: {len(names)} students, so {len(names)} names. Make one "
                "[score, name] pair per student with zip(names, scores), sort the pairs, and "
                "take every name back out.",
                see=SEE,
            )
        either = " or ".join(repr(r) for r in right)
        tie_note = " (Ada and Cy tied, so either order is fine)" if cls == TIED else ""
        expect(
            got in right,
            f"{shown(ranked, cls)} should return {either}{tie_note}, highest score first, but it "
            f"returned {got!r}.",
            see=SEE,
        )
