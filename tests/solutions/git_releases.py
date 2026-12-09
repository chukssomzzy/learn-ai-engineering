"""Reference solution for git-releases: ship the reportcard package from python-packages.

`package(learner)` first does python-packages (all of it, tests included) and pushes it, the
way a learner arrives at this module. Each task's function then does what the lesson says,
in the learner's real repo, and pushes, so `git ls-remote origin` (the local bare "GitHub")
sees the tags.
"""

from __future__ import annotations

import datetime
import re
from pathlib import Path

from helpers import ROOT, commit_all, git, start
from solutions import python_packages as pk

PKG = "work/python-packages"
CI_FILE = ".github/workflows/reportcard-tests.yml"
RELEASE_FILE = ".github/workflows/reportcard-release.yml"
TODAY = datetime.date.today().isoformat()

CI_WORKFLOW = """\
name: reportcard tests

on:
  push:
    paths:
      - "work/python-packages/**"
      - ".github/workflows/reportcard-tests.yml"
  pull_request:
    paths:
      - "work/python-packages/**"
      - ".github/workflows/reportcard-tests.yml"

jobs:
  test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: work/python-packages
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - name: Run the tests
        run: uv run pytest
"""

RELEASE_WORKFLOW = """\
name: reportcard release

on:
  push:
    tags:
      - "reportcard-v*"

permissions:
  contents: write

jobs:
  release:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: work/python-packages
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - name: Run the tests
        run: uv run pytest
      - name: Build the package
        run: uv build
      - name: Create the GitHub release
        run: gh release create "$GITHUB_REF_NAME" dist/* --title "$GITHUB_REF_NAME" --notes "See CHANGELOG.md for what changed."
        env:
          GH_TOKEN: ${{ github.token }}
"""

# What `uv add --dev pytest` appends (written by hand here: the tests have no network).
DEV_GROUP = """
[dependency-groups]
dev = [
    "pytest>=8",
]
"""

CHANGELOG_020 = f"""\
# Changelog

All notable changes to reportcard are written down here.
The format is based on Keep a Changelog, and reportcard uses Semantic Versioning.

## [Unreleased]

## [0.2.0] - {TODAY}

### Added

- Tests for grade(), initials() and report_line().
- A GitHub Actions workflow that runs the tests on every push.
"""

CHANGELOG_030 = CHANGELOG_020.replace("## [Unreleased]\n", f"""\
## [Unreleased]

## [0.3.0] - {TODAY}

### Added

- Every release on GitHub comes with the built package files.
""")


def path(learner: Path, rel: str) -> Path:
    return learner / rel


def write(learner: Path, rel: str, text: str) -> None:
    p = path(learner, rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def commit_push(learner: Path, message: str) -> None:
    commit_all(learner, message)
    git(learner, "push", "-q", "origin", "HEAD:main")


def set_version(learner: Path, version: str) -> None:
    p = path(learner, f"{PKG}/pyproject.toml")
    text = p.read_text()
    old = next(line for line in text.splitlines() if line.startswith("version = "))
    p.write_text(text.replace(old, f'version = "{version}"', 1))


def tag(learner: Path, version: str, annotated: bool = True, push: bool = True,
        name: str | None = None, at: str = "HEAD") -> str:
    name = name or f"reportcard-v{version}"
    if annotated:
        git(learner, "tag", "-a", name, "-m", f"reportcard {version}", at)
    else:
        git(learner, "tag", name, at)
    if push:
        git(learner, "push", "-q", "origin", name)
    return name


def no_tests_snippet() -> tuple[str, str]:
    """The test file and the pytest settings from the lesson's "No tests yet?" section."""
    lesson = (ROOT / "modules/git-releases/lesson.md").read_text()
    section = lesson.split("### No tests yet?")[1].split("\n### ")[0]
    python = re.search(r"```python\n(.*?)```", section, re.S).group(1)
    toml = re.search(r"```toml\n(.*?)```", section, re.S).group(1)
    return python, toml


def add_lesson_tests(learner: Path) -> None:
    """What a learner who skipped python-packages' optional Task 6 does first."""
    python, toml = no_tests_snippet()
    write(learner, f"{PKG}/tests/test_reportcard.py", python)
    p = path(learner, f"{PKG}/pyproject.toml")
    p.write_text(p.read_text() + "\n" + toml)


def package(learner: Path, with_tests: bool = True) -> None:
    """python-packages committed and pushed: where this module starts. Without its optional
    Task 6, the tests come from this lesson's "No tests yet?" section instead."""
    start(learner, "python-packages")
    if with_tests:
        pk.solve(learner)
    else:
        pk.solve_required(learner)
        add_lesson_tests(learner)
    commit_push(learner, "python-packages: package the report-card tools")


def ensure_package(learner: Path) -> None:
    """Do python-packages first if it isn't there (a learner may arrive from either path)."""
    if not path(learner, f"{PKG}/pyproject.toml").exists():
        package(learner)
    elif not list(path(learner, f"{PKG}/tests").glob("test_*.py")):
        add_lesson_tests(learner)


def task1(learner: Path) -> None:
    p = path(learner, f"{PKG}/pyproject.toml")
    p.write_text(p.read_text() + DEV_GROUP)
    write(learner, CI_FILE, CI_WORKFLOW)
    commit_push(learner, "reportcard: run the tests on every push")


def task2(learner: Path, version: str = "0.2.0", changelog: str = CHANGELOG_020) -> None:
    set_version(learner, version)
    write(learner, f"{PKG}/CHANGELOG.md", changelog)
    commit_push(learner, f"reportcard: release {version}")


def task3(learner: Path, version: str = "0.2.0") -> None:
    tag(learner, version)


def task4(learner: Path) -> None:
    write(learner, RELEASE_FILE, RELEASE_WORKFLOW)
    task2(learner, "0.3.0", CHANGELOG_030)
    task3(learner, "0.3.0")


def solve(learner: Path) -> None:
    """Every required task, doing python-packages first if it isn't done yet."""
    ensure_package(learner)
    task1(learner)
    task2(learner)
    task3(learner)


def solve_all(learner: Path) -> None:
    solve(learner)
    task4(learner)
