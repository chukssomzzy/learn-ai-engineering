"""Shared helpers for this module's task checks (not a test file itself).

Every check loads solution.py ONCE (`solution()`) and fetches every class from that one load:
classes from two loads are different classes, and their objects never compare equal.
"""

import ast
import contextlib
import inspect
import io
import re
import textwrap
from datetime import date
from pathlib import Path

from course.testing import FriendlyFailure, expect, fail, load_solution, slug

WHY = "lesson.md#why-classes"
FIRST_CLASS = "lesson.md#your-first-class"
SELF = "lesson.md#self"
METHODS = "lesson.md#methods"
REPR = "lesson.md#printing-an-object-repr-and-str"
DATACLASSES = "lesson.md#dataclasses"
DEFAULTS = "lesson.md#default-values"
LISTS = "lesson.md#lists-as-defaults"
COMPARING = "lesson.md#comparing-objects"
CHANGING = "lesson.md#methods-that-change-the-object"
LOOPING = "lesson.md#changing-a-list-while-looping-over-it"
RAISING = "lesson.md#raising-errors-from-methods"
HOLDING = "lesson.md#objects-that-hold-other-objects"
DATES = "lesson.md#dates"
READING = "lesson.md#reading-an-error"
FUNCTIONS = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-describe-a-book"
TASK2 = "lesson.md#task-2-members-and-a-library"
TASK3 = "lesson.md#task-3-find-a-book-or-a-member"
TASK4 = "lesson.md#task-4-lend-and-return-books"
TASK5 = "lesson.md#task-5-charge-overdue-fines"
TASK6 = "lesson.md#task-6-save-and-load-the-library"

# Names that live on an object, so inside a method they need `self.` in front.
ATTRIBUTES = {"books", "members", "title", "author", "year", "available", "loans", "name", "due"}
# What a Library method can't reach through self: the data belongs to another object.
OWNED_ELSEWHERE = {
    "loans": ("a Member", "member.loans", "member", "for member in self.members:"),
    "name": ("a Member", "member.name", "member", "for member in self.members: (or, if you mean a "
             "value passed in, use the parameter's name from the def line, like member_name)"),
    "due": ("a Loan", "loan.due", "loan", "for loan in member.loans:"),
    "title": ("a Book or a Loan", "book.title or loan.title", "book or loan",
              "for book in self.books: or for loan in member.loans: (or, if you mean a value passed "
              "in, use the parameter's name from the def line)"),
    "author": ("a Book", "book.author", "book", "for book in self.books:"),
    "year": ("a Book", "book.year", "book", "for book in self.books:"),
    "available": ("a Book", "book.available", "book", "for book in self.books:"),
}
LIBRARY_METHODS = {"add_book", "add_member", "find_by_author", "find_book", "find_member", "lend",
                   "return_book", "fines", "settle", "to_dict"}
CLASSES = {"Book": "Task 1", "Member": "Task 2", "Library": "Task 2", "LibraryError": "Task 3",
           "Loan": "Task 4"}
CLASS_SEE = {"Book": TASK1, "Member": TASK2, "Library": TASK2, "LibraryError": TASK3, "Loan": TASK4}

MUTABLE_DEFAULT = (
    "A list written as a default, loans: list = [], would be made ONCE and shared by every "
    "object, so Python refuses it in a dataclass. Ask for a new list for each object instead: "
    "loans: list = field(default_factory=list)")


def solution():
    """Load solution.py fresh, explaining the crashes that happen while a class is being made."""
    try:
        return load_solution("solution.py")
    except FriendlyFailure as failure:
        text = failure.friendly
        if "mutable default" in text:
            fail(f"Your file crashed while loading: {text.splitlines()[0].split(': ', 1)[-1]}\n"
                 + MUTABLE_DEFAULT, see=LISTS)
        if "follows default argument" in text:
            fail(f"Your file crashed while loading: {text.splitlines()[0].split(': ', 1)[-1]}\n"
                 "In a dataclass, fields with a default value must come AFTER the fields without "
                 "one. Move available: bool = True to the end of Book.", see=DEFAULTS)
        if "name 'dataclass' is not defined" in text or "name 'field' is not defined" in text:
            fail(f"Your file crashed while loading: {text.splitlines()[0].split(': ', 1)[-1]}\n"
                 "Keep the import at the top of the file, exactly as it was: "
                 "from dataclasses import dataclass, field", see=DATACLASSES)
        raise


