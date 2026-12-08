"""Builds the practice repo for this module in .scenarios/git-bisect/.

The story: the report-card toolkit's tests passed when version 1.0 was tagged.
Ten commits later, `test_report.py` fails on main. One commit, "Tidy up
grade()", quietly changed `>=` to `>`, so a score of exactly 90 gets a B.

    0  Start the report-card toolkit          tag v0.1
       ... 13 commits, tests pass ...
    14 Add top_students()                     syntax error: can't be tested
    15 Fix the missing colon in top_students()
       ...
    18 Release version 1.0                    tag v1.0
       ...
    22 Tidy up grade()                        the first bad commit
       ... 6 harmless commits ...
    28 Thank the testers in the README        main

- Task 1: bisect by hand from v1.0 to main (10 candidates, 3 or 4 steps).
- Task 2: the same with `git bisect run`.
- Task 3: fix grade() on a fix- branch, hand in a bundle.
- Task 4 (optional): bisect from v0.1. The first commit bisect picks is the
  untestable one (28 candidates, so it's the exact midpoint), which pytest
  can't load (exit code 2, which `bisect run` counts as bad). It has to be
  skipped, by hand or with a script that exits 125.

Authors, dates and settings are fixed (signing off, SHA-1, branch name main)
so every learner gets the same hashes; the task checks rely on them. Every
version of report.py and of test_report.py has a different size: Python
reuses cached bytecode when a file's size and modification second match, and
`bisect run` checks out several commits a second.
"""

import os
import subprocess
from pathlib import Path

ADA = {"GIT_AUTHOR_NAME": "Ada", "GIT_AUTHOR_EMAIL": "ada@example.com"}
SAM = {"GIT_AUTHOR_NAME": "Sam", "GIT_AUTHOR_EMAIL": "sam@example.com"}
COMMITTER = {"GIT_COMMITTER_NAME": "School Bot", "GIT_COMMITTER_EMAIL": "bot@school.example"}

GITIGNORE = "__pycache__/\n.pytest_cache/\n"

REPORT = '''\
"""The report-card toolkit: grades and reports for a class."""


def grade(score):
    """The letter grade for a score out of 100."""
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"
'''

TESTS = '''\
from report import grade


def test_grade():
    assert grade(95) == "A"
    assert grade(90) == "A"
    assert grade(80) == "B"
    assert grade(72) == "C"
    assert grade(60) == "D"
    assert grade(59) == "F"
'''

README = """\
# Report-card toolkit

Small functions that turn a class's scores into grades and reports.
"""


def _git(repo: Path, *args: str, who: dict | None = None, date: str | None = None) -> None:
    env = {**os.environ, **COMMITTER, **(who or ADA)}
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    # A learner's global config must not change the hashes (e.g. signed commits).
    cmd = ["git", "-c", "commit.gpgsign=false", *args]
    subprocess.run(cmd, cwd=repo, env=env, check=True, capture_output=True)


def _write(repo: Path, name: str, text: str) -> None:
    (repo / name).write_text(text)


def _append(repo: Path, name: str, text: str) -> None:
    with (repo / name).open("a") as fh:
        fh.write(text)


def _edit(repo: Path, name: str, old: str, new: str) -> None:
    path = repo / name
    text = path.read_text()
    assert old in text, f"{old!r} not in {name}"
    path.write_text(text.replace(old, new, 1))


def _imports(repo: Path, names: str) -> None:
    """Rewrite test_report.py's import line."""
    path = repo / "test_report.py"
    lines = path.read_text().splitlines(keepends=True)
    lines[0] = f"from report import {names}\n"
    path.write_text("".join(lines))


class _History:
    def __init__(self, repo: Path):
        self.repo = repo
        self.hour = 0

    def commit(self, message: str, who: dict = ADA) -> None:
        # One commit an hour from 9am on 2 June 2025, so dates (and hashes) never change.
        day, hour = divmod(self.hour, 8)
        self.hour += 1
        date = f"2025-06-{2 + day:02d}T{9 + hour:02d}:00:00+00:00"
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "--quiet", "-m", message, who=who, date=date)

    def tag(self, name: str) -> None:
        # A plain ref, not `git tag`: tag.gpgSign in a learner's config can't touch it.
        _git(self.repo, "update-ref", f"refs/tags/{name}", "HEAD")


