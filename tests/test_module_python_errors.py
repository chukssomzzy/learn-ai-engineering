"""python-errors: the module's checks, driven through the CLI.

Each mistake variant keeps every other part correct (via python_errors.write), so the check
for the mistaken task is the one that fails and explains itself.
"""

import ast
import json
import re

import pytest
from helpers import ROOT, course, start
from solutions import python_errors
from solutions.python_errors import FUNCTIONS

MODULE = ROOT / "modules/python-errors"

PORT = FUNCTIONS["parse_port"]
LOAD = FUNCTIONS["load_settings"]
CHECK = FUNCTIONS["check_port"]
VALIDATE = FUNCTIONS["validate"]
DEFAULTS = FUNCTIONS["load_with_defaults"]
ALL = FUNCTIONS["validate_all"]


def check(learner):
    return course(learner, "check", "python-errors")


def fn(signature, body):
    return f"\ndef {signature}:\n" + "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_starter_functions_match_the_reference():
    starter = ast.parse((MODULE / "starter/solution.py").read_text())
    names = [n.name for n in starter.body if isinstance(n, ast.FunctionDef)]
    assert names == [name for name in FUNCTIONS if name != "SettingsError"]
    # The learner writes SettingsError in Task 2: the starter must not already have it.
    assert not [n for n in starter.body if isinstance(n, ast.ClassDef)]


def test_lesson_headings_that_course_testing_links_to_exist():
    lesson = (MODULE / "lesson.md").read_text()
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", lesson, re.MULTILINE), heading


def test_starter_sample_files_match_the_lesson():
    """The lesson promises what each sample file in the starter holds."""
    namespace = {"__file__": str(MODULE / "starter/solution.py")}
    exec(python_errors.SOLUTION, namespace)  # noqa: S102 - our own reference code
    here = namespace["HERE"]
    SettingsError = namespace["SettingsError"]
    assert namespace["load_settings"](here / "settings.json") == {"name": "Pet shop", "port": 8080, "debug": False}
    broken = (here / "broken.json").read_text()
    with pytest.raises(json.JSONDecodeError) as decode:
        json.loads(broken)
    line = decode.value.lineno  # this Python's own answer, so a version change can't break it
    with pytest.raises(SettingsError, match=rf"broken\.json is not valid JSON \(line {line}\)"):
        namespace["load_settings"](here / "broken.json")
    # The lesson shows the real output: same line, and the same error on Python 3.12 and 3.13.
    assert f"broken.json is not valid JSON (line {line})" in (MODULE / "lesson.md").read_text()
    assert decode.value.msg == "Expecting ',' delimiter"
    with pytest.raises(SettingsError, match="between 1 and 65535, got 70000"):
        namespace["validate"](namespace["load_settings"](here / "bad_port.json"))
    got = namespace["load_with_defaults"](here / "short.json", {"port": 8000, "debug": False})
    assert got == {"port": 8000, "debug": False, "name": "Pet shop"}
    assert repr(got) in (MODULE / "lesson.md").read_text()
    for name in ("settings.json", "broken.json", "bad_port.json", "short.json"):
        assert f"`{name}`" in (MODULE / "lesson.md").read_text()
    json.loads((here / "short.json").read_text())


def test_unwritten_functions_are_explained(learner):
    start(learner, "python-errors")
    r = check(learner)
    assert r.returncode == 1 and "isn't written yet" in r.stdout
    assert "Task 1: Turn text into a port number" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-errors")
    python_errors.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 6 (optional): Report every problem at once" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-errors")
    python_errors.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "validate_all() isn't written yet" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-errors")
    python_errors.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "printed" in r.stdout and "instead" in r.stdout


def test_missing_settings_error_class_is_explained(learner):
    start(learner, "python-errors")
    python_errors.write(learner, SettingsError="\n")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✓ Task 1" in r.stdout
    assert "I can't find SettingsError in your file" in r.stdout


def starter_docstring(name):
    """The docstring a function has in the starter, which learners keep as they write it."""
    tree = ast.parse((MODULE / "starter/solution.py").read_text())
    return next(ast.get_docstring(n) for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)


