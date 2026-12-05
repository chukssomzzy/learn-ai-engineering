from course.testing import call, expect, get_function, load_solution


def fn(name):
    return get_function(load_solution("solution.py"), name)


def check(func, args, expected, see):
    got = call(func, *args)
    shown = ", ".join(repr(a) for a in args)
    if got is None and expected is not None:
        expect(
            False,
            f"{func.__name__}({shown}) gave back None, which means no `return` line ran for this "
            "input. Check that every path through your function ends in a return (did you forget "
            "an else?), and that you used return, not print().",
            see="lesson.md#return-vs-print",
        )
    expect(
        got == expected,
        f"{func.__name__}({shown}) should return {expected!r}, but it returned {got!r}.",
        see=see,
    )


def test_greet():
    """greet() builds a greeting"""
    greet = fn("greet")
    check(greet, ("Ada",), "Hello, Ada!", "lesson.md#strings")
    check(greet, ("Grace",), "Hello, Grace!", "lesson.md#strings")


def test_rectangle_area():
    """rectangle_area() multiplies"""
    area = fn("rectangle_area")
    check(area, (3, 4), 12, "lesson.md#values-and-types")
    check(area, (10, 1), 10, "lesson.md#values-and-types")
    check(area, (2.5, 3), 7.5, "lesson.md#values-and-types")


def test_is_even():
    """is_even() tells even from odd"""
    is_even = fn("is_even")
    for n, expected in [(4, True), (7, False), (0, True), (-3, False), (10, True), (13, False), (100, True), (-8, True)]:
        check(is_even, (n,), expected, "lesson.md#values-and-types")
        got = call(is_even, n)
        expect(
            isinstance(got, bool),
            f"is_even({n}) should return True or False (a bool), not {got!r}.",
            see="lesson.md#making-decisions-if",
        )


def test_initials():
    """initials() works for any number of names"""
    initials = fn("initials")
    for name, first_only in [("Ada Lovelace", "A."), ("grace brewster hopper", "G.")]:
        got = call(initials, name)
        expect(
            got != first_only,
            f"initials({name!r}) returned {got!r}: only the first word was used. "
            "Is your return indented inside the loop?",
            see="lesson.md#return-ends-the-function",
        )
    check(initials, ("Ada Lovelace",), "A.L.", "lesson.md#repeating-for-loops")
    got = call(initials, "grace brewster hopper")
    expect(
        got != "g.b.h.",
        "initials('grace brewster hopper') returned 'g.b.h.': the letters should be capitals.",
        see="lesson.md#strings",
    )
    check(initials, ("grace brewster hopper",), "G.B.H.", "lesson.md#repeating-for-loops")
    check(initials, ("Linus",), "L.", "lesson.md#repeating-for-loops")
    got = call(initials, "martin luther king jr")
    expect(
        got == "M.L.K.J.",
        f"initials('martin luther king jr') should return 'M.L.K.J.', but it returned {got!r}. "
        "Your function should work for any number of words: loop over full_name.split().",
        see="lesson.md#repeating-for-loops",
    )


def test_count_vowels():
    """count_vowels() counts upper and lower case"""
    count_vowels = fn("count_vowels")
    check(count_vowels, ("Hello",), 2, "lesson.md#repeating-for-loops")
    check(count_vowels, ("rhythm",), 0, "lesson.md#repeating-for-loops")
    check(count_vowels, ("",), 0, "lesson.md#repeating-for-loops")
    got = call(count_vowels, "aeiou aeiou")
    expect(
        got == 10,
        f"count_vowels('aeiou aeiou') should return 10, but it returned {got!r}. Every vowel "
        "counts, including repeats: add 1 for each vowel letter you see.",
        see="lesson.md#repeating-for-loops",
    )
    got = call(count_vowels, "AEIOU aeiou")
    expect(
        got == 10,
        f"count_vowels('AEIOU aeiou') should return 10, but it returned {got!r}: the capital "
        "vowels weren't counted. Remember that text.lower() gives back a NEW string and doesn't "
        "change text. Store it (text = text.lower()) or loop over text.lower() directly.",
        see="lesson.md#strings",
    )


def test_grade():
    """grade() turns a score into a letter"""
    grade = fn("grade")
    got = call(grade, 95)
    expect(
        got not in ("B", "C"),
        f"grade(95) returned {got!r}. Python runs the first condition that's True, so check the "
        "highest score first (score >= 90), then the next one down.",
        see="lesson.md#making-decisions-if",
    )
    for score, expected in [(95, "A"), (90, "A"), (89, "B"), (80, "B"), (75, "C"), (70, "C"), (69, "F"), (0, "F")]:
        check(grade, (score,), expected, "lesson.md#making-decisions-if")