def setup(scenario_dir: Path, work_dir: Path) -> None:
    repo = scenario_dir
    repo.mkdir(parents=True)
    _git(repo, "init", "--quiet", "--initial-branch=main", "--object-format=sha1")
    h = _History(repo)

    # 0
    _write(repo, ".gitignore", GITIGNORE)
    _write(repo, "report.py", REPORT)
    _write(repo, "test_report.py", TESTS)
    h.commit("Start the report-card toolkit")
    h.tag("v0.1")

    # 1
    _write(repo, "README.md", README)
    h.commit("Add a README")

    # 2
    _append(repo, "report.py", '''

def report_line(name, score):
    """One line of a report card, e.g. "Ada: 91 (A)"."""
    return f"{name}: {score} ({grade(score)})"
''')
    _imports(repo, "grade, report_line")
    _append(repo, "test_report.py", '''

def test_report_line():
    assert report_line("Ada", 91) == "Ada: 91 (A)"
''')
    h.commit("Add report_line()", SAM)

    # 3
    _append(repo, "README.md", """
## Running the tests

    uv run pytest -q test_report.py
""")
    h.commit("Explain how to run the tests")

    # 4
    _append(repo, "report.py", '''

def class_average(scores):
    """The mean of a list of scores."""
    return sum(scores) / len(scores)
''')
    _imports(repo, "class_average, grade, report_line")
    _append(repo, "test_report.py", '''

def test_class_average():
    assert class_average([80, 90, 70]) == 80
''')
    h.commit("Add class_average()", SAM)

    # 5
    _edit(repo, "report.py", '    """The mean of a list of scores."""\n',
          '    """The mean of a list of scores, or 0 for an empty class."""\n    if not scores:\n        return 0\n')
    _append(repo, "test_report.py", "    assert class_average([]) == 0\n")
    h.commit("Handle an empty class in class_average()", SAM)

    # 6
    _write(repo, "CHANGELOG.md", "# Changelog\n\n## Unreleased\n\n- grade(), report_line() and class_average()\n")
    h.commit("Add a changelog")

    # 7
    _append(repo, "report.py", '''

def count_passes(scores):
    """How many scores are a pass (50 or more)."""
    return sum(1 for score in scores if score >= 50)
''')
    _imports(repo, "class_average, count_passes, grade, report_line")
    _append(repo, "test_report.py", '''

def test_count_passes():
    assert count_passes([49, 50, 90]) == 2
''')
    h.commit("Add count_passes()")

    # 8
    _append(repo, "README.md", """
## Functions

- `grade(score)`: the letter grade for a score
- `report_line(name, score)`: one line of a report card
- `class_average(scores)`: the mean score
- `count_passes(scores)`: how many students passed
""")
    h.commit("Describe the functions in the README")

    # 9
    _append(repo, "report.py", '''

def best_score(scores):
    """The highest score, or None for an empty class."""
    return max(scores, default=None)
''')
    _imports(repo, "best_score, class_average, count_passes, grade, report_line")
    _append(repo, "test_report.py", '''

def test_best_score():
    assert best_score([61, 93, 78]) == 93
    assert best_score([]) is None
''')
    h.commit("Add best_score()", SAM)

    # 10
    _edit(repo, "report.py", '"""\n\n\ndef grade', '"""\n\nPASS_MARK = 50\n\n\ndef grade')
    _edit(repo, "report.py", "(50 or more)", "(PASS_MARK or more)")
    _edit(repo, "report.py", "if score >= 50)", "if score >= PASS_MARK)")
    h.commit("Move the pass mark into a setting")

    # 11
    _append(repo, "test_report.py", "    assert count_passes([50]) == 1\n")
    h.commit("Test a score right on the pass mark")

    # 12
    _edit(repo, "CHANGELOG.md", "class_average()\n", "class_average()\n- count_passes() and best_score()\n")
    h.commit("Update the changelog")

    # 13
    _write(repo, "CONTRIBUTING.md", "# Contributing\n\nRun the tests before every commit. Every function needs a test.\n"
           "Small commits with clear messages, please: we recieve a lot of them.\n")
    h.commit("Add a contributing guide")

    # 14: the commit nobody can test (Task 4). The def line has no colon.
    _append(repo, "report.py", '''

def top_students(scores, n)
    """The names of the n best students, best first. `scores` maps names to scores."""
    return sorted(scores, key=scores.get, reverse=True)[:n]
''')
    h.commit("Add top_students()", SAM)

    # 15
    _edit(repo, "report.py", "def top_students(scores, n)\n", "def top_students(scores, n):\n")
    h.commit("Fix the missing colon in top_students()", SAM)

    # 16
    _imports(repo, "best_score, class_average, count_passes, grade, report_line, top_students")
    _append(repo, "test_report.py", '''

def test_top_students():
    assert top_students({"Ada": 91, "Bo": 78, "Cy": 85}, 2) == ["Ada", "Cy"]
''')
    h.commit("Test top_students()", SAM)

    # 17
    _append(repo, "README.md", "- `top_students(scores, n)`: the names of the n best students\n")
    h.commit("Mention top_students() in the README")

    # 18
    _edit(repo, "CHANGELOG.md", "## Unreleased\n", "## 1.0\n")
    _append(repo, "CHANGELOG.md", "- top_students()\n")
    h.commit("Release version 1.0")
    h.tag("v1.0")

    # 19
    _append(repo, "report.py", '''

def grade_counts(scores):
    """How many students got each letter, e.g. {"A": 2, "B": 1}."""
    counts = {}
    for score in scores:
        letter = grade(score)
        counts[letter] = counts.get(letter, 0) + 1
    return counts
''')
    _imports(repo, "best_score, class_average, count_passes, grade, grade_counts, report_line, top_students")
    _append(repo, "test_report.py", '''

def test_grade_counts():
    assert grade_counts([95, 91, 85]) == {"A": 2, "B": 1}
''')
    h.commit("Add grade_counts()")

    # 20
    _append(repo, "README.md", "- `grade_counts(scores)`: how many students got each letter\n")
    h.commit("Mention grade_counts() in the README")

    # 21
    _edit(repo, "CONTRIBUTING.md", "recieve", "receive")
    h.commit("Fix a typo in the contributing guide", SAM)

    # 22: the first bad commit. Looks like a tidy-up; `>` should be `>=`.
    _edit(repo, "report.py", '''PASS_MARK = 50


def grade(score):
    """The letter grade for a score out of 100."""
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"
''', '''PASS_MARK = 50
BANDS = [(90, "A"), (80, "B"), (70, "C"), (60, "D")]


def grade(score):
    """The letter grade for a score out of 100."""
    for lowest, letter in BANDS:
        if score > lowest:
            return letter
    return "F"
''')
    h.commit("Tidy up grade()", SAM)

    # 23
    _append(repo, "report.py", '''

def report_card(scores):
    """A whole class's report card: one line per student, best first."""
    names = top_students(scores, len(scores))
    return "\\n".join(report_line(name, scores[name]) for name in names)
''')
    _imports(repo, "best_score, class_average, count_passes, grade, grade_counts, report_card, report_line, top_students")
    _append(repo, "test_report.py", '''

def test_report_card():
    assert report_card({"Bo": 78, "Ada": 91}) == "Ada: 91 (A)\\nBo: 78 (C)"
''')
    h.commit("Add report_card()")

    # 24
    _edit(repo, "report.py", "    return sum(scores) / len(scores)\n", "    return round(sum(scores) / len(scores), 1)\n")
    _edit(repo, "test_report.py", "    assert class_average([]) == 0\n",
          "    assert class_average([]) == 0\n    assert class_average([70, 80, 81]) == 77.0\n")
    h.commit("Round class_average() to one decimal place", SAM)

    # 25
    _append(repo, "README.md", """
## Grade bands

| Score | Grade |
|---|---|
| 90 and above | A |
| 80 to 89 | B |
| 70 to 79 | C |
| 60 to 69 | D |
| below 60 | F |
""")
    h.commit("Explain the grade bands in the README")

    # 26
    _edit(repo, "CHANGELOG.md", "## 1.0\n", "## Unreleased\n\n- grade_counts() and report_card()\n\n## 1.0\n")
    h.commit("Update the changelog", SAM)

    # 27
    _edit(repo, "test_report.py", "    assert best_score([]) is None\n",
          "    assert best_score([]) is None\n    assert best_score([77]) == 77\n")
    h.commit("Test best_score() with one student")

    # 28
    _append(repo, "README.md", "\nThanks to everyone who tested version 1.0!\n")
    h.commit("Thank the testers in the README", SAM)
