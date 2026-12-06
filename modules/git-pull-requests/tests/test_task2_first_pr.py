"""Open and merge your first PR"""

from course.testing import expect, fail
from pr_checks import (
    FAQ,
    PULL_NUDGE,
    fast_forward_message,
    fast_forwarded_branch,
    github_main,
    in_tree,
    local_merge_message,
    local_merges_touching,
    main_ref,
    new_branch_name,
    not_pulled_message,
    open_and_merge_message,
    pending_branches,
    prs_touching,
    straight_to_main_message,
)

OPTIONAL = False

SEE = "lesson.md#task-2-open-and-merge-your-first-pr"
WHAT = "Add another question and answer"


def test_faq_merged_through_a_pull_request():
    """a pull request merged on GitHub brought faq.md into main"""
    main = main_ref()
    expect(main, "I can't find a `main` branch in your repo. Run `git switch main` and check again.",
           see="lesson.md#bringing-the-merge-home-git-pull")
    if prs_touching(FAQ, main):
        return

    msg = not_pulled_message(FAQ)
    if msg:
        fail(msg, see="lesson.md#bringing-the-merge-home-git-pull")

    pending = pending_branches(FAQ, main, still_different=True)
    if pending:
        fail(open_and_merge_message(pending[0][0]), see=SEE)

    local = local_merges_touching(FAQ, main)
    if local:
        fail(local_merge_message(FAQ, local[0], new_branch_name("add-faq"), WHAT),
             see="lesson.md#merging-on-github-vs-merging-in-your-codespace")

    merged = fast_forwarded_branch(FAQ, github_main())
    if merged:
        fail(fast_forward_message(FAQ, merged, new_branch_name("add-faq"), WHAT),
             see="lesson.md#merging-on-github-vs-merging-in-your-codespace")

    if in_tree(github_main(), FAQ):
        fail(straight_to_main_message(FAQ, new_branch_name("add-faq"), WHAT), see="lesson.md#merging-on-github")

    # Your `main` already has the branch's commits but GitHub's doesn't (you committed on `main`, then
    # branched and pushed the branch; or an unpushed fast-forward `git merge`). The pull request is
    # still the way in: GitHub's `main` doesn't have them.
    pending = pending_branches(FAQ, github_main(), still_different=True)
    if pending:
        fail(open_and_merge_message(pending[0][0]), see=SEE)

    fail(
        f"I can't find a pull request merge that brought {FAQ} into `main` yet. Finish Task 1 (push your "
        "`add-faq` branch), then open a pull request for it on GitHub and merge it with 'Create a merge "
        "commit'. " + PULL_NUDGE,
        see=SEE,
    )
