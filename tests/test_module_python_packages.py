"""python-packages: the module's checks, driven through the CLI.

The project is a folder of files, and Task 2 moves what Task 1 made, so each mistake is
written on top of a finished stage (python_packages.stage) and only changes what it needs to.
"""

import ast
import doctest
import json
import re
import subprocess
import sys

import pytest
from helpers import ROOT, course, start
from solutions import python_packages as pk
from solutions.python_packages import GRADES, INIT, MAIN, MAIN_TASK3, NAMES, PYPROJECT, REPORT

MODULE = ROOT / "modules/python-packages"
TITLES = {
    1: "Move initials() into its own module",
    2: "Turn the tools into a package",
    3: "Print the report with python -m",
    4: "Handle a missing file name",
    5: "Describe the project in pyproject.toml",
    6: "Test your package",
}


def check(learner):
    return course(learner, "check", "python-packages")


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == len(TITLES)
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert title == TITLES[int(number)]
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_lesson_headings_that_course_testing_links_to_exist():
    lesson = (MODULE / "lesson.md").read_text()
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", lesson, re.MULTILINE), heading


def test_starter_functions_match_the_reference():
    """The starter's functions are the ones the reference package splits up, unchanged."""
    starter, names, grades = {}, {}, {}
    exec((MODULE / "starter/report_tools.py").read_text(), starter)  # noqa: S102 - our own code
    exec(NAMES, names)  # noqa: S102
    exec(GRADES, grades)  # noqa: S102
    for name in ("Ada Lovelace", "grace brewster hopper", "Ada"):
        assert starter["initials"](name) == names["initials"](name)
    for score in range(101):
        assert starter["grade"](score) == grades["grade"](score)
    assert starter["report_line"]("Ada Lovelace", 91) == "Ada Lovelace (A.L.): 91, grade A"
    assert "Ada Lovelace (A.L.): 91, grade A" in (MODULE / "lesson.md").read_text()


def test_unstarted_module_is_explained(learner):
    start(learner, "python-packages")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert f"Task 1: {TITLES[1]}" in r.stdout
    assert "I can't find work/python-packages/names.py" in r.stdout, r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-packages")
    pk.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and f"Task 6 (optional): {TITLES[6]}" in r.stdout, r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-packages")
    pk.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "I can't find the folder work/python-packages/tests" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-packages")
    pk.break_it(learner)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "still imports from report_tools.py" in r.stdout, r.stdout


@pytest.mark.parametrize("done", [1, 2, 3, 4])
def test_earlier_tasks_keep_their_tick(learner, done):
    """Task 2 moves and deletes Task 1's files: every finished task must stay ✓."""
    start(learner, "python-packages")
    pk.stage(learner, done)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for n in range(1, done + 1):
        assert f"✓ Task {n}: {TITLES[n]}" in r.stdout, r.stdout
    assert f"✗ Task {done + 1}: {TITLES[done + 1]}" in r.stdout, r.stdout


def test_task1_names_moved_but_tools_left_flat_is_fine(learner):
    """Halfway through Task 2: names.py moved into the package, report_tools.py not yet deleted."""
    start(learner, "python-packages")
    pk.stage(learner, 1)
    pk.write(learner, {"reportcard/names.py": NAMES})
    pk.remove(learner, "names.py")
    r = check(learner)
    assert f"✓ Task 1: {TITLES[1]}" in r.stdout, r.stdout


TOOLS = pk.STAGE1_TOOLS
USAGE = 'def main(argv):\n    if not argv:\n        print("usage: python -m reportcard <scores.csv>")\n        return 1\n'

# The usage and error lines on stderr, where the lesson says messages belong.
STDERR_USAGE = USAGE.replace('print("usage: python -m reportcard <scores.csv>")',
                             'print("usage: python -m reportcard <scores.csv>", file=sys.stderr)')
STDERR_MAIN = pk.MAIN_TASK4.replace(
    'print("usage: python -m reportcard <scores.csv>")',
    'print("usage: python -m reportcard <scores.csv>", file=sys.stderr)').replace(
    'print(f"error: can\'t find {argv[0]}")', 'print(f"error: can\'t find {argv[0]}", file=sys.stderr)')
