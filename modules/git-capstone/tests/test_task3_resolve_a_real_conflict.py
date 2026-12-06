"""Resolve a real conflict"""

from _bundle import (
    BUNDLE_CMD,
    LEMONADE_LINE,
    LIST_LEMONADE,
    LIST_MERGE,
    MAIN,
    ME,
    ORIGIN_MAIN,
    PANCAKES_LINE,
    PULL,
    RECIPES,
    SEE_FIX,
    SEE_FORCE,
    SEE_MERGE,
    SEE_REJECTED,
    FollowUp,
    answer,  # noqa: F401 - pytest fixture
    branches,
    bullet_list,
    edited_not_committed,
    follow_up_steps,
    has,
    has_markers,
    landed,
    no_merge_message,
    not_pushed_message,
    recipes,
    recipes_ok,
    shared_repo,
    short,
    stale_note,
    task_done,
    team_steps,
    teammate_missing_message,
    unfinished_note,
)
from course.testing import fail

OPTIONAL = False

SEE = "lesson.md#task-3-resolve-a-real-conflict"
SEE_SIDES = "lesson.md#recap-conflicts-and-which-side-is-yours"
PATH = "index.md"
DONE = task_done(3)
FOLLOW = FollowUp(
    "pancakes-news",
    "add a line under `## News` in index.md, for example `- Pancakes are on the menu!`",
    "Add the pancakes to the news",
)
FIX = FollowUp(
    "fix-recipe-list",
    "edit the `## Recipes` list in index.md so it's exactly the three lines above, with no marker lines",
    "Fix the recipe list",
)
EXPECTED = f"Expected, in alphabetical order (team rule 4):\n{bullet_list(RECIPES)}"


def fix_with_new_commits(answer, problem: str) -> str:
    note = stale_note(answer, DONE)
    if note:
        return problem + note
    return problem + "\nThe merge is already committed, so fix it with new commits. " + follow_up_steps(FIX)


def priya_not_pulled(answer) -> str:
    start = "The recipe list on main has your pancakes but not Priya's lemonade line. "
    if has(answer, ORIGIN_MAIN, LIST_LEMONADE):
        return start + (
            f"Your clone has fetched Priya's work (it's on origin/main), but main doesn't have it. Inside {ME}:\n"
            f"  git switch main\n  {PULL}\nthen finish the merge and push, and make the bundle again:\n  {BUNDLE_CMD}"
            + unfinished_note()
        )
    shared = shared_repo()
    if shared is not None and "task3" not in team_steps() and not has(shared, "main", LIST_LEMONADE):
        return start + (
            f"Priya hasn't listed it yet: that's her part of this task. Inside {ME}:\n"
            f"  python ../team.py task3\n  git switch main\n  {PULL}\n"
            f"then push, and make the bundle again:\n  {BUNDLE_CMD}"
        )
    return start + (
        f"Get Priya's work into main first. Inside {ME}:\n  git switch main\n  {PULL}\n"
        f"(if Priya hasn't run yet, run `python ../team.py task3` first). Fix any conflict, push, and "
        f"make the bundle again:\n  {BUNDLE_CMD}" + unfinished_note()
    )


