"""Reference solution for python-capstone: the studytrack package, built in 9 tasks.

    1 set up the package        2 the Session model          3 save and log
    4 totals, week, streak      5 report and streak commands 6 test it
    7 CI on every push          8 release 1.0.0              9 containerise it (optional)

The package's code is the checks' own reference (modules/python-capstone/tests/_reference),
so the solution and the planted-bug versions share one source. The files a learner has after
Tasks 2 to 4 are cut out of that reference (the Task 3 db.py stops before `totals`; the Task 3
and 4 __main__.py has no report or streak command yet), so each task has files only it adds.

`stage(learner, n)` leaves work/python-capstone as a learner has it after Task n (files only).
`through(learner, n)` is the whole story: Tasks 7 and 8 also commit, push and tag, in the
learner's real repo, with the local bare "GitHub" as origin: the CI commit (Task 7) first,
then the release commit and its tag (Task 8).

`uv.lock` comes from python_capstone_uv.lock, made once with `uv lock` from FINAL_PYPROJECT
(the tests have no network). Task 7's lock is the same file at version 0.1.0 (that's what
`uv add --dev pytest` leaves). Task 9's Docker build uses the 1.0.0 lock with `uv sync --frozen`.
"""

from __future__ import annotations

import datetime
from pathlib import Path

from helpers import ROOT, commit_all, git

WORK = "work/python-capstone"
MODULE = ROOT / "modules/python-capstone"
REFERENCE = MODULE / "tests/_reference/studytrack"
LOCK = Path(__file__).with_name("python_capstone_uv.lock").read_text()
LOCK_0_1_0 = LOCK.replace('name = "studytrack"\nversion = "1.0.0"', 'name = "studytrack"\nversion = "0.1.0"')
assert LOCK_0_1_0 != LOCK
TODAY = datetime.date.today().isoformat()
CI_FILE = ".github/workflows/studytrack-tests.yml"
RELEASE_FILE = ".github/workflows/studytrack-release.yml"
TAG = "studytrack-v1.0.0"
CI_MESSAGE = "studytrack: CI on every push"
RELEASE_MESSAGE = "studytrack: release 1.0.0"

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

CI_PYPROJECT = PYPROJECT + PYTEST_SETTINGS + DEV_GROUP  # after Task 7, still version 0.1.0
FINAL_PYPROJECT = CI_PYPROJECT.replace('version = "0.1.0"', 'version = "1.0.0"')

INIT = '"""studytrack: log study sessions and see your progress."""\n'

TASK1_MAIN = '''\
"""The study command: log study sessions and see your progress."""

import sys

USAGE = "usage: study log <subject> <minutes> [--day YYYY-MM-DD] [--note TEXT] | study report [--week] | study streak"


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        print(USAGE, file=sys.stderr)
        return 1
    print(f"error: unknown command {argv[0]}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
'''

TESTS = '''\
from datetime import date

import pytest
from pydantic import ValidationError

from studytrack.__main__ import main
from studytrack.db import add_session, study_days, totals
from studytrack.models import Session
from studytrack.reports import report_lines, streak, week_start

TODAY = date(2026, 3, 10)


def save_all(db, sessions):
    """Save (subject, minutes, day) sessions in the database."""
    for subject, minutes, day in sessions:
        add_session(db, Session(subject=subject, minutes=minutes, day=day))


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


def test_totals_add_up_minutes_biggest_first_ties_by_name(db):
    save_all(db, [("SQL", 45, TODAY), ("Python", 60, TODAY), ("Git", 45, TODAY), ("Python", 60, TODAY)])
    assert totals(db) == [("Python", 120), ("Git", 45), ("SQL", 45)]


def test_report_lines():
    assert report_lines([("Python", 120), ("Git", 45)]) == [
        "Python  120 min",
        "Git      45 min",
        "Total   165 min",
    ]


def test_report_lines_pad_to_the_word_total_when_it_is_the_longest_name():
    assert report_lines([("Go", 5)]) == [
        "Go     5 min",
        "Total  5 min",
    ]


def test_week_starts_six_days_before_today():
    assert week_start(TODAY) == date(2026, 3, 4)


def test_the_first_day_of_the_week_counts(db):
    save_all(db, [("Python", 30, date(2026, 3, 4)), ("Python", 99, date(2026, 3, 3))])
    assert totals(db, date(2026, 3, 4)) == [("Python", 30)]


def test_streak_ending_today_stops_at_a_gap():
    days = {date(2026, 3, 10), date(2026, 3, 9), date(2026, 3, 7)}
    assert streak(days, TODAY) == 2


def test_streak_ending_yesterday_when_nothing_today_yet():
    days = {date(2026, 3, 9), date(2026, 3, 8)}
    assert streak(days, TODAY) == 2


def test_study_days(db):
    save_all(db, [("Python", 30, TODAY), ("Git", 10, TODAY)])
    assert study_days(db) == {TODAY}


def test_log_saves_the_session(db, capsys):
    code = main(["log", "Python", "45", "--day", "2026-03-01"], today=TODAY)
    assert code == 0
    assert capsys.readouterr().out == "Logged 45 min of Python on 2026-03-01.\\n"
    assert totals(db) == [("Python", 45)]
    assert study_days(db) == {date(2026, 3, 1)}


def test_log_refuses_bad_input_and_saves_nothing(db, capsys):
    code = main(["log", "Python", "0"], today=TODAY)
    assert code == 1
    assert capsys.readouterr().err.startswith("error:")
    assert totals(db) == []
'''