def test_task2_only_load_settings_is_told_task3_is_next(learner):
    """After Task 2, the starter docstring mentions JSONDecodeError, but there's no except for it yet."""
    doc = starter_docstring("load_settings")
    assert "JSONDecodeError" in doc  # otherwise this test proves nothing
    task2_only = LOAD.replace('''    try:
        return json.loads(text)
    except json.JSONDecodeError as err:
        raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err''',
                              "    return json.loads(text)")
    assert task2_only != LOAD
    code = task2_only.replace("def load_settings(path):\n",
                              f'def load_settings(path):\n    """{doc}"""\n')
    start(learner, "python-errors")
    python_errors.write(learner, load_settings=code)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✓ Task 2" in r.stdout, r.stdout
    assert "doesn't handle broken JSON yet: that's Task 3" in r.stdout, r.stdout
    assert "You have an except" not in r.stdout, r.stdout


def test_task3_only_load_settings_is_not_told_it_has_a_file_except(learner):
    """The starter docstring mentions FileNotFoundError: that's not an except in the code."""
    doc = starter_docstring("load_settings")
    assert "FileNotFoundError" in doc  # otherwise this test proves nothing
    code = fn("load_settings(path)", f'''
"""{doc}"""
text = path.read_text()
try:
    return json.loads(text)
except json.JSONDecodeError as err:
    raise SettingsError(f"{{path}} is not valid JSON (line {{err.lineno}})") from err''')
    start(learner, "python-errors")
    python_errors.write(learner, load_settings=code)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "Catch it and raise a clearer error instead" in r.stdout, r.stdout
    assert "You have an except" not in r.stdout, r.stdout


