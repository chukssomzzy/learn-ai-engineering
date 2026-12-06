"""Rescue the secret sauce"""

from _bundle import (
    BUNDLE_CMD,
    DESSERT,
    RESET_CMD,
    SAUCE,
    SAUCE_RECIPE,
    answer,  # noqa: F401 - pytest fixture
    recipe_lines,
    sauce_fixed_locally,
    sauce_lines,
    stale_note,
    subjects,
    wrong_message,
)
from course.testing import expect, fail

OPTIONAL = False

# This task judges only its own work. The garnish line and any conflict markers come
# from optional Task 3, which reports them, so a slip there can't undo this task.
SEE_CHERRY_PICK = "lesson.md#bringing-a-commit-back-cherry-pick"


def sauce_missing(answer) -> str:
    return (
        "recipe.md on main in your bundle doesn't have the secret sauce line from the lost commit. "
        "Find that commit with `git reflog` and bring it back with cherry-pick, then make the bundle "
        f"again:\n  {BUNDLE_CMD}" + stale_note(answer, sauce_fixed_locally)
    )


def test_sauce_is_back(answer):
    """the secret sauce is back in recipe.md"""
    recipe = (answer / "recipe.md").read_text()
    expect(SAUCE in recipe, sauce_missing(answer), see="lesson.md#task-2-rescue-the-secret-sauce")


def test_recipe_is_otherwise_unchanged(answer):
    """the rest of the recipe is exactly as it was"""
    recipe = (answer / "recipe.md").read_text()
    if SAUCE not in recipe:
        fail(sauce_missing(answer), see="lesson.md#task-2-rescue-the-secret-sauce")
    got = sauce_lines(recipe)
    expect(
        got == SAUCE_RECIPE,
        "recipe.md on main in your bundle should be the original recipe with the sauce line added at "
        "the end, nothing else changed. Expected these lines:\n"
        + "\n".join(f"  {line}" for line in SAUCE_RECIPE)
        + "\nYour bundle has:\n"
        + "\n".join(f"  {line}" for line in recipe_lines(recipe))
        + f"\nTo start over, run `{RESET_CMD}` from the course folder and use cherry-pick."
        + stale_note(answer, sauce_fixed_locally),
        see=SEE_CHERRY_PICK,
    )


def test_dessert_is_kept(answer):
    """the dessert wasn't lost along the way"""
    dessert = answer / "dessert.md"
    expect(
        dessert.is_file() and DESSERT in dessert.read_text(),
        "dessert.md is missing or changed on main in your bundle. Bring the sauce back without "
        f"throwing away newer work: reset the practice repo (from the course folder: {RESET_CMD}) "
        "and use cherry-pick." + stale_note(answer, sauce_fixed_locally),
        see=SEE_CHERRY_PICK,
    )


def test_history_tells_the_story(answer):
    """main's history has all three commits"""
    found = subjects(answer)
    if "Add secret sauce" not in found and SAUCE in (answer / "recipe.md").read_text():
        fail(
            wrong_message(
                answer, SAUCE, "Add secret sauce",
                "`git cherry-pick 9021976` inside .scenarios/git-undo", sauce_fixed_locally,
            )
            + "\nYour history:\n" + "\n".join(f"  - {s}" for s in found),
            see=SEE_CHERRY_PICK,
        )
    for subject in ("Start the recipe", "Add dessert", "Add secret sauce"):
        expect(
            subject in found,
            f"main's history in your bundle has no \"{subject}\" commit. Your history:\n"
            + "\n".join(f"  - {s}" for s in found) + stale_note(answer, sauce_fixed_locally),
            see=SEE_CHERRY_PICK,
        )
