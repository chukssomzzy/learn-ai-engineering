"""Keep both changes"""

from _bundle import (
    CHIPS,
    CREAM,
    RICE,
    TASK2,
    answer,  # noqa: F401 - pytest fixture
    bullet_list,
    check_merge_commit,
    check_merged_and_clean,
    fix_message,
    part,
)
from course.testing import expect, fail

OPTIONAL = False

SEE = "lesson.md#task-2-keep-both-changes"


def test_sides_is_merged(answer):
    """main has a merge commit that joins the `sides` branch"""
    check_merge_commit(answer, TASK2)


def test_both_sides_are_kept(answer):
    """"To serve" keeps both new lines, with no conflict markers"""
    check_merged_and_clean(answer, TASK2)
    got = part(answer, "chilli.md", "## To serve")
    for kept, lost, cook in ((RICE, CHIPS, "Bo"), (CHIPS, RICE, "Ada")):
        if kept in got and lost not in got:
            fail(fix_message(
                answer, TASK2,
                f"\"## To serve\" in chilli.md has `{kept}` but lost {cook}'s line `{lost}`. Both cooks "
                "added a line here and the recipe wants both, so this conflict is solved by keeping both "
                "sides and deleting only the three marker lines. Add the missing line under the other one.",
                "chilli.md",
            ), see=SEE)
    expected = [CREAM, RICE, CHIPS]
    expect(
        got[:1] == [CREAM] and sorted(got[1:]) == sorted([RICE, CHIPS]),
        fix_message(
            answer, TASK2,
            "\"## To serve\" in chilli.md should be the soured cream line followed by both new lines "
            f"(in either order). Expected:\n{bullet_list(expected)}\nYour bundle has:\n{bullet_list(got)}",
            "chilli.md",
        ),
        see=SEE,
    )