MISTAKES = {
    # Task 1
    "port_no_try": (
        dict(parse_port=fn("parse_port(text)", "return int(text)")),
        "raised Python's own error",
    ),
    "port_print": (
        dict(parse_port=PORT.replace("raise ValueError(", "print(")),
        "printed \"port must be a number, got 'abc'\"",
    ),
    "port_return_none": (
        dict(parse_port=PORT.replace("raise ValueError(f\"port must be a number, got '{text}'\")", "return None")),
        "gave back None instead of raising",
    ),
    "port_return_message": (
        dict(parse_port=PORT.replace("raise ValueError(f\"port must be a number, got '{text}'\")",
                                     "return f\"port must be a number, got '{text}'\"")),
        "gave back the text",
    ),
    "port_return_error": (
        dict(parse_port=PORT.replace("raise ValueError(", "return ValueError(")),
        "instead of raising it",
    ),
    "port_bare_except": (
        dict(parse_port=PORT.replace("except ValueError:", "except:")),
        "your except catches more than ValueError",
    ),
    "port_except_exception": (
        dict(parse_port=PORT.replace("except ValueError:", "except Exception:")),
        "your except catches more than ValueError",
    ),
    "port_except_tuple": (
        dict(parse_port=PORT.replace("except ValueError:", "except (ValueError, TypeError):")),
        "your except catches more than ValueError",
    ),
    "port_raise_exception": (
        dict(parse_port=PORT.replace("raise ValueError(", "raise Exception(")),
        "It should raise ValueError",
    ),
    "port_no_quotes": (
        dict(parse_port=PORT.replace("got '{text}'", "got {text}")),
        "put quotes around the text",
    ),
    "port_missing_f": (
        dict(parse_port=PORT.replace("raise ValueError(f\"", "raise ValueError(\"")),
        "The curly brackets are still in the message",
    ),
    "port_empty_message": (
        dict(parse_port=PORT.replace("raise ValueError(f\"port must be a number, got '{text}'\")", "raise ValueError")),
        "with no message",
    ),
    "port_raise_text": (
        dict(parse_port=PORT.replace("raise ValueError(f\"port must be a number, got '{text}'\")",
                                     "raise f\"port must be a number, got '{text}'\"")),
        "raise needs an error object",
    ),
    "port_isdigit": (
        dict(parse_port=fn("parse_port(text)", '''
if not text.isdigit():
    raise ValueError(f"port must be a number, got '{text}'")
return int(text)''')),
        "int() ignores spaces around a number",
    ),
    "port_no_return": (
        dict(parse_port=PORT.replace("return int(text)", "int(text)")),
        "no `return` line ran",
    ),
    # Task 2
    "class_missing": (dict(SettingsError="\n"), "I can't find SettingsError in your file"),
    "class_indented": (  # indented under parse_port, so it's part of that function
        dict(SettingsError="\n    class SettingsError(Exception):\n        pass\n"),
        "it's indented",
    ),
    "class_no_base": (
        dict(SettingsError="\nclass SettingsError:\n    pass\n"),
        "not an error class",
    ),
    "class_alias": (dict(SettingsError="\nSettingsError = ValueError\n"), "just another name for ValueError"),
    "load_no_try": (
        dict(load_settings=fn("load_settings(path)", "return json.loads(path.read_text())")),
        "Catch it and raise a clearer error instead",
    ),
    "load_read_outside_try": (
        dict(load_settings=fn("load_settings(path)", '''
text = path.read_text()
try:
    return json.loads(text)
except FileNotFoundError as err:
    raise SettingsError(f"can't find the settings file {path}") from err
except json.JSONDecodeError as err:
    raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err''')),
        "the line that reads the file isn't inside its try",
    ),
    "load_no_from": (
        dict(load_settings=LOAD.replace("{path}\") from err", "{path}\")")),
        "it doesn't say what caused it",
    ),
    "load_from_none": (
        dict(load_settings=LOAD.replace("{path}\") from err", "{path}\") from None")),
        "`from None` throws away the original error",
    ),
    "load_check_first": (
        dict(load_settings=fn("load_settings(path)", '''
if not path.exists():
    raise SettingsError(f"can't find the settings file {path}")
text = path.read_text()
try:
    return json.loads(text)
except json.JSONDecodeError as err:
    raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err''')),
        "don't check first, try the risky line",
    ),
    "load_no_file_name": (
        dict(load_settings=LOAD.replace("can't find the settings file {path}", "can't find the settings file")),
        "The message should mention 'missing.json'",
    ),
    "load_raises_value_error": (
        dict(load_settings=LOAD.replace("raise SettingsError(f\"can't", "raise ValueError(f\"can't")),
        "It should raise your own SettingsError",
    ),
    "load_except_exception": (
        dict(load_settings=LOAD.replace("except FileNotFoundError as err:", "except Exception as err:")),
        "Yours raised SettingsError: can't find the settings file None",
    ),
    "load_returns_text": (
        dict(load_settings=LOAD.replace("return json.loads(text)", "return text")),
        "that's the text of the file",
    ),
    "load_json_load_path": (
        dict(load_settings=LOAD.replace("return json.loads(text)", "return json.load(path)")),
        "json.load() wants an open file",
    ),
    "load_returns_none_when_missing": (
        dict(load_settings=LOAD.replace("raise SettingsError(f\"can't find the settings file {path}\") from err",
                                        "return None")),
        "gave back None instead of raising",
    ),
    "load_prints_when_missing": (
        dict(load_settings=LOAD.replace("raise SettingsError(f\"can't find the settings file {path}\") from err",
                                        "print(f\"can't find the settings file {path}\")\n        return {}")),
        "printed \"can't find the settings file missing.json\"",
    ),
    # Task 3
    "json_not_caught": (
        dict(load_settings=LOAD.replace('''    try:
        return json.loads(text)
    except json.JSONDecodeError as err:
        raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err''',
                                        "    return json.loads(text)")),
        "crashed with Python's own JSONDecodeError",
        "isn't inside its try",
    ),
    "json_loads_outside_try": (
        dict(load_settings=fn("load_settings(path)", '''
try:
    text = path.read_text()
except FileNotFoundError as err:
    raise SettingsError(f"can't find the settings file {path}") from err
except json.JSONDecodeError as err:
    raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err
return json.loads(text)''')),
        "json.loads(...) isn't inside its try",
    ),
    "json_one_message_for_both": (
        dict(load_settings=fn("load_settings(path)", '''
try:
    return json.loads(path.read_text())
except (FileNotFoundError, json.JSONDecodeError) as err:
    raise SettingsError(f"can't find the settings file {path}") from err''')),
        "That says the file can't be found, but it's there",
    ),
    "json_no_line": (
        dict(load_settings=LOAD.replace(" (line {err.lineno})", "")),
        "should also say which line the JSON breaks on",
    ),
    "json_bare_name": (
        dict(load_settings=LOAD.replace("except json.JSONDecodeError", "except JSONDecodeError")),
        "JSONDecodeError lives in the json module",
    ),
    "json_no_from": (
        dict(load_settings=LOAD.replace("(line {err.lineno})\") from err", "(line {err.lineno})\")")),
        "it doesn't say what caused it",
    ),
    # Task 4
    "check_no_text": (
        dict(check_port=fn("check_port(value)", '''
if not isinstance(value, int):
    raise SettingsError(f"port must be a whole number, got {value}")
if value < 1 or value > 65535:
    raise SettingsError(f"port must be between 1 and 65535, got {value}")
return value''')),
        "Text like '8080' is allowed",
    ),
    "check_range_inclusive": (
        dict(check_port=CHECK.replace("value < 1 or value > 65535", "value <= 1 or value >= 65535")),
        "1 and 65535 are both allowed",
    ),
    "check_no_int_check": (
        dict(check_port=CHECK.replace('''    if isinstance(value, bool) or not isinstance(value, int):
        raise SettingsError(f"port must be a whole number, got {value}")
''', "")),
        "It isn't a whole number: check isinstance(value, int)",
    ),
    "check_accepts_true": (  # isinstance(True, int) is True, so the int check alone lets it through
        dict(check_port=CHECK.replace("isinstance(value, bool) or not isinstance(value, int)",
                                      "not isinstance(value, int)")),
        ("check_port(True) gave back True", "isinstance(True, int) is True"),
    ),
    "check_value_error_escapes": (
        dict(check_port=CHECK.replace('''        try:
            value = parse_port(value)
        except ValueError as err:
            raise SettingsError(str(err)) from err''', "        value = parse_port(value)")),
        "let parse_port()'s ValueError through",
    ),
    "check_result_not_stored": (
        dict(check_port=CHECK.replace("value = parse_port(value)", "parse_port(value)")),
        "you must store what it gives back",
    ),
    "check_except_exception": (
        dict(check_port=CHECK.replace("except ValueError as err:", "except Exception as err:")),
        "turned that bug into SettingsError",
    ),
    "check_own_int": (
        dict(check_port=CHECK.replace("value = parse_port(value)", "value = int(value)")),
        "doesn't use your parse_port() function",
    ),
    "check_no_from": (
        dict(check_port=CHECK.replace("raise SettingsError(str(err)) from err", "raise SettingsError(str(err))")),
        "it doesn't say what caused it",
    ),
    "check_returns_false": (
        dict(check_port=CHECK.replace(
            'raise SettingsError(f"port must be between 1 and 65535, got {value}")', "return False")),
        "gave back False, but it should raise SettingsError",
    ),
    "validate_key_error": (
        dict(validate=VALIDATE.replace('''    for key in REQUIRED:
        if key not in settings:
            raise SettingsError(f"missing setting: {key}")
''', "")),
        "crashed with Python's own KeyError",
    ),
    "validate_returns_true": (
        dict(validate=VALIDATE.replace("return clean", "return True")),
        "validate() doesn't answer yes or no",
    ),
    "validate_port_not_stored": (
        dict(validate=VALIDATE.replace('clean["port"] = check_port(settings["port"])', 'check_port(settings["port"])')),
        "the port is still text",
    ),
    "validate_no_name_check": (
        dict(validate=VALIDATE.replace('''    if not isinstance(name, str):
        raise SettingsError(f"name must be text, got {name}")
''', "")),
        "The name must be text",
    ),
    "validate_drops_settings": (
        dict(validate=VALIDATE.replace("clean = dict(settings)", "clean = {\"name\": name}")),
        "it should keep every setting",
    ),
    "validate_hides_check_port_bugs": (
        dict(validate=VALIDATE.replace('''    clean["port"] = check_port(settings["port"])''', '''    try:
        clean["port"] = check_port(settings["port"])
    except Exception as err:
        raise SettingsError(str(err)) from err''')),
        ("turned that bug into SettingsError", "validate() doesn't need a try/except at all"),
        "like except ValueError as err:",
    ),
    "validate_no_check_port": (
        dict(validate=VALIDATE.replace('clean["port"] = check_port(settings["port"])',
                                       'clean["port"] = parse_port(str(settings["port"]))\n'
                                       '    if not 1 <= clean["port"] <= 65535:\n'
                                       '        raise SettingsError(f"port must be between 1 and 65535, got {clean[\'port\']}")')),
        "doesn't use your check_port() function",
    ),
    "validate_raises_value_error": (
        dict(validate=VALIDATE.replace('raise SettingsError(f"missing setting: {key}")', 'raise ValueError(f"missing setting: {key}")')),
        "It should raise your own SettingsError",
    ),
    "validate_prints": (
        dict(validate=VALIDATE.replace('raise SettingsError(f"missing setting: {key}")', 'print(f"missing setting: {key}")\n            return None')),
        "printed 'missing setting: name'",
    ),
    # Task 5
    "defaults_alias": (
        dict(load_with_defaults=DEFAULTS.replace("settings = dict(defaults)", "settings = defaults")),
        "changed the defaults dictionary it was given",
    ),
    "defaults_win": (
        dict(load_with_defaults=fn("load_with_defaults(path, defaults)", '''
settings = load_settings(path)
for key in defaults:
    settings[key] = defaults[key]
return validate(settings)''')),
        "the name is the default, not the one in the file",
    ),
    "defaults_validate_first": (
        dict(load_with_defaults=fn("load_with_defaults(path, defaults)", '''
loaded = validate(load_settings(path))
settings = dict(defaults)
for key in loaded:
    settings[key] = loaded[key]
return settings''')),
        "validate() ran before the defaults were filled in",
    ),
    "defaults_not_validated": (
        dict(load_with_defaults=DEFAULTS.replace("return validate(settings)", "return settings")),
        "Check the result: return validate(settings)",
    ),
    "defaults_validated_but_not_returned": (
        dict(load_with_defaults=DEFAULTS.replace("return validate(settings)", "validate(settings)\n    return settings")),
        "the port is still text",
    ),
    "defaults_hide_missing_file": (
        dict(load_with_defaults=DEFAULTS.replace("    loaded = load_settings(path)\n", '''    try:
        loaded = load_settings(path)
    except SettingsError:
        loaded = {}
''')),
        "Don't catch the SettingsError from load_settings() here",
    ),
    "defaults_except_exception": (
        dict(load_with_defaults=fn("load_with_defaults(path, defaults)", '''
try:
    settings = dict(defaults)
    loaded = load_settings(path)
    for key in loaded:
        settings[key] = loaded[key]
    return validate(settings)
except Exception:
    return dict(defaults)''')),
        "Don't catch the SettingsError from load_settings() here",
    ),
    "defaults_own_reading": (
        dict(load_with_defaults=DEFAULTS.replace("loaded = load_settings(path)", "loaded = json.loads(path.read_text())")),
        "Read the file with your load_settings()",
    ),
}


