"""Get your teammate's work"""

from _bundle import (
    BUNDLE_CMD,
    MAIN,
    ME,
    ORIGIN_MAIN,
    SNACKS,
    answer,  # noqa: F401 - pytest fixture
    has_sam,
    shared_repo,
    stale_note,
    task2_done,
    unfinished_note,
)
from course.testing import fail

OPTIONAL = False

SEE = "lesson.md#task-2-get-your-teammates-work"
TEAMMATE_CMD = "python ../teammate.py task2"


def not_pulled(answer) -> str:
    if has_sam(answer, ORIGIN_MAIN, SNACKS):
        return (
            f"Your clone has fetched Sam's \"{SNACKS}\" commit (it's on origin/main), but your own main "
            f"doesn't have it yet. `git fetch` only downloads. Inside {ME} run `git pull` to bring it "
            f"into main, then make the bundle again:\n  {BUNDLE_CMD}"
            + unfinished_note() + stale_note(answer, task2_done)
        )
    shared = shared_repo()
    if shared is not None and has_sam(shared, MAIN, SNACKS):
        return (
            f"Sam pushed \"{SNACKS}\" to shared.git, but your clone doesn't have it yet: Git doesn't "
            f"download anything until you ask. Inside {ME} run `git pull`, check that snacks.md is "
            f"there with `ls`, then make the bundle again:\n  {BUNDLE_CMD}"
            + unfinished_note() + stale_note(answer, task2_done)
        )
    if shared is not None:
        return (
            f"Sam hasn't pushed his snack rota yet. Inside {ME} run:\n  {TEAMMATE_CMD}\n"
            f"then `git pull`, and make the bundle again:\n  {BUNDLE_CMD}"
        )
    return (  # CI: no practice area, so cover both cases
        f"main in your bundle doesn't have Sam's \"{SNACKS}\" commit. Inside {ME}, make Sam push "
        f"it (if you haven't yet) with `{TEAMMATE_CMD}`, then run `git pull` and make the bundle "
        f"again:\n  {BUNDLE_CMD}"
    )


def test_your_main_has_sams_commit(answer):
    """your main has Sam's snack rota commit (you pulled)"""
    if not task2_done(answer):
        fail(not_pulled(answer), see=SEE)
