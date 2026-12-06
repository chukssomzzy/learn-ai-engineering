"""Reject bad values"""

from _checks import (
    CATCH_OR_CRASH, FROM_ERR, GOOD, OWN_CLASS, earlier_tasks_done, expect_cause, expect_message,
    lets_bug_through, no_except_needed, raises, returns, settings_error, shown, solution, source,
)

from course.testing import expect, fail, get_function

STEPS = "lesson.md#task-4-reject-bad-values"
ISINSTANCE = "lesson.md#checking-a-values-type-isinstance"
PARSE_PORT = [("parse_port", "Task 1", ("8080",), 8080, "lesson.md#task-1-turn-text-into-a-port-number")]
RANGE = "SettingsError(f\"port must be between 1 and 65535, got {value}\")"
WHOLE = "SettingsError(f\"port must be a whole number, got {value}\")"
BOOL = ("A JSON true becomes Python's True, and isinstance(True, int) is True: Python counts True "
        "and False as whole numbers. Rule them out first: if isinstance(value, bool) or not "
        "isinstance(value, int), raise " + WHOLE + ".")


def port_crashes(SettingsError):
    """What check_port's usual crashes mean."""
    return [
        (SettingsError, "whole number",
         "Text like '8080' is allowed: it goes through parse_port() FIRST, and you must store "
         "what it gives back: value = parse_port(value). Only after that, check that the value "
         "is an int.", STEPS),
        (SettingsError, "65535",
         "1 and 65535 are both allowed. Raise only when value < 1 or value > 65535.", STEPS),
        (TypeError, "not supported between instances of 'str' and 'int'",
         "The port was still text when you compared it with a number. If it's text "
         "(isinstance(value, str)), turn it into a number with parse_port() first, and store the "
         "result: value = parse_port(value).", ISINSTANCE),
    ]


def test_check_port_accepts_good_ports():
    """check_port() gives back good ports as numbers, text ones too"""
    module = solution()
    earlier_tasks_done(module, PARSE_PORT)
    SettingsError = settings_error(module)
    check_port = get_function(module, "check_port")
    for value, expected in [(8080, 8080), ("8080", 8080), (1, 1), (65535, 65535), (" 443 ", 443)]:
        got = returns(check_port, value, crashes=port_crashes(SettingsError))
        what = f"check_port({value!r}) gave back {got!r}"
        expect(got is not None, f"{what}: no `return` line ran. End with return value, after "
               "every check.", see="lesson.md#functions")
        expect(not isinstance(got, str),
               f"{what}, which is still text. Store the number parse_port() gives back, "
               "value = parse_port(value), and return that.", see=STEPS)
        expect(got == expected, f"check_port({value!r}) should give back {expected}, but it gave "
               f"back {got!r}.", see=STEPS)


def test_check_port_rejects_ports_out_of_range():
    """check_port() rejects ports below 1 or above 65535"""
    module = solution()
    SettingsError = settings_error(module)
    check_port = get_function(module, "check_port")
    for value in [0, -1, 65536, 70000]:
        what = f"check_port({value!r})"
        exc = raises(check_port, value, should="raise SettingsError", see=STEPS,
                     hint="Ports go from 1 to 65535: raise SettingsError when value < 1 or "
                          "value > 65535.")
        expect(isinstance(exc, SettingsError),
               f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own "
               "SettingsError.", see=OWN_CLASS)
        expect_message(what, exc, ["port", value, "65535"], RANGE, see=STEPS)


def test_check_port_rejects_text_that_is_not_a_number():
    """check_port() turns parse_port()'s ValueError into a SettingsError"""
    module = solution()
    earlier_tasks_done(module, PARSE_PORT)
    SettingsError = settings_error(module)
    check_port = get_function(module, "check_port")
    for text in ["abc", "80a"]:
        what = f"check_port({text!r})"
        expected = f"port must be a number, got '{text}'"
        exc = raises(check_port, text, should="raise SettingsError", see=STEPS)
        if isinstance(exc, ValueError) and not isinstance(exc, SettingsError):
            fail(f"{what} let parse_port()'s ValueError through: {exc}\nThe code that loads "
                 "settings expects a SettingsError for every settings problem. Catch it in "
                 "check_port() and raise a SettingsError with the same message:\n"
                 "    try:\n        value = parse_port(value)\n    except ValueError as err:\n"
                 "        raise SettingsError(str(err)) from err", see=FROM_ERR)
        expect(isinstance(exc, SettingsError),
               f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own "
               "SettingsError.", see=OWN_CLASS)
        expect("whole number" not in str(exc),
               f"{what} raised SettingsError: {exc}\nText goes through parse_port() first, and "
               f"its message is the clearer one here: {expected}", see=STEPS)
        expect(str(exc) == expected,
               f"{what} raised SettingsError: {exc}\nUse parse_port()'s message as it is: "
               f"raise SettingsError(str(err)) from err, which gives: {expected}", see=STEPS)
        expect_cause(what, exc, ValueError, "ValueError")