assert STDERR_MAIN.count("file=sys.stderr") == 2 and STDERR_USAGE.count("file=sys.stderr") == 1

# name: (stage it's written on, files written, files removed, the task that fails, text shown)
MISTAKES = {
    # Task 1
    "names_misspelled": (0, {"name.py": NAMES, "report_tools.py": TOOLS}, [], 1,
                         "but there's work/python-packages/name.py"),
    "copied_not_moved": (0, {"names.py": NAMES}, [], 1, "still has its own def initials"),
    "relative_in_flat_file": (1, {"report_tools.py": TOOLS.replace("from names", "from .names")}, [], 1,
                              "no known parent package"),
    "module_imported_not_function": (1, {"report_tools.py": TOOLS.replace(
        "from names import initials", "import names")}, [], 1, "you have the module, not the function"),
    "print_left_in_names": (1, {"names.py": NAMES + '\nprint(initials("Ada Lovelace"))\n'}, [], 1,
                            "printed 'A.L.'"),
    "indented_def": (1, {"names.py": NAMES.replace("\ndef initials", "\n    def initials")}, [], 1,
                     "indentation is wrong"),
    # Task 2
    "no_init": (2, {}, ["reportcard/__init__.py"], 2, "It's what makes the folder a package"),
    "init_misspelled": (2, {"reportcard/__init.py": INIT}, ["reportcard/__init__.py"], 2,
                        "but there's work/python-packages/reportcard/__init.py"),
    "folder_misspelled": (1, {f"report_card/{k.split('/')[1]}": v for k, v in pk.PACKAGE.items()},
                          ["names.py", "report_tools.py"], 2, "there's work/python-packages/report_card"),
    "module_misspelled": (2, {"reportcard/grade.py": GRADES}, ["reportcard/grades.py"], 2,
                          "but there's work/python-packages/reportcard/grade.py"),
    "leftover_report_tools_import": (2, {"reportcard/report.py": REPORT.replace(
        "from .grades import grade\n", "from report_tools import grade\n")}, [], 2,
        "still imports from report_tools.py"),
    "missing_dot": (2, {"reportcard/report.py": REPORT.replace("from .names", "from names")}, [], 2,
                    "Add a dot: from .names import"),
    "import_typo": (2, {"reportcard/report.py": REPORT.replace("from .grades", "from .grade")}, [], 2,
                    "There's no grade.py in the reportcard folder. Did you mean grades?"),
    "leftover_files": (2, {"names.py": NAMES}, [], 2, "names.py is still there"),
    "circular_through_package": (2, {
        "reportcard/__init__.py": INIT.replace(
            "from .grades import grade\nfrom .names import initials\nfrom .report import report_line\n",
            "from .report import report_line\nfrom .grades import grade\nfrom .names import initials\n"),
        "reportcard/report.py": REPORT.replace("from .grades import grade\nfrom .names import initials\n",
                                               "from reportcard import grade, initials\n")}, [], 2,
        "That's a circular import: a module in reportcard imports from reportcard itself"),
    "circular_between_modules": (2, {
        "reportcard/grades.py": "from .names import initials\n" + GRADES,
        "reportcard/names.py": "from .grades import grade\n" + NAMES}, [], 2,
        "because the two import each other"),
    "empty_init": (2, {"reportcard/__init__.py": '"""Report-card tools."""\n'}, [], 2,
                   "__init__.py doesn't import grade"),
    "print_in_package": (2, {"reportcard/grades.py": GRADES + "\nprint(grade(85))\n"}, [], 2,
                         "printed 'B'"),
    "copy_in_report": (2, {"reportcard/report.py": REPORT + "\n\n" + GRADES.split('"""\n\n\n', 1)[1]}, [], 2,
                       "has its own copy of def grade"),
    "report_imports_from_package_itself": (2, {"reportcard/report.py": REPORT.replace(
        "from .grades import grade\nfrom .names import initials\n", "from reportcard import grade, initials\n")},
        [], 2, "imports grade from the package itself"),
    "report_imports_dot_from_package": (2, {"reportcard/report.py": REPORT.replace(
        "from .grades import grade\nfrom .names import initials\n", "from . import grade, initials\n")},
        [], 2, "imports grade from the package itself"),
    "leftover_grades_next_to_package": (2, {"grades.py": GRADES}, [], 2, "grades.py is still there"),
    "leftover_report_next_to_package": (2, {"report.py": REPORT}, [], 2, "report.py is still there"),
    # Task 3
    "main_file_misspelled": (2, {"reportcard/main.py": MAIN_TASK3}, [], 3,
                             "but there's work/python-packages/reportcard/main.py"),
    "main_missing_dot": (2, {"reportcard/__main__.py": MAIN_TASK3.replace("from .report", "from report")}, [], 3,
                         "Add a dot: from .report import"),
    "unguarded_main": (2, {"reportcard/__main__.py": MAIN_TASK3.replace(
        'if __name__ == "__main__":\n    sys.exit(main(sys.argv[1:]))', "main(sys.argv[1:])")}, [], 3,
        "it ran main() straight away"),
    "guard_misspelled": (2, {"reportcard/__main__.py": MAIN_TASK3.replace('"__main__"', '"main"')}, [], 3,
                         "never matches"),
    "hard_coded_file": (2, {"reportcard/__main__.py": MAIN_TASK3.replace("open(argv[0]", 'open("scores.csv"')},
                        [], 3, 'opens "scores.csv"'),
    "header_as_row": (2, {"reportcard/__main__.py": MAIN_TASK3.replace("csv.DictReader(f)", "csv.reader(f)")
                          .replace('row["name"], int(row["score"])', "row[0], int(row[1])")}, [], 3,
                      "read the header row"),
    "score_left_as_text": (2, {"reportcard/__main__.py": MAIN_TASK3.replace('int(row["score"])', 'row["score"]')},
                           [], 3, 'int(row["score"])'),
    "main_reads_sys_argv": (2, {"reportcard/__main__.py": MAIN_TASK3.replace(
        "    with open(argv[0]", "    argv = sys.argv[1:]\n    with open(argv[0]")}, [], 3,
        "didn't use the list it was given"),
    "blank_lines_between_report_lines": (2, {"reportcard/__main__.py": MAIN_TASK3.replace(
        'print(report_line(row["name"], int(row["score"])))',
        'print(report_line(row["name"], int(row["score"])))\n            print()')}, [], 3,
        "extra blank lines or spaces"),
    "hard_coded_file_with_try": (3, {"reportcard/__main__.py": pk.MAIN_TASK4.replace(
        "open(argv[0]", 'open("scores.csv"')}, [], 3, "but marks.csv is there"),
    "argv_none_not_handled": (2, {"reportcard/__main__.py": MAIN.replace(
        "    if argv is None:\n        argv = sys.argv[1:]\n", "")}, [], 3, "argv is None"),
    # Task 4
    "no_usage": (3, {}, [], 4, "argv[0] doesn't exist"),
    "missing_file_traceback": (3, {"reportcard/__main__.py": MAIN_TASK3.replace("def main(argv):\n", USAGE)},
                               [], 4, "Put the with block in a try:"),
    "exit_code_zero": (4, {"reportcard/__main__.py": pk.MAIN_TASK4.replace("return 1", "return 0")}, [], 4,
                       "its exit code is 0"),
    "no_sys_exit": (4, {"reportcard/__main__.py": pk.MAIN_TASK4.replace("sys.exit(main(sys.argv[1:]))",
                                                                        "main(sys.argv[1:])")}, [], 4,
                    "make the bottom line sys.exit(main(sys.argv[1:]))"),
    "missing_file_message_written_out": (3, {"reportcard/__main__.py": pk.MAIN_TASK4.replace(
        'print(f"error: can\'t find {argv[0]}")', 'print("error: can\'t find nope.csv")')}, [], 4,
        "error: can't find marks-2099.csv"),
    "except_exception": (3, {"reportcard/__main__.py": pk.MAIN_TASK4.replace(
        "except FileNotFoundError:", "except Exception:")}, [], 4, "Your except catches too much"),
    "bare_except": (3, {"reportcard/__main__.py": pk.MAIN_TASK4.replace(
        "except FileNotFoundError:", "except:")}, [], 4, "Your except catches too much"),
    "except_exception_with_stderr_messages": (3, {"reportcard/__main__.py": STDERR_MAIN.replace(
        "except FileNotFoundError:", "except Exception:")}, [], 4, "Your except catches too much"),
    # A broad handler is refused even when its message is worded so it can't be mistaken for
    # "can't find" (the old check only caught the ones that sounded like a missing file).
    "except_exception_other_wording": (3, {"reportcard/__main__.py": pk.MAIN_TASK4.replace(
        "except FileNotFoundError:", "except Exception as e:").replace(
        'print(f"error: can\'t find {argv[0]}")', 'print(f"error: {argv[0]}: {e}", file=sys.stderr)')},
        [], 4, "`except Exception:` on line"),
    "bare_except_other_wording": (3, {"reportcard/__main__.py": pk.MAIN_TASK4.replace(
        "except FileNotFoundError:", "except:").replace(
        'print(f"error: can\'t find {argv[0]}")', 'print(f"error: problem with {argv[0]}")')},
        [], 4, "`except:` on line"),
    "except_exception_in_a_tuple": (3, {"reportcard/__main__.py": pk.MAIN_TASK4.replace(
        "except FileNotFoundError:", "except (FileNotFoundError, Exception):")}, [], 4,
        "`except Exception:` on line"),
    "missing_file_traceback_with_usage_on_stderr": (3, {"reportcard/__main__.py": MAIN_TASK3.replace(
        "def main(argv):\n", STDERR_USAGE)}, [], 4, "Put the with block in a try:"),
    # the same mistakes as for Task 3 and 5, when the usage and error lines are on stderr
    "hard_coded_file_with_stderr_messages": (3, {"reportcard/__main__.py": STDERR_MAIN.replace(
        "open(argv[0]", 'open("scores.csv"')}, [], 3, "but marks.csv is there"),
    "argv_none_not_handled_with_stderr_messages": (2, {"reportcard/__main__.py": STDERR_MAIN.replace(
        "def main(argv):\n", "def main(argv=None):\n").replace(
        "sys.exit(main(sys.argv[1:]))", "sys.exit(main())")}, [], 3, "argv is None"),
    "main_needs_argv_with_stderr_messages": (5, {"reportcard/__main__.py": STDERR_MAIN}, [], 5,
                                             "argv needs a default"),
    "argv_none_ignored_with_stderr_messages": (5, {"reportcard/__main__.py": STDERR_MAIN.replace(
        "def main(argv):", "def main(argv=None):")}, [], 5, "it must read the arguments from sys.argv"),
    "stderr_exit_code_zero": (4, {"reportcard/__main__.py": STDERR_MAIN.replace("return 1", "return 0")}, [], 4,
                              "its exit code is 0"),
    # Task 5
    "no_pyproject": (4, {}, [], 5, "I can't find work/python-packages/pyproject.toml"),
    "pyproject_in_package": (4, {"reportcard/pyproject.toml": PYPROJECT}, [], 5,
                             "is inside the reportcard folder"),
    "unquoted_version": (5, {"pyproject.toml": PYPROJECT.replace('"0.1.0"', "0.1.0")}, [], 5,
                         "tomllib can't read"),
    "capital_project": (5, {"pyproject.toml": PYPROJECT.replace("[project]", "[Project]").replace(
        "[project.scripts]", "[Project.scripts]")}, [], 5, "must be exactly [project]"),
    "no_dependencies": (5, {"pyproject.toml": PYPROJECT.replace("dependencies = []\n", "")}, [], 5,
                        "has no dependencies"),
    "scripts_table_wrong": (5, {"pyproject.toml": PYPROJECT.replace("[project.scripts]", "[scripts]")}, [], 5,
                            "has a table called [scripts]"),
    "entry_dot_not_colon": (5, {"pyproject.toml": PYPROJECT.replace("__main__:main", "__main__.main")}, [], 5,
                            "after a colon, not a dot"),
    "entry_is_a_path": (5, {"pyproject.toml": PYPROJECT.replace('"reportcard.__main__:main"',
                                                                '"reportcard/__main__.py:main"')}, [], 5,
                        "That's a file's path"),
    "entry_with_brackets": (5, {"pyproject.toml": PYPROJECT.replace("__main__:main", "__main__:main()")}, [], 5,
                            "Leave out the brackets"),
    "entry_misspelled_module": (5, {"pyproject.toml": PYPROJECT.replace("reportcard.__main__:",
                                                                        "reportcard.__mian__:")}, [], 5,
                                "which doesn't exist"),
    "no_build_system": (5, {"pyproject.toml": PYPROJECT.split("\n[build-system]")[0] + "\n"}, [], 5,
                        "has no [build-system] table"),
    "misspelled_build_system": (5, {"pyproject.toml": PYPROJECT.replace("[build-system]", "[build_system]")},
                                [], 5, "must be exactly [build-system]"),
    "no_build_backend": (5, {"pyproject.toml": PYPROJECT.replace('build-backend = "hatchling.build"\n', "")},
                         [], 5, "has no build-backend"),
    "wrong_build_backend": (5, {"pyproject.toml": PYPROJECT.replace('"hatchling.build"', '"hatchling"')},
                            [], 5, "build-backend is 'hatchling'"),
    "no_build_requires": (5, {"pyproject.toml": PYPROJECT.replace('requires = ["hatchling"]\n', "")},
                          [], 5, "has no requires"),
    "entry_names_the_wrong_function": (5, {"pyproject.toml": PYPROJECT.replace(
        "reportcard.__main__:main", "reportcard.report:report_line")}, [], 5,
        "The report command should run the whole report"),
    "pyproject_with_a_byte_order_mark": (5, {"pyproject.toml": "\ufeff" + PYPROJECT}, [], 5,
                                         "hidden byte-order mark"),
    "main_needs_argv": (5, {"reportcard/__main__.py": pk.MAIN_TASK4}, [], 5, "argv needs a default"),
    "argv_none_ignored": (5, {"reportcard/__main__.py": pk.MAIN_TASK4.replace("def main(argv):",
                                                                              "def main(argv=None):")}, [], 5,
                          "it must read the arguments from sys.argv"),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_mistake_is_explained(learner, name):
    stage, files, gone, task, message = MISTAKES[name]
    start(learner, "python-packages")
    pk.stage(learner, stage)
    pk.write(learner, files)
    pk.remove(learner, *gone)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for n in range(1, task):
        assert f"✓ Task {n}: {TITLES[n]}" in r.stdout, r.stdout
    assert f"✗ Task {task}: {TITLES[task]}" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


@pytest.mark.parametrize("which", ["both_on_stderr", "only_the_error_on_stderr", "only_usage_on_stderr"])
def test_messages_may_go_to_either_stream(learner, which):
    """Released work printed them to stdout and stays green. The lesson now says stderr: also green."""
    start(learner, "python-packages")
    pk.solve_required(learner)
    usage_out = 'print("usage: python -m reportcard <scores.csv>")'
    error_out = 'print(f"error: can\'t find {argv[0]}")'
    to_stderr = {"both_on_stderr": (usage_out, error_out), "only_the_error_on_stderr": (error_out,),
                 "only_usage_on_stderr": (usage_out,)}[which]
    main = pk.MAIN  # the finished __main__.py: main(argv=None), as Task 5 leaves it
    for line in to_stderr:
        assert line in main
        main = main.replace(line, line[:-1] + ", file=sys.stderr)")
    pk.write(learner, {"reportcard/__main__.py": main})
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout and "✓ Task 4" in r.stdout, r.stdout


def test_a_separate_handler_for_another_specific_error_is_left_alone(learner):
    """Only the catch-everything handlers are refused: naming ValueError is a choice, not a trap."""
    start(learner, "python-packages")
    pk.stage(learner, 4)
    pk.write(learner, {"reportcard/__main__.py": pk.MAIN_TASK4.replace(
        "    return 0\n", "    except ValueError:\n        print(\"error: a score isn't a number\")\n"
        "        return 1\n    return 0\n")})
    assert f"✓ Task 4: {TITLES[4]}" in check(learner).stdout


def test_reference_task4_prints_to_stdout_and_stays_green(learner):
    """The reference solution (and released learners' work) prints the messages to stdout."""
    assert "file=sys.stderr" not in pk.MAIN_TASK4
    start(learner, "python-packages")
    pk.stage(learner, 4)
    assert f"✓ Task 4: {TITLES[4]}" in check(learner).stdout


def reads_the_starter_csv(path):
    """A test that opens the CSV the way a learner running pytest from the course folder would."""
    return pk.TESTS + f'''

def test_the_starter_file_has_five_students():
    import csv

    with open({path!r}, newline="", encoding="utf-8") as f:
        assert len(list(csv.DictReader(f))) == 5
'''


def test_a_hidden_byte_order_mark_at_the_start_of_a_python_file_is_fine(learner):
    """Some editors save a BOM first. Python reads such a file, so the checks must too."""
    start(learner, "python-packages")
    pk.solve_required(learner)
    for rel, text in [("reportcard/names.py", pk.NAMES), ("reportcard/__main__.py", pk.MAIN)]:
        (pk.work(learner) / rel).write_text(text, encoding="utf-8-sig")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout, r.stdout


def test_main_with_a_default_taken_from_sys_argv_passes(learner):
    """def main(argv=sys.argv[1:]) works for the report command, so it's accepted."""
    start(learner, "python-packages")
    pk.solve_required(learner)
    pk.write(learner, {"reportcard/__main__.py": pk.MAIN_TASK4.replace(
        "def main(argv):", "def main(argv=sys.argv[1:]):").replace("sys.exit(main(sys.argv[1:]))", "sys.exit(main())")})
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout, r.stdout


# Task 6 (optional): written on top of the finished required tasks.
TESTS_MISTAKES = {
    "no_pythonpath": ({"tests/test_reportcard.py": pk.TESTS}, PYPROJECT, "pythonpath = [\".\"]"),
    "imports_report_tools": ({"tests/test_reportcard.py": pk.TESTS.replace("from reportcard", "from report_tools")},
                             PYPROJECT + pk.PYTEST_CONFIG, "report_tools.py is gone"),
    "wrong_expected_value": ({"tests/test_reportcard.py": pk.TESTS.replace('grade(89) == "B"', 'grade(89) == "A"')},
                             PYPROJECT + pk.PYTEST_CONFIG, "Some fail on your package"),
    "grade_bug_slips_through": ({"tests/test_reportcard.py": "from reportcard import grade, report_line\n\n\n"
                                 "def test_90_is_an_a():\n    assert grade(90) == \"A\"\n\n\n"
                                 "def test_report_line_starts_with_the_name():\n"
                                 "    assert report_line(\"Grace Hopper\", 85).startswith(\"Grace Hopper (G.H.)\")\n"},
                                PYPROJECT + pk.PYTEST_CONFIG, "grade() gives every score an \"A\""),
    "report_bug_slips_through": ({"tests/test_reportcard.py": "from reportcard import grade\n\n\n"
                                  "def test_89_is_a_b():\n    assert grade(89) == \"B\"\n"},
                                 PYPROJECT + pk.PYTEST_CONFIG, "report_line() leaves out the grade"),
    "csv_opened_by_a_path_relative_to_the_project": (
        {"tests/test_reportcard.py": reads_the_starter_csv("scores.csv")}, PYPROJECT + pk.PYTEST_CONFIG,
        "Path(__file__).parent.parent"),
    "test_file_not_in_tests": ({"test_reportcard.py": pk.TESTS}, PYPROJECT + pk.PYTEST_CONFIG,
                               "should be in a folder called tests"),
}


@pytest.mark.parametrize("name", TESTS_MISTAKES)
def test_task6_mistake_is_explained(learner, name):
    files, pyproject, message = TESTS_MISTAKES[name]
    start(learner, "python-packages")
    pk.solve_required(learner)
    pk.write(learner, {**files, "pyproject.toml": pyproject})
    r = check(learner)
    assert r.returncode == 0, r.stdout  # optional: the module is still complete
    assert "✗ Task 6 (optional)" in r.stdout and message in r.stdout, r.stdout


@pytest.mark.parametrize("files", [
    {"tests/reportcard_test.py": pk.TESTS},  # pytest also collects files that end in _test.py
    {"tests/test_reportcard.py": reads_the_starter_csv("work/python-packages/scores.csv")},  # from the course folder
], ids=["file_ends_in_test", "csv_opened_from_the_course_folder"])
def test_task6_other_correct_tests_pass(learner, files):
    start(learner, "python-packages")
    pk.solve_required(learner)
    pk.write(learner, {**files, "pyproject.toml": PYPROJECT + pk.PYTEST_CONFIG})
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✓ Task 6 (optional)" in r.stdout, r.stdout


# ---------------------------------------------------------------- the lesson's examples

def section(heading):
    text = (MODULE / "lesson.md").read_text().split(f"\n## {heading}\n")[1]
    return text.split("\n## ")[0]


def test_the_hello_example_sends_usage_to_stderr_and_the_greeting_to_stdout(tmp_path):
    hello = re.search(r"```python\n(\"\"\"Say hello.*?)```", section("A main function"), re.DOTALL).group(1)
    (tmp_path / "hello.py").write_text(hello)

    def run(*args):
        return subprocess.run([sys.executable, "-m", "hello", *args], cwd=tmp_path, capture_output=True,
                              text=True, stdin=subprocess.DEVNULL, timeout=60)

    nothing, ada = run(), run("Ada")
    assert (nothing.returncode, nothing.stdout, nothing.stderr) == (1, "", "usage: python -m hello <name>\n")
    assert (ada.returncode, ada.stdout, ada.stderr) == (0, "Hello, Ada!\n", "")


def test_the_stdout_and_stderr_commands_print_what_the_lesson_says():
    text = section("Messages, data and logs")
    python_c = 'python -c "import sys; print(\'the data\'); print(\'a message\', file=sys.stderr)"'
    for redirect, shown in (">", "a message"), ("2>", "the data"):
        assert f"{python_c} {redirect} /dev/null\n" in text
        # the lesson's `python` is the course's: run the same line with this interpreter
        run = subprocess.run(f"{python_c.replace('python', sys.executable, 1)} {redirect} /dev/null", shell=True,
                             capture_output=True, text=True, timeout=60)
        shown_here = run.stderr if redirect == ">" else run.stdout
        assert shown_here == shown + "\n", (redirect, run)
        assert (run.stdout if redirect == ">" else run.stderr) == ""
        assert f"It prints `{shown}`" in text or f"it prints `{shown}`" in text.lower() or f"prints `{shown}`" in text


def test_the_logging_prompt_example_shows_what_python_shows():
    """Run each >>> line in a fresh interpreter, with stderr and stdout together, as the terminal shows them."""
    block = re.search(r"```python\n(>>> import logging.*?)```", section("Messages, data and logs"), re.DOTALL).group(1)
    examples = doctest.DocTestParser().get_examples(block)
    assert len(examples) == 7
    script = (
        "import sys, json\n"
        "examples = json.loads(sys.argv[1])\n"
        "ns = {'__name__': '__main__'}\n"
        "for src in examples:\n"
        "    exec(compile(src, '<stdin>', 'single'), ns)\n"
        "    sys.stdout.flush(); sys.stderr.flush()\n"
        "    print('\\x00', end='', flush=True)\n")
    run = subprocess.run([sys.executable, "-c", script, json.dumps([e.source for e in examples])],
                         capture_output=True, text=True, timeout=60, env={"PYTHONUNBUFFERED": "1", "PATH": ""})
    assert run.returncode == 0, run.stderr
    # stdout holds only the separators, stderr the log lines: pair each example with the stderr it added
    log_lines = run.stderr.splitlines(keepends=True)
    wanted = [e.want for e in examples]
    assert "".join(log_lines) == "".join(wanted), (log_lines, wanted)
