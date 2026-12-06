"""Shared helpers for this module's task checks (not a test file itself).

Most checks here expect the learner's function to RAISE, so they can't use
course.testing.call() (which reports any exception as a crash). `raises()` calls the
function itself and explains every way of not raising: printing, returning None,
returning the message, returning the error object.
"""

import ast
import contextlib
import inspect
import io
import json
import textwrap
from pathlib import Path

from course.testing import expect, fail, get_function, load_solution, slug

RAISING = "lesson.md#raising-an-error"
OWN_CLASS = "lesson.md#your-own-kind-of-error"
FROM_ERR = "lesson.md#keeping-the-original-error-from-err"
ONLY_EXPECTED = "lesson.md#catch-only-the-errors-you-expect"
TRY = "lesson.md#catching-an-error-try-and-except"
AS_ERR = "lesson.md#the-error-object-as-err"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
CATCH_OR_CRASH = "lesson.md#catch-it-or-let-it-crash"

GOOD = {"name": "Pet shop", "port": 8080, "debug": False}

# Crashes a beginner is likely to cause in this module: (error type, text in the error, why, link).
COMMON_CRASHES = [
    (TypeError, "exceptions must derive from BaseException",
     "raise needs an error object, made from an error class: raise ValueError(\"...\") or "
     "raise SettingsError(\"...\"). Raising plain text doesn't work, and a class only counts as "
     "an error if it's written class SettingsError(Exception):, with (Exception) in the brackets.",
     RAISING),
    (TypeError, "catching classes that do not inherit from BaseException",
     "Something after an except isn't an error class. Name an error class there: "
     "except ValueError:, except FileNotFoundError as err:, except json.JSONDecodeError as err:.",
     TRY),
    (NameError, "name 'JSONDecodeError' is not defined",
     "JSONDecodeError lives in the json module, so write its full name: "
     "except json.JSONDecodeError as err:",
     AS_ERR),
    (NameError, "name 'SettingsError' is not defined",
     "Your code raises SettingsError, but there's no class with that name in your file yet. "
     "Write it above load_settings(): class SettingsError(Exception): with a docstring under it.",
     OWN_CLASS),
    (NameError, "name 'err' is not defined",
     "err only exists if the except line names it: except FileNotFoundError as err:",
     AS_ERR),
    (AttributeError, "'str' object has no attribute 'read_text'",
     "path should be a Path, and the checks always give it one. If you made it text with "
     "str(path) or an f-string, use path itself: path.read_text().",
     "lesson.md#try-your-function"),
    (AttributeError, "object has no attribute 'read'",
     "json.load() wants an open file, not a path. Read the text first and use json.loads(): "
     "json.loads(path.read_text()).",
     "lesson.md#functions"),
]


def solution():
    """Load solution.py fresh. Fetch everything a check needs from this ONE module, because
    each load makes a new SettingsError class."""
    return load_solution("solution.py")


def shown(args):
    """Arguments the way the learner would type them: Path('x.json'), not PosixPath('x.json')."""
    return ", ".join(f"Path({str(a)!r})" if isinstance(a, Path) else repr(a) for a in args)


def source(func):
    """The learner's code for a function, or "" if it can't be read."""
    try:
        return inspect.getsource(func)
    except (OSError, TypeError):
        return ""


def has_except(func, error_name):
    """Whether func's code has an `except` naming error_name (alone, as json.X, or in a tuple).

    Reads the code itself, not its text: the starter docstrings mention FileNotFoundError and
    JSONDecodeError long before the learner writes an except for them.
    """
    try:
        tree = ast.parse(textwrap.dedent(source(func)))
    except SyntaxError:
        return False
    for handler in ast.walk(tree):
        if isinstance(handler, ast.ExceptHandler) and handler.type is not None:
            for node in ast.walk(handler.type):
                if (isinstance(node, ast.Name) and node.id == error_name
                        or isinstance(node, ast.Attribute) and node.attr == error_name):
                    return True
    return False


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def settings_error(module):
    """The learner's SettingsError class, with a clear message if it's missing or not an error."""
    cls = getattr(module, "SettingsError", None)
    if cls is None:
        text = Path(module.__file__).read_text() if getattr(module, "__file__", None) else ""
        if "class SettingsError" in text:
            fail("Your file has `class SettingsError` but it's indented, so Python treats it as "
                 "part of the code above it. Move `class SettingsError(Exception):` to the very "
                 "left edge of the line.", see=OWN_CLASS)
        fail("I can't find SettingsError in your file. Task 2 starts by writing it, above "
             "load_settings():\n\nclass SettingsError(Exception):\n"
             "    \"\"\"A problem with a settings file.\"\"\"", see=OWN_CLASS)
    if not isinstance(cls, type):
        fail(f"SettingsError should be a class, but in your file it's {cls!r}. Write it as "
             "class SettingsError(Exception):", see=OWN_CLASS)
    if not issubclass(cls, Exception):
        fail("SettingsError is a class, but not an error class, so Python can't raise it. Put "
             "Exception in the brackets: class SettingsError(Exception):", see=OWN_CLASS)
    if cls.__name__ != "SettingsError":
        fail(f"SettingsError is just another name for {cls.__name__}. Write your own class: "
             "class SettingsError(Exception):", see=OWN_CLASS)
    return cls


