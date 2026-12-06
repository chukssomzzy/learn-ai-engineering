"""Start a branch"""

from branch_checks import (
    ABOUT,
    DIR,
    commits_touching,
    current_branch,
    first_parent_chain,
    has_local_main,
    no_branch_in_history,
    on_main,
    require_main,
    saved_on_disk,
)
from course.testing import fail

OPTIONAL = False


def test_about_page_committed_on_a_branch():
    """about.md is committed on a branch, not straight on main"""
    main = require_main()
    made_on_main = first_parent_chain(main)
    touching = commits_touching(ABOUT)
    if any(sha not in made_on_main for sha in touching):
        return

    if not touching:
        if saved_on_disk(ABOUT):
            where = current_branch()
            if has_local_main() and where == "main":
                first = (
                    "You're on main right now. Switch to your branch first (the file comes with you, "
                    "because it isn't committed yet): `git switch add-about`, or create the branch if "
                    "it doesn't exist: `git switch -c add-about`. Then:\n"
                )
            else:
                first = "Commit it on your branch:\n"
            fail(
                f"{ABOUT} is saved but not committed yet. Saved isn't enough: Git only keeps what you "
                f"commit. {first}"
                f"  git add {ABOUT}\n"
                "  git commit -m \"site: add the about page\"",
                see="lesson.md#committing-on-a-branch",
            )
        starter = ""
        if not on_main(main, f"{DIR}/index.md"):
            starter = (
                "  git switch main\n"
                f"  git add {DIR}\n"
                "  git commit -m \"git-branches: start the module\"\n"
            )
        fail(
            f"I can't find {ABOUT} in any commit yet. "
            + ("First commit the starter files on main, then make" if starter else "Make")
            + " a branch, create the page and commit it there:\n"
            + starter
            + "  git switch -c add-about\n"
            f"  (create {ABOUT} and save it)\n"
            f"  git add {ABOUT}\n"
            "  git commit -m \"site: add the about page\"",
            see="lesson.md#task-1-start-a-branch",
        )

    fail(
        no_branch_in_history(ABOUT, "add-about", "about", "update-about")
        + "\nAfter step 5 this task passes. Steps 6 and 7 are Task 2's merge (with update-about "
        "instead of add-about).",
        see="lesson.md#making-and-switching-branches-git-switch",
    )