def not_right_on_main(answer) -> tuple[str, str]:
    got = recipes(answer, MAIN)
    if has_markers(got):
        return fix_with_new_commits(answer, (
            "The `## Recipes` list in index.md on main still has conflict marker lines (<<<<<<<, ======= "
            "or >>>>>>>): they were committed, so `git merge --abort` won't help now. Keep both recipe "
            f"lines and delete the three marker lines.\n{EXPECTED}\nYour bundle has:\n{bullet_list(got)}"
        )), SEE_FIX
    if PANCAKES_LINE not in got:
        busy = unfinished_note()
        if busy:  # finishing (or aborting) that merge comes first
            return "Your pancakes line isn't merged into main yet." + busy + (
                f"\nThen push, and make the bundle again:\n  {BUNDLE_CMD}"
            ), SEE_SIDES
        for b in branches(answer):
            if PANCAKES_LINE in recipes(answer, b):
                return (
                    f"You listed the pancakes on the `{short(b)}` branch, but it isn't merged into main yet. "
                    f"Inside {ME}:\n  git switch main\n  {PULL}\n  git merge --no-ff --no-edit {short(b)}\n"
                    "Git will stop at a conflict in index.md: keep both lines in alphabetical order, delete "
                    "the markers, then `git add index.md` and `git commit --no-edit`. Push, and make the "
                    f"bundle again:\n  {BUNDLE_CMD}" + unfinished_note() + stale_note(answer, DONE)
                ), SEE
        if edited_not_committed(PATH):
            return (
                "You edited index.md in your clone, but you haven't committed it yet. Inside "
                f"{ME}, on your `list-pancakes` branch:\n"
                '  git commit -am "List the pancakes on the home page"\n'
                "then carry on with Task 3." + unfinished_note()
            ), SEE
        if LEMONADE_LINE in got and landed(answer, MAIN, PATH):
            return fix_with_new_commits(answer, (
                f"The recipe list on main has Priya's lemonade but lost your `{PANCAKES_LINE}`. When you "
                "resolved the conflict, you kept only one side. Here both sides are right: keep both.\n"
                f"{EXPECTED}\nYour bundle has:\n{bullet_list(got)}"
            )), SEE_SIDES
        return (
            "The `## Recipes` list in index.md on main doesn't list the pancakes yet. Inside "
            f"{ME}, follow Task 3: `git switch -c list-pancakes`, add `{PANCAKES_LINE}` to the list in "
            "alphabetical order, commit, then get Priya's work and merge your branch. Then make the bundle "
            f"again:\n  {BUNDLE_CMD}" + unfinished_note() + stale_note(answer, DONE)
        ), SEE
    if LEMONADE_LINE not in got:
        if not has(answer, MAIN, LIST_LEMONADE):
            return priya_not_pulled(answer), SEE
        return fix_with_new_commits(answer, (
            f"The recipe list on main has your pancakes but lost Priya's `{LEMONADE_LINE}`. When you "
            "resolved the conflict, you kept only your side. Here both sides are right: keep both.\n"
            f"{EXPECTED}\nYour bundle has:\n{bullet_list(got)}"
        )), SEE_SIDES
    return fix_with_new_commits(answer, (
        "The `## Recipes` list in index.md on main has both new recipes, but it isn't quite right.\n"
        f"{EXPECTED}\nYour bundle has:\n{bullet_list(got)}"
    )), SEE


def check_merged(answer) -> None:
    if not recipes_ok(answer, MAIN):
        message, see = not_right_on_main(answer)
        fail(message, see=see)
    if not landed(answer, MAIN, PATH):
        fail(no_merge_message(answer, PATH, "Your pancakes line in index.md", FOLLOW), see=SEE_MERGE)


def check_pushed(answer) -> None:
    check_merged(answer)
    if not (recipes_ok(answer, ORIGIN_MAIN) and landed(answer, ORIGIN_MAIN, PATH)):
        fail(not_pushed_message(answer, "Your resolved merge", DONE, teammate=LIST_MERGE), see=SEE_REJECTED)


def test_conflict_resolved_on_main(answer):
    """the recipe list on main keeps both new recipes, in order, merged with a merge commit"""
    check_merged(answer)


def test_pushed(answer):
    """your merge is pushed: it's on origin/main"""
    check_pushed(answer)


def test_priyas_work_is_kept(answer):
    """Priya's merge is on origin/main too (nothing was force-pushed away)"""
    check_pushed(answer)
    missing = [t for t in (LIST_LEMONADE, LIST_MERGE) if not has(answer, ORIGIN_MAIN, t)]
    if missing:
        fail(teammate_missing_message(answer, "task3", missing, DONE), see=SEE_FORCE)