def as_tuple(text):
    """One string, or a tuple of them, as a tuple."""
    return (text,) if isinstance(text, str) else text


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message, *wrong = MISTAKES[name]
    start(learner, "python-errors")
    python_errors.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for m in as_tuple(message):  # one message, or several that must all be shown
        assert m in r.stdout, r.stdout
    for w in as_tuple(wrong[0]) if wrong else ():
        assert w not in r.stdout, r.stdout


def test_hidden_bugs_are_explained_even_when_the_rest_passes(learner):
    """A too-broad except around a helper is caught by its own check, with the others passing."""
    start(learner, "python-errors")
    python_errors.write(learner, load_with_defaults=fn("load_with_defaults(path, defaults)", '''
settings = dict(defaults)
try:
    loaded = load_settings(path)
except Exception as err:
    raise SettingsError(str(err)) from err
for key in loaded:
    settings[key] = loaded[key]
return validate(settings)'''))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✓ load_with_defaults() still raises SettingsError for a missing or broken file" in r.stdout
    assert "turned that bug into SettingsError" in r.stdout
    assert "load_with_defaults() doesn't need a try/except at all" in r.stdout, r.stdout
    assert "like except ValueError as err:" not in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the functions must pass too.
    dict(parse_port=fn("parse_port(text)", '''
try:
    port = int(text)
except ValueError as err:
    raise ValueError(f"port must be a number, got '{text}'") from err
return port''')),
    dict(parse_port=fn("parse_port(text)", '''
if not text.strip().isdigit():
    raise ValueError(f"port must be a number, got '{text}'")
return int(text)''')),
    dict(SettingsError="\nclass SettingsError(ValueError):\n    pass\n"),
    dict(load_settings=fn("load_settings(path)", '''
try:
    file = open(path)
except FileNotFoundError as err:
    raise SettingsError(f"can't find the settings file {path}") from err
with file:
    try:
        return json.load(file)
    except json.JSONDecodeError as err:
        raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err''')),
    dict(load_settings=fn("load_settings(path)", '''
try:
    return json.loads(path.read_text())
except FileNotFoundError as err:
    raise SettingsError(f"can't find the settings file {path}") from err
except json.JSONDecodeError as err:
    raise SettingsError(f"{path} is not valid JSON: {err}") from err''')),
    dict(load_settings=fn("load_settings(path)", '''
try:
    text = path.read_text()
except OSError as err:
    raise SettingsError(f"can't read the settings file {path}") from err
try:
    return json.loads(text)
except ValueError as err:
    raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err''')),
    dict(check_port=fn("check_port(value)", '''
if isinstance(value, str):
    try:
        value = parse_port(value)
    except ValueError as err:
        raise SettingsError(str(err)) from err
if isinstance(value, bool):
    raise SettingsError(f"port must be a number, not {value}")
elif not isinstance(value, int):
    raise SettingsError(f"port must be a whole number, got {value}")
elif not 1 <= value <= 65535:
    raise SettingsError(f"port must be between 1 and 65535, got {value}")
else:
    return value''')),
    dict(validate=fn("validate(settings)", '''
for key in REQUIRED:
    if key not in settings:
        raise SettingsError(f"missing setting: {key}")
if not isinstance(settings["name"], str):
    raise SettingsError(f"name must be text, got {settings['name']}")
port = check_port(settings["port"])
result = settings.copy()
result["port"] = port
return result''')),
    dict(load_with_defaults=fn("load_with_defaults(path, defaults)", '''
settings = dict(defaults)
settings.update(load_settings(path))
return validate(settings)''')),
    dict(validate_all=fn("validate_all(settings)", '''
problems = []
for key in REQUIRED:
    if key not in settings:
        problems.append(f"missing setting: {key}")
if "name" in settings:
    name = settings["name"]
    if not isinstance(name, str):
        problems.append(f"name must be text, got {name}")
if "port" in settings:
    try:
        check_port(settings["port"])
    except SettingsError as err:
        problems.append(str(err))
if len(problems) > 0:
    raise SettingsError("; ".join(problems))
return validate(settings)''')),
], ids=["parse_port_from_err", "parse_port_check_first", "settings_error_value_error", "load_open_json_load",
        "load_one_try", "load_os_and_value_errors", "check_port_elif", "validate_copy", "defaults_update",
        "validate_all"])
