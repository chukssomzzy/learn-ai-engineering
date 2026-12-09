"""Reference solution for python-capstone: the studytrack package, built in 6 tasks.

The package's code is the checks' own reference (modules/python-capstone/tests/_reference),
so the solution and the planted-bug versions share one source. `stage(learner, n)` leaves
work/python-capstone as a learner has it after Task n; Task 5 also commits, pushes and tags,
in the learner's real repo, with the local bare "GitHub" as origin.

`uv.lock` comes from python_capstone_uv.lock, made once with `uv lock` from FINAL_PYPROJECT
(the tests have no network). Task 6's Docker build uses it with `uv sync --frozen`.
"""

from __future__ import annotations

import datetime
from pathlib import Path

from helpers import ROOT, commit_all, git

WORK = "work/python-capstone"
MODULE = ROOT / "modules/python-capstone"
REFERENCE = MODULE / "tests/_reference/studytrack"
LOCK = Path(__file__).with_name("python_capstone_uv.lock").read_text()
TODAY = datetime.date.today().isoformat()
CI_FILE = ".github/workflows/studytrack-tests.yml"
RELEASE_FILE = ".github/workflows/studytrack-release.yml"
TAG = "studytrack-v1.0.0"

PYPROJECT = """\
[project]
name = "studytrack"
version = "0.1.0"
description = "Log study sessions and see your progress."
requires-python = ">=3.12"
dependencies = ["pydantic>=2"]

[project.scripts]
study = "studytrack.__main__:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
"""

PYTEST_SETTINGS = """
[tool.pytest.ini_options]
pythonpath = ["."]
"""

# What `uv add --dev pytest` appends (written by hand here: the tests have no network).
DEV_GROUP = """
[dependency-groups]
dev = [
    "pytest>=8",
]
"""

FINAL_PYPROJECT = (PYPROJECT + PYTEST_SETTINGS + DEV_GROUP).replace('version = "0.1.0"',
                                                                    'version = "1.0.0"')

INIT = '"""studytrack: log study sessions and see your progress."""\n'

TASK1_MAIN = '''\
"""The study command: log study sessions and see your progress."""

import sys

USAGE = "usage: study log <subject> <minutes> [--day YYYY-MM-DD] [--note TEXT] | study report [--week] | study streak"


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        print(USAGE)
        return 1
    print(f"error: unknown command {argv[0]}")
    print(USAGE)
    return 1


if __name__ == "__main__":
    sys.exit(main())
'''

TESTS = '''\
from datetime import date

import pytest
from pydantic import ValidationError

from studytrack.db import add_session, connect, study_days, totals
from studytrack.models import Session
from studytrack.reports import report_lines, streak, week_start

TODAY = date(2026, 3, 10)


def make_db(tmp_path, sessions):
    """A database in a fresh folder, with (subject, minutes, day) sessions saved in it."""
    conn = connect(tmp_path / "test.db")
    for subject, minutes, day in sessions:
        add_session(conn, Session(subject=subject, minutes=minutes, day=day))
    return conn


def test_subject_is_stripped():
    assert Session(subject="  Python ", minutes=30).subject == "Python"


def test_subject_of_only_spaces_is_refused():
    with pytest.raises(ValidationError):
        Session(subject="   ", minutes=30)


def test_subject_over_40_characters_is_refused():
    with pytest.raises(ValidationError):
        Session(subject="x" * 41, minutes=30)


def test_subject_of_40_characters_is_accepted_even_with_spaces_around_it():
    assert Session(subject="x" * 40, minutes=30).subject == "x" * 40
    assert Session(subject=" " + "x" * 40 + " ", minutes=30).subject == "x" * 40


@pytest.mark.parametrize("minutes", [0, 601])
def test_minutes_out_of_range_are_refused(minutes):
    with pytest.raises(ValidationError):
        Session(subject="Python", minutes=minutes)


@pytest.mark.parametrize("minutes", [1, 600])
def test_minutes_at_the_edges_are_accepted(minutes):
    assert Session(subject="Python", minutes=minutes).minutes == minutes


def test_totals_add_up_minutes_biggest_first_ties_by_name(tmp_path):
    conn = make_db(tmp_path, [("SQL", 45, TODAY), ("Python", 60, TODAY),
                              ("Git", 45, TODAY), ("Python", 60, TODAY)])
    assert totals(conn) == [("Python", 120), ("Git", 45), ("SQL", 45)]


def test_report_lines():
    assert report_lines([("Python", 120), ("Git", 45)]) == [
        "Python  120 min",
        "Git      45 min",
        "Total   165 min",
    ]


def test_week_starts_six_days_before_today():
    assert week_start(TODAY) == date(2026, 3, 4)


def test_the_first_day_of_the_week_counts(tmp_path):
    conn = make_db(tmp_path, [("Python", 30, date(2026, 3, 4)), ("Python", 99, date(2026, 3, 3))])
    assert totals(conn, date(2026, 3, 4)) == [("Python", 30)]


def test_streak_ending_today_stops_at_a_gap():
    days = {date(2026, 3, 10), date(2026, 3, 9), date(2026, 3, 7)}
    assert streak(days, TODAY) == 2


def test_streak_ending_yesterday_when_nothing_today_yet():
    days = {date(2026, 3, 9), date(2026, 3, 8)}
    assert streak(days, TODAY) == 2


def test_study_days(tmp_path):
    conn = make_db(tmp_path, [("Python", 30, TODAY), ("Git", 10, TODAY)])
    assert study_days(conn) == {TODAY}
'''

