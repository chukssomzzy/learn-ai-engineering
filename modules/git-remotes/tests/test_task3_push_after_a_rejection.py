"""Push after a rejection"""

from _bundle import (
    BUNDLE_CMD,
    IDEAS_START,
    MAIN,
    ME,
    ORIGIN_MAIN,
    SCHEDULE,
    SNACKS,
    added_idea,
    answer,  # noqa: F401 - pytest fixture
    edited_not_committed,
    has_sam,
    sam_clone,
    shared_repo,
    stale_note,
    task3_done,
    unfinished_note,
)
from course.testing import fail

OPTIONAL = False

SEE = "lesson.md#task-3-push-after-a-rejection"
SEE_REJECTED = "lesson.md#when-a-push-is-rejected"
SEE_FORCE = "lesson.md#never-force-push-a-shared-branch"
TEAMMATE_CMD = "python ../teammate.py task3"


def no_idea(answer) -> str:
    if edited_not_committed("ideas.md", IDEAS_START):
        return (
            "You added a line to ideas.md in your clone, but you haven't committed it yet. Inside "
            f"{ME} run:\n"
            '  git commit -am "Add an idea"\n'
            "then carry on with the task's steps."
        )
    return (
        "main in your bundle has no commit of yours that adds an idea to ideas.md. Inside "
        f"{ME}, add a line to ideas.md and commit it:\n"
        '  git commit -am "Add an idea"\n'
        f"then follow the rest of Task 3 and make the bundle again:\n  {BUNDLE_CMD}"
        + stale_note(answer, task3_done)
    )


def not_pushed(answer) -> str:
    if has_sam(answer, MAIN, SCHEDULE):
        return (
            "You've pulled Sam's work into main and your idea is on top of it, but you haven't pushed "
            f"since. Inside {ME} run `git push`, then make the bundle again:\n  {BUNDLE_CMD}"
            + unfinished_note() + stale_note(answer, task3_done)
        )
    if has_sam(answer, ORIGIN_MAIN, SCHEDULE):
        return (
            "Your idea isn't on origin/main: your push was rejected, because shared.git has Sam's "
            f"\"{SCHEDULE}\" commit and your main doesn't. Get his work first, then push again. "
            f"Inside {ME}:\n  git pull --rebase\n  git push\n"
            f"then make the bundle again:\n  {BUNDLE_CMD}"
            + unfinished_note() + stale_note(answer, task3_done)
        )
    shared = shared_repo()
    if shared is not None and has_sam(shared, MAIN, SCHEDULE):
        return (
            "Your idea isn't on origin/main yet, and Sam has pushed his meeting schedule meanwhile, so "
            f"a plain `git push` will be rejected. Inside {ME}:\n"
            "  git push            (read the rejection message)\n"
            "  git pull --rebase\n  git push\n"
            f"then make the bundle again:\n  {BUNDLE_CMD}"
            + unfinished_note() + stale_note(answer, task3_done)
        )
    if shared is not None:
        return (
            "Your idea isn't pushed yet, and Sam hasn't pushed his meeting schedule. The task wants Sam "
            f"to push while you're working. Inside {ME} run:\n  {TEAMMATE_CMD}\n"
            "then `git push`. It will be rejected: fix it with `git pull --rebase` and push again."
        )
    return (  # CI: no practice area, so cover both cases
        f"Your idea isn't on origin/main in your bundle: it hasn't been pushed yet. Inside {ME}, "
        f"run `{TEAMMATE_CMD}` if you haven't yet, then `git push`. If the push is rejected, run "
        f"`git pull --rebase` and `git push` again. Then make the bundle again:\n  {BUNDLE_CMD}"
    )


def sam_missing(answer, missing: list[str]) -> str:
    """Your idea is on origin/main, but some of Sam's commits aren't."""
    names = " and ".join(f'"{s}"' for s in missing)
    start = f"origin/main in your bundle has your idea but not Sam's {names} commit. "
    shared, sam = shared_repo(), sam_clone()
    if shared is not None and sam is not None:
        lost = [s for s in missing if has_sam(sam, MAIN, s) and not has_sam(shared, MAIN, s)]
        if lost:
            return start + (
                "Sam pushed it, but it's gone from shared.git now: a `git push --force` replaced main on "
                "shared.git with your copy, which didn't have his work. Never force-push a shared branch. "
                "To repair it, ask Sam to push his work again, then pull it. Inside "
                f"{ME}:\n  {TEAMMATE_CMD}\n  git pull\n"
                f"then make the bundle again:\n  {BUNDLE_CMD}"
            )
        if all(has_sam(shared, MAIN, s) for s in missing):
            return start + (
                "It's on shared.git, but your clone hasn't fetched it. Inside "
                f"{ME} run `git pull`, then make the bundle again:\n  {BUNDLE_CMD}"
                + unfinished_note() + stale_note(answer, task3_done)
            )
        return start + (
            f"Sam hasn't pushed it yet. Inside {ME} run:\n  {TEAMMATE_CMD}\n  git pull\n"
            f"then make the bundle again:\n  {BUNDLE_CMD}"
        )
    return start + (  # CI: no practice area, so cover both cases
        "If you used `git push --force`, it replaced main on shared.git with your copy and threw "
        "Sam's work away: never force-push a shared branch. To repair it, ask Sam to push his work "
        f"again: inside {ME} run `{TEAMMATE_CMD}`, then `git pull`. If you never ran that command, "
        f"run it now, then `git pull`. Then make the bundle again:\n  {BUNDLE_CMD}"
    )


def test_you_committed_an_idea(answer):
    """you committed a new idea in ideas.md"""
    if not added_idea(answer, MAIN):
        fail(no_idea(answer), see=SEE)


def test_your_idea_reached_shared(answer):
    """your idea is pushed: it's on origin/main"""
    if not added_idea(answer, MAIN):
        fail(no_idea(answer), see=SEE)
    if not added_idea(answer, ORIGIN_MAIN):
        fail(not_pushed(answer), see=SEE_REJECTED)


def test_sams_work_is_kept(answer):
    """Sam's commits are still on origin/main (nothing was force-pushed away)"""
    if not added_idea(answer, MAIN):
        fail(no_idea(answer), see=SEE)
    if not added_idea(answer, ORIGIN_MAIN):
        fail(not_pushed(answer), see=SEE_REJECTED)
    missing = [s for s in (SNACKS, SCHEDULE) if not has_sam(answer, ORIGIN_MAIN, s)]
    if missing:
        fail(sam_missing(answer, missing), see=SEE_FORCE)
