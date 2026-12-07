"""Turn the tools into a package"""

from _checks import (
    LINES, NAMES, PACKAGES, SCORES, TASK2, check_no_leftovers, check_package,
    check_package_files, check_package_imports, explain_crash, probe, ref_grade, ref_initials,
    ref_report_line,
)

from course.testing import expect


def test_package_has_its_modules():
    """reportcard is a package: __init__.py, names.py, grades.py and report.py"""
    check_package_files()
    check_package_imports()
    check_no_leftovers()


def test_package_imports_cleanly():
    """import reportcard works, and prints nothing"""
    check_package()


def test_package_gives_its_functions():
    """from reportcard import grade, initials, report_line gives working functions"""
    check_package()
    step = probe([("values", f"""
import reportcard
from reportcard import grade, initials, report_line
value = {{
    "initials": [initials(n) for n in {NAMES!r}],
    "grade": [grade(s) for s in {SCORES!r}],
    "line": [report_line(n, s) for n, s in {LINES!r}],
    "same": [reportcard.grade is reportcard.grades.grade,
             reportcard.initials is reportcard.names.initials,
             reportcard.report_line is reportcard.report.report_line],
}}""")])["values"]
    if not step.ok:
        explain_crash(step, "Calling grade(), initials() and report_line() from reportcard")
    got = step.value
    expect(all(got["same"]),
           "reportcard/__init__.py has functions of its own. It should only import them from "
           "the modules that define them: from .grades import grade, from .names import "
           "initials, from .report import report_line.", see=PACKAGES)
    for key, want, call in [
        ("initials", [ref_initials(n) for n in NAMES], f"initials() for {NAMES!r}"),
        ("grade", [ref_grade(s) for s in SCORES], f"grade() for {SCORES!r}"),
        ("line", [ref_report_line(n, s) for n, s in LINES], f"report_line() for {LINES!r}"),
    ]:
        expect(got[key] == want,
               f"{call} gave {got[key]!r}, but should give {want!r}. Move the functions as "
               "they were, without changing them.", see=TASK2)
