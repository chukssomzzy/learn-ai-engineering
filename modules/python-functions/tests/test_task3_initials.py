"""Build a student's initials"""

from _checks import check, fn

from course.testing import call, expect

SEE = "lesson.md#repeating-for-loops"


def checked_loop(initials):
    """Catch the two loop mistakes first, so every check below reports the same problem.

    A return inside the loop stops after the FIRST word ('A.'); a result = "" inside
    the loop (or result = ... instead of result = result + ...) keeps only the LAST
    word ('L.').
    """
    for name, first_only, last_only in [("Ada Lovelace", "A.", "L."),
                                        ("grace brewster hopper", "G.", "H.")]:
        got = call(initials, name)
        shout = got.upper() if isinstance(got, str) else got
        expect(
            shout != first_only,
            f"initials({name!r}) returned {got!r}: only the first word was used, so the "
            "function stopped after one pass of the loop. Is your return indented inside the "
            "loop? It belongs after the loop, lined up with for.",
            see="lesson.md#return-ends-the-function",
        )
        expect(
            shout != last_only,
            f"initials({name!r}) returned {got!r}: only the LAST word was kept, because each "
            "pass of the loop throws away the letters from before. Is result = \"\" indented "
            "inside the loop? Move it above the for, lined up with it, so it runs once. Inside "
            "the loop, add to result (result = result + ...) rather than replacing it.",
            see=SEE,
        )


def test_initials_uses_every_word():
    """initials() uses every word, not just the first"""
    checked_loop(fn("initials"))


def test_initials_are_capitals():
    """initials() gives capital letters with dots"""
    initials = fn("initials")
    checked_loop(initials)
    check(initials, ("Ada Lovelace",), "A.L.", SEE)
    got = call(initials, "grace brewster hopper")
    expect(
        got != "g.b.h.",
        "initials('grace brewster hopper') returned 'g.b.h.': the letters should be capitals. "
        "word[0].upper() gives back a NEW string and doesn't change word, so use its result "
        "straight away: add word[0].upper() (not word[0]) to your result.",
        see="lesson.md#strings",
    )
    check(initials, ("grace brewster hopper",), "G.B.H.", SEE)


def test_initials_any_number_of_words():
    """initials() works for any number of names"""
    initials = fn("initials")
    checked_loop(initials)
    check(initials, ("Linus",), "L.", SEE)
    got = call(initials, "martin luther king jr")
    tail = ""
    if not isinstance(got, str) or got.count(".") < 4:  # fewer initials than words
        tail = " Your function should work for any number of words: loop over full_name.split()."
    expect(
        got == "M.L.K.J.",
        f"initials('martin luther king jr') should return 'M.L.K.J.', but it returned {got!r}.{tail}",
        see=SEE,
    )
