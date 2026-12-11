"""Handle a missing file name"""

from _checks import (
    TASK4, check_main_imports_quietly, check_only_missing_files_are_caught, check_problem_command,
    needs_package,
)


def test_no_file_name_prints_usage():
    """With no file name, it prints a usage line and fails"""
    needs_package("Task 4")
    check_main_imports_quietly()
    check_problem_command([], "usage",
                          "print a usage line, like usage: python -m reportcard <scores.csv>, "
                          "and return 1", see=TASK4)


def test_missing_file_is_explained():
    """A file that isn't there gets a short message that names it, not a traceback"""
    needs_package("Task 4")
    check_main_imports_quietly()
    # Two different names, so a message written out in full for one of them can't pass.
    for name in ["nope.csv", "marks-2099.csv"]:
        check_problem_command([name], name,
                              f"print a short message that names the file, like "
                              f"error: can't find {name}, and return 1", see=TASK4)


def test_only_a_missing_file_is_caught():
    """Only a missing file is caught: any other error still shows its traceback"""
    needs_package("Task 4")
    check_main_imports_quietly()
    check_only_missing_files_are_caught()
