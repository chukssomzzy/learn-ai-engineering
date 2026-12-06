"""Join the team"""

from _bundle import (
    BUNDLE_CMD,
    MAIN,
    ME,
    ORIGIN_MAIN,
    PRIYA_JOINS,
    SEE_FIX,
    SEE_MERGE,
    SEE_REJECTED,
    START,
    TEAM_LINES,
    FollowUp,
    answer,  # noqa: F401 - pytest fixture
    branches,
    edited_not_committed,
    follow_up_steps,
    has,
    has_markers,
    landed,
    lines_of,
    new_team_lines,
    no_merge_message,
    not_pushed_message,
    short,
    show,
    stale_note,
    task_done,
    team_ok,
    unfinished_note,
)
from course.testing import fail

OPTIONAL = False

SEE = "lesson.md#task-1-join-the-team"
PATH = "TEAM.md"
DONE = task_done(1)
FOLLOW = FollowUp(
    "update-my-entry",
    "edit your line in TEAM.md, for example change `new cook` to what you'd like to cook",
    "Say what I like to cook",
)
FIX = FollowUp(
    "fix-team-list",
    "edit TEAM.md so it has `- Sam: recipes`, `- Priya: the website` and your own line, with no marker lines",
    "Fix the team list",
)


def not_on_main(answer) -> str:
    got = lines_of(show(answer, MAIN, PATH))
    if has_markers(got):
        return (
            "TEAM.md on main in your bundle has conflict marker lines (<<<<<<<, ======= or >>>>>>>). "
            "The merge is committed, so fix it with new commits. " + follow_up_steps(FIX)
        )
    lost = [t for t in TEAM_LINES[1:] if t not in got]
    if lost and new_team_lines(got):
        return (
            f"TEAM.md on main has your line, but it lost {' and '.join(f'`{t}`' for t in lost)}. "
            "Add yourself under your teammates; don't replace them. " + follow_up_steps(FIX)
        )
    for b in branches(answer):
        if team_ok(answer, b):
            return (
                f"You committed your name on the `{short(b)}` branch, but it isn't merged into main yet. "
                f"Inside {ME}:\n  git switch main\n  git merge --no-ff --no-edit {short(b)}\n  git push\n"
                f"then make the bundle again:\n  {BUNDLE_CMD}" + unfinished_note() + stale_note(answer, DONE)
            )
    if edited_not_committed(PATH):
        return (
            "You edited TEAM.md in your clone, but you haven't committed it yet. Inside "
            f"{ME}, on your `join-the-team` branch:\n"
            '  git commit -am "Add me to the team"\n'
            "then carry on with Task 1: switch to main, merge the branch with --no-ff, push."
        )
    return (
        "main in your bundle has no line of yours in TEAM.md. Inside "
        f"{ME}, follow Task 1: make a branch with `git switch -c join-the-team`, add a line with your "
        "name to TEAM.md, commit, then `git switch main`, `git merge --no-ff --no-edit join-the-team` "
        f"and `git push`. Then make the bundle again:\n  {BUNDLE_CMD}" + stale_note(answer, DONE)
    )


def check_merged(answer) -> None:
    if not team_ok(answer, MAIN):
        fail(not_on_main(answer), see=SEE)
    if not landed(answer, MAIN, PATH):
        fail(no_merge_message(answer, PATH, "Your line in TEAM.md", FOLLOW), see=SEE_MERGE)


def test_merged_with_a_merge_commit(answer):
    """your name in TEAM.md is merged into main with a merge commit"""
    check_merged(answer)


def test_pushed(answer):
    """the merge is pushed: it's on origin/main"""
    check_merged(answer)
    if not (team_ok(answer, ORIGIN_MAIN) and landed(answer, ORIGIN_MAIN, PATH)):
        fail(not_pushed_message(answer, "Your merge with your name", DONE), see=SEE_REJECTED)
    if not all(has(answer, ORIGIN_MAIN, t) for t in (START, PRIYA_JOINS)):
        fail(
            "origin/main in your bundle has lost the team's first commits (Sam's \"Start the team "
            "cookbook\" or Priya's \"Add Priya to the team\"). That only happens with a force-push. Start "
            "again with a fresh practice area: from the course folder run\n"
            "  uv run course start git-capstone --reset-scenario",
            see=SEE_FIX,
        )
