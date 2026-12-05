"""Greet a student"""

from _checks import check, fn

from course.testing import call, expect


def test_greet():
    """greet() builds a greeting"""
    greet = fn("greet")
    got = call(greet, "Ada")
    expect(
        got != "Hello, {name}!",
        "greet('Ada') returned 'Hello, {name}!': the name wasn't filled in. Put an f right before "
        "the opening quote, f\"Hello, {name}!\", so Python swaps {name} for the value.",
        see="lesson.md#strings",
    )
    check(greet, ("Ada",), "Hello, Ada!", "lesson.md#strings")
    check(greet, ("Grace",), "Hello, Grace!", "lesson.md#strings")