def module_source(module):
    path = getattr(module, "__file__", None)
    return Path(path).read_text() if path else ""


def get_class(module, name):
    """The learner's class called `name`, with a clear message if it's missing or not a class."""
    cls = getattr(module, name, None)
    task, see = CLASSES[name], CLASS_SEE[name]
    if cls is None:
        if re.search(rf"^[ \t]+class {name}\b", module_source(module), re.MULTILINE):
            fail(f"Your file has `class {name}` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `class {name}` (and the @dataclass line above it, if it "
                 "has one) to the very left edge of the line.", see=FIRST_CLASS)
        fail(f"I can't find a class called {name} in your file. {task} asks you to write it, "
             f"where the `# {task}: write the ...` comment is. If you have, check the spelling "
             f"(capital letter included) of the `class {name}` line.", see=see)
    if not isinstance(cls, type):
        fail(f"{name} should be a class, but in your file it's {cls!r}. Write it with "
             f"`class {name}`.", see=FIRST_CLASS)
    return cls


def shown_value(value):
    """A value the way the learner would type it: date(2024, 3, 1), not datetime.date(...)."""
    if isinstance(value, date):
        return f"date({value.year}, {value.month}, {value.day})"
    return repr(value)


def shown(args):
    return ", ".join(shown_value(a) for a in args)


