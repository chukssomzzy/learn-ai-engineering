"""Reference solution for python-packages: report_tools.py becomes the reportcard package.

The project is a set of files, not one file, and Task 2 moves (and deletes) what Task 1 made.
So the reference is a list of stages: `stage(learner, n)` leaves the work folder exactly as a
learner has it after finishing Task n. Module tests then change single files on top of a
stage with `write(learner, {path: code})` and `remove(learner, path)`.
"""

from pathlib import Path

from helpers import ROOT

WORK = "work/python-packages"
STARTER = ROOT / "modules/python-packages/starter"

NAMES = '''"""Names: initials()."""


def initials(name):
    """The first letter of each part of a name, each followed by a dot."""
    return "".join(part[0].upper() + "." for part in name.split())
'''

GRADES = '''"""Grades: grade()."""


def grade(score):
    """The letter for a score out of 100."""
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

REPORT = '''"""One line of the report: report_line()."""

from .grades import grade
from .names import initials


def report_line(name, score):
    """report_line("Ada Lovelace", 91) is "Ada Lovelace (A.L.): 91, grade A"."""
    return f"{name} ({initials(name)}): {score}, grade {grade(score)}"
'''

INIT = '''"""Report-card tools: initials(), grade() and report_line()."""

from .grades import grade
from .names import initials
from .report import report_line
'''

# Task 3: main(argv) prints the report for the file named in argv.
MAIN_TASK3 = '''"""Print a report: python -m reportcard scores.csv"""

import csv
import sys

from .report import report_line


def main(argv):
    with open(argv[0], newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            print(report_line(row["name"], int(row["score"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
'''

# Task 4: a usage line when no file is named, and a clear message for a missing file.
MAIN_TASK4 = '''"""Print a report: python -m reportcard scores.csv"""

import csv
import sys

from .report import report_line


def main(argv):
    if not argv:
        print("usage: python -m reportcard <scores.csv>")
        return 1
    try:
        with open(argv[0], newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                print(report_line(row["name"], int(row["score"])))
    except FileNotFoundError:
        print(f"error: can't find {argv[0]}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
'''

# Task 5: argv=None, so the `report` command can call main() with nothing in the brackets.
MAIN = MAIN_TASK4.replace("def main(argv):\n", '''def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
''').replace("sys.exit(main(sys.argv[1:]))", "sys.exit(main())")

PYPROJECT = '''[project]
name = "reportcard"
version = "0.1.0"
description = "Report-card tools"
requires-python = ">=3.12"
dependencies = []

[project.scripts]
report = "reportcard.__main__:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
'''

PYTEST_CONFIG = '''
[tool.pytest.ini_options]
pythonpath = ["."]
'''

TESTS = '''from reportcard import grade, initials, report_line


def test_initials_of_two_names():
    assert initials("Grace Hopper") == "G.H."


def test_90_is_an_a():
    assert grade(90) == "A"


def test_89_is_a_b():
    assert grade(89) == "B"


def test_59_is_an_f():
    assert grade(59) == "F"


def test_report_line():
    assert report_line("Grace Hopper", 85) == "Grace Hopper (G.H.): 85, grade B"
'''

# Task 1: initials() moves into names.py, and report_tools.py imports it back.
STAGE1_TOOLS = (STARTER / "report_tools.py").read_text()
_START = STAGE1_TOOLS.index("def initials(")
_END = STAGE1_TOOLS.index("def grade(")
STAGE1_TOOLS = (STAGE1_TOOLS[:_START] + "from names import initials\n\n\n" + STAGE1_TOOLS[_END:])
STAGE1_NAMES = NAMES

PACKAGE = {
    "reportcard/__init__.py": INIT,
    "reportcard/names.py": NAMES,
    "reportcard/grades.py": GRADES,
    "reportcard/report.py": REPORT,
}

# (files written, files removed) by each task, in order.
STAGES = {
    1: ({"names.py": STAGE1_NAMES, "report_tools.py": STAGE1_TOOLS}, []),
    2: (PACKAGE, ["names.py", "report_tools.py"]),
    3: ({"reportcard/__main__.py": MAIN_TASK3}, []),
    4: ({"reportcard/__main__.py": MAIN_TASK4}, []),
    5: ({"reportcard/__main__.py": MAIN, "pyproject.toml": PYPROJECT}, []),
    6: ({"pyproject.toml": PYPROJECT + PYTEST_CONFIG, "tests/test_reportcard.py": TESTS}, []),
}


def work(learner: Path) -> Path:
    return learner / WORK


def write(learner: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = work(learner) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def remove(learner: Path, *rels: str) -> None:
    for rel in rels:
        (work(learner) / rel).unlink(missing_ok=True)


def stage(learner: Path, n: int) -> None:
    """Leave the work folder as it is after finishing Task n."""
    for task in range(1, n + 1):
        files, gone = STAGES[task]
        write(learner, files)
        remove(learner, *gone)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    stage(learner, 6)


def solve_required(learner: Path) -> None:
    """Only the required tasks."""
    stage(learner, 5)


def break_it(learner: Path) -> None:
    """A wrong solution: report.py still imports from report_tools, which Task 2 deleted."""
    solve(learner)
    write(learner, {"reportcard/report.py": REPORT.replace(
        "from .grades import grade\nfrom .names import initials\n",
        "from report_tools import grade, initials\n")})
