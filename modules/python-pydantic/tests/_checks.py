"""Shared helpers for this module's task checks (not a test file itself).

Every check loads solution.py ONCE (`solution()`) and fetches Order and the functions from that
one load: models from two loads are different classes, and their objects never compare equal.
"""

import ast
import contextlib
import dataclasses
import inspect
import io
import json
import re
import shutil
import textwrap
import typing
import warnings
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel, ValidationError

from course.testing import FriendlyFailure, fail, load_solution, module_dir, slug

MESSY = "lesson.md#messy-data-from-outside"
HINTS = "lesson.md#type-hints"
CONTAINERS = "lesson.md#hints-for-lists-dictionaries-and-tuples"
NONE = "lesson.md#values-that-may-be-missing-none"
HINTS_DONT = "lesson.md#what-hints-dont-do"
FIRST_MODEL = "lesson.md#your-first-model"
CONVERTS = "lesson.md#pydantic-converts-what-it-safely-can"
DEFAULTS = "lesson.md#defaults-and-optional-fields"
RULES = "lesson.md#rules-with-field"
VALIDATION_ERROR = "lesson.md#validationerror"
READING_VE = "lesson.md#reading-a-validationerror"
FROM_JSON = "lesson.md#from-dictionaries-and-json-text"
DUMP = "lesson.md#back-to-plain-data-model_dump"
BOUNDARY = "lesson.md#validate-at-the-boundary"
JSON_LINES = "lesson.md#json-lines"
KEEP_GOING = "lesson.md#one-bad-line-shouldnt-stop-the-rest"
VALIDATORS = "lesson.md#rules-of-your-own-validators"
OLD = "lesson.md#old-pydantic-code"
READING = "lesson.md#reading-an-error"
TRY = "lesson.md#try-your-function"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-describe-one-order"
TASK2 = "lesson.md#task-2-reject-bad-orders-with-readable-reasons"
TASK3 = "lesson.md#task-3-check-the-whole-export"
TASK4 = "lesson.md#task-4-save-the-clean-orders"
TASK5 = "lesson.md#task-5-rules-types-cant-express"

FIELDS = ["order_id", "email", "item", "quantity", "ordered_on", "shipped_on"]
FIELD_LINES = ("order_id: int\n    email: str\n    item: str\n    quantity: int\n    ordered_on: date\n"
               "    shipped_on: date | None = None")
FUNCTION_TASKS = {"reasons": ("Task 2", TASK2), "load_orders": ("Task 3", TASK3),
                  "clean_export": ("Task 4", TASK4)}
IMPORTS = ("from datetime import date\nfrom pathlib import Path\n\nfrom pydantic import BaseModel, "
           "Field, ValidationError, field_validator, model_validator")

EMAIL_RULE = "email must look like name@example.com"
DATES_RULE = "shipped_on can't be before ordered_on"

# ---------------------------------------------------------------- loading the learner's file


def old_api_warnings(caught):
    """The Pydantic 1 names (deprecated in Pydantic 2) that the learner's code used."""
    found = []
    for w in caught:
        if issubclass(w.category, DeprecationWarning) and "Pydantic V2" in str(w.message) \
                or "V1 style" in str(w.message):
            text = str(w.message).split(" Deprecated in Pydantic V2")[0].split(", see the")[0]
            if text not in found:
                found.append(text)
    return found


def old_api_message(what, found):
    return (f"{what} uses an old Pydantic 1 name. Pydantic says: {found[0]}\n"
            "Old code and old tutorials are full of these names. They still work for now, but "
            "they'll be removed: write the Pydantic 2 name instead (the table in the lesson has "
            "them all).")


