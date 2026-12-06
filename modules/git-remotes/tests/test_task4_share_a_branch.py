"""Share a branch"""

from _bundle import (
    BRANCH,
    BUNDLE_CMD,
    LOCAL_BRANCH,
    ME,
    ORIGIN_BRANCH,
    SAMS_BRANCH,
    answer,  # noqa: F401 - pytest fixture
    branch_done,
    has_ref,
    refs,
    stale_note,
    task4_done,
)
from course.testing import fail

OPTIONAL = True

SEE = "lesson.md#task-4-share-a-branch"
SEE_PUSH_U = "lesson.md#pushing-a-new-branch"
PUSH_U = f"git push -u origin {BRANCH}"


def other_branches(answer) -> list[str]:
    """Branch names in the bundle other than main and Sam's party-games (local or on origin)."""
    names = set()
    for ref in refs(answer):
        for prefix in ("refs/heads/", "refs/remotes/origin/"):
            if ref.startswith(prefix):
                names.add(ref[len(prefix):])
    return sorted(names - {"main", SAMS_BRANCH})


def test_branch_is_on_shared(answer):
    """the party-plan branch, with your party.md commit, is on origin"""
    if task4_done(answer):
        return
    if has_ref(answer, ORIGIN_BRANCH):
        if branch_done(answer, LOCAL_BRANCH):
            fail(
                f"{BRANCH} is on origin, but your commit that adds party.md isn't: it was made after "
                f"your last push. Inside {ME}, on {BRANCH}, run `git push`, then make the bundle "
                f"again:\n  {BUNDLE_CMD}" + stale_note(answer, task4_done),
                see=SEE_PUSH_U,
            )
        fail(
            f"{BRANCH} is on origin, but it has no commit of yours that adds party.md. Inside {ME}, "
            f"switch to it with `git switch {BRANCH}`, create party.md, commit it and `git push`. "
            f"Then make the bundle again:\n  {BUNDLE_CMD}" + stale_note(answer, task4_done),
            see=SEE,
        )
    if has_ref(answer, LOCAL_BRANCH):
        if not branch_done(answer, LOCAL_BRANCH):
            fail(
                f"Your clone has a {BRANCH} branch, but no commit of yours that adds party.md on it. "
                f"Switch to it with `git switch {BRANCH}`, create party.md and commit it. Then push "
                f"the branch:\n  {PUSH_U}\nand make the bundle again:\n  {BUNDLE_CMD}"
                + stale_note(answer, task4_done),
                see=SEE,
            )
        fail(
            f"The {BRANCH} branch is only in your clone: it isn't on origin yet. A new branch isn't "
            f"pushed until you push it by name. Inside {ME} run:\n  {PUSH_U}\n"
            f"then make the bundle again:\n  {BUNDLE_CMD}" + stale_note(answer, task4_done),
            see=SEE_PUSH_U,
        )
    others = other_branches(answer)
    if others:
        fail(
            f"I can't find a branch called {BRANCH} in your bundle. I found: {', '.join(others)}. The "
            f"name must be exactly {BRANCH}. To rename your branch, switch to it and run "
            f"`git branch -m {BRANCH}`, then:\n  {PUSH_U}\nand make the bundle again:\n  {BUNDLE_CMD}"
            + stale_note(answer, task4_done),
            see=SEE,
        )
    fail(
        f"There's no {BRANCH} branch in your bundle yet. This task is optional: follow Task 4's steps "
        f"inside {ME}, then make the bundle again:\n  {BUNDLE_CMD}" + stale_note(answer, task4_done),
        see=SEE,
    )
