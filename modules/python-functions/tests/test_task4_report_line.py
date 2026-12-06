"""Write a report line"""

from _checks import check

from course.testing import call, expect, fail, get_function, load_solution

SEE = "lesson.md#functions-that-use-other-functions"


EARLIER_TASKS = [
    # function, its task, a call that should work, its answer, that task's heading
    ("grade", 2, (95,), "A", "lesson.md#task-2-turn-a-score-into-a-grade"),
    ("initials", 3, ("Ada Lovelace",), "A.L.", "lesson.md#task-3-build-a-students-initials"),
]


def earlier_tasks_done(module):
    """report_line() relies on grade() and initials(): make sure they work first."""
    for name, task, args, expected, see in EARLIER_TASKS:
        func = get_function(module, name)
        try:
            got = func(*args)
        except NotImplementedError:
            fail(f"report_line() uses {name}() from Task {task}, which isn't written yet. "
                 f"Finish Task {task} first.", see=see)
        except Exception:  # noqa: BLE001 - that task's own check explains the crash
            got = None
        if got != expected:
            fail(f"report_line() uses {name}() from Task {task}, which isn't working yet. "
                 f"Get Task {task} passing first.", see=see)


def checked_report_line(module):
    """Fetch report_line and check its answers (shared, so both checks report one problem)."""
    earlier_tasks_done(module)
    report_line = get_function(module, "report_line")
    got = call(report_line, "Ada Lovelace", 95)
    if isinstance(got, str):
        expect(
            "Ada" not in got,
            f"report_line('Ada Lovelace', 95) returned {got!r}: it should show the initials, "
            "not the full name. Call initials(full_name) inside your f-string.",
            see=SEE,
        )
    check(report_line, ("Ada Lovelace", 95), "A.L. scored 95: A", SEE)
    check(report_line, ("grace brewster hopper", 72), "G.B.H. scored 72: C", SEE)
    check(report_line, ("Linus", 40), "L. scored 40: F", SEE)
    return report_line


def test_report_line():
    """report_line() builds 'A.L. scored 95: A'"""
    checked_report_line(load_solution("solution.py"))


def test_report_line_reuses_your_functions():
    """report_line() calls initials() and grade()"""
    module = load_solution("solution.py")
    report_line = checked_report_line(module)  # a wrong answer shows as "same problem as above"
    # Swap in stand-ins: if report_line really calls initials() and grade(), their
    # answers show up in its result.
    module.initials = lambda full_name: "X.Y."
    module.grade = lambda score: "Q"
    got = call(report_line, "Ada Lovelace", 95)
    expect(
        isinstance(got, str) and "X.Y." in got,
        "report_line() gets the right answer, but doesn't call your initials() function. "
        "Use initials(full_name) inside it instead of repeating that code.",
        see=SEE,
    )
    expect(
        "Q" in got,
        "report_line() gets the right answer, but doesn't call your grade() function. "
        "Use grade(score) inside it instead of repeating that if/elif/else.",
        see=SEE,
    )
