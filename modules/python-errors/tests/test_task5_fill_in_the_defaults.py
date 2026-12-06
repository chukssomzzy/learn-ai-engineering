"""Fill in the defaults"""

from pathlib import Path

from _checks import (
    GOOD, OWN_CLASS, earlier_tasks_done, expect_message, lets_bug_through, no_except_needed,
    raises, returns, settings_error, solution, write_json,
)

from course.testing import expect, get_function

STEPS = "lesson.md#task-5-fill-in-the-defaults"
CATCH_OR_CRASH = "lesson.md#catch-it-or-let-it-crash"
DEFAULTS = {"name": "My app", "port": 8000, "debug": False}


def defaults():
    """A fresh copy each time, so one call that changes it can't spoil the next check."""
    return dict(DEFAULTS)


def earlier(module):
    write_json("settings.json", GOOD)
    earlier_tasks_done(module, [
        ("load_settings", "Task 2", (Path("settings.json"),), GOOD,
         "lesson.md#task-2-explain-a-missing-file"),
        ("validate", "Task 4", ({"name": "Pet shop", "port": "8080"},),
         {"name": "Pet shop", "port": 8080}, "lesson.md#task-4-reject-bad-values"),
    ])


def run_quietly(func, *args):
    """func(*args), or None if it raises: only used to spot a wrong answer before the main check."""
    try:
        return func(*args)
    except Exception:  # noqa: BLE001 - the main check explains errors
        return None


def crashes(SettingsError):
    return [(SettingsError, "missing setting",
             "validate() ran before the defaults were filled in. Fill them in first, then "
             "validate the finished dictionary: return validate(settings).", STEPS)]


def test_load_with_defaults_fills_in_missing_settings(tmp_path, monkeypatch):
    """load_with_defaults() fills in missing settings, and the file's values win"""
    monkeypatch.chdir(tmp_path)
    module = solution()
    earlier(module)
    SettingsError = settings_error(module)
    load_with_defaults = get_function(module, "load_with_defaults")
    cases = [
        ({"name": "Pet shop"}, {"name": "Pet shop", "port": 8000, "debug": False}),
        ({"name": "Pet shop", "port": 9000}, {"name": "Pet shop", "port": 9000, "debug": False}),
    ]
    for in_file, expected in cases:
        path = write_json("short.json", in_file)
        got = returns(load_with_defaults, path, defaults(), crashes=crashes(SettingsError),
                      label=f"load_with_defaults(...) on a file holding {in_file!r}")
        what = (f"With {in_file!r} in the file and the defaults {DEFAULTS!r}, "
                f"load_with_defaults() gave back {got!r}")
        expect(got is not None, f"{what}: no `return` line ran. End with return "
               "validate(settings).", see="lesson.md#functions")
        expect(got != in_file, f"{what}: only the settings from the file. Start with a copy of "
               "the defaults, settings = dict(defaults), then add the file's settings to it.",
               see=STEPS)
        expect(not isinstance(got, dict) or got.get("name") != "My app",
               f"{what}: the name is the default, not the one in the file. The file's values "
               "must win: copy the defaults FIRST, then add every setting from the file on top, "
               "so they replace the defaults.", see=STEPS)
        expect(got == expected, f"{what}, but it should give back {expected!r}.", see=STEPS)


def test_load_with_defaults_leaves_the_defaults_alone(tmp_path, monkeypatch):
    """load_with_defaults() doesn't change the defaults dictionary it was given"""
    monkeypatch.chdir(tmp_path)
    module = solution()
    load_with_defaults = get_function(module, "load_with_defaults")
    given = defaults()
    path = write_json("short.json", {"name": "Pet shop"})
    returns(load_with_defaults, path, given, label="load_with_defaults(...)")
    expect(given == DEFAULTS,
           f"load_with_defaults() changed the defaults dictionary it was given: it was "
           f"{DEFAULTS!r} and is now {given!r}. settings = defaults doesn't copy anything, it "
           "gives the same dictionary a second name. Make a copy: settings = dict(defaults).",
           see=STEPS)


