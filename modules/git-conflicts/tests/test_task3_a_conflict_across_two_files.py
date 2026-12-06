"""A conflict across two files"""

from _bundle import (
    BOWLS,
    INGREDIENTS,
    LIMES,
    SERVES_ADA,
    SERVES_BO,
    SHOP_TITLE,
    TASK3,
    TITLE,
    TOP,
    answer,  # noqa: F401 - pytest fixture
    bullet_list,
    check_merge_commit,
    check_merged_and_clean,
    fix_message,
    part,
)
from course.testing import expect, fail

OPTIONAL = False

SEE = "lesson.md#task-3-a-conflict-across-two-files"


def test_party_is_merged(answer):
    """main has a merge commit that joins the `party` branch"""
    check_merge_commit(answer, TASK3)


def test_it_serves_twelve(answer):
    """chilli.md says it serves 12 (the party's side)"""
    check_merged_and_clean(answer, TASK3, only="chilli.md")
    got = part(answer, "chilli.md", TOP)
    if SERVES_ADA in got and SERVES_BO not in got:
        fail(fix_message(
            answer, TASK3,
            f"chilli.md still says `{SERVES_ADA}` (Ada's side). It's for the party, so keep Bo's "
            f"`{SERVES_BO}` instead.",
            "chilli.md",
        ), see=SEE)
    expected = [TITLE, SERVES_BO]
    expect(
        got == expected,
        fix_message(
            answer, TASK3,
            "The top of chilli.md (above \"## Ingredients\") should be exactly:\n"
            f"{bullet_list(expected)}\nYour bundle has:\n{bullet_list(got)}",
            "chilli.md",
        ),
        see=SEE,
    )


def test_shopping_list_keeps_both(answer):
    """shopping.md keeps both new items, with no conflict markers"""
    check_merged_and_clean(answer, TASK3, only="shopping.md")
    got = part(answer, "shopping.md", None)
    for kept, lost, cook in ((LIMES, BOWLS, "Bo"), (BOWLS, LIMES, "Ada")):
        if kept in got and lost not in got:
            fail(fix_message(
                answer, TASK3,
                f"shopping.md has `{kept}` but lost {cook}'s `{lost}`. You'll need both for the party, so "
                "in this file keep both sides. Add the missing line under the other one.",
                "shopping.md",
            ), see=SEE)
    expected = [SHOP_TITLE, *INGREDIENTS, LIMES, BOWLS]
    expect(
        got[:4] == expected[:4] and sorted(got[4:]) == sorted([LIMES, BOWLS]),
        fix_message(
            answer, TASK3,
            "shopping.md should be the original list followed by both new items (in either order). "
            f"Expected:\n{bullet_list(expected)}\nYour bundle has:\n{bullet_list(got)}",
            "shopping.md",
        ),
        see=SEE,
    )
