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
SAUCE_RECIPE = [TITLE, *ORIGINAL, SAUCE]  # Task 2: the original recipe plus the sauce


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


def subjects(repo: Path | None) -> list[str]:
    """Commit messages (first lines) on main in `repo`, newest first."""
    if repo is None or not git_ok("rev-parse", "--verify", "--quiet", "main", cwd=repo):
        return []
    return git("log", "--format=%s", "main", cwd=repo).splitlines()


def sauce_lines(recipe: str) -> list[str]:
    """What Task 2 judges: the recipe without Task 3's garnish line and conflict markers."""
    return [line for line in recipe_lines(recipe) if line != GARNISH and not line.startswith(MARKERS)]


def sauce_done(recipe: str, dessert: str | None, found: list[str]) -> bool:
    """Task 2's whole check, for any copy of main."""
    return (
        sauce_lines(recipe) == SAUCE_RECIPE
        and dessert is not None
        and DESSERT in dessert
        and all(s in found for s in ("Start the recipe", "Add dessert", "Add secret sauce"))
    )


def garnish_done(recipe: str, found: list[str]) -> bool:
    """Task 3's whole check, for any copy of main."""
    got = recipe_lines(recipe)
    return (
        not has_markers(recipe)
        and got[:4] == [TITLE, *ORIGINAL]
        and sorted(got[4:]) == sorted([SAUCE, GARNISH])
        and "Add a basil garnish" in found
    )


def sauce_fixed_locally() -> bool:
    recipe = practice_main("recipe.md") or ""
    return sauce_done(recipe, practice_main("dessert.md"), subjects(practice_repo()))


def garnish_fixed_locally() -> bool:
    return garnish_done(practice_main("recipe.md") or "", subjects(practice_repo()))


def cherry_pick_in_progress() -> bool:
    """True if the practice repo is stopped in the middle of a cherry-pick (never in CI)."""
    repo = practice_repo()
    return repo is not None and git_ok("rev-parse", "--verify", "--quiet", "CHERRY_PICK_HEAD", cwd=repo)


def bundle_is_behind(answer: Path) -> bool:
    """True if the practice repo's main is a different commit from the bundle's main."""
    repo = practice_repo()
    if repo is None or not git_ok("rev-parse", "--verify", "--quiet", "main", cwd=repo):
        return False
    local = git("rev-parse", "main", cwd=repo).strip()
    return local != git("rev-parse", "main", cwd=answer).strip()


def stale_note(answer: Path, fixed_locally) -> str:
    """Extra advice, only when the practice repo has moved on AND passes this task there."""
    if bundle_is_behind(answer) and fixed_locally():
        return (
            "\nYour practice repo is already fixed, but answer.bundle was made before that. "
            f"Make it again from inside .scenarios/git-undo:\n  {BUNDLE_CMD}"
        )
    return ""


def last_commit_added(answer: Path) -> list[str]:
    """The recipe.md lines that the newest commit on main added."""
    if not git_ok("rev-parse", "--verify", "--quiet", "main~1", cwd=answer):
        return []
    diff = git("diff", "main~1", "main", "--", "recipe.md", cwd=answer)
    return [
        line[1:].rstrip() for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++")
    ]


def wrong_message(answer: Path, line: str, subject: str, redo: str, fixed_locally) -> str:
    """The content is right but the commit that added `line` isn't called `subject`."""
    note = stale_note(answer, fixed_locally)
    if note:  # already renamed in the practice repo: only the bundle is old
        return f"main's history in your bundle has no \"{subject}\" commit." + note
    start = (
        f"recipe.md in your bundle has the line `{line}`, but main's history has no \"{subject}\" commit: "
        "the commit that added it has a different message. The check needs the original message, "
        "which cherry-pick keeps on its own. "
    )
    if line in last_commit_added(answer):
        return start + (
            "It's your newest commit, so rename it from inside .scenarios/git-undo, then make the bundle "
            f"again (amend is safe here because the practice repo is never pushed):\n"
            f"  git commit --amend -m \"{subject}\"\n  {BUNDLE_CMD}"
        )
    return start + (
        f"It isn't your newest commit, so start over: from the course folder run `{RESET_CMD}`, "
        f"then {redo}, and make the bundle again."
    )


def conflict_message(answer: Path, subject: str) -> str:
    """Conflict markers are committed on main in the bundle."""
    start = (
        "recipe.md on main in your bundle still has conflict marker lines (<<<<<<<, ======= or "
        ">>>>>>>). "
    )
    edit = (
        "In .scenarios/git-undo, open recipe.md, keep the lines you want, delete the three marker "
        "lines and save. "
    )
    note = stale_note(answer, garnish_fixed_locally)
    if note:  # already fixed in the practice repo: only the bundle is old
        return start + note.lstrip("\n")
    if cherry_pick_in_progress():
        return start + (
            "Your practice repo is still in the middle of a cherry-pick. " + edit
            + "Then run `git add recipe.md` and `git cherry-pick --continue --no-edit`, and make the "
            f"bundle again:\n  {BUNDLE_CMD}"
        )
    start += (
        "They were committed, so the cherry-pick is already over and `git cherry-pick --continue` or "
        "`git cherry-pick --abort` won't work now. " + edit
    )
    newest_has_markers = any(line.startswith(MARKERS) for line in last_commit_added(answer))
    if subject not in subjects(answer) and newest_has_markers:
        return start + (
            f"Then fix your newest commit (the one with the markers) and give it the name \"{subject}\" "
            f"in one go, and make the bundle again:\n  git commit -a --amend -m \"{subject}\"\n  {BUNDLE_CMD}"
        )
    return start + (
        "Then commit the fix and make the bundle again:\n"
        f"  git commit -am \"Remove conflict markers\"\n  {BUNDLE_CMD}"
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
