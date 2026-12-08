"""Print the report with python -m"""

from _checks import (
    check_main_function, check_main_imports_quietly, check_report_command, main_file,
    needs_package,
)


def test_main_module_runs_nothing_when_imported():
    """reportcard/__main__.py has main(), and importing it runs nothing"""
    needs_package("Task 3")
    check_main_imports_quietly()


def test_python_m_prints_the_report():
    """python -m reportcard <file> prints one report line per row"""
    needs_package("Task 3")
    main_file()
    check_report_command()


def test_main_uses_its_argv():
    """main(["marks.csv"]) prints the report for that file"""
    needs_package("Task 3")
    check_main_imports_quietly()
    check_main_function()
