"""Reference solution for python-errors: a safe settings loader built in 6 tasks.

Written the way the lesson teaches, so tests can swap in a single mistaken
function (or the SettingsError class) with `write(learner, name=code)`.
"""

from pathlib import Path

HEADER = '''
import json
from pathlib import Path

HERE = Path(__file__).parent
REQUIRED = ["name", "port"]
'''

FUNCTIONS = {
    "parse_port": '''
def parse_port(text):
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"port must be a number, got '{text}'")
''',
    "SettingsError": '''
class SettingsError(Exception):
    """A problem with a settings file."""
''',
    "load_settings": '''
def load_settings(path):
    try:
        text = path.read_text()
    except FileNotFoundError as err:
        raise SettingsError(f"can't find the settings file {path}") from err
    try:
        return json.loads(text)
    except json.JSONDecodeError as err:
        raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err
''',
    "check_port": '''
def check_port(value):
    if isinstance(value, str):
        try:
            value = parse_port(value)
        except ValueError as err:
            raise SettingsError(str(err)) from err
    if isinstance(value, bool) or not isinstance(value, int):
        raise SettingsError(f"port must be a whole number, got {value}")
    if value < 1 or value > 65535:
        raise SettingsError(f"port must be between 1 and 65535, got {value}")
    return value
''',
    "validate": '''
def validate(settings):
    for key in REQUIRED:
        if key not in settings:
            raise SettingsError(f"missing setting: {key}")
    name = settings["name"]
    if not isinstance(name, str):
        raise SettingsError(f"name must be text, got {name}")
    clean = dict(settings)
    clean["port"] = check_port(settings["port"])
    return clean
''',
    "load_with_defaults": '''
def load_with_defaults(path, defaults):
    settings = dict(defaults)
    loaded = load_settings(path)
    for key in loaded:
        settings[key] = loaded[key]
    return validate(settings)
''',
    "validate_all": '''
def validate_all(settings):
    problems = []
    for key in REQUIRED:
        if key not in settings:
            problems.append(f"missing setting: {key}")
    if "name" in settings and not isinstance(settings["name"], str):
        problems.append(f"name must be text, got {settings['name']}")
    if "port" in settings:
        try:
            check_port(settings["port"])
        except SettingsError as err:
            problems.append(str(err))
    if problems:
        raise SettingsError("; ".join(problems))
    return validate(settings)
''',
}

# What the optional task looks like before it's written (as in the starter).
STUBS = {
    "validate_all": '''
def validate_all(settings):
    """Like validate(), but report every problem at once."""
    raise NotImplementedError
''',
}

SOLUTION = HEADER + "".join(FUNCTIONS.values())


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some parts replaced."""
    parts = {**FUNCTIONS, **replace}
    (learner / "work/python-errors/solution.py").write_text(HEADER + "".join(parts.values()))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional one is still the starter stub."""
    write(learner, **STUBS)


def break_it(learner: Path) -> None:
    """A wrong solution: one required function prints its message instead of raising it."""
    write(learner, parse_port='''
def parse_port(text):
    try:
        return int(text)
    except ValueError:
        print(f"port must be a number, got '{text}'")
''')
