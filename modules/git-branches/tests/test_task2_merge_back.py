"""Merge it back with a merge commit"""

from branch_checks import (
    ABOUT,
    merge_in_progress_hint,
    merges_touching,
    no_branch_in_history,
    on_branch_hint,
    on_main,
    require_main,
)
from course.testing import expect, fail

OPTIONAL = False


def test_merge_commit_brought_in_about():
    """main has a merge commit that brought in about.md"""
    main = require_main()
    if merges_touching(main, ABOUT):
        return
    if on_main(main, ABOUT):
        fail(no_branch_in_history(ABOUT, "add-about", "about", "update-about"),
             see="lesson.md#keeping-the-branch-visible")
    fail(
        f"main doesn't have {ABOUT} yet: your add-about branch isn't merged into main. Switch to main "
        "and merge it with a merge commit:\n"
        "  git switch main\n"
        "  git merge --no-ff --no-edit add-about"
        + on_branch_hint() + merge_in_progress_hint(),
        see="lesson.md#task-2-merge-it-back-with-a-merge-commit",
    )


def test_about_is_on_main():
    """about.md is on main"""
    main = require_main()
    expect(
        on_main(main, ABOUT),
        f"main doesn't have {ABOUT}. Merge your add-about branch into main (the check above shows how).",
        see="lesson.md#merging-git-merge",
    )
