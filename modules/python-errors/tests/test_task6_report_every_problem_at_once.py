"""Report every problem at once"""

from _checks import GOOD, OWN_CLASS, raises, returns, settings_error, shown, solution

from course.testing import expect, fail, get_function

OPTIONAL = True
STEPS = "lesson.md#task-6-report-every-problem-at-once"


def checked(module, settings, problems):
    """validate_all(settings) must raise one SettingsError listing every problem, in order."""
    SettingsError = settings_error(module)
    validate_all = get_function(module, "validate_all")
    what = f"validate_all({shown([settings])})"
    expected = "; ".join(problems)
    exc = raises(validate_all, dict(settings), should="raise SettingsError", see=STEPS,
                 hint=f"Collect the problems in a list, then raise SettingsError(\"; \".join(problems)), "
                      f"which here gives: {expected}")
    expect(isinstance(exc, SettingsError),
           f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own SettingsError.",
           see=OWN_CLASS)
    message = str(exc)
    if message == expected:
        return
    if len(problems) > 1 and message == problems[0]:
        fail(f"{what} raised SettingsError: {message}\nThat's only the FIRST problem: there are "
             f"{len(problems)}. Instead of raising as soon as you find one, append its message to "
             "a list, problems.append(...), and raise once at the end, if the list isn't empty.",
             see=STEPS)
    if all(p in message for p in problems):
        positions = [message.find(p) for p in problems]
        expect(positions == sorted(positions),
               f"{what} raised SettingsError: {message}\nEvery problem is there, but in a "
               f"different order. Check in the same order as validate(): {expected}", see=STEPS)
        fail(f"{what} raised SettingsError: {message}\nEvery problem is there: join them with a "
             f"semicolon and a space, \"; \".join(problems), to get exactly: {expected}",
             see=STEPS)
    fail(f"{what} raised SettingsError: {message}\nIt should be exactly: {expected}", see=STEPS)


def test_validate_all_accepts_good_settings():
    """validate_all() gives back good settings, like validate()"""
    module = solution()
    SettingsError = settings_error(module)
    validate_all = get_function(module, "validate_all")
    crashes = [(SettingsError, "",
                "These settings are fine, so there's nothing to report. Raise only when the list "
                "of problems isn't empty: if problems:", STEPS)]
    for settings, expected in [(GOOD, GOOD),
                               ({"name": "Pet shop", "port": "8080"}, {"name": "Pet shop", "port": 8080})]:
        got = returns(validate_all, dict(settings), crashes=crashes)
        expect(got == expected,
               f"validate_all({settings!r}) should give back {expected!r}, like validate() does, "
               f"but it gave back {got!r}. When there are no problems, return validate(settings).",
               see=STEPS)


def test_validate_all_reports_one_problem():
    """validate_all() reports a single problem the way validate() does"""
    module = solution()
    checked(module, {"name": "Pet shop"}, ["missing setting: port"])
    checked(module, {"name": "Pet shop", "port": "abc"}, ["port must be a number, got 'abc'"])


def test_validate_all_reports_every_problem():
    """validate_all() reports every problem in one SettingsError"""
    module = solution()
    checked(module, {"name": 42, "port": 0},
            ["name must be text, got 42", "port must be between 1 and 65535, got 0"])
    checked(module, {}, ["missing setting: name", "missing setting: port"])
    checked(module, {"port": "abc"}, ["missing setting: name", "port must be a number, got 'abc'"])
