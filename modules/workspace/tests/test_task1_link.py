"""Link the course to your repo"""

import re
import tomllib

from course.testing import expect, fail, git, work_root

SEE = "lesson.md#task-1-link-the-course-to-your-repo"
COMMIT = '  git add -A\n  git commit -m "Link the course to my repo"'


def committed(path: str) -> str | None:
    """The file's contents in the latest commit, or None if it was never committed."""
    out = git("show", f"HEAD:{path}", check=False)
    return out if out else None


def on_disk(path: str) -> str:
    file = work_root() / path
    return file.read_text() if file.is_file() else ""


def repo_in(text: str | None) -> str:
    try:
        repo = tomllib.loads(text or "").get("repo", "")
    except tomllib.TOMLDecodeError:
        return ""
    return repo if isinstance(repo, str) and re.fullmatch(r"[\w.-]+/[\w.-]+", repo) else ""


def has_card(text: str | None) -> bool:
    text = text or ""
    return "raw.githubusercontent.com/" in text and "/progress/progress.svg" in text


def test_course_toml_has_your_repo():
    """course.toml knows your GitHub repo, and it's committed"""
    if repo_in(committed("course.toml")):
        return
    expect(
        not repo_in(on_disk("course.toml")),
        "You ran `uv run course init`, but its changes aren't committed yet. "
        "This check reads what's committed, so commit them:\n" + COMMIT,
        see=SEE,
    )
    fail(
        "course.toml doesn't have your repo name yet. In the terminal, run:\n"
        "  uv run course init\n"
        "then commit:\n" + COMMIT,
        see=SEE,
    )


def test_readme_shows_your_progress_card():
    """README.md shows your own progress card, and it's committed"""
    if has_card(committed("README.md")):
        return
    expect(
        not has_card(on_disk("README.md")),
        "Your README has your progress card, but it isn't committed yet. "
        "This check reads what's committed, so commit it:\n" + COMMIT,
        see=SEE,
    )
    fail(
        "Your README doesn't have your progress card yet. Run `uv run course init`, then commit:\n" + COMMIT,
        see=SEE,
    )
