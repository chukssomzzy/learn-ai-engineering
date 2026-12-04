from course.testing import call, expect, load_solution


def solution():
    return load_solution("solution.py")


def check(func, args, expected, see):
    got = call(func, *args)
    shown = ", ".join(repr(a) for a in args)
    if got is None and expected is not None:
        expect(
            False,
            f"{func.__name__}({shown}) returned None. Did you use print() instead of return?",
            see="lesson.md#return-vs-print",
        )
    expect(
        got == expected,
        f"{func.__name__}({shown}) should return {expected!r}, but it returned {got!r}.",
        see=see,
    )


def test_greet():
    """greet() builds a greeting"""
    s = solution()
    check(s.greet, ("Ada",), "Hello, Ada!", "lesson.md#strings")
    check(s.greet, ("Grace",), "Hello, Grace!", "lesson.md#strings")


def test_rectangle_area():
    """rectangle_area() multiplies"""
    s = solution()
    check(s.rectangle_area, (3, 4), 12, "lesson.md#values-and-types")
    check(s.rectangle_area, (10, 1), 10, "lesson.md#values-and-types")
    check(s.rectangle_area, (2.5, 2), 5.0, "lesson.md#values-and-types")


def test_is_even():
    """is_even() tells even from odd"""
    s = solution()
    for n, expected in [(4, True), (7, False), (0, True), (-3, False)]:
        check(s.is_even, (n,), expected, "lesson.md#values-and-types")
        expect(
            isinstance(call(s.is_even, n), bool),
            f"is_even({n}) should return True or False (a bool), not {call(s.is_even, n)!r}.",
            see="lesson.md#making-decisions-if",
        )


def test_initials():
    """initials() works for any number of names"""
    s = solution()
    check(s.initials, ("Ada Lovelace",), "A.L.", "lesson.md#strings")
    check(s.initials, ("grace brewster hopper",), "G.B.H.", "lesson.md#repeating-for-loops")
    check(s.initials, ("Linus",), "L.", "lesson.md#repeating-for-loops")


def test_count_vowels():
    """count_vowels() counts upper and lower case"""
    s = solution()
    check(s.count_vowels, ("Hello",), 2, "lesson.md#repeating-for-loops")
    check(s.count_vowels, ("AEIOU aeiou",), 10, "lesson.md#strings")
    check(s.count_vowels, ("rhythm",), 0, "lesson.md#repeating-for-loops")
    check(s.count_vowels, ("",), 0, "lesson.md#repeating-for-loops")
