"""Find a book or a member"""

from _checks import (
    method_of,
    COMPARING, HOLDING, IS_COMPARE, RAISING, TASK3, compares_with_is, expect_library_error,
    explain_none, get_class, library_error, method_source, new_library, raises, run_quietly,
    runtime, solution,
)

from course.testing import expect, fail


def test_library_error_is_an_error_class():
    """LibraryError is your own kind of error"""
    LibraryError = library_error(solution())
    expect(str(LibraryError("no book called 'Nope'")) == "no book called 'Nope'",
           "LibraryError(\"no book called 'Nope'\") should keep its message. Don't give the class "
           "an __init__ or __str__: two lines are enough, class LibraryError(Exception): and a "
           "docstring.", see=RAISING)


def found(module, method, name, kind):
    """Look `name` up with library.<method>(), which should give back the matching object."""
    library = new_library(module)
    Library = get_class(module, "Library")
    what = f"library.{method}({name!r})"
    things = library.books if kind == "Book" else library.members
    field = "title" if kind == "Book" else "name"
    expected = next(t for t in things if getattr(t, field) == name)
    LibraryError = library_error(module)
    if compares_with_is(method_source(Library, method)):
        early = [(LibraryError, "", f"'{name}' IS in the library. {IS_COMPARE}", COMPARING)]
    else:
        early = [(LibraryError, "",
                  f"'{name}' IS in the library, so this shouldn't raise. Raise only AFTER the "
                  f"loop has looked at every {kind.lower()}: an else: inside the loop raises as "
                  f"soon as the FIRST {kind.lower()} doesn't match. Line the raise up with for, "
                  "not with if.", RAISING)]
    got, printed = run_quietly(what, method_of(library, method), runtime(name), crashes=early)
    if got is None and not printed and compares_with_is(method_source(Library, method)):
        fail(f"{what} gave back None. {IS_COMPARE}", see=COMPARING)
    explain_none(what, got, printed, f"the {kind}: {expected!r}")
    if got == name:
        fail(f"{what} gave back {got!r}, the text you passed in. Give back the {kind} object "
             f"itself: return {kind.lower()}", see=HOLDING)
    if isinstance(got, bool):
        fail(f"{what} gave back {got!r}. It should give back the {kind} object itself, not "
             "whether it's there.", see=HOLDING)
    if isinstance(got, list):
        fail(f"{what} gave back a list, {got!r}. Give back just the one {kind}: return it as "
             "soon as you find it, inside the loop.", see=TASK3)
    expect(got == expected, f"{what} should give back {expected!r}, but it gave back {got!r}.",
           see=TASK3)
    expect(got is expected,
           f"{what} gave back a copy of the {kind}. Give back the very object from the library's "
           "list, so changes to it (like lending it) stick.", see=HOLDING)


def missing(module, method, name, kind):
    """library.<method>(name) for a name that isn't there should raise LibraryError."""
    LibraryError = library_error(module)
    library = new_library(module)
    what = f"library.{method}({name!r})"
    message = f"no {kind} called '{name}'"
    exc = raises(what, method_of(library, method), name,
                 should=f"raise LibraryError(f\"no {kind} called '{{...}}'\")", see=RAISING,
                 hint=f"After the loop has looked at every {kind}, nothing matched: raise "
                      "LibraryError there.")
    if isinstance(exc, LibraryError) and str(exc) == message:
        return
    if isinstance(exc, (IndexError, StopIteration, KeyError)):
        fail(f"{what} crashed with Python's own {type(exc).__name__}: {exc}\nRaise your own, "
             f"clearer error instead: loop over the {kind}s, return the one that matches, and "
             f"after the loop, raise LibraryError(f\"no {kind} called '{{...}}'\").", see=RAISING)
    expect_library_error(what, exc, LibraryError, [name],
                         f"LibraryError(\"{message}\")", see=TASK3)
    expect(len(str(exc)) > len(name) + 2,
           f"{what} raised LibraryError: {exc}\nSay what's wrong, not just the name: {message}",
           see=TASK3)


def test_find_book_gives_back_the_book():
    """find_book() gives back the Book with that title"""
    module = solution()
    found(module, "find_book", "Hamlet", "Book")


def test_find_book_explains_a_missing_book():
    """find_book() raises LibraryError for a title the library doesn't have"""
    module = solution()
    missing(module, "find_book", "Nope", "book")


def test_find_member_gives_back_the_member():
    """find_member() gives back the Member with that name"""
    module = solution()
    found(module, "find_member", "Grace", "Member")


def test_find_member_explains_a_missing_member():
    """find_member() raises LibraryError for a name that isn't a member"""
    module = solution()
    missing(module, "find_member", "Zed", "member")
