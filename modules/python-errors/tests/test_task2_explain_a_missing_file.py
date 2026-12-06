"""Explain a missing file"""

from pathlib import Path

from _checks import (
    GOOD, ONLY_EXPECTED, OWN_CLASS, TRY, expect_cause, expect_message, not_written, raises,
    returns, settings_error, solution, source, write_json,
)

from course.testing import expect, fail, get_function

STEPS = "lesson.md#task-2-explain-a-missing-file"


def test_settings_error_is_an_error_class():
    """SettingsError is your own kind of error"""
    settings_error(solution())


def test_load_settings_reads_the_file(tmp_path, monkeypatch):
    """load_settings() gives back the settings in the file, as a dictionary"""
    monkeypatch.chdir(tmp_path)
    load_settings = get_function(solution(), "load_settings")
    path = write_json("settings.json", GOOD)
    got = returns(load_settings, path)
    what = f"load_settings(Path('settings.json')) gave back {got!r}"
    expect(got is not None, f"{what}: no `return` line ran. Return the dictionary that "
           "json.loads(text) gives you.", see="lesson.md#functions")
    expect(not isinstance(got, str),
           f"{what}: that's the text of the file. Turn it into a dictionary with json.loads(text) "
           "and return that.", see=STEPS)
    expect(got == GOOD, f"load_settings(Path('settings.json')) should give back {GOOD!r}, but it "
           f"gave back {got!r}.", see=STEPS)


def test_load_settings_explains_a_missing_file(tmp_path, monkeypatch):
    """load_settings() raises SettingsError, from the FileNotFoundError, for a missing file"""
    monkeypatch.chdir(tmp_path)
    module = solution()
    SettingsError = settings_error(module)
    load_settings = get_function(module, "load_settings")
    what = "load_settings(Path('missing.json'))"
    exc = raises(load_settings, Path("missing.json"), should="raise SettingsError", see=STEPS)
    if isinstance(exc, FileNotFoundError):
        code = source(load_settings)
        if "FileNotFoundError" in code and "try" in code:
            fail(f"{what} crashed with Python's own FileNotFoundError: {exc}\nYou have an except "
                 "FileNotFoundError, but the line that reads the file isn't inside its try, so it "
                 "can't catch anything. Move text = path.read_text() into the try block.",
                 see=TRY)
        fail(f"{what} crashed with Python's own FileNotFoundError: {exc}\nCatch it and raise a "
             "clearer error instead: put text = path.read_text() in a try block, then\n"
             "    except FileNotFoundError as err:\n"
             "        raise SettingsError(f\"can't find the settings file {path}\") from err",
             see=TRY)
    expect(isinstance(exc, SettingsError),
           f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own SettingsError, "
           "so the code that calls load_settings() can catch every settings problem with one "
           "except SettingsError:.", see=OWN_CLASS)
    expect_message(what, exc, ["missing.json"],
                   "SettingsError(f\"can't find the settings file {path}\")", see=STEPS)
    expect_cause(what, exc, FileNotFoundError, "FileNotFoundError")


def test_load_settings_lets_other_errors_crash():
    """load_settings() catches only the errors it expects: other errors still crash"""
    module = solution()
    SettingsError = settings_error(module)
    load_settings = get_function(module, "load_settings")
    intro = ("load_settings(None) should crash with Python's own error. None isn't a path at all: "
             "that's a bug in the code that called load_settings(), not a problem with a "
             "settings file, and the programmer needs Python's real error to find it.")
    try:
        got = load_settings(None)
    except NotImplementedError as exc:
        not_written("load_settings", exc)
    except SettingsError as exc:
        fail(f"{intro} Yours raised SettingsError: {exc}\nSo your except catches every kind of "
             "error. Name only the error you expect: except FileNotFoundError as err: (not "
             "except: or except Exception:).", see=ONLY_EXPECTED)
    except Exception:  # noqa: BLE001 - Python's own error got through, as it should
        return
    else:
        fail(f"{intro} Yours gave back {got!r} instead, so your except catches every kind of "
             "error and hides it. Name only the error you expect: except FileNotFoundError as "
             "err:, and raise SettingsError from it.", see=ONLY_EXPECTED)
