"""Clone the shared repo and push"""

from _bundle import (
    BUNDLE_CMD,
    MAIN,
    ME,
    ORIGIN_MAIN,
    TEAM_START,
    added_name,
    answer,  # noqa: F401 - pytest fixture
    edited_not_committed,
    stale_note,
    task1_done,
)
from course.testing import fail

OPTIONAL = False

SEE = "lesson.md#task-1-clone-the-shared-repo-and-push"


def not_committed(answer) -> str:
    if edited_not_committed("team.md", TEAM_START):
        return (
            "You added a line to team.md in your clone, but you haven't committed it yet. Inside "
            f"{ME} run:\n"
            '  git commit -am "Add me to the team"\n  git push\n'
            f"then make the bundle again:\n  {BUNDLE_CMD}"
        )
    return (
        "main in your bundle has no commit of yours that adds your name to team.md. Inside "
        f"{ME}, add a line with your name to team.md, then commit and push:\n"
        '  git commit -am "Add me to the team"\n  git push\n'
        f"then make the bundle again:\n  {BUNDLE_CMD}" + stale_note(answer, task1_done)
    )


def test_you_committed_your_name(answer):
    """you committed your name in team.md"""
    if not added_name(answer, MAIN):
        fail(not_committed(answer), see=SEE)


def test_your_commit_reached_shared(answer):
    """your commit is pushed: it's on origin/main"""
    if not added_name(answer, MAIN):
        fail(not_committed(answer), see=SEE)
    if not added_name(answer, ORIGIN_MAIN):
        fail(
            "Your commit with your name is on main in your clone, but not on origin/main: it hasn't "
            "been pushed yet, so your teammates can't see it. Inside "
            f"{ME} run `git push`, then make the bundle again:\n  {BUNDLE_CMD}"
            + stale_note(answer, task1_done),
            see="lesson.md#sending-your-commits-git-push",
        )
