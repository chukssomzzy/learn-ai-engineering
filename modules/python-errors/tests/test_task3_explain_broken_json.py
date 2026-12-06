"""Explain broken JSON"""

import json
from pathlib import Path

from _checks import (
    AS_ERR, GOOD, OWN_CLASS, TRY, earlier_tasks_done, expect_cause, expect_message, has_except,
    raises, settings_error, solution,
)

from course.testing import expect, fail, get_function

STEPS = "lesson.md#task-3-explain-broken-json"
EXAMPLE = "SettingsError(f\"{path} is not valid JSON (line {err.lineno})\")"


def broken_line(text):
    """The line this Python's json module says the text breaks on. Worked out here, not written
    down, because Python versions differ (3.13 blames a trailing comma a line earlier than 3.12)."""
    try:
        json.loads(text)
    except json.JSONDecodeError as err:
        return err.lineno
    raise AssertionError(f"not broken JSON: {text!r}")


BROKEN = [
    # (file name, text): the line where the JSON breaks comes from broken_line()
    ("broken.json", '{\n  "name": "Pet shop"\n  "port": 8080\n}\n'),  # as in the starter
    ("trailing-comma.json", '{\n  "name": "Pet shop",\n  "port": 8080,\n}\n'),
    ("empty.json", ""),
]


def checked_broken(module, name, text):
    line = broken_line(text)
    SettingsError = settings_error(module)
    load_settings = get_function(module, "load_settings")
    path = Path(name)
    path.write_text(text)
    what = f"load_settings(Path({name!r}))"
    exc = raises(load_settings, path, should="raise SettingsError", see=STEPS)
    if isinstance(exc, json.JSONDecodeError):
        if has_except(load_settings, "JSONDecodeError"):
            fail(f"{what} crashed with Python's own JSONDecodeError: {exc}\nYou have an except "
                 "json.JSONDecodeError, but json.loads(...) isn't inside its try, so it can't "
                 "catch anything. Put the line that calls json.loads() in the try block.", see=TRY)
        fail(f"{what} crashed with Python's own JSONDecodeError: {exc}\nload_settings() "
             "doesn't handle broken JSON yet: that's Task 3. Put return json.loads(text) in a "
             "second try block, then\n"
             "    except json.JSONDecodeError as err:\n"
             f"        raise {EXAMPLE} from err", see=STEPS)
    expect(isinstance(exc, SettingsError),
           f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own SettingsError, "
           "like a missing file does.", see=OWN_CLASS)
    message = str(exc)
    expect(not any(word in message.lower() for word in ("can't find", "cannot find", "not found",
                                                         "missing", "doesn't exist", "no such")),
           f"{what} raised SettingsError: {message}\nThat says the file can't be found, but it's "
           "there: it's the JSON inside that's broken. Give each error its own except, with its "
           "own message.", see=STEPS)
    expect_message(what, exc, [name], EXAMPLE, see=STEPS)
    expect(f"line {line}" in message,
           f"{what} raised SettingsError: {message}\nGood, but the message should also say which "
           f"line the JSON breaks on (line {line} here), so the reader knows where to look. Name "
           "the error with except json.JSONDecodeError as err: and put err.lineno in the "
           f"message: {EXAMPLE}", see=AS_ERR)
    expect_cause(what, exc, json.JSONDecodeError, "json.JSONDecodeError")


def test_load_settings_explains_broken_json(tmp_path, monkeypatch):
    """load_settings() raises SettingsError, naming the file and the line, for broken JSON"""
    monkeypatch.chdir(tmp_path)
    module = solution()
    Path("settings.json").write_text(json.dumps(GOOD))
    earlier_tasks_done(module, [("load_settings", "Task 2", (Path("settings.json"),), GOOD,
                                 "lesson.md#task-2-explain-a-missing-file")])
    for name, text in BROKEN[:2]:
        checked_broken(module, name, text)


def test_load_settings_explains_an_empty_file(tmp_path, monkeypatch):
    """load_settings() explains an empty file too"""
    monkeypatch.chdir(tmp_path)
    module = solution()
    checked_broken(module, *BROKEN[0])  # the same problem as above, if any
    checked_broken(module, *BROKEN[2])
