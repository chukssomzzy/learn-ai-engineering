"""Ship a feature while a teammate ships theirs"""

from _bundle import (
    BUNDLE_CMD,
    LEMONADE,
    LEMONADE_MERGE,
    MAIN,
    ME,
    ORIGIN_MAIN,
    SEE_FORCE,
    SEE_MERGE,
    SEE_REJECTED,
    FollowUp,
    answer,  # noqa: F401 - pytest fixture
    branches,
    commits,
    edited_not_committed,
    follow_up_steps,
    has,
    landed,
    lines_of,
    no_merge_message,
    not_pushed_message,
    pancakes_ok,
    short,
    show,
    stale_note,
    task_done,
    teammate_missing_message,
    unfinished_note,
)
from course.testing import fail

OPTIONAL = False

SEE = "lesson.md#task-2-ship-a-feature-while-a-teammate-ships-theirs"
PATH = "recipes/pancakes.md"
DONE = task_done(2)
FOLLOW = FollowUp(
    "pancakes-tip",
    "add a line at the end of recipes/pancakes.md, for example `Serve with lemon and sugar.`",
    "Add a serving tip for the pancakes",
)
KNOWN = {"recipes/tomato-soup.md", "recipes/lemonade.md", "recipes/smoothie.md", PATH}


def not_on_main(answer) -> str:
    got = lines_of(show(answer, MAIN, PATH))
    if got:
        return (
            f"recipes/pancakes.md is on main, but it should start with the line `# Pancakes`, and have no "
            f"conflict marker lines. Its first line is `{got[0]}`. Fix it with new commits. "
            + follow_up_steps(FollowUp("fix-pancakes", "fix recipes/pancakes.md", "Fix the pancakes recipe"))
        )
    for b in branches(answer):
        if pancakes_ok(answer, b):
            return (
                f"Your pancakes recipe is committed on the `{short(b)}` branch, but it isn't merged into main "
                f"yet. Inside {ME}:\n  git switch main\n  git merge --no-ff --no-edit {short(b)}\n"
                f"then push (see Task 2), and make the bundle again:\n  {BUNDLE_CMD}"
                + unfinished_note() + stale_note(answer, DONE)
            )
    if edited_not_committed(PATH):
        return (
            "You made recipes/pancakes.md in your clone, but you haven't committed it yet. Inside "
            f"{ME}, on your `add-pancakes` branch:\n"
            '  git add recipes/pancakes.md\n  git commit -m "Add the pancakes recipe"\n'
            "then carry on with Task 2."
        )
    others = sorted({
        f for b in branches(answer) + [MAIN] for c in commits(answer, b) if c.by_learner
        for f in c.files if f.startswith("recipes/") and f not in KNOWN
    })
    if others:
        return (
            f"I can't find recipes/pancakes.md, but I found {', '.join(others)}. The file must be called "
            "exactly recipes/pancakes.md (in the recipes folder, all lowercase). Rename it on your branch "
            "with `git mv <old name> recipes/pancakes.md`, commit, then follow the rest of Task 2."
        )
    return (
        "main in your bundle has no recipes/pancakes.md yet. Inside "
        f"{ME}, follow Task 2: `git switch -c add-pancakes`, create recipes/pancakes.md, add and commit it, "
        "then `git switch main` and `git merge --no-ff --no-edit add-pancakes`. Then make the bundle "
        f"again:\n  {BUNDLE_CMD}" + stale_note(answer, DONE)
    )


def check_merged(answer) -> None:
    if not pancakes_ok(answer, MAIN):
        fail(not_on_main(answer), see=SEE)
    if not landed(answer, MAIN, PATH):
        fail(no_merge_message(answer, PATH, "Your pancakes recipe", FOLLOW), see=SEE_MERGE)


def check_pushed(answer) -> None:
    check_merged(answer)
    if not (pancakes_ok(answer, ORIGIN_MAIN) and landed(answer, ORIGIN_MAIN, PATH)):
        fail(not_pushed_message(answer, "Your pancakes merge", DONE, teammate=LEMONADE_MERGE), see=SEE_REJECTED)


def test_merged_with_a_merge_commit(answer):
    """your pancakes recipe is merged into main with a merge commit"""
    check_merged(answer)


def test_pushed(answer):
    """your merge is pushed: it's on origin/main"""
    check_pushed(answer)


def test_sams_lemonade_is_kept(answer):
    """Sam's lemonade merge is on origin/main too (nothing was force-pushed away)"""
    check_pushed(answer)
    missing = [t for t in (LEMONADE, LEMONADE_MERGE) if not has(answer, ORIGIN_MAIN, t)]
    if missing:
        fail(teammate_missing_message(answer, "task2", missing, DONE), see=SEE_FORCE)
