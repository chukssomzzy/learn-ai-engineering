"""A safe settings loader: read a JSON settings file, and explain every problem clearly.

Each task in the lesson's "Your project" section adds to this file.
Replace each `raise NotImplementedError` with your own code.
Try your functions with:  python -i work/python-errors/solution.py
Check your work with:     uv run course check python-errors
"""

import json
from pathlib import Path

# The folder this file is in. It holds some settings files to try your functions on:
#   >>> load_settings(HERE / "settings.json")
#   >>> load_settings(HERE / "broken.json")
HERE = Path(__file__).parent

# The settings every settings file must have (Task 4).
REQUIRED = ["name", "port"]


# Task 1
def parse_port(text):
    """Turn text such as "8080" into the number 8080.

    If the text isn't a whole number, raise ValueError with this message:
        parse_port("abc") -> ValueError: port must be a number, got 'abc'
    Catch only ValueError: any other error must crash as usual.

    parse_port("8080") -> 8080
    parse_port(" 443 ") -> 443
    """
    raise NotImplementedError


# Task 2: write the SettingsError class here, above load_settings.


# Tasks 2 and 3
def load_settings(path):
    """Read the JSON settings file at `path` (a Path) and return what's in it, a dictionary.

    Task 2: if the file doesn't exist, raise SettingsError from the FileNotFoundError:
        SettingsError: can't find the settings file missing.json
    Task 3: if the file isn't valid JSON, raise SettingsError from the JSONDecodeError:
        SettingsError: broken.json is not valid JSON (line 3)

    load_settings(HERE / "settings.json") -> {"name": "Pet shop", "port": 8080, "debug": False}
    """
    raise NotImplementedError


# Task 4
def check_port(value):
    """Return the port as a number from 1 to 65535, or raise SettingsError.

    Text goes through parse_port() first; its ValueError becomes a SettingsError
    (from the ValueError), with the same message.

    check_port(8080) -> 8080
    check_port("8080") -> 8080
    check_port("abc") -> SettingsError: port must be a number, got 'abc'
    check_port(80.5) -> SettingsError: port must be a whole number, got 80.5
    check_port(True) -> SettingsError: port must be a whole number, got True
    check_port(70000) -> SettingsError: port must be between 1 and 65535, got 70000
    """
    raise NotImplementedError


# Task 4
def validate(settings):
    """Check a settings dictionary. Return a copy with the port as a number, or raise SettingsError.

    1. Every setting in REQUIRED must be there:  SettingsError: missing setting: port
    2. The name must be text:                    SettingsError: name must be text, got 42
    3. The port must pass check_port().

    validate({"name": "Pet shop", "port": "8080"}) -> {"name": "Pet shop", "port": 8080}
    """
    raise NotImplementedError


# Task 5
def load_with_defaults(path, defaults):
    """Load the settings file, fill in any missing settings from `defaults`, then validate.

    Values in the file win over the defaults. Don't change the defaults dictionary.
    A missing or broken file still raises SettingsError.

    load_with_defaults(HERE / "short.json", {"port": 8000, "debug": False})
      -> {"port": 8000, "debug": False, "name": "Pet shop"}
    """
    raise NotImplementedError


# Task 6 (optional)
def validate_all(settings):
    """Like validate(), but report EVERY problem at once instead of stopping at the first.

    Collect the messages in a list, in the same order validate() checks them, and raise
    one SettingsError with them joined by "; ". If there are no problems, return
    validate(settings).

    validate_all({"name": 42, "port": 0})
      -> SettingsError: name must be text, got 42; port must be between 1 and 65535, got 0
    """
    raise NotImplementedError
