"""Resolve your first conflict"""

from _bundle import (
    INGREDIENTS,
    MILD,
    SPICY,
    TASK1,
    answer,  # noqa: F401 - pytest fixture
    bullet_list,
    check_merge_commit,
    check_merged_and_clean,
    fix_message,
    part,
)
from course.testing import expect, fail

OPTIONAL = False

SEE_PICK = "lesson.md#resolving-a-conflict"


def test_spicy_is_merged(answer):
    """main has a merge commit that joins the `spicy` branch"""
    check_merge_commit(answer, TASK1)


def test_one_chilli_amount(answer):
    """the ingredients keep one chilli line, with no conflict markers"""
    check_merged_and_clean(answer, TASK1)
    got = part(answer, "chilli.md", "## Ingredients")
    if MILD in got and SPICY in got:
        fail(fix_message(
            answer, TASK1,
            "The ingredients in chilli.md keep both chilli lines, so the recipe now asks for two amounts. "
            f"Pick one cook's line, `{SPICY}` or `{MILD}`, and delete the other.",
            "chilli.md",
        ), see=SEE_PICK)
    if MILD not in got and SPICY not in got:
        fail(fix_message(
            answer, TASK1,
            "The chilli flakes line in chilli.md should be exactly one cook's version:\n"
            f"  {SPICY}\nor\n  {MILD}\nYour ingredients are:\n{bullet_list(got)}",
            "chilli.md",
        ), see=SEE_PICK)
    expect(
        got in ([*INGREDIENTS, MILD], [*INGREDIENTS, SPICY]),
        fix_message(
            answer, TASK1,
            "The other ingredients in chilli.md should be exactly as they were. Expected:\n"
            f"{bullet_list([*INGREDIENTS, SPICY if SPICY in got else MILD])}\n"
            f"Your bundle has:\n{bullet_list(got)}",
            "chilli.md",
        ),
        see=SEE_PICK,
    )