def raised_in(exc):
    """The qualified name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_qualname
        tb = tb.tb_next
    return name


def not_written(what, exc):
    where = raised_in(exc) or ""
    method = where.split(".")[-1]
    if method == "__init__":
        fail("Library()'s __init__ method isn't written yet. Replace its "
             "`raise NotImplementedError` with self.books = [] and self.members = [] (Task 2).",
             see=TASK2)
    if where and f"{method}(" not in what:
        fail(f"{what} uses {where}(), which isn't written yet. Write {where}() first: replace "
             "its `raise NotImplementedError` line with your code.", see=PROJECT)
    fail(f"{where or what}() isn't written yet. Replace the `raise NotImplementedError` line with "
         "your code.", see=PROJECT)


def exc_class(exc, name):
    """The learner's class called `name`, found through the frames of the error's traceback."""
    tb = exc.__traceback__
    while tb is not None:
        for value in list(tb.tb_frame.f_locals.values()) + list(tb.tb_frame.f_globals.values()):
            cls = value if isinstance(value, type) else type(value)
            if cls.__name__ == name:
                return cls
        tb = tb.tb_next
    return None


def first_parameter(func):
    try:
        params = list(inspect.signature(func).parameters)
    except (TypeError, ValueError):
        return None
    return params[0] if params else ""


def explain_crash(what, exc, crashes=()):
    """Fail with the best explanation of an unexpected error."""
    message = str(exc)
    head = f"{what} crashed with {type(exc).__name__}: {message}\n"
    for kind, needle, why, see in crashes:
        if isinstance(exc, kind) and needle in message:
            fail(head + why, see=see)

    if isinstance(exc, TypeError):
        # def label(): or def add_book(book): with no self
        m = re.search(r"(\w+)\.(\w+)\(\) takes (\d+) positional arguments? but (\d+) (?:was|were) given",
                      message)
        if m and m.group(2) != "__init__":
            cls_name, method = m.group(1), m.group(2)
            func = getattr(exc_class(exc, cls_name), method, None)
            if func is not None and first_parameter(func) == "self":
                fail(head + f"{method}() was called with more values than it takes. Check the "
                     f"call against its def line: def {method}(self, ...) lists what it needs "
                     "(self is filled in for you, from what's before the dot).", see=METHODS)
            fail(head + f"Python passes the object itself as the first value to every method, so "
                 f"{method} needs self as its first parameter: def {method}(self, ...). (Inside a "
                 f"method, self is the {cls_name} you called it on.)", see=SELF)
        # Library.find_book(title) inside a method: the title lands in self
        m = re.search(r"(\w+)\.(\w+)\(\) missing (\d+) required positional argument", message)
        if m and m.group(2) != "__init__":
            cls_name, method = m.group(1), m.group(2)
            fail(head + f"Did you call the method on the class, {cls_name}.{method}(...)? That "
                 f"doesn't say WHICH {cls_name.lower()} to use, so the first value you passed "
                 f"went into self. Call it on an object instead: self.{method}(...) inside a "
                 f"method, or library.{method}(...) outside one. If you did call it on an object, "
                 f"pass every value {method}() needs.", see=METHODS)
        if "takes no arguments" in message:
            name = message.split("(")[0]
            fail(head + f"{name} has no fields yet, so it can't take any values. Put @dataclass on "
                 f"the line right above class {name}: (it's what turns the field lines into an "
                 "__init__), and list its fields under the class line.", see=DATACLASSES)
        if "not supported between instances of 'datetime.timedelta' and 'int'" in message:
            fail(head + "Subtracting one date from another gives a timedelta (a length of time), "
                 "not a number. Its .days is the number of days: (today - loan.due).days",
                 see=DATES)
        if "unsupported operand type(s) for +: 'datetime.date' and 'int'" in message:
            fail(head + "You can't add a plain number to a date. Add a timedelta: "
                 "today + timedelta(days=LOAN_DAYS)", see=DATES)
        if "unsupported operand type(s) for -: 'str' and" in message or \
                "unsupported operand type(s) for -: 'datetime.date' and 'str'" in message:
            fail(head + "A due date is text here, not a date. Dates you get from JSON are text: "
                 "turn them back with date.fromisoformat(text).", see=DATES)
        if "is not JSON serializable" in message:
            kind = re.search(r"Object of type (\w+)", message)
            kind = kind.group(1) if kind else "that"
            if kind == "date":
                why = ("json.dumps() only knows text, numbers, True/False/None, lists and "
                       "dictionaries. Turn each due date into text first: loan.due.isoformat()")
            else:
                why = (f"json.dumps() doesn't know what a {kind} object is. Put its fields in a "
                       "plain dictionary yourself, like {\"title\": book.title, ...}")
            fail(head + why, see=TASK6)

    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        if name == "self":
            fail(head + "self only exists inside a method that has it as its first parameter: "
                 "def method(self, ...). Check the def line, and that the code is indented inside "
                 "the method.", see=SELF)
        in_library = (raised_in(exc) or "").startswith("Library.")
        if in_library and name in OWNED_ELSEWHERE:
            owner, example, variable, loop = OWNED_ELSEWHERE[name]
            fail(head + f"{name} isn't the library's own data: it belongs to {owner}, so "
                 f"self.{name} wouldn't work either. Reach it through that object: {example}. "
                 f"Get {variable} first, for example: {loop}", see=HOLDING)
        where = raised_in(exc) or ""
        if where and "." not in where and name in ATTRIBUTES:
            fail(head + f"{name} is a field of an object, and there's no variable called {name} "
                 f"here. Reach it through the object it belongs to (like member.{name} or "
                 f"loan.{name}), or check the spelling of the variable you meant.", see=HOLDING)
        if name in ATTRIBUTES:
            fail(head + f"Inside a method, the object's own data is reached through self: "
                 f"self.{name}, not {name}. A bare {name} would be a variable of the method "
                 "itself, and there isn't one.", see=SELF)
        if name in LIBRARY_METHODS:
            fail(head + f"{name}() is a method, so it lives on the object, not loose in the file. "
                 f"Inside another method, call it through self: self.{name}(...)", see=METHODS)
        if name in CLASSES:
            fail(head + f"There's no class called {name} in your file yet. {CLASSES[name]} asks "
                 f"you to write it, where the `# {CLASSES[name]}: write the ...` comment is.",
                 see=CLASS_SEE[name])
        if name in ("date", "timedelta", "json"):
            fail(head + "Keep the imports at the top of the file exactly as they were: import "
                 "json, from dataclasses import dataclass, field, and from datetime import date, "
                 "timedelta.", see=DATES)

    if isinstance(exc, AttributeError):
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", message)
        owner, attr = (m.group(1), m.group(2)) if m else ("", "")
        if owner == "NoneType":
            fail(head + "Something was None where an object was expected. A method that should "
                 "give something back is missing its `return` (or printed it instead). Look at "
                 "the method whose result was used here.", see=CHANGING)
        if owner == "str" and attr in ATTRIBUTES:
            fail(head + f"Text was used where a whole object was expected. Keep the objects "
                 f"themselves in the lists (self.books.append(book)), and return the object, "
                 f"not its title, so .{attr} works on it.", see=HOLDING)
        if owner == "Library" and attr in ("books", "members"):
            fail(head + f"The library has no {attr} list. In __init__, write self.{attr} = [] "
                 f"(with self. in front: a bare {attr} = [] makes a variable that's thrown away "
                 "when __init__ ends).", see=SELF)
        if owner == "Library" and attr in OWNED_ELSEWHERE:
            who, example, variable, loop = OWNED_ELSEWHERE[attr]
            fail(head + f"The library doesn't have {attr} of its own: {attr} belongs to {who}. "
                 f"Reach it through that object: {example}. Get {variable} first, for example: "
                 f"{loop}", see=HOLDING)
        if owner == "Library" and attr in LIBRARY_METHODS:
            fail(head + f"Library has no {attr}() method. Is `def {attr}(self, ...)` indented "
                 "by 4 spaces, inside class Library:? At the left edge, it's a plain function, "
                 "not a method.", see=METHODS)
        if owner in ("Book", "Member", "Loan") and attr in ATTRIBUTES:
            fail(head + f"A {owner} has no {attr}. Check the field names in your {owner} "
                 "dataclass: they must be exactly the ones the task lists.", see=DATACLASSES)
        if owner == "Book" and attr == "label":
            fail(head + "Book has no label() method. Is `def label(self):` indented by 4 spaces, "
                 "inside class Book:?", see=METHODS)
        if "type object" in message:
            fail(head + "That's the class, not an object made from it. Make an object first, "
                 "library = Library(), and use library.something.", see=FIRST_CLASS)

    fail(head + f"Try the same thing yourself with `python -i work/{slug()}/solution.py` to see "
         "the full error, and read it from the bottom up.", see=READING)


def method_of(obj, name):
    """obj.name, explaining a method that's missing (usually: not indented inside the class)."""
    if obj is None:
        fail(f"A method that should give back a Library gave back None, so there's no {name}() "
             "to call. Check it ends with return library.", see=CHANGING)
    func = getattr(obj, name, None)
    if func is None:
        owner = type(obj).__name__
        fail(f"{owner} has no {name}() method. Is `def {name}(self, ...)` indented by 4 spaces, "
             f"inside class {owner}:, lined up with the other methods? At the left edge, it's a "
             "plain function (and the methods after it end up inside it).", see=METHODS)
    return func