def not_written(name, exc):
    where = raised_in(exc)
    if where and where != name:
        fail(f"{name}() uses {where}(), which isn't written yet. Write {where}() first: "
             "replace its `raise NotImplementedError` line with your code.", see=PROJECT)
    fail(f"{name}() isn't written yet. Replace the `raise NotImplementedError` line with your code.",
         see=PROJECT)


def explain_crash(what, exc, crashes=()):
    """Fail with the best explanation of an unexpected error."""
    for kind, needle, why, see in [*crashes, *COMMON_CRASHES]:
        if isinstance(exc, kind) and needle in str(exc):
            fail(f"{what} crashed with {type(exc).__name__}: {exc}\n{why}", see=see)
    fail(f"{what} crashed with {type(exc).__name__}: {exc}\n"
         f"Try the same call yourself with `python -i work/{slug()}/solution.py` to see the "
         "full error, and read it from the bottom up.", see=READING)


def returns(func, *args, crashes=(), label=None):
    """Call func(*args), which should return normally, explaining any error it raises."""
    name = getattr(func, "__name__", "function")
    what = label or f"{name}({shown(args)})"
    try:
        return func(*args)
    except NotImplementedError as exc:
        not_written(name, exc)
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained below
        explain_crash(what, exc, crashes)


def raises(func, *args, should, see, label=None, hint=""):
    """Call func(*args), which should raise. Return the error it raised (of any type).

    If it doesn't raise, explain what it did instead. `should` describes what it should raise,
    e.g. "raise ValueError" or "raise SettingsError".
    """
    name = getattr(func, "__name__", "function")
    what = label or f"{name}({shown(args)})"
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            got = func(*args)
    except NotImplementedError as exc:
        not_written(name, exc)
    except Exception as exc:  # noqa: BLE001 - the caller checks the kind and the message
        for kind, needle, why, link in COMMON_CRASHES:
            if isinstance(exc, kind) and needle in str(exc):
                fail(f"{what} crashed with {type(exc).__name__}: {exc}\n{why}", see=link)
        return exc
    printed = out.getvalue().strip()
    if isinstance(got, BaseException):
        fail(f"{what} gave back the error {type(got).__name__}({str(got)!r}) instead of raising "
             f"it. Write raise, not return: {should}(...). Returning an error just hands it back "
             "like any other value, and the program carries on as if nothing went wrong.", see=see)
    if printed:
        fail(f"{what} printed {printed!r} and then carried on, giving back {got!r}. It should "
             f"{should}(...) instead. print() only shows text on the screen: the code that called "
             "the function never finds out something went wrong.", see=see)
    if got is None:
        fail(f"{what} gave back None instead of raising an error. It should {should}(...) with "
             "a message that says what's wrong. Returning None hides the problem: the code that "
             "called it carries on with None and crashes later, somewhere harder to find.",
             see=see)
    if isinstance(got, str) and " " in got:
        fail(f"{what} gave back the text {got!r} instead of raising an error. Put the message in "
             f"an error and raise it: {should}(\"...\"). Returned text looks like any other "
             "value, so the caller can't tell it's a problem.", see=see)
    fail(f"{what} gave back {got!r}, but it should {should}(...): that value isn't allowed. "
         + hint, see=see)


def expect_message(what, exc, must_contain, example, see):
    """The error's message must mention every piece in must_contain."""
    message = str(exc)
    expect(message != "",
           f"{what} raised {type(exc).__name__} with no message. Put the message in the "
           f"brackets, like {example}: someone reading it should know what to fix.", see=see)
    expect("{" not in message,
           f"{what} raised {type(exc).__name__}: {message}\nThe curly brackets are still in "
           "the message, so the values weren't filled in. Put an f right before the opening "
           "quote: f\"...\".", see=see)
    missing = [str(piece) for piece in must_contain if str(piece) not in message]
    expect(not missing,
           f"{what} raised {type(exc).__name__}: {message}\nThe message should mention "
           f"{' and '.join(repr(m) for m in missing)}, like {example}.", see=see)


