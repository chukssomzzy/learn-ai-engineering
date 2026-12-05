"""Rescue the secret sauce"""

from _bundle import (
    BUNDLE_CMD,
    DESSERT,
    GARNISH,
    ORIGINAL,
    RESET_CMD,
    SAUCE,
    TITLE,
    answer,  # noqa: F401 - pytest fixture
    conflict_message,
    has_markers,
    recipe_lines,
    sauce_fixed_locally,
    stale_note,
)
from course.testing import expect, fail, git

OPTIONAL = False

# The garnish line belongs to optional task 3, so it's allowed here but not required.
EXPECTED = [TITLE, *ORIGINAL, SAUCE]


def sauce_missing() -> str:
    return (
        "recipe.md on main in your bundle doesn't have the secret sauce line from the lost commit. "
        "Find that commit with `git reflog` and bring it back with cherry-pick, then make the bundle "
        f"again:\n  {BUNDLE_CMD}" + stale_note(sauce_fixed_locally)
    )


def test_sauce_is_back(answer):
    """the secret sauce is back in recipe.md"""
    recipe = (answer / "recipe.md").read_text()
    expect(SAUCE in recipe, sauce_missing(), see="lesson.md#the-reflog-gits-flight-recorder")


def test_recipe_is_otherwise_unchanged(answer):
    """the rest of the recipe is exactly as it was"""
    recipe = (answer / "recipe.md").read_text()
    if has_markers(recipe):
        fail(conflict_message(), see="lesson.md#if-a-cherry-pick-hits-a-conflict")
    if SAUCE not in recipe:
        fail(sauce_missing(), see="lesson.md#the-reflog-gits-flight-recorder")
    got = [line for line in recipe_lines(recipe) if line != GARNISH]
    expect(
        got == EXPECTED,
        "recipe.md on main in your bundle should be the original recipe with the sauce line added at "
        "the end, nothing else changed. Expected these lines:\n"
        + "\n".join(f"  {line}" for line in EXPECTED)
        + "\nYour bundle has:\n"
        + "\n".join(f"  {line}" for line in got)
        + f"\nTo start over, run `{RESET_CMD}` from the course folder and use cherry-pick."
        + stale_note(sauce_fixed_locally),
        see="lesson.md#bringing-a-commit-back-cherry-pick",
    )


def test_dessert_is_kept(answer):
    """the dessert wasn't lost along the way"""
    dessert = answer / "dessert.md"
    expect(
        dessert.is_file() and DESSERT in dessert.read_text(),
        "dessert.md is missing or changed on main in your bundle. Bring the sauce back without "
        f"throwing away newer work: reset the practice repo (from the course folder: {RESET_CMD}) "
        "and use cherry-pick." + stale_note(sauce_fixed_locally),
        see="lesson.md#bringing-a-commit-back-cherry-pick",
    )


def test_history_tells_the_story(answer):
    """main's history has all three commits"""
    found = git("log", "--format=%s", "main", cwd=answer).splitlines()
    for subject in ("Start the recipe", "Add dessert", "Add secret sauce"):
        expect(
            subject in found,
            f"main's history in your bundle has no \"{subject}\" commit. Your history:\n"
            + "\n".join(f"  - {s}" for s in found) + stale_note(sauce_fixed_locally),
            see="lesson.md#bringing-a-commit-back-cherry-pick",
        )