def test_check_port_rejects_values_that_are_not_whole_numbers():
    """check_port() rejects ports that aren't whole numbers"""
    module = solution()
    SettingsError = settings_error(module)
    check_port = get_function(module, "check_port")
    for value in [80.5, None, [8080], True]:
        what = f"check_port({value!r})"
        hint = (BOOL if isinstance(value, bool)
                else "It isn't a whole number: check isinstance(value, int).")
        exc = raises(check_port, value, should="raise SettingsError", see=ISINSTANCE, hint=hint)
        if isinstance(exc, TypeError):
            fail(f"{what} crashed with {type(exc).__name__}: {exc}\nCheck the type BEFORE you "
                 "compare: if not isinstance(value, int), raise "
                 f"{WHOLE}. A JSON file can hold any kind of value.", see=ISINSTANCE)
        expect(isinstance(exc, SettingsError),
               f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own "
               "SettingsError.", see=OWN_CLASS)
        expect_message(what, exc, ["port", value], WHOLE, see=ISINSTANCE)


def test_check_port_lets_bugs_crash():
    """check_port() doesn't hide a bug in parse_port()"""
    module = solution()
    check_port = get_function(module, "check_port")
    returns(check_port, 8080)  # check_port() must be written before this check means anything
    lets_bug_through(module, check_port, ("8080",), "parse_port", "Task 1")


def test_validate_accepts_good_settings():
    """validate() gives back good settings, with the port as a number"""
    module = solution()
    validate = get_function(module, "validate")
    if "check_port(" in source(validate):
        earlier_tasks_done(module, [("check_port", "the first half of this task", ("8080",), 8080, STEPS)])
    for settings, expected in [(GOOD, GOOD),
                               ({"name": "Pet shop", "port": "8080"}, {"name": "Pet shop", "port": 8080})]:
        got = returns(validate, dict(settings))
        what = f"validate({settings!r}) gave back {got!r}"
        expect(got is not None, f"{what}: no `return` line ran. Good settings come back: end with "
               "return clean (a copy of settings, with the port from check_port()).",
               see="lesson.md#functions")
        expect(not isinstance(got, bool),
               f"{what}. validate() doesn't answer yes or no: it gives back the settings when "
               "they're good, and RAISES SettingsError when they're not.", see=STEPS)
        expect(isinstance(got, dict), f"{what}, but it should give back a dictionary.", see=STEPS)
        expect(got.get("port") != "8080",
               f"{what}: the port is still text. Store what check_port() gives back: "
               "clean[\"port\"] = check_port(settings[\"port\"]).", see=STEPS)
        expect(set(got) == set(expected),
               f"{what}, but it should keep every setting: {expected!r}. Start from a copy of "
               "all the settings, clean = dict(settings), and only change the port.", see=STEPS)
        expect(got == expected, f"validate({settings!r}) should give back {expected!r}, but it "
               f"gave back {got!r}.", see=STEPS)


def test_validate_reports_missing_settings():
    """validate() raises SettingsError for a missing setting"""
    module = solution()
    SettingsError = settings_error(module)
    validate = get_function(module, "validate")
    for settings, key in [({"port": 8080}, "name"), ({"name": "Pet shop"}, "port"), ({}, "name")]:
        what = f"validate({shown([settings])})"
        exc = raises(validate, settings, should="raise SettingsError", see=STEPS)
        if isinstance(exc, KeyError):
            fail(f"{what} crashed with Python's own KeyError: {exc}\nThat tells a programmer "
                 "which key, but not that the settings FILE is missing something. Check first: "
                 "for key in REQUIRED: if key not in settings, raise "
                 "SettingsError(f\"missing setting: {key}\").", see=STEPS)
        expect(isinstance(exc, SettingsError),
               f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own "
               "SettingsError.", see=OWN_CLASS)
        expect_message(what, exc, ["missing", key], "SettingsError(f\"missing setting: {key}\")",
                       see=STEPS)


def test_validate_reports_bad_values():
    """validate() raises SettingsError for a bad name or a bad port"""
    module = solution()
    SettingsError = settings_error(module)
    validate = get_function(module, "validate")
    name_example = "SettingsError(f\"name must be text, got {name}\")"
    use_check_port = "Check the port with check_port(settings[\"port\"])."
    cases = [
        ({"name": 42, "port": 8080}, ["name", "42"], name_example,
         f"The name must be text: if not isinstance(name, str), raise {name_example}."),
        ({"name": "Pet shop", "port": 70000}, ["port", "70000"], RANGE, use_check_port),
        ({"name": "Pet shop", "port": "abc"}, ["port", "abc"],
         "SettingsError(\"port must be a number, got 'abc'\")", use_check_port),
    ]
    for settings, pieces, example, hint in cases:
        what = f"validate({shown([settings])})"
        exc = raises(validate, settings, should="raise SettingsError", see=STEPS, hint=hint)
        expect(isinstance(exc, SettingsError),
               f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own "
               f"SettingsError. {hint}", see=OWN_CLASS)
        expect_message(what, exc, pieces, example, see=STEPS)


def test_validate_lets_bugs_crash():
    """validate() uses check_port(), and doesn't hide a bug in it"""
    module = solution()
    validate = get_function(module, "validate")
    returns(validate, dict(GOOD))  # validate() must be written before this check means anything
    lets_bug_through(module, validate, (dict(GOOD),), "check_port", "this task",
                     see=CATCH_OR_CRASH,
                     fix=no_except_needed("validate", "check_port() already raises"))
