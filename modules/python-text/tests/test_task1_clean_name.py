"""Tidy up a name"""

from _checks import check, fn, leftover_spaces, run, source

from course.testing import expect

STRIP = "lesson.md#trimming-spaces-strip"
CASE = "lesson.md#changing-case"
NEW_STRING = "lesson.md#a-method-gives-back-a-new-string"


def checked_spaces(clean_name):
    """Explain spaces left at the ends first, so every check reports the same problem."""
    for raw in ["  Ada Lovelace  ", "\tGrace Hopper\n", "  ada LOVELACE "]:
        got = run(clean_name, raw)
        what = f"clean_name({raw!r})"
        leftover_spaces(what, got, STRIP)
        if not isinstance(got, str) or got == got.strip():
            continue
        expect(
            got.strip(" ") != got,
            f"{what} is {got!r}: the tab (\\t) or newline (\\n) at the ends is still there. "
            "strip() with nothing in the brackets removes every kind of whitespace; "
            "strip(\" \") only removes spaces.",
            see=STRIP,
        )
        expect(
            ".strip()" not in source(clean_name),
            f"{what} is {got!r}: the spaces are still there. Your function calls strip(), but "
            "strip() gives back a NEW string and doesn't change raw. Use the stripped string: "
            "chain the methods, return raw.strip().title(), or store it first, raw = raw.strip().",
            see=NEW_STRING,
        )
        expect(
            False,
            f"{what} is {got!r}: the spaces at both ends are still there. "
            "Remove them with strip().",
            see=STRIP,
        )


def checked_case(clean_name, raw, expected):
    """Explain the wrong case method (upper, lower, capitalize, or a thrown-away title())."""
    got = run(clean_name, raw)
    if not isinstance(got, str) or got == expected:
        return
    what = f"clean_name({raw!r}) is {got!r}"
    expect(got != expected.upper(),
           f"{what}: upper() makes every letter a capital. Use title(): a capital at the start "
           "of each word, the rest small.", see=CASE)
    expect(got != expected.lower(),
           f"{what}: lower() makes every letter small. Use title(): a capital at the start of "
           "each word, the rest small.", see=CASE)
    expect(got != expected.capitalize(),
           f"{what}: capitalize() only gives the FIRST word a capital. Use title(), which "
           "capitalises every word.", see=CASE)
    if got == raw.strip():
        expect(
            ".title()" not in source(clean_name),
            f"{what}: the letters haven't changed. Your function calls title(), but title() "
            "gives back a NEW string and doesn't change the one you called it on. Use its "
            "result: return raw.strip().title()",
            see=NEW_STRING,
        )
        expect(False, f"{what}: the letters haven't changed. Fix them with title().", see=CASE)


def test_clean_name_trims_spaces():
    """clean_name() trims spaces from both ends"""
    clean_name = fn("clean_name")
    checked_spaces(clean_name)
    check(clean_name, ("  Ada Lovelace  ",), "Ada Lovelace", STRIP)
    check(clean_name, ("\tGrace Hopper\n",), "Grace Hopper", STRIP)


def test_clean_name_capitalises_every_word():
    """clean_name() gives every word a capital letter"""
    clean_name = fn("clean_name")
    checked_spaces(clean_name)
    for raw, expected in [("ada LOVELACE", "Ada Lovelace"),
                          ("GRACE brewster HOPPER", "Grace Brewster Hopper"),
                          ("linus", "Linus"),
                          ("  ada LOVELACE ", "Ada Lovelace")]:
        checked_case(clean_name, raw, expected)
        check(clean_name, (raw,), expected, CASE)