def expect_cause(what, exc, kind, kind_name, see=FROM_ERR):
    """exc must be raised `from err`, where err is the original `kind` error."""
    if isinstance(exc.__cause__, kind):
        return
    original = exc.__context__
    if exc.__suppress_context__ and exc.__cause__ is None:
        fail(f"{what} raised {type(exc).__name__}: {exc}\nThat's the right error, but "
             "`from None` throws away the original error. Keep it: name it with "
             f"except {kind_name} as err: and end the raise line with from err.", see=see)
    if isinstance(original, kind):
        fail(f"{what} raised {type(exc).__name__}: {exc}\nThat's the right error, but it doesn't "
             f"say what caused it. Name the original error with except {kind_name} as err: and "
             "end the raise line with from err. Then the traceback shows both errors, linked by "
             "\"The above exception was the direct cause\".", see=see)
    fail(f"{what} raised {type(exc).__name__}: {exc}\nThat's the right error, but it should come "
         f"from the original {kind_name}: don't check first, try the risky line, catch the error "
         f"with except {kind_name} as err:, and raise yours from err. That way the original error "
         "is kept, attached to yours.", see=see)


def write_json(name, data):
    """Write a settings file in the current folder (a fresh temporary one) and return its Path."""
    path = Path(name)
    path.write_text(json.dumps(data, indent=2) + "\n")
    return path


def earlier_tasks_done(module, needed):
    """Make sure the functions this task builds on work, and point back at their task if not."""
    for name, task, args, expected, see in needed:
        func = get_function(module, name)
        try:
            got = func(*args)
        except NotImplementedError:
            fail(f"This uses {name}() from {task}, which isn't written yet. "
                 f"Finish {task} first.", see=see)
        except Exception:  # noqa: BLE001 - that task's own check explains the crash
            got = None
        if got != expected:
            fail(f"This uses {name}() from {task}, which isn't working yet: "
                 f"{name}({shown(args)}) should return {expected!r}. Get {task} passing first.",
                 see=see)


def planted(name):
    """A stand-in for one of the learner's functions, with a bug in it: it raises
    ZeroDivisionError, an error no settings check should ever catch. `buggy.calls` counts
    how many times it ran, to tell "caught the bug" apart from "never called it"."""
    def buggy(*args):
        buggy.calls += 1
        return 1 / 0
    buggy.__name__ = name
    buggy.calls = 0
    return buggy


NARROW_EXCEPT = ("Your except catches every kind of error: name only the error you expect, like "
                 "except ValueError as err: (not except: or except Exception:), and let anything "
                 "else crash.")


def no_except_needed(name, helpers):
    """The fix for a function the lesson says should catch nothing at all.
    `helpers` is what already raises SettingsError, e.g. "check_port() already raises"."""
    return (f"{name}() doesn't need a try/except at all: {helpers} SettingsError for a settings "
            "problem. Take the try/except out and let errors go up to the code that called "
            f"{name}().")


def lets_bug_through(module, func, args, swapped, task, see=ONLY_EXPECTED, fix=NARROW_EXCEPT):
    """With `swapped` replaced by a buggy stand-in, func(*args) must crash with the bug.

    `fix` says what to change if the bug gets hidden: narrow the except where catching is
    right (check_port), or remove it where the lesson says to catch nothing.
    """
    name = func.__name__
    what = f"{name}({shown(args)})"
    buggy = planted(swapped)
    setattr(module, swapped, buggy)
    intro = (f"To check that your {name}() doesn't hide real bugs, I swapped your {swapped}() for "
             "one with a bug in it (it divides by zero).")
    try:
        got = func(*args)
    except NotImplementedError as exc:
        not_written(name, exc)
    except ZeroDivisionError:
        return
    except Exception as exc:  # noqa: BLE001 - explained below
        if buggy.calls:
            fail(f"{intro} {what} turned that bug into {type(exc).__name__}: {exc}\n"
                 "So a real bug would be reported as a problem with the settings, and nobody "
                 f"would look for it in the code. {fix}", see=see)
        explain_crash(what, exc)
    else:
        if buggy.calls:
            fail(f"{intro} {what} carried on anyway and gave back {got!r}, so the bug was "
                 f"hidden. {fix}", see=see)
    expect(buggy.calls,
           f"{what} doesn't use your {swapped}() function. Call {swapped}() from {task} instead "
           "of repeating its work, so each rule is written once.", see=see)