def explain_load_failure(text):
    """load_solution() failed while loading: explain the Pydantic-specific reasons."""
    first = text.splitlines()[0].split(": ", 1)[-1]
    head = f"Your file crashed while loading: {first}\n"
    if "email-validator is not installed" in text:
        fail(head + "EmailStr needs an extra package that isn't installed in this course. Write "
             "email: str instead. (Task 5 adds a check of your own for what an email looks "
             "like.)", see=TASK5)
    m = re.search(r"Field '(\w+)' requires a type annotation", text) or \
        re.search(r"non-annotated attribute was detected: `(\w+) =", text)
    if m:
        fail(head + f"Every field of a model needs a type hint, or Pydantic doesn't know what it "
             f"should hold. Write it with a colon and the type, like {m.group(1)}: int = "
             "Field(gt=0).", see=FIRST_MODEL)
    if "follows default argument" in text:
        fail(head + "That rule comes from @dataclass: a dataclass only stores what it's given, and "
             "never checks or converts anything. Make Order a Pydantic model instead: delete the "
             "@dataclass line and write class Order(BaseModel):", see=FIRST_MODEL)
    if "Decorators defined with incorrect fields" in text:
        fail(head + "@field_validator(...) names a field that Order doesn't have. Check the "
             "spelling in the quotes: @field_validator(\"email\")", see=VALIDATORS)
    if "decorator cannot be used without arguments" in text:
        fail(head + "Say which field the validator checks, in quotes: @field_validator(\"email\")",
             see=VALIDATORS)
    if "model_validator() takes 0 positional arguments" in text:
        fail(head + "Write the decorator with its mode: @model_validator(mode=\"after\")",
             see=VALIDATORS)
    if "name 'Order' is not defined" in text:
        fail(head + "Your file has no Order class any more, but the code below it uses one. Put "
             "it back where the `# Task 1` comment is: class Order(BaseModel):", see=TASK1)
    m = re.search(r"name '(BaseModel|Field|ValidationError|field_validator|model_validator|date|"
                  r"Path|datetime)' is not defined", text)
    if m:
        fail(head + "Keep the imports at the top of the file exactly as they were:\n\n" + IMPORTS,
             see=FIRST_MODEL)
    if "No module named 'pydantic'" in text:
        fail(head + "Pydantic isn't installed where your Python looks for it. In the terminal, in "
             "the course folder, run uv sync, then check again with uv run course check.",
             see=FIRST_MODEL)


def solution():
    """Load solution.py fresh, explaining the crashes that happen while a model is being made.

    Pydantic 1 names used while loading (like @validator) are kept in module._old_api: the
    checks of the task that uses them report them.
    """
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            module = load_solution("solution.py")
        except FriendlyFailure as failure:
            explain_load_failure(failure.friendly)
            raise
    module._old_api = old_api_warnings(caught)
    return module


def module_source(module):
    path = getattr(module, "__file__", None)
    return Path(path).read_text() if path else ""


def order_model(module):
    """The learner's Order model, with a clear message if it isn't one yet."""
    cls = getattr(module, "Order", None)
    if cls is None:
        if re.search(r"^[ \t]+class Order\b", module_source(module), re.MULTILINE):
            fail("Your file has `class Order` but it's indented, so Python treats it as part of "
                 "the code above it. Move `class Order(BaseModel):` to the very left edge of the "
                 "line.", see=FIRST_MODEL)
        fail("I can't find a class called Order in your file. Task 1 asks you to write it, where "
             "the `# Task 1` comment is: class Order(BaseModel):", see=TASK1)
    if not isinstance(cls, type):
        fail(f"Order should be a class, but in your file it's {cls!r}. Write it with "
             "class Order(BaseModel):", see=FIRST_MODEL)
    if not issubclass(cls, BaseModel):
        if dataclasses.is_dataclass(cls):
            fail("Order is a dataclass. A dataclass only stores what it's given: it never checks "
                 "or converts anything. Make it a Pydantic model instead: delete the @dataclass "
                 "line and write class Order(BaseModel):", see=FIRST_MODEL)
        fail("Order must be a Pydantic model, so it can check what it's given. Put BaseModel in "
             "the brackets: class Order(BaseModel):", see=FIRST_MODEL)
    if "__init__" in vars(cls):
        fail("Your Order has its own __init__. Delete it: BaseModel writes __init__ for you, and "
             "it's the part that does the checking.", see=FIRST_MODEL)
    if not cls.model_fields:
        fail("Order has no fields yet. Task 1 asks you to list them under class Order(BaseModel):, "
             "indented by 4 spaces, one per line, each with its type:\n\n    " + FIELD_LINES,
             see=TASK1)
    for field in ("ordered_on", "shipped_on"):
        info = cls.model_fields.get(field)
        kinds = [info.annotation, *typing.get_args(info.annotation)] if info else []
        if any(isinstance(k, type) and issubclass(k, datetime) for k in kinds):
            fail(f"Order's {field} is a datetime: a date AND a time. The export only has days, so "
                 f"use date, not datetime: {field}: " + ("date | None = None" if field == "shipped_on"
                                                         else "date"), see=CONVERTS)
    return cls


