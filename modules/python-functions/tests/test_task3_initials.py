"""Build a student's initials"""

from _checks import check, fn

from course.testing import call, expect


def test_initials_uses_every_word():
    """initials() uses every word, not just the first"""
    initials = fn("initials")
    for name, first_only in [("Ada Lovelace", "A."), ("grace brewster hopper", "G.")]:
        got = call(initials, name)
        expect(
            got != first_only,
            f"initials({name!r}) returned {got!r}: only the first word was used. "
            "Is your return indented inside the loop?",
            see="lesson.md#return-ends-the-function",
        )


def test_initials_are_capitals():
    """initials() gives capital letters with dots"""
    initials = fn("initials")
    check(initials, ("Ada Lovelace",), "A.L.", "lesson.md#repeating-for-loops")
    got = call(initials, "grace brewster hopper")
    expect(
        got != "g.b.h.",
        "initials('grace brewster hopper') returned 'g.b.h.': the letters should be capitals. "
        "word[0].upper() gives back a NEW string and doesn't change word, so use its result "
        "straight away: add word[0].upper() (not word[0]) to your result.",
        see="lesson.md#strings",
    )
    check(initials, ("grace brewster hopper",), "G.B.H.", "lesson.md#repeating-for-loops")


def test_initials_any_number_of_words():
    """initials() works for any number of names"""
    initials = fn("initials")
    check(initials, ("Linus",), "L.", "lesson.md#repeating-for-loops")
    got = call(initials, "martin luther king jr")
    expect(
        got == "M.L.K.J.",
        f"initials('martin luther king jr') should return 'M.L.K.J.', but it returned {got!r}. "
        "Your function should work for any number of words: loop over full_name.split().",
        see="lesson.md#repeating-for-loops",
    )
