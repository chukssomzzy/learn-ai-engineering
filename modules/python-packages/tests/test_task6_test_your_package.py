"""Test your package"""

OPTIONAL = True

import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from _checks import (
    CLUTTER, FUNCTIONS, PKG, READING, TASK6, imports, listing, lookalike, needs_package, parse,
    rel,
)

from course.testing import expect, fail, slug, work_dir

RUN_TIMEOUT = 60


# Bugs planted in a copy of the learner's package: (module file, code added at its end, what
# slipped through, the test that would catch it). A def added at the end replaces the real one.
MUTANTS = {
    "grade": ("grades.py", '\n\ndef grade(score):\n    return "A"\n',
              "grade() gives every score an \"A\"",
              "Add a test for a score that isn't an A, like grade(89) == \"B\", and one at the "
              "boundary: grade(90) == \"A\"."),
    "report_line": ("report.py",
                    '\n\ndef report_line(name, score):\n'
                    '    short = "".join(part[0].upper() + "." for part in name.split())\n'
                    '    return f"{name} ({short}): {score}"\n',
                    "report_line() leaves out the grade",
                    "Add a test like report_line(\"Grace Hopper\", 85) == "
                    "\"Grace Hopper (G.H.): 85, grade B\"."),
}


@dataclass
class Run:
    code: int | None
    output: str

    @property
    def problems(self) -> list[str]:
        return [ln for ln in self.output.splitlines() if ln.startswith(("FAILED ", "ERROR "))]


_runs: dict[str, Run] = {}


def run_tests(mutant: str | None = None) -> Run:
    """Run the learner's tests on a copy of their project, as `uv run pytest
    work/python-packages/tests` does from the course folder (the empty pytest.ini stands in for
    the course's own settings, one folder up)."""
    key = mutant or ""
    if key in _runs:
        return _runs[key]
    with tempfile.TemporaryDirectory() as tmp:
        course = Path(tmp)
        (course / "pytest.ini").write_text("[pytest]\n")
        # work/python-packages inside the temporary course folder, as in the real one: a test
        # that opens "work/python-packages/scores.csv" works when pytest runs from the course folder.
        copy = course / "work" / slug()
        shutil.copytree(work_dir(), copy, ignore=shutil.ignore_patterns(*CLUTTER, "*.egg-info"))
        if mutant:
            name, extra, _, _ = MUTANTS[mutant]
            target = copy / PKG / name
            target.write_text(target.read_text(encoding="utf-8") + extra, encoding="utf-8")
        e = {k: v for k, v in os.environ.items()
             if not k.startswith(("COURSE_", "PYTEST_", "PYTHON", "VIRTUAL_ENV"))}
        e.update(PYTHONDONTWRITEBYTECODE="1", PYTHONSAFEPATH="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
                 NO_COLOR="1", PYTHONIOENCODING="utf-8")
        cmd = [sys.executable, "-m", "pytest", str(copy / "tests"), "-q", "-p", "no:cacheprovider",
               "--color=no", "-rfE", "-x" if mutant else "-q"]
        try:
            proc = subprocess.run(cmd, cwd=course, env=e, stdin=subprocess.DEVNULL,
                                  capture_output=True, text=True, timeout=RUN_TIMEOUT)
            run = Run(proc.returncode, (proc.stdout + proc.stderr).replace(str(copy), f"work/{slug()}"))
        except subprocess.TimeoutExpired:
            run = Run(None, "")
    _runs[key] = run
    return run


def learner_test_files():
    folder = work_dir() / "tests"
    if not folder.is_dir():
        stray = sorted(work_dir().glob("test_*.py"))
        if stray:
            fail(f"{rel(stray[0])} should be in a folder called tests: "
                 f"work/{slug()}/tests/{stray[0].name}.", see=TASK6)
        folders = [n for n in listing(work_dir()) if (work_dir() / n).is_dir()]
        near = lookalike("tests", folders, taken=[PKG])
        if near:
            fail(f"I can't find work/{slug()}/tests, but there's work/{slug()}/{near}. Rename it "
                 "to exactly tests.", see=TASK6)
        fail(f"I can't find the folder work/{slug()}/tests. Task 6 starts by making it, with "
             "test_reportcard.py in it.", see=TASK6)
    files = sorted({*folder.glob("test_*.py"), *folder.glob("*_test.py")})
    if not files:
        others = sorted(p.name for p in folder.glob("*.py"))
        fail(f"work/{slug()}/tests has no file whose name starts with test_ (or ends with _test), "
             f"so pytest finds nothing to run (Python files there: {', '.join(others) or 'none'}). "
             "Call it test_reportcard.py.", see=TASK6)
    return files


