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
)
from course.testing import expect, fail, git

OPTIONAL = True

SEE = "lesson.md#task-3-rescue-the-garnish-and-solve-a-conflict"


def not_yet() -> str:
    return (
        "recipe.md on main in your bundle has no basil garnish line yet. Find the lost "
        "\"Add a basil garnish\" commit with `git reflog`, cherry-pick it, solve the conflict, then "
        f"make the bundle again:\n  {BUNDLE_CMD}" + stale_note(garnish_fixed_locally)
    )


def test_garnish_is_back(answer):
    """the basil garnish is back in recipe.md"""
    recipe = (answer / "recipe.md").read_text()
    expect(GARNISH in recipe, not_yet(), see=SEE)


def test_conflict_is_resolved(answer):
    """recipe.md keeps both new lines and has no conflict markers"""
    recipe = (answer / "recipe.md").read_text()
    if has_markers(recipe):
        fail(conflict_message(), see="lesson.md#if-a-cherry-pick-hits-a-conflict")
    if GARNISH not in recipe:
        fail(not_yet(), see=SEE)
    got = recipe_lines(recipe)
    expected = [TITLE, *ORIGINAL]
    expect(
        got[:4] == expected and sorted(got[4:]) == sorted([SAUCE, GARNISH]),
        "recipe.md on main in your bundle should keep both new lines: the secret sauce and the "
        "garnish, after the stock, and nothing else changed. Expected these lines:\n"
        + "\n".join(f"  {line}" for line in [*expected, SAUCE, GARNISH])
        + "\nYour bundle has:\n"
        + "\n".join(f"  {line}" for line in got)
        + stale_note(garnish_fixed_locally),
        see="lesson.md#if-a-cherry-pick-hits-a-conflict",
    )


def test_history_has_the_garnish_commit(answer):
    """main's history has the \"Add a basil garnish\" commit"""
    if GARNISH not in (answer / "recipe.md").read_text():
        fail(not_yet(), see=SEE)
    found = git("log", "--format=%s", "main", cwd=answer).splitlines()
    expect(
        "Add a basil garnish" in found,
        "main's history in your bundle has no \"Add a basil garnish\" commit. Bring it back with "
        "`git cherry-pick`, and after solving the conflict finish with "
        "`git cherry-pick --continue --no-edit` so the commit keeps its message. Your history:\n"
        + "\n".join(f"  - {s}" for s in found) + stale_note(garnish_fixed_locally),
        see=SEE,
    )
