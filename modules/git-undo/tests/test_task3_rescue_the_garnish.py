"""Rescue the garnish and solve a conflict"""

from _bundle import (
    BUNDLE_CMD,
    GARNISH,
    ORIGINAL,
    SAUCE,
    TITLE,
    answer,  # noqa: F401 - pytest fixture
    conflict_message,
    garnish_fixed_locally,
    has_markers,
    recipe_lines,
    stale_note,
    subjects,
    wrong_message,
)
from course.testing import expect, fail

OPTIONAL = True

SEE = "lesson.md#task-3-rescue-the-garnish-and-solve-a-conflict"
SUBJECT = "Add a basil garnish"


def not_yet(answer) -> str:
    return (
        "recipe.md on main in your bundle has no basil garnish line yet. Find the lost "
        f"\"{SUBJECT}\" commit with `git reflog`, cherry-pick it, solve the conflict, then "
        f"make the bundle again:\n  {BUNDLE_CMD}" + stale_note(answer, garnish_fixed_locally)
    )


def test_garnish_is_back(answer):
    """the basil garnish is back in recipe.md"""
    recipe = (answer / "recipe.md").read_text()
    expect(GARNISH in recipe, not_yet(answer), see=SEE)


def test_conflict_is_resolved(answer):
    """recipe.md keeps both new lines and has no conflict markers"""
    recipe = (answer / "recipe.md").read_text()
    if has_markers(recipe):
        fail(conflict_message(answer, SUBJECT), see="lesson.md#if-a-cherry-pick-hits-a-conflict")
    if GARNISH not in recipe:
        fail(not_yet(answer), see=SEE)
    got = recipe_lines(recipe)
    expected = [TITLE, *ORIGINAL]
    expect(
        got[:4] == expected and sorted(got[4:]) == sorted([SAUCE, GARNISH]),
        "recipe.md on main in your bundle should keep both new lines: the secret sauce and the "
        "garnish, after the stock, and nothing else changed. Expected these lines:\n"
        + "\n".join(f"  {line}" for line in [*expected, SAUCE, GARNISH])
        + "\nYour bundle has:\n"
        + "\n".join(f"  {line}" for line in got)
        + stale_note(answer, garnish_fixed_locally),
        see="lesson.md#if-a-cherry-pick-hits-a-conflict",
    )


def test_history_has_the_garnish_commit(answer):
    """main's history has the \"Add a basil garnish\" commit"""
    recipe = (answer / "recipe.md").read_text()
    if GARNISH not in recipe:
        fail(not_yet(answer), see=SEE)
    found = subjects(answer)
    if SUBJECT in found:
        return
    if has_markers(recipe):  # the markers check above already gives the one fix for both
        fail(conflict_message(answer, SUBJECT), see="lesson.md#if-a-cherry-pick-hits-a-conflict")
    fail(
        wrong_message(
            answer, GARNISH, SUBJECT,
            "cherry-pick the sauce (9021976) and the garnish (3f51c5d) again inside .scenarios/git-undo, "
            "solve the conflict and finish with `git cherry-pick --continue --no-edit`",
            garnish_fixed_locally,
        )
        + "\nYour history:\n" + "\n".join(f"  - {s}" for s in found),
        see=SEE,
    )
