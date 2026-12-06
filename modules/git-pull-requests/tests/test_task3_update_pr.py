"""Update a PR before merging"""

from course.testing import expect, fail
from pr_checks import (
    GLOSSARY,
    PULL_NUDGE,
    already_merged_message,
    fast_forward_message,
    fast_forwarded_branch,
    github_main,
    in_tree,
    local_merge_message,
    local_merges_touching,
    main_ref,
    new_branch_name,
    not_pulled_message,
    one_more_pr_steps,
    open_and_merge_message,
    pending_branches,
    prs_touching,
    straight_to_main_message,
    uncommitted,
    unpushed_branches,
)

OPTIONAL = False

SEE = "lesson.md#task-3-update-a-pr-before-merging"
WHAT = "Add a term"
NEEDED = 2


def test_glossary_pr_was_updated_before_merging():
    """a pull request with 2 or more commits brought glossary.md into main"""
    main = main_ref()
    expect(main, "I can't find a `main` branch in your repo. Run `git switch main` and check again.",
           see="lesson.md#bringing-the-merge-home-git-pull")
    prs = prs_touching(GLOSSARY, main)
    if any(pr.commits_for(GLOSSARY) >= NEEDED for pr in prs):
        return

    msg = not_pulled_message(GLOSSARY)
    if msg:
        fail(msg, see="lesson.md#bringing-the-merge-home-git-pull")

    unpushed = unpushed_branches(GLOSSARY)
    if unpushed:
        name, n = unpushed[0]
        fail(
            f"Your branch `{name}` has {n} commit(s) changing glossary.md that aren't on GitHub yet. "
            f"Push them: `git push` (the very first time: `git push -u origin {name}`). An open pull request "
            "picks up new commits on its branch by itself.",
            see="lesson.md#updating-a-pull-request",
        )

    branch = new_branch_name("add-glossary")
    pending = pending_branches(GLOSSARY, main, still_different=True)
    merged_from = {pr.branch: pr for pr in prs if pr.branch}
    # A branch whose pull request is already merged can't update it: look at the others first.
    live = [p for p in pending if p[0] not in merged_from]
    if live:
        name, n = live[0]
        if n < NEEDED:
            fail(
                f"Your branch `{name}` is on GitHub with 1 commit changing glossary.md. Open its pull request "
                "if you haven't yet, but don't merge it: first add a second term to glossary.md, then commit "
                "and push to the same branch:\n"
                f"  git add {GLOSSARY}\n  git commit -m \"glossary: add pull request\"\n  git push\n"
                "The pull request updates by itself and shows 2 commits. Then merge it. "
                "(Already merged it with 1 commit? Run `git switch main` and `git pull`, and check again for "
                "what to do next.)",
                see="lesson.md#updating-a-pull-request",
            )
        fail(open_and_merge_message(name), see=SEE)
    if pending:
        name = pending[0][0]
        fail(already_merged_message(GLOSSARY, name, merged_from[name], branch, WHAT),
             see="lesson.md#updating-a-pull-request")

    if prs:
        pr = prs[0]
        if pr.squashed:
            why = (
                f"Pull request #{pr.number} ({pr.short}) was merged with 'Squash and merge', which folds "
                "all its commits into one, so your history can't show that you updated it before merging. "
                "Use 'Create a merge commit' this time."
            )
        else:
            why = (
                f"Pull request #{pr.number} ({pr.short}) had only 1 commit changing glossary.md. This task is "
                "about updating an open pull request: push a second commit to the same branch before you merge."
            )
        fail(why + "\n" + one_more_pr_steps(GLOSSARY, branch, WHAT, two_commits=True),
             see="lesson.md#updating-a-pull-request")

    local = local_merges_touching(GLOSSARY, main)
    if local:
        fail(local_merge_message(GLOSSARY, local[0], branch, WHAT, two_commits=True),
             see="lesson.md#merging-on-github-vs-merging-in-your-codespace")

    merged = fast_forwarded_branch(GLOSSARY, github_main())
    if merged:
        fail(fast_forward_message(GLOSSARY, merged, branch, WHAT, two_commits=True),
             see="lesson.md#merging-on-github-vs-merging-in-your-codespace")

    if in_tree(github_main(), GLOSSARY):
        fail(straight_to_main_message(GLOSSARY, branch, WHAT, two_commits=True), see="lesson.md#merging-on-github")

    if uncommitted(GLOSSARY):
        fail(
            f"{GLOSSARY} is saved but not committed yet. Make sure you're on your `add-glossary` branch "
            "(`git switch -c add-glossary` if you haven't made it), then commit it and push the branch:\n"
            f"  git add {GLOSSARY}\n  git commit -m \"glossary: add branch\"\n  git push -u origin add-glossary",
            see=SEE,
        )
    fail(
        f"I can't find a pull request with 2 commits that brought {GLOSSARY} into `main` yet. Follow Task 3: "
        "a new branch `add-glossary`, one commit, push, open the pull request, a second commit, push again, "
        "then merge. " + PULL_NUDGE,
        see=SEE,
    )