def test_other_correct_solutions_pass(learner, code):
    start(learner, "python-errors")
    python_errors.write(learner, **code)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "all_stops_at_first": (ALL.replace("def validate_all(settings):", "def validate_all(settings):\n    return validate(settings)"),
                           "That's only the FIRST problem"),
    "all_wrong_separator": (ALL.replace('"; ".join(problems)', '", ".join(problems)'), "join them with a semicolon"),
    "all_returns_list": (ALL.replace('raise SettingsError("; ".join(problems))', "return problems"),
                         "Collect the problems in a list"),
    "all_raises_always": (ALL.replace('    if problems:\n        raise SettingsError("; ".join(problems))\n',
                                      '    raise SettingsError("; ".join(problems))\n'),
                          "Raise only when the list of problems isn't empty"),
    "all_wrong_order": (fn("validate_all(settings)", '''
problems = []
if "port" in settings:
    try:
        check_port(settings["port"])
    except SettingsError as err:
        problems.append(str(err))
for key in REQUIRED:
    if key not in settings:
        problems.append(f"missing setting: {key}")
if "name" in settings and not isinstance(settings["name"], str):
    problems.append(f"name must be text, got {settings['name']}")
if problems:
    raise SettingsError("; ".join(problems))
return validate(settings)'''), "in a different order"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    code, message = OPTIONAL_MISTAKES[name]
    start(learner, "python-errors")
    python_errors.write(learner, validate_all=code)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert message in r.stdout, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout, r.stdout