def get_function(module, name):
    func = getattr(module, name, None)
    task, see = FUNCTION_TASKS[name]
    if func is None:
        if re.search(rf"^[ \t]+def {name}\(", module_source(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it (maybe the Order class). Move `def {name}(` to the very left "
                 "edge of the line.", see=PROJECT)
        fail(f"I can't find a function called {name} in your file. {task} asks you to write it. "
             f"Check the spelling of the `def {name}(` line.", see=see)
    return func


# ---------------------------------------------------------------- showing values


def shown(value):
    """A value the way the learner would type it."""
    if isinstance(value, datetime):
        return repr(value)
    if isinstance(value, date):
        return f"date({value.year}, {value.month}, {value.day})"
    if isinstance(value, Path):
        return f"Path('{value.name}')"
    return repr(value)


def hint_name(hint):
    """A type hint written the way the learner writes it: list[Order], not list[learner_x.Order]."""
    if hint is None:
        return "(none)"
    if isinstance(hint, type) and not typing.get_args(hint):
        return hint.__name__
    text = repr(hint)
    text = re.sub(r"[\w.<>]*\.(\w+)", r"\1", text)
    return text.replace("NoneType", "None")


def same_hint(got, wanted):
    def norm(hint):
        origin = typing.get_origin(hint)
        if origin is None:
            return hint
        return (origin, tuple(norm(a) for a in typing.get_args(hint)))
    return norm(got) == norm(wanted)


def expect_hints(func, wanted, returns, def_line, see):
    """func's type hints must be exactly `wanted` (parameter -> type) and `returns`.

    Hints are matched to parameters by position, not name: a learner may rename `error` to `err`.
    """
    name = func.__name__
    try:
        hints = typing.get_type_hints(func)
    except Exception:  # noqa: BLE001 - a hint that names something missing
        hints = dict(getattr(func, "__annotations__", {}))
    if not hints:
        fail(f"{name}() has no type hints yet. Add them to its def line, so a reader (and your "
             f"editor) knows what goes in and what comes out:\n\n{def_line}", see=see)
    # Match by position, so a renamed parameter (err for error) still counts.
    try:
        names = list(inspect.signature(func).parameters)
    except (TypeError, ValueError):
        names = []
    if len(names) < len(wanted):
        fail(f"{name}() takes {len(names)} parameter{'' if len(names) == 1 else 's'}, but it should "
             f"take {len(wanted)}. Write the def line like this:\n\n{def_line}", see=see)
    for param, (_, hint) in zip(names, wanted.items()):
        got = hints.get(param)
        if got is None:
            fail(f"{name}()'s parameter {param} has no type hint. Write the def line like this:\n\n"
                 f"{def_line}", see=see)
        if not same_hint(got, hint):
            fail(f"The hint on {name}()'s parameter {param} is {hint_name(got)}, but it should be "
                 f"{hint_name(hint)}. Write the def line like this:\n\n{def_line}", see=see)
    got = hints.get("return")
    if got is None:
        fail(f"{name}() has no hint for what it gives back. Put it after the brackets, before the "
             f"colon, with an arrow ->:\n\n{def_line}", see=see)
    if not same_hint(got, returns):
        fail(f"{name}() says it gives back {hint_name(got)}, but it gives back "
             f"{hint_name(returns)}. Write the def line like this:\n\n{def_line}", see=CONTAINERS)


# ---------------------------------------------------------------- calling the learner's code


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        filename = tb.tb_frame.f_code.co_filename
        if "site-packages" not in filename and "/pydantic/" not in filename:
            name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def not_written(what, exc):
    where = raised_in(exc) or ""
    if where in FUNCTION_TASKS and f"{where}(" not in what:
        task, see = FUNCTION_TASKS[where]
        fail(f"{what} uses {where}(), which isn't written yet. Write {where}() first ({task}): "
             "replace its `raise NotImplementedError` line with your code.", see=see)
    task, see = FUNCTION_TASKS.get(where, ("", PROJECT))
    fail(f"{where or what}() isn't written yet. Replace the `raise NotImplementedError` line with "
         "your code.", see=see)


def explain_crash(what, exc):
    """Fail with the best explanation of an unexpected error."""
    message = str(exc)
    head = f"{what} crashed with {type(exc).__name__}: {message}\n"
    where = raised_in(exc) or ""

    if isinstance(exc, TypeError):
        if "not supported between instances of 'NoneType' and" in message or \
                "and 'NoneType'" in message:
            fail(head + "shipped_on can be None (the order hasn't shipped yet), and None can't be "
                 "compared with a date. Check it first: if self.shipped_on is not None and "
                 "self.shipped_on < self.ordered_on:", see=VALIDATORS)
        if "BaseModel.__init__() takes 1 positional argument" in message:
            fail(head + "A model takes its values by name only, like Order(order_id=1001, ...), "
                 "never in order. To check a dictionary, use Order.model_validate(data); to check "
                 "a line of JSON text, use Order.model_validate_json(line).", see=FROM_JSON)
        if "argument after ** must be a mapping" in message:
            fail(head + "That line is still JSON text, not a dictionary. Let Pydantic read and "
                 "check it in one step: Order.model_validate_json(line)", see=FROM_JSON)
        if "'method' object is not iterable" in message or \
                "'builtin_function_or_method' object is not iterable" in message:
            fail(head + "errors is a method: call it, with brackets: error.errors()",
                 see=READING_VE)
        if "can't compare datetime.datetime to datetime.date" in message or \
                ("not supported between instances of" in message and "datetime.date" in message
                 and "datetime.datetime" in message):
            fail(head + "One of the dates is a datetime (a date AND a time), so it can't be "
                 "compared with the other. The export only has days: use date, not datetime, "
                 "for both ordered_on and shipped_on.", see=CONVERTS)
        if "is not JSON serializable" in message:
            fail(head + "json.dumps() doesn't know what to do with a date (model_dump() keeps "
                 "dates as date objects). Let Pydantic write the JSON: order.model_dump_json() "
                 "turns the dates into text for you.", see=DUMP)
        if "string indices must be integers" in message:
            fail(head + "Each problem in error.errors() is a dictionary: get its parts by key, "
                 "like problem[\"loc\"] and problem[\"msg\"].", see=READING_VE)
        if where.startswith("check_") or "validator" in where:
            fail(head + "Inside a validator, raise ValueError for a value you refuse. Pydantic turns "
                 "ValueError into a ValidationError; a TypeError, or an error class of your own, "
                 "crashes the program instead.", see=VALIDATORS)

    if isinstance(exc, json.JSONDecodeError):
        fail(head + "json.loads() crashed on a line that isn't valid JSON. Let Pydantic read the "
             "line instead: Order.model_validate_json(line) reads and checks it in one step, so "
             "broken JSON becomes a ValidationError like any other problem.", see=FROM_JSON)

    if isinstance(exc, KeyError) and str(exc).strip("'") in ("message", "field", "location", "error"):
        fail(head + "Each problem has the keys type, loc, msg and input: the message is "
             "problem[\"msg\"] and the field is problem[\"loc\"].", see=READING_VE)

    if isinstance(exc, AttributeError):
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", message)
        owner, attr = (m.group(1), m.group(2)) if m else ("", "")
        if owner == "dict" and attr in ("loc", "msg", "type", "input"):
            fail(head + f"Each problem is a dictionary, so use square brackets: "
                 f"problem[\"{attr}\"], not problem.{attr}.", see=READING_VE)
        if owner in ("PosixPath", "WindowsPath", "Path"):
            fail(head + "path is a Path, not the text in the file. Read the text first: "
                 "path.read_text(encoding=\"utf-8\").splitlines() gives you its lines.",
                 see=JSON_LINES)
        if owner == "JSONDecodeError":
            fail(head + "That's the error from json.loads(), not a ValidationError, so it has no "
                 ".errors(). " + JSON_LOADS_ADVICE, see=FROM_JSON)
        if owner == "dict" and attr.startswith("model_"):
            fail(head + "That's a plain dictionary, not an Order. load_orders() should give back "
                 "the Order objects that model_validate_json() made.", see=TASK3)
        if owner == "str" and attr.startswith("model_"):
            fail(head + "That's text, not an Order. load_orders() should give back the Order "
                 "objects that model_validate_json() made.", see=TASK3)
        if owner == "NoneType":
            fail(head + "Something was None where a value was expected. A function that should "
                 "give something back is missing its `return`, or printed it instead.",
                 see=PROJECT)

    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        if name in FUNCTION_TASKS:
            fail(head + f"There's no function called {name} in your file. Check the spelling of "
                 f"its def line.", see=FUNCTION_TASKS[name][1])
        if name in ("ValidationError", "BaseModel", "Field", "date", "Path", "json"):
            fail(head + f"{name} isn't imported. Keep the imports at the top of the file exactly as "
                 "they were (add import json too if you use it):\n\n" + IMPORTS, see=FIRST_MODEL)

    if isinstance(exc, FileNotFoundError):
        fail(head + "Open the file you were given: use the path that was passed in, not a name "
             "of your own.", see=JSON_LINES)

    fail(head + f"Try the same call yourself with `uv run python -i work/{slug()}/solution.py` "
         "to see the full error, and read it from the bottom up.", see=READING)


@contextlib.contextmanager
def watching(what):
    """Run learner code, capturing its printing and explaining Pydantic 1 names it calls."""
    out = io.StringIO()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with contextlib.redirect_stdout(out):
            yield out
    found = old_api_warnings(caught)
    if found:
        fail(old_api_message(what, found), see=OLD)


def run(what, func, *args, escaped_validation_error=None):
    """Call func(*args), which should return normally. Returns (result, printed text).

    `escaped_validation_error(exc)` explains a ValidationError that got out (a bad line that
    stopped the whole function).
    """
    try:
        with watching(what) as out:
            got = func(*args)
    except NotImplementedError as exc:
        not_written(what, exc)
    except FriendlyFailure:
        raise
    except ValidationError as exc:
        if escaped_validation_error:
            escaped_validation_error(exc)
        explain_crash(what, exc)
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained below
        explain_crash(what, exc)
    return got, out.getvalue().strip()


def validate(Order, data, *, as_json=False):
    """Order.model_validate(data) (or _json). Returns (order, None) or (None, ValidationError)."""
    method = "model_validate_json" if as_json else "model_validate"
    what = f"Order.{method}({shown(data)})"
    try:
        with watching(what):
            got = getattr(Order, method)(data)
    except ValidationError as err:
        return None, err
    except FriendlyFailure:
        raise
    except NotImplementedError as exc:
        not_written(what, exc)
    except Exception as exc:  # noqa: BLE001 - explained below
        explain_crash(what, exc)
    for field in FIELDS[:-1]:
        if getattr(got, field, "") is None:
            fail(f"{what} gave {field}=None. A field validator must end by giving back the value "
                 "to keep: return value", see=VALIDATORS)
    if got is None:
        fail(f"{what} gave back None instead of an Order. Your model validator is missing its "
             "last line: return self. (A model validator in mode=\"after\" must give back the "
             "order it checked.)", see=VALIDATORS)
    return got, None


def problems(err):
    """(field, msg) for each problem in a ValidationError, the field "" for a whole-record one."""
    return [(".".join(str(p) for p in e["loc"]), e["msg"]) for e in err.errors()]


def reasons_of(err):
    """What reasons(err) should give back for this error."""
    return [f"{where}: {msg}" if where else msg for where, msg in problems(err)]


def listed(lines, indent="  "):
    return "\n".join(f"{indent}{line!r}" for line in lines) if lines else f"{indent}(nothing)"


# ---------------------------------------------------------------- reading the learner's code


def function_source(func):
    try:
        return textwrap.dedent(inspect.getsource(func))
    except (OSError, TypeError):
        return ""


def uses_json_loads(func):
    """True when func's code calls json.loads(...) (or loads(...)) itself."""
    try:
        tree = ast.parse(function_source(func))
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            if (isinstance(f, ast.Attribute) and f.attr == "loads") or \
                    (isinstance(f, ast.Name) and f.id == "loads"):
                return True
    return False


JSON_LOADS_ADVICE = (
    "Let Pydantic read each line instead of json.loads: Order.model_validate_json(line) reads "
    "the JSON and checks it in one step. Broken JSON then becomes a ValidationError with the "
    "message the lesson shows, like every other problem, so one `except ValidationError` "
    "covers the lot.")


def broad_except(func):
    """The first too-broad `except` in func: (line, what it catches), or None."""
    try:
        tree = ast.parse(function_source(func))
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            names = []
            kinds = node.type.elts if isinstance(node.type, ast.Tuple) else [node.type]
            for kind in kinds:
                if kind is None:
                    names.append(None)
                elif isinstance(kind, ast.Name):
                    names.append(kind.id)
                elif isinstance(kind, ast.Attribute):
                    names.append(kind.attr)
            for name in names:
                if name is None:
                    return "except:"
                if name in ("Exception", "BaseException", "ValueError"):
                    return f"except {name}"
    return None


def expect_narrow_except(func, see):
    caught = broad_except(func)
    if caught is None:
        return
    name = func.__name__
    if caught == "except ValueError":
        fail(f"{name}() has `except ValueError`. A ValidationError is a kind of ValueError, so "
             "it works, but it also hides every OTHER ValueError, including ones that are bugs "
             "in your own code. Catch exactly the error you expect: except ValidationError as "
             "err:", see=KEEP_GOING)
    fail(f"{name}() has `{caught}`, which catches every kind of error: a typo in your own code "
         "would be hidden and reported as a bad line. Catch only the error a bad line causes: "
         "except ValidationError as err:", see=KEEP_GOING)


# ---------------------------------------------------------------- test data

GOOD = {"order_id": 1001, "email": "ada@example.com", "item": "Dune", "quantity": 1,
        "ordered_on": "2026-03-01", "shipped_on": "2026-03-02"}
GOOD_TEXT = {"order_id": "1002", "email": "grace@example.com", "item": "Emma", "quantity": "2",
             "ordered_on": "2026-03-01"}


def line(data):
    return json.dumps(data)


# A small export, built for the checks. Every rule here is one Tasks 1 and 2 already have, so
# the report is the same whether or not Task 5's extra rules are written.
MIXED = [
    line({"order_id": 2001, "email": "ada@example.com", "item": "Dune", "quantity": -1,
          "ordered_on": "2026-04-01"}),
    line({"order_id": "2002", "email": "grace@example.com", "item": "Emma", "quantity": "3",
          "ordered_on": "2026-04-01", "shipped_on": "2026-04-02"}),
    "",
    line({"order_id": 2003, "email": "linus@example.com", "item": "", "quantity": 1,
          "ordered_on": "1 April"}),
    '{"order_id": 2004, "email": "alan@example.com", "item": "Dune"',
    line({"order_id": 2005, "email": "hedy@example.com", "item": "Persuasion", "quantity": 2,
          "ordered_on": "2026-04-03", "shipped_on": None}),
    "   ",
    line({"order_id": 2006, "item": "Emma", "quantity": "two", "ordered_on": "2026-04-04"}),
    line({"order_id": 2007, "email": "tim@example.com", "item": "The Hobbit", "quantity": 1,
          "ordered_on": "2026-04-05"}),
]
CLEAN = [MIXED[1], MIXED[5], MIXED[8]]


def normal(report):
    """A report with the column numbers inside "Invalid JSON" messages blanked out.

    They depend on whether a line still has its newline (reading with `for line in f` keeps it),
    which doesn't matter here.
    """
    if not isinstance(report, list):
        return report
    return [re.sub(r"at line \d+ column \d+", "at line ... column ...", r) if isinstance(r, str)
            else r for r in report]


def write_lines(path, lines, end="\n"):
    path.write_text("\n".join(lines) + end, encoding="utf-8")
    return path


def expected_load(Order, lines, *, start=1, count_blank=True, skip_blank=True):
    """(orders, report) for these lines, made with the learner's Order and the lesson's format.

    The keyword arguments make the usual wrong versions, to recognise them.
    """
    orders, report = [], []
    number = start - 1
    for text in lines:
        blank = text.strip() == ""
        if count_blank or not blank:
            number += 1
        if blank and skip_blank:
            continue
        order, err = validate(Order, text, as_json=True)
        if err is None:
            orders.append(order)
        else:
            report.extend(f"line {number}: {reason}" for reason in reasons_of(err))
    return orders, report


def pristine_export(tmp_path):
    """A fresh copy of the partner export from the course's starter folder."""
    return Path(shutil.copy(module_dir() / "starter" / "orders.jsonl", tmp_path / "orders.jsonl"))


def working_reasons(module, Order):
    """reasons() from Task 2, checked on one error, for the tasks that build on it."""
    func = get_function(module, "reasons")
    _, err = validate(Order, {**GOOD, "quantity": -2})
    if err is None:
        fail("This task needs Task 2 done first: Order still accepts quantity -2.", see=TASK2)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            got = func(err)
    except NotImplementedError:
        fail("This task uses reasons() from Task 2, which isn't written yet. Finish Task 2 first.",
             see=TASK2)
    except Exception:  # noqa: BLE001 - Task 2's own checks explain it
        got = None
    if got != reasons_of(err):
        fail("This task uses reasons() from Task 2, which isn't working yet. Get Task 2 passing "
             "first.", see=TASK2)
    return func


def working_load_orders(module, Order, tmp_path):
    """load_orders() from Task 3, checked on a small file, for Task 4."""
    working_reasons(module, Order)
    func = get_function(module, "load_orders")
    path = write_lines(tmp_path / "check.jsonl", MIXED)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            got = func(path)
    except NotImplementedError:
        fail("This task uses load_orders() from Task 3, which isn't written yet. Finish Task 3 "
             "first.", see=TASK3)
    except Exception:  # noqa: BLE001 - Task 3's own checks explain it
        got = None
    orders, report = expected_load(Order, MIXED)
    if not isinstance(got, (tuple, list)) or len(got) != 2 or got[0] != orders or \
            normal(got[1]) != normal(report):
        fail("This task uses load_orders() from Task 3, which isn't working yet. Get Task 3 "
             "passing first.", see=TASK3)
    return func
