"""Checks the learner's answer.bundle. Asserts on content and commit messages,
never on hashes, so any correct route (cherry-pick, merge, ...) passes."""

import tempfile
from pathlib import Path

import pytest

from course.testing import expect, fail, git, git_ok, work_dir, work_root

BUNDLE_CMD = "git bundle create ../../work/git-undo/answer.bundle main"
SAUCE = "- 1 spoon of secret sauce (smoked paprika)"
DESSERT = "Baked apples with cinnamon."
ORIGINAL = ["# Tomato soup", "- 4 tomatoes", "- 1 onion", "- 1 litre of stock"]


def practice_repo_is_fixed() -> bool:
    """True if the local practice repo (absent in CI) already has the sauce and dessert on main."""
    repo = work_root() / ".scenarios" / "git-undo"
    if not (repo / ".git").exists():
        return False
    recipe = git("show", "main:recipe.md", cwd=repo, check=False)
    return SAUCE in recipe and git_ok("cat-file", "-e", "main:dessert.md", cwd=repo)


def stale_note() -> str:
    if practice_repo_is_fixed():
        return (
            "\nYour practice repo is already fixed, but answer.bundle was made before that. "
            f"Make it again from inside .scenarios/git-undo:\n  {BUNDLE_CMD}"
        )
    return ""


@pytest.fixture(scope="module")
def answer():
    bundle = work_dir() / "answer.bundle"
    if not bundle.is_file():
        fail(
            "work/git-undo/answer.bundle doesn't exist yet. From inside .scenarios/git-undo run:\n"
            f"  {BUNDLE_CMD}",
            see="lesson.md#your-project",
        )
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "answer"
        if not git_ok("clone", "--quiet", "--branch", "main", str(bundle), str(dest), cwd=Path(tmp)):
            fail(
                "answer.bundle can't be opened, or it has no `main` branch. Make it again from inside "
                f".scenarios/git-undo with:\n  {BUNDLE_CMD}",
                see="lesson.md#sending-history-as-a-file-git-bundle",
            )
        if not (dest / "recipe.md").is_file():
            fail(
                "answer.bundle doesn't contain the practice repo (there's no recipe.md in it). It was "
                "probably made from the course folder. Run `pwd` to check where you are, `cd "
                f".scenarios/git-undo`, then:\n  {BUNDLE_CMD}",
                see="lesson.md#moving-around-in-the-terminal",
            )
        yield dest


def test_sauce_is_back(answer):
    """the secret sauce is back in recipe.md"""
    recipe = (answer / "recipe.md").read_text()
    expect(
        SAUCE in recipe,
        "recipe.md on main in your bundle doesn't have the secret sauce line from the lost commit. "
        "Find that commit with `git reflog` and bring it back with cherry-pick." + stale_note(),
        see="lesson.md#the-reflog-gits-flight-recorder",
    )
    missing = [line for line in ORIGINAL if line not in recipe]
    expect(
        not missing,
        f"recipe.md lost some of its original lines: {', '.join(missing)}. Bring back the sauce "
        "without changing the rest of the recipe.",
        see="lesson.md#bringing-a-commit-back-cherry-pick",
    )


def test_dessert_is_kept(answer):
    """the dessert wasn't lost along the way"""
    dessert = answer / "dessert.md"
    expect(
        dessert.is_file() and DESSERT in dessert.read_text(),
        "dessert.md is missing or changed on main in your bundle. Bring the sauce back without "
        "throwing away newer work: reset the practice repo (from the course folder: "
        "uv run course start git-undo --reset-scenario) and use cherry-pick." + stale_note(),
        see="lesson.md#bringing-a-commit-back-cherry-pick",
    )


def test_history_tells_the_story(answer):
    """main's history has all three commits"""
    found = git("log", "--format=%s", "main", cwd=answer).splitlines()
    for subject in ("Start the recipe", "Add dessert", "Add secret sauce"):
        expect(
            subject in found,
            f"main's history in your bundle has no \"{subject}\" commit. Your history:\n"
            + "\n".join(f"  - {s}" for s in found) + stale_note(),
            see="lesson.md#bringing-a-commit-back-cherry-pick",
        )
