"""Keep only the phone digits"""

from _checks import check, fn, run

from course.testing import expect

OPTIONAL = True
SEE = "lesson.md#checking-characters"
STEPS = "lesson.md#task-6-keep-only-the-phone-digits"


def checked(phone_digits, phone, expected):
    """Explain the likely mistakes for one phone number."""
    got = run(phone_digits, phone)
    what = f"phone_digits({phone!r}) gave back {got!r}"
    expect(not isinstance(got, int),
           f"{what}, a number. Keep it a string: join the digits with \"\".join(kept) and don't "
           "turn it into an int (a number would lose a 0 at the start, like in 0161).",
           see=STEPS)
    expect(not isinstance(got, list),
           f"{what}, a list. Join the kept characters into one string: return \"\".join(kept)",
           see="lesson.md#splitting-and-joining")
    if isinstance(got, str) and got != expected:
        expect(got.replace(" ", "") != expected,
               f"{what}: there are spaces between the digits. Join with nothing between them: "
               "\"\".join(kept), not \" \".join(kept).", see="lesson.md#splitting-and-joining")
        expect(not any(ch in got for ch in "+()-"),
               f"{what}: it should keep ONLY the digits, so +, (, ) and - must go too. Keep a "
               "character only when ch.isdigit() is True.", see=SEE)
        expect(not any(ch.isalpha() for ch in got),
               f"{what}: it still has letters in it. Keep ONLY the digits: keep a character only "
               "when ch.isdigit() is True (isalnum() lets letters through too).", see=SEE)
        expect(not any(ch in got for ch in "./"),
               f"{what}: it should keep ONLY the digits, so dots and slashes must go too. Removing "
               "symbols one at a time with replace() always misses some: keep a character only "
               "when ch.isdigit() is True.", see=SEE)
        expect(not (len(expected) > 1 and len(got) <= 1),
               f"{what}: only one character (or none) was kept. Check two lines: kept = [] goes "
               "BEFORE the for, lined up with it (inside, the list starts again for every "
               "character), and the return goes AFTER the loop (inside, the function stops "
               "after the first character).", see=SEE)
    check(phone_digits, (phone,), expected, SEE)


def test_phone_digits_keeps_only_digits():
    """phone_digits() keeps only the digits"""
    phone_digits = fn("phone_digits")
    for phone, expected in [("+44 20 7946 0000", "442079460000"), ("555-0100", "5550100"),
                            ("(0161) 496-0000", "01614960000")]:
        checked(phone_digits, phone, expected)


def test_phone_digits_drops_letters_and_other_symbols():
    """phone_digits() drops letters, dots and slashes too"""
    phone_digits = fn("phone_digits")
    for phone, expected in [("020.7946.0000", "02079460000"), ("555/0100 ext. 5", "55501005"),
                            ("555-CALL", "555")]:
        checked(phone_digits, phone, expected)


def test_phone_digits_empty():
    """phone_digits("") is an empty string"""
    phone_digits = fn("phone_digits")
    checked(phone_digits, "+44 20 7946 0000", "442079460000")  # same problem as above, if any
    checked(phone_digits, "", "")
