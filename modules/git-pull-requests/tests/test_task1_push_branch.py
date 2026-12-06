"""Push a branch"""

from course.testing import expect, fail
from pr_checks import (
    FAQ,
    LOCAL_MAIN,
    ORIGIN_MAIN,
    current_branch,
    exists,
    fast_forwarded_branch,
    github_main,
    in_tree,
    local_merges_touching,
    main_ref,
    new_branch_name,
    one_more_pr_steps,
    pending_branches,
    prs_touching,
    uncommitted,
    unpushed_branches,
)

OPTIONAL = False

SEE = "lesson.md#task-1-push-a-branch"


def test_faq_branch_is_on_github():
    """a branch (not main) with your faq.md commit is pushed to GitHub"""
    main = main_ref()
    expect(main, "I can't find a `main` branch in your repo. Run `git switch main` and check again.",
           see="lesson.md#pushing-a-branch")

    # Already merged (Task 2 done, maybe the branch deleted too): this task stays ✓.
    if prs_touching(FAQ, main) or prs_touching(FAQ, ORIGIN_MAIN) or local_merges_touching(FAQ, main):
        return
    if pending_branches(FAQ, github_main()):
        return

    unpushed = unpushed_branches(FAQ)
    if unpushed:
        name = unpushed[0][0]
        fail(
            f"Your branch `{name}` has your {FAQ} commit, but it isn't on GitHub yet: a branch you made "
            f"with `git switch -c` only exists in your Codespace until you push it. Push it:\n"
            f"  git push -u origin {name}",
            see="lesson.md#pushing-a-branch",
        )
    # Pushed the branch, then fast-forwarded it into main with `git merge` and pushed main: the branch
    # was made and pushed, so this task is done. Task 2 explains the merge.
    if fast_forwarded_branch(FAQ, github_main()):
        return
    if exists(ORIGIN_MAIN) and in_tree(ORIGIN_MAIN, FAQ):
        fail(
            f"{FAQ} went straight onto `main` and was pushed, without a branch. In this module every change "
            "goes to `main` through a pull request, so it needs a branch.\n"
            + one_more_pr_steps(FAQ, new_branch_name("add-faq"), "Add another question and answer"),
            see="lesson.md#pushing-a-branch",
        )
    if in_tree(LOCAL_MAIN, FAQ):
        name = new_branch_name("add-faq")
        fail(
            f"You committed {FAQ} on `main` instead of on a branch. Easy to fix, because you haven't pushed "
            f"`main`: make the branch now, from where you are (it takes your commit with it), and push the "
            f"branch, not `main`:\n  git switch -c {name}\n  git push -u origin {name}",
            see=SEE,
        )
    if uncommitted(FAQ):
        branch = current_branch()
        if branch in ("main", ""):
            first = (
                "You're on `main`. Make your branch first (your saved file comes along): "
                "`git switch -c add-faq`. Then commit"
            )
        else:
            first = f"You're on branch `{branch}`. Commit it"
        fail(
            f"{FAQ} is saved but not committed yet. {first}:\n"
            f"  git add {FAQ}\n  git commit -m \"faq: add the first question\"\n"
            f"and push the branch: `git push -u origin {branch if branch not in ('main', '') else 'add-faq'}`.",
            see=SEE,
        )
    fail(
        f"I can't find a pushed branch with {FAQ} yet. Follow Task 1: `git switch -c add-faq`, create "
        f"{FAQ}, commit it, then `git push -u origin add-faq`.",
        see=SEE,
    )