def run(what, func, *args, crashes=()):
    """Call func(*args), which should return normally, explaining any error it raises.

    `what` is how the call is shown to the learner, e.g. "library.lend('Dune', 'Ada', date(...))".
    """
    try:
        return func(*args)
    except NotImplementedError as exc:
        not_written(what, exc)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained below
        explain_crash(what, exc, crashes)


def run_quietly(what, func, *args, crashes=()):
    """run(), but also capture anything printed. Returns (result, printed text)."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        got = run(what, func, *args, crashes=crashes)
    return got, out.getvalue().strip()


def explain_none(what, got, printed, should):
    """A method that should give something back gave back None."""
    if got is not None:
        return
    if printed:
        fail(f"{what} printed {printed!r} and gave back None. It should RETURN {should}: print() "
             "only shows text on the screen, and the code that called it gets nothing.",
             see=CHANGING)
    fail(f"{what} gave back None, which means no `return` line ran. It should return {should}. "
         "Check the return is there, after the loop (not inside it).", see=CHANGING)


def raises(what, func, *args, should, see, hint=""):
    """Call func(*args), which should raise. Return the error it raised (of any type)."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            got = func(*args)
    except NotImplementedError as exc:
        not_written(what, exc)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the caller checks the kind and the message
        return exc
    printed = out.getvalue().strip()
    if isinstance(got, BaseException):
        fail(f"{what} gave back the error {type(got).__name__}({str(got)!r}) instead of raising "
             f"it. Write raise, not return: {should}.", see=see)
    if printed:
        fail(f"{what} printed {printed!r} and carried on. It should {should}. print() only shows "
             "text: the code that called the method never finds out something went wrong.",
             see=see)
    if got is None:
        fail(f"{what} gave back None instead of raising an error. It should {should}. "
             + hint, see=see)
    if isinstance(got, str) and " " in got:
        fail(f"{what} gave back the text {got!r} instead of raising an error. Put the message in "
             f"an error and raise it: {should}.", see=see)
    fail(f"{what} gave back {got!r}, but it should {should}. " + hint, see=see)


