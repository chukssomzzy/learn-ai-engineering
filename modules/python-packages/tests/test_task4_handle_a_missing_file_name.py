"""Handle a missing file name"""

from _checks import TASK4, check_main_imports_quietly, check_problem_command, needs_package


def test_no_file_name_prints_usage():
    """With no file name, it prints a usage line and fails"""
    needs_package("Task 4")
    check_main_imports_quietly()
    check_problem_command([], "usage",
                          "print a usage line, like usage: python -m reportcard <scores.csv>, "
                          "and return 1", see=TASK4)


def test_missing_file_is_explained():
    """A file that isn't there gets a short message, not a traceback"""
    needs_package("Task 4")
    check_main_imports_quietly()
    check_problem_command(["nope.csv"], "nope.csv",
                          "print a short message that names the file, like "
                          "error: can't find nope.csv, and return 1", see=TASK4)