CONFTEST = '''\
import pytest

from studytrack.db import connect


@pytest.fixture
def db(tmp_path, monkeypatch):
    """A new, empty database for one test. STUDY_DB points at it, so main() saves there too."""
    path = tmp_path / "test.db"
    monkeypatch.setenv("STUDY_DB", str(path))
    conn = connect(path)
    yield conn
    conn.close()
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
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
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
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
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


def reference_text(name: str) -> str:
    return (REFERENCE / name).read_text()


def drop(text: str, *parts: str) -> str:
    """`text` without each of `parts` (each must be in it exactly once)."""
    for part in parts:
        assert text.count(part) == 1, part
        text = text.replace(part, "")
    return text


def between(text: str, start: str, end: str) -> str:
    """The part of `text` from `start` up to (not including) `end`."""
    begin = text.index(start)
    return text[begin:text.index(end, begin)]


# Task 3's db.py: connect and add_session (the reference up to `totals`).
DB_SAVE = drop(reference_text("db.py")[:reference_text("db.py").index("\n\ndef totals(")].rstrip() + "\n",
               "from datetime import date\n")

# Tasks 3 and 4's __main__.py: the log command only (the reference without report and streak).
_MAIN = reference_text("__main__.py")
MAIN_LOG = drop(_MAIN,
                "from .reports import report_lines, streak, week_start\n",
                between(_MAIN, "def report(args, today):", "def main("),
                '    if command == "report":\n        return report(args, today)\n'
                '    if command == "streak":\n        return show_streak(args, today)\n').replace(
    "from .db import add_session, connect, study_days, totals\n", "from .db import add_session, connect\n")
assert "totals" not in MAIN_LOG and "reports" not in MAIN_LOG and "streak(" not in MAIN_LOG

STAGES = {
    1: {"pyproject.toml": PYPROJECT, "studytrack/__init__.py": INIT,
        "studytrack/__main__.py": TASK1_MAIN},
    2: {"studytrack/models.py": reference_text("models.py")},
    3: {"studytrack/db.py": DB_SAVE, "studytrack/__main__.py": MAIN_LOG},
    4: {"studytrack/db.py": reference_text("db.py"), "studytrack/reports.py": reference_text("reports.py")},
    5: {"studytrack/__main__.py": _MAIN},
    6: {"tests/test_studytrack.py": TESTS, "tests/conftest.py": CONFTEST,
        "pyproject.toml": PYPROJECT + PYTEST_SETTINGS},
    7: {"pyproject.toml": CI_PYPROJECT, "uv.lock": LOCK_0_1_0},
    8: {"pyproject.toml": FINAL_PYPROJECT, "CHANGELOG.md": CHANGELOG, "uv.lock": LOCK},
    9: {"Dockerfile": DOCKERFILE, ".dockerignore": DOCKERIGNORE},
}
# Workflow files go at the top of the repository, not in work/python-capstone.
WORKFLOW_FILES = {7: {CI_FILE: CI_WORKFLOW}, 8: {RELEASE_FILE: RELEASE_WORKFLOW}}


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


def stage_task(learner: Path, task: int) -> None:
    """Write the files Task `task` adds (no Git)."""
    write(learner, STAGES[task])
    write(learner, WORKFLOW_FILES.get(task, {}), base=".")


def stage(learner: Path, n: int) -> None:
    """Leave work/python-capstone as it is after finishing Task n (files only, no Git)."""
    for task in range(1, n + 1):
        stage_task(learner, task)


def task7(learner: Path) -> None:
    """CI: the dev dependency and the tests workflow, in a commit of their own, pushed."""
    stage_task(learner, 7)
    commit_push(learner, CI_MESSAGE)


def task8(learner: Path) -> None:
    """The release: version, changelog, lock and the release workflow in one commit, pushed,
    then the annotated tag, pushed."""
    stage_task(learner, 8)
    commit_push(learner, RELEASE_MESSAGE)
    tag(learner)


def through(learner: Path, n: int) -> None:
    """Everything a learner has after finishing Task n, Git included. Tasks 1 to 6 are files
    only. From Task 7 on, these are committed and pushed, in this order: the package and its
    tests, the CI commit (Task 7), then the release commit and its annotated tag (Task 8).
    Task 9 adds one more commit."""
    stage(learner, min(n, 6))
    if n < 7:
        return
    commit_push(learner, "studytrack: the package and its tests")
    task7(learner)
    if n < 8:
        return
    task8(learner)
    if n < 9:
        return
    stage_task(learner, 9)
    commit_push(learner, "studytrack: a Dockerfile")


def solve(learner: Path) -> None:
    """Every required task (1 to 8)."""
    through(learner, 8)


def solve_all(learner: Path) -> None:
    """Every task, the optional Docker one too (it needs no commit: it's checked on disk)."""
    through(learner, 9)


def break_it(learner: Path) -> None:
    """A wrong solution: report totals count sessions instead of minutes."""
    stage(learner, 6)
    p = work(learner) / "studytrack/db.py"
    p.write_text(p.read_text().replace("SUM(minutes)", "COUNT(*)"))