def test_tests_import_the_package():
    """tests/ has test files that import from reportcard"""
    count = 0
    uses_package = False
    for path in learner_test_files():
        tree = parse(path)
        for imp in imports(path, tree):
            if imp.module.split(".")[0] == "report_tools":
                fail(f"{rel(path)}, line {imp.line}: {imp.text}\nreport_tools.py is gone: "
                     "import from the package, from reportcard import grade, initials, "
                     "report_line.", see=TASK6)
            if imp.level:
                fail(f"{rel(path)}, line {imp.line}: {imp.text}\nThe tests aren't part of the "
                     "package, so use the absolute form: from reportcard import grade.",
                     see=TASK6)
            if imp.module.split(".")[0] == PKG:
                uses_package = True
        count += sum(1 for n in ast.walk(tree)
                     if isinstance(n, ast.FunctionDef) and n.name.startswith("test"))
    expect(count, "Your test files have no test functions: pytest only runs functions whose "
           "names start with test_.", see=FUNCTIONS)
    expect(uses_package, "Your tests don't import anything from reportcard. Start the file with "
           "from reportcard import grade, initials, report_line.", see=TASK6)


def explain_run(run: Run, on: str) -> None:
    if run.code is None:
        fail(f"Your tests were still running after {RUN_TIMEOUT} seconds on {on}, so I stopped "
             "them. Is a test waiting for input, or stuck in a loop?", see=READING)
    if "No module named 'reportcard'" in run.output:
        fail("pytest can't import reportcard: \"ModuleNotFoundError: No module named "
             "'reportcard'\". pytest puts the tests folder on sys.path, not the project folder. "
             "Add this to the end of pyproject.toml:\n\n[tool.pytest.ini_options]\n"
             "pythonpath = [\".\"]", see=TASK6)
    if run.code != 0 and re.search(r"^E\s+FileNotFoundError", run.output, re.MULTILINE):
        fail("One of your tests stopped with FileNotFoundError: it opens a file by a path that "
             "doesn't work from where pytest runs. Build the path from the test file's own "
             "place, so it works from any folder: Path(__file__).parent.parent / \"scores.csv\" "
             "(with from pathlib import Path). Or, better, give the test a small file of its own, "
             "made in tmp_path.", see=TASK6)
    if run.code == 5:
        fail("pytest found no tests to run. Test functions need names starting with test_, in "
             "files whose names start with test_.", see=TASK6)


def test_tests_pass():
    """Your tests pass when pytest runs them"""
    needs_package("Task 6")
    learner_test_files()
    run = run_tests()
    explain_run(run, "your package")
    if run.code == 0:
        return
    shown = "\n".join(run.problems[:3]) or run.output.strip()[-800:]
    fail(f"Run your tests yourself, from the course folder: uv run pytest work/{slug()}/tests\n"
         f"Some fail on your package, which works:\n{shown}\nIf a test fails on working code, "
         "the test expects the wrong thing: work out the expected value again from the rules "
         "in the docstrings.", see=TASK6)


def test_tests_catch_bugs():
    """Your tests catch a bug planted in grade() and one in report_line()"""
    needs_package("Task 6")
    learner_test_files()
    run = run_tests()
    explain_run(run, "your package")
    expect(run.code == 0, "First make your tests pass on your own package (see the check above).",
           see=TASK6)
    for name, (_, _, slipped, fix) in MUTANTS.items():
        bad = run_tests(name)
        explain_run(bad, "a copy of your package")
        expect(bad.code == 1 and bad.problems,
               f"I planted a bug in a copy of your package: {slipped}. Your tests all still "
               f"passed, so they wouldn't notice it. {fix}", see=TASK6)
