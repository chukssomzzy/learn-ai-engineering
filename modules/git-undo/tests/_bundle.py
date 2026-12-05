"""Shared by the task checks: the recipe's expected lines, the practice repo,
and the `answer` fixture that clones work/git-undo/answer.bundle.

Bundle checks assert on content and commit messages, never on hashes, so any
correct route (cherry-pick, merge, ...) passes. CI has no practice repo, only
the committed bundle, so the practice repo is used for nicer messages only.
"""

import tempfile
from pathlib import Path

import pytest

from course.testing import fail, git, git_ok, work_dir, work_root

BUNDLE_CMD = "git bundle create ../../work/git-undo/answer.bundle main"
RESET_CMD = "uv run course start git-undo --reset-scenario"

TITLE = "# Tomato soup"
ORIGINAL = ["- 4 tomatoes", "- 1 onion", "- 1 litre of stock"]
SAUCE = "- 1 spoon of secret sauce (smoked paprika)"
GARNISH = "- fresh basil leaves on top"
DESSERT = "Baked apples with cinnamon."
MARKERS = ("<<<<<<<", "=======", ">>>>>>>")


def practice_repo() -> Path | None:
    """The local practice repo, or None (always None in CI)."""
    repo = work_root() / ".scenarios" / "git-undo"
    return repo if (repo / ".git").exists() else None


def has_markers(text: str) -> bool:
    return any(line.startswith(MARKERS) for line in text.splitlines())


def recipe_lines(text: str) -> list[str]:
    """The recipe's lines without blank lines or trailing spaces."""
    return [line.rstrip() for line in text.splitlines() if line.strip()]


def practice_main(path: str) -> str | None:
    """A file as committed on main in the practice repo, or None."""
    repo = practice_repo()
    if repo is None or not git_ok("cat-file", "-e", f"main:{path}", cwd=repo):
        return None
    return git("show", f"main:{path}", cwd=repo)


def sauce_fixed_locally() -> bool:
    recipe = practice_main("recipe.md") or ""
    return SAUCE in recipe and practice_main("dessert.md") is not None


def garnish_fixed_locally() -> bool:
    recipe = practice_main("recipe.md") or ""
    return GARNISH in recipe and not has_markers(recipe)


def stale_note(fixed_locally) -> str:
    """Extra advice when the practice repo is right but the bundle is old."""
    if fixed_locally():
        return (
            "\nYour practice repo is already fixed, but answer.bundle was made before that. "
            f"Make it again from inside .scenarios/git-undo:\n  {BUNDLE_CMD}"
        )
    return ""


def conflict_message() -> str:
    return (
        "recipe.md on main in your bundle still has conflict marker lines (<<<<<<<, ======= or "
        ">>>>>>>). In the practice repo, open recipe.md, keep the lines you want, delete the three "
        "marker lines, then run `git add recipe.md` and `git cherry-pick --continue --no-edit`. "
        "Make the bundle again afterwards."
    )


@pytest.fixture(scope="module")
def answer():
    """A fresh clone of the learner's bundle, on main."""
    bundle = work_dir() / "answer.bundle"
    if not bundle.is_file():
        fail(
            "work/git-undo/answer.bundle doesn't exist yet. From inside .scenarios/git-undo run:\n"
            f"  {BUNDLE_CMD}",
            see="lesson.md#task-2-rescue-the-secret-sauce",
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
