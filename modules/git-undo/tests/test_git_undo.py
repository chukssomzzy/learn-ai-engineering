"""Checks the learner's answer.bundle. Asserts on content and commit messages,
never on hashes, so any correct route (cherry-pick, merge, ...) passes."""

import tempfile
from pathlib import Path

import pytest

from course.testing import expect, fail, git, git_ok, work_dir, work_root

BUNDLE_CMD = "git bundle create ../../work/git-undo/answer.bundle main"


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
                "answer.bundle can't be opened, or it has no `main` branch. Recreate it from inside "
                f".scenarios/git-undo with:\n  {BUNDLE_CMD}",
                see="lesson.md#sending-history-as-a-file-git-bundle",
            )
        yield dest


def subjects(repo: Path) -> list[str]:
    return git("log", "--format=%s", "main", cwd=repo).splitlines()


def test_sauce_is_back(answer):
    """the secret sauce is back in recipe.md"""
    recipe = (answer / "recipe.md").read_text()
    expect(
        "secret sauce" in recipe,
        "recipe.md on main still has no secret sauce. Find the lost commit with `git reflog`.",
        see="lesson.md#the-reflog-gits-flight-recorder",
    )


def test_dessert_is_kept(answer):
    """the dessert wasn't lost along the way"""
    expect(
        (answer / "dessert.md").is_file(),
        "dessert.md is missing from main. Bring the sauce back without throwing away newer work: "
        "reset the scenario and try cherry-pick.",
        see="lesson.md#bringing-a-commit-back-cherry-pick",
    )


def test_history_tells_the_story(answer):
    """main's history has all three commits"""
    found = subjects(answer)
    for subject in ("Start the recipe", "Add dessert", "Add secret sauce"):
        expect(
            subject in found,
            f"main's history has no \"{subject}\" commit. Your history:\n"
            + "\n".join(f"  - {s}" for s in found),
            see="lesson.md#bringing-a-commit-back-cherry-pick",
        )


def test_bundle_is_up_to_date(answer):
    """the bundle matches your practice repo"""
    scenario = work_root() / ".scenarios" / "git-undo"
    if not (scenario / ".git").exists():
        pytest.skip("practice repo not present (normal in CI)")
    live = git("rev-parse", "main", cwd=scenario).strip()
    packed = git("rev-parse", "main", cwd=answer).strip()
    expect(
        live == packed,
        "Your practice repo has changed since you made answer.bundle. Recreate it:\n"
        f"  cd .scenarios/git-undo && {BUNDLE_CMD} && cd ../..",
        see="lesson.md#sending-history-as-a-file-git-bundle",
    )
