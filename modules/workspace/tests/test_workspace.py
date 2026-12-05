import re
import tomllib

from course.testing import expect, git, work_root

HELLO = "work/workspace/hello.md"


def committed(path: str) -> str | None:
    """The file's contents in the latest commit, or None if it was never committed."""
    out = git("show", f"HEAD:{path}", check=False)
    return out if out else None


def test_course_is_linked_to_your_repo():
    """course.toml knows your GitHub repo"""
    saved = committed("course.toml") or ""
    repo = tomllib.loads(saved).get("repo", "") if saved else ""
    expect(
        re.fullmatch(r"[\w.-]+/[\w.-]+", repo),
        "Your committed course.toml doesn't have your repo name yet. Run `uv run course init`, "
        "then commit.",
        see="lesson.md#your-project",
    )


def test_readme_shows_your_progress_card():
    """README.md shows your own progress card"""
    readme = committed("README.md") or ""
    expect(
        "raw.githubusercontent.com/" in readme and "/progress/progress.svg" in readme,
        "Your README doesn't have your progress card yet, or it isn't committed. "
        "Run `uv run course init`, then commit.",
        see="lesson.md#your-project",
    )


def test_hello_is_filled_in():
    """hello.md has no blanks left"""
    text = (work_root() / HELLO).read_text()
    expect(
        "___" not in text,
        f"{HELLO} still has {text.count('___')} blank(s) (___). Replace each one with your own words.",
        see="lesson.md#your-project",
    )


def test_hello_is_committed():
    """hello.md is committed"""
    saved = committed(HELLO)
    expect(saved is not None, f"{HELLO} has never been committed.", see="lesson.md#saving-your-work-commit-and-push")
    current = (work_root() / HELLO).read_text()
    expect(
        saved == current,
        f"You've changed {HELLO} since your last commit. Commit it:\n"
        '  git add -A\n  git commit -m "Say hello"',
        see="lesson.md#saving-your-work-commit-and-push",
    )