CHANGELOG = f"""\
# Changelog

All notable changes to studytrack are written down here.
The format is based on Keep a Changelog, and studytrack uses Semantic Versioning.

## [Unreleased]

## [1.0.0] - {TODAY}

### Added

- `study log` saves a study session, checked by Pydantic, to SQLite.
- `study report` and `study report --week` show the minutes per subject.
- `study streak` counts the days in a row you studied.
"""

CI_WORKFLOW = """\
name: studytrack tests

on:
  push:
    paths:
      - "work/python-capstone/**"
      - ".github/workflows/studytrack-tests.yml"
  pull_request:
    paths:
      - "work/python-capstone/**"
      - ".github/workflows/studytrack-tests.yml"

jobs:
  test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: work/python-capstone
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - name: Run the tests
        run: uv run pytest
"""

RELEASE_WORKFLOW = """\
name: studytrack release

on:
  push:
    tags:
      - "studytrack-v*"

permissions:
  contents: write

jobs:
  release:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: work/python-capstone
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - name: Run the tests
        run: uv run pytest
      - name: Build the package
        run: uv build
      - name: Create the GitHub release
        run: gh release create "$GITHUB_REF_NAME" dist/* --title "$GITHUB_REF_NAME" --notes "See work/python-capstone/CHANGELOG.md for what changed."
        env:
          GH_TOKEN: ${{ github.token }}
"""

DOCKERFILE = """\
FROM python:3.12-slim
RUN pip install --no-cache-dir uv==0.9.27
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY studytrack ./studytrack
RUN uv sync --frozen --no-editable --no-dev
ENV PATH="/app/.venv/bin:$PATH"
ENV STUDY_DB=/data/study.db
ENTRYPOINT ["study"]
"""

DOCKERIGNORE = ".venv\n**/__pycache__\n*.db\n"


def reference_package() -> dict[str, str]:
    return {f"studytrack/{p.name}": p.read_text() for p in sorted(REFERENCE.glob("*.py"))}


STAGES = {
    1: {"pyproject.toml": PYPROJECT, "studytrack/__init__.py": INIT,
        "studytrack/__main__.py": TASK1_MAIN},
    2: reference_package(),
    3: {},
    4: {"tests/test_studytrack.py": TESTS, "pyproject.toml": PYPROJECT + PYTEST_SETTINGS},
    5: {"pyproject.toml": FINAL_PYPROJECT, "CHANGELOG.md": CHANGELOG, "uv.lock": LOCK},
    6: {"Dockerfile": DOCKERFILE, ".dockerignore": DOCKERIGNORE},
}


def work(learner: Path) -> Path:
    return learner / WORK


def write(learner: Path, files: dict, base: str = WORK) -> None:
    for rel, text in files.items():
        path = learner / base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def remove(learner: Path, *rels: str) -> None:
    for rel in rels:
        (work(learner) / rel).unlink(missing_ok=True)


def commit_push(learner: Path, message: str) -> None:
    commit_all(learner, message)
    git(learner, "push", "-q", "origin", "HEAD:main")


def workflows(learner: Path, ci: str = CI_WORKFLOW, release: str | None = RELEASE_WORKFLOW) -> None:
    write(learner, {CI_FILE: ci}, base=".")
    if release is not None:
        write(learner, {RELEASE_FILE: release}, base=".")


def tag(learner: Path, name: str = TAG, annotated: bool = True, push: bool = True,
        at: str = "HEAD") -> None:
    if annotated:
        git(learner, "tag", "-a", name, "-m", f"studytrack {name.removeprefix('studytrack-v')}", at)
    else:
        git(learner, "tag", name, at)
    if push:
        git(learner, "push", "-q", "origin", name)


def stage(learner: Path, n: int) -> None:
    """Leave work/python-capstone as it is after finishing Task n (files only, no Git)."""
    for task in range(1, n + 1):
        write(learner, STAGES[task])
        if task == 5:
            workflows(learner)


def task5(learner: Path) -> None:
    """The release: files, one release commit pushed, then the annotated tag pushed."""
    stage(learner, 5)
    commit_push(learner, "studytrack: release 1.0.0")
    tag(learner)


def solve(learner: Path) -> None:
    """Every required task (1 to 5)."""
    stage(learner, 4)
    task5(learner)


def solve_all(learner: Path) -> None:
    """Every task, the optional Docker one too (it needs no commit: it's checked on disk)."""
    solve(learner)
    write(learner, STAGES[6])
    commit_push(learner, "studytrack: a Dockerfile")


def break_it(learner: Path) -> None:
    """A wrong solution: report totals count sessions instead of minutes."""
    stage(learner, 4)
    p = work(learner) / "studytrack/db.py"
    p.write_text(p.read_text().replace("SUM(minutes)", "COUNT(*)"))