def library_error(module):
    """The learner's LibraryError class, with a clear message if it's missing or not an error."""
    cls = getattr(module, "LibraryError", None)
    if cls is None:
        if re.search(r"^[ \t]+class LibraryError\b", module_source(module), re.MULTILINE):
            fail("Your file has `class LibraryError` but it's indented, so Python treats it as "
                 "part of the code above it. Move it to the very left edge of the line.",
                 see=RAISING)
        fail("I can't find LibraryError in your file. Task 3 starts by writing it, where the "
             "`# Task 3` comment is:\n\nclass LibraryError(Exception):\n"
             "    \"\"\"Something the library can't do.\"\"\"", see=RAISING)
    if not isinstance(cls, type) or not issubclass(cls, Exception):
        fail("LibraryError must be an error class, or Python can't raise it. Put Exception in "
             "the brackets: class LibraryError(Exception):", see=RAISING)
    if cls.__name__ != "LibraryError":
        fail(f"LibraryError is just another name for {cls.__name__}. Write your own class: "
             "class LibraryError(Exception):", see=RAISING)
    return cls


def expect_library_error(what, exc, LibraryError, pieces, example, see):
    """exc must be a LibraryError whose message mentions every piece."""
    if isinstance(exc, NotImplementedError):
        not_written(what, exc)
    if not isinstance(exc, LibraryError):
        if isinstance(exc, (TypeError, NameError, AttributeError)):
            explain_crash(what, exc)
        fail(f"{what} raised {type(exc).__name__}: {exc}\nIt should raise your own LibraryError, "
             f"like raise {example}.", see=RAISING)
    message = str(exc)
    expect(message != "",
           f"{what} raised LibraryError with no message. Put one in the brackets, like "
           f"raise {example}, so the reader knows what went wrong.", see=see)
    expect("{" not in message,
           f"{what} raised LibraryError: {message}\nThe curly brackets are still in the message, "
           "so the values weren't filled in. Put an f right before the opening quote: f\"...\".",
           see=see)
    missing = [p for p in pieces if p not in message]
    expect(not missing,
           f"{what} raised LibraryError: {message}\nThe message should mention "
           f"{' and '.join(repr(m) for m in missing)}, like {example}.", see=see)


# ---------------------------------------------------------------- reading the learner's code

def method_source(cls, name):
    func = getattr(cls, name, None)
    try:
        return textwrap.dedent(inspect.getsource(func))
    except (OSError, TypeError):
        return ""