def test_load_with_defaults_still_rejects_bad_values(tmp_path, monkeypatch):
    """load_with_defaults() validates the result"""
    monkeypatch.chdir(tmp_path)
    module = solution()
    earlier(module)
    SettingsError = settings_error(module)
    load_with_defaults = get_function(module, "load_with_defaults")
    path = write_json("bad_port.json", {"port": 70000})
    what = "load_with_defaults(...) on a file holding {'port': 70000}"
    out = run_quietly(load_with_defaults, path, defaults())
    expect(not isinstance(out, dict) or out.get("port") != 8000,
           f"{what} gave back {out!r}: the port is the default, not the one in the file. The "
           "file's values must win: copy the defaults FIRST, then add every setting from the "
           "file on top, so they replace the defaults.",
           see=STEPS)
    exc = raises(load_with_defaults, path, defaults(), should="raise SettingsError", see=STEPS,
                 label=what, hint="Check the result: return validate(settings).")
    expect(isinstance(exc, SettingsError),
           f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own SettingsError, "
           "which validate() does for you.", see=OWN_CLASS)
    expect_message(what, exc, ["70000"],
                   "SettingsError(f\"port must be between 1 and 65535, got {value}\")", see=STEPS)
    path = write_json("text_port.json", {"port": "9000"})
    got = returns(load_with_defaults, path, defaults(), crashes=crashes(SettingsError),
                  label="load_with_defaults(...) on a file holding {'port': '9000'}")
    expect(not isinstance(got, dict) or got.get("port") != "9000",
           f"With {{'port': '9000'}} in the file, load_with_defaults() gave back {got!r}: the "
           "port is still text. Give back what validate() gives back: return validate(settings).",
           see=STEPS)
    expected = {"name": "My app", "port": 9000, "debug": False}
    expect(got == expected, f"With {{'port': '9000'}} in the file, load_with_defaults() should "
           f"give back {expected!r}, but it gave back {got!r}.", see=STEPS)


def test_load_with_defaults_reports_a_missing_or_broken_file(tmp_path, monkeypatch):
    """load_with_defaults() still raises SettingsError for a missing or broken file"""
    monkeypatch.chdir(tmp_path)
    module = solution()
    SettingsError = settings_error(module)
    load_with_defaults = get_function(module, "load_with_defaults")
    Path("broken.json").write_text('{\n  "name": "Pet shop",\n}\n')
    for name in ["missing.json", "broken.json"]:
        what = f"load_with_defaults(Path({name!r}), ...)"
        exc = raises(load_with_defaults, Path(name), defaults(), should="raise SettingsError",
                     see=CATCH_OR_CRASH, label=what,
                     hint="Don't catch the SettingsError from load_settings() here: the defaults "
                          "can't fix a file that's missing or broken, so let the error reach the "
                          "caller.")
        expect(isinstance(exc, SettingsError),
               f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own "
               "SettingsError. Read the file with your load_settings(), which already turns "
               "file problems into SettingsError.", see=STEPS)


def test_load_with_defaults_lets_bugs_crash(tmp_path, monkeypatch):
    """load_with_defaults() uses load_settings() and validate(), and doesn't hide bugs in them"""
    monkeypatch.chdir(tmp_path)
    path = write_json("settings.json", GOOD)
    for swapped, task in [("load_settings", "Tasks 2 and 3"), ("validate", "Task 4")]:
        module = solution()
        load_with_defaults = get_function(module, "load_with_defaults")
        returns(load_with_defaults, path, defaults(), label="load_with_defaults(...)")
        lets_bug_through(module, load_with_defaults, (path, defaults()), swapped, task,
                         see=CATCH_OR_CRASH,
                         fix=no_except_needed("load_with_defaults",
                                              "load_settings() and validate() already raise"))