def compares_with_is(code):
    """Whether code compares two values with `is` / `is not` (other than against None)."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and any(isinstance(op, (ast.Is, ast.IsNot)) for op in node.ops):
            sides = [node.left, *node.comparators]
            if not any(isinstance(s, ast.Constant) and s.value in (None, True, False) for s in sides):
                return True
    return False


def calls_date_today(code):
    return "date.today()" in code or "datetime.now()" in code or "datetime.today()" in code


IS_COMPARE = ("You compared with `is`. `is` asks \"is this the very same object in memory?\", not "
              "\"are these equal?\". Two texts can both be 'Dune' and still be two different "
              "objects, so `is` says no. Compare values with ==.")


def runtime(text):
    """The same text, built at run time, so it's equal to the literal but a different object."""
    return "".join(list(text))


# ---------------------------------------------------------------- building test objects

BOOKS = [
    ("Dune", "Frank Herbert", 1965),
    ("Emma", "Jane Austen", 1815),
    ("Hamlet", "William Shakespeare", 1603),
    ("Persuasion", "Jane Austen", 1817),
]
MEMBERS = ["Ada", "Grace"]


def make(cls, *args):
    """Make an object of one of the learner's classes, explaining why that fails."""
    name = cls.__name__
    what = f"{name}({shown(args)})"
    try:
        return cls(*args)
    except NotImplementedError as exc:
        not_written(what, exc)
    except TypeError as exc:
        message = str(exc)
        head = f"{what} crashed with TypeError: {message}\n"
        if "takes no arguments" in message:
            fail(head + f"Python doesn't know {name} has fields. Put @dataclass on the line right "
                 f"above class {name}:, and list the fields under it, one per line, like "
                 "title: str", see=DATACLASSES)
        m = re.search(r"missing \d+ required positional argument: '(\w+)'", message)
        if m and m.group(1) == "loans":
            fail(head + "A new member has no loans yet, so loans needs a default. A list "
                 "default must be made fresh for each member: loans: list = "
                 "field(default_factory=list)", see=LISTS)
        if m and m.group(1) == "available":
            fail(head + "A new book is on the shelf, so available needs a default: "
                 "available: bool = True", see=DEFAULTS)
        if "positional argument" in message:
            fail(head + f"{name} should have exactly the fields the task lists, in that order. "
                 f"Check the field lines under class {name}:.", see=DATACLASSES)
        explain_crash(what, exc)
    except Exception as exc:  # noqa: BLE001 - explained below
        explain_crash(what, exc)


def module_classes(module):
    return get_class(module, "Book"), get_class(module, "Member"), get_class(module, "Library")


def new_library(module, books=BOOKS, members=MEMBERS):
    """A library with some books and members, made with the learner's Task 1 and 2 code.

    If that code doesn't work yet, point back at Task 2 instead of failing in a confusing way.
    """
    Book, Member, Library = module_classes(module)
    try:
        first, second = Library(), Library()
        first.add_book(Book("Dune", "Frank Herbert", 1965))
        shared = second.books != []
        library = Library()
        for title, author, year in books:
            library.add_book(Book(title, author, year))
        for name in members:
            library.add_member(Member(name))
        works = (len(library.books) == len(books) and len(library.members) == len(members)
                 and all(isinstance(b, Book) for b in library.books))
    except NotImplementedError:
        fail("This task uses the Library from Task 2, which isn't written yet. Finish Task 2 "
             "first.", see=TASK2)
    except Exception:  # noqa: BLE001 - Task 2's own checks explain the crash
        works, shared = False, False
    if shared:
        fail("This task uses the Library from Task 2, but every Library shares the same books "
             "list. Get Task 2 passing first.", see=TASK2)
    if not works:
        fail("This task uses the Library from Task 2 (Library(), add_book() and add_member()), "
             "which isn't working yet. Get Task 2 passing first.", see=TASK2)
    return library
