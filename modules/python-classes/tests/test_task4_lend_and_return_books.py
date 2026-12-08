"""Lend and return books"""

from datetime import date, timedelta

from _checks import (
    method_of,
    CHANGING, COMPARING, DATACLASSES, DATES, HOLDING, RAISING, TASK3, TASK4, expect_library_error,
    explain_crash, explain_none, get_class, library_error, make, new_library, not_written, raises, run,
    run_quietly, shown, solution,
)

from course.testing import FriendlyFailure, expect, fail

TODAY = date(2024, 3, 1)
DUE = date(2024, 3, 15)
FINDING = [("find_book", "Hamlet"), ("find_member", "Grace")]


def finding_works(library):
    """lend() and return_book() build on Task 3: make sure it works first."""
    for method, name in FINDING:
        try:
            got = getattr(library, method)(name)
        except NotImplementedError:
            fail(f"This task uses {method}() from Task 3, which isn't written yet. Finish Task 3 "
                 "first.", see=TASK3)
        except Exception:  # noqa: BLE001 - Task 3's own checks explain it
            got = None
        if got is None or getattr(got, "title", getattr(got, "name", None)) != name:
            fail(f"This task uses {method}() from Task 3, which isn't working yet. Get Task 3 "
                 "passing first.", see=TASK3)


def setup():
    module = solution()
    library = new_library(module)
    finding_works(library)
    return module, library


def member(library, name):
    return next(m for m in library.members if m.name == name)


def book(library, title):
    return next(b for b in library.books if b.title == title)


def titles(someone):
    """The titles of a member's loans: these checks are about which books, not due dates."""
    return [getattr(loan, "title", loan) for loan in someone.loans]


def lend(library, title, name, today):
    what = f"library.lend({shown([title, name, today])})"
    got, printed = run_quietly(what, method_of(library, "lend"), title, name, today)
    explain_none(what, got, printed, "the new Loan")
    return what, got


def test_loan_is_a_dataclass():
    """Loan("Dune", date(2024, 3, 15)) keeps a title and a due date"""
    Loan = get_class(solution(), "Loan")
    loan = make(Loan, "Dune", DUE)
    expect(getattr(loan, "title", None) == "Dune" and getattr(loan, "due", None) == DUE,
           f"Loan('Dune', date(2024, 3, 15)) should have title='Dune' and due=date(2024, 3, 15), "
           f"but it's {loan!r}. Its fields are title, then due.", see=DATACLASSES)
    expect(loan == make(Loan, "Dune", DUE),
           "Loan('Dune', date(2024, 3, 15)) == Loan('Dune', date(2024, 3, 15)) is False. Make Loan "
           "a dataclass: @dataclass on the line above class Loan:.", see=COMPARING)


def test_lend_records_the_loan():
    """lend() gives back a Loan due in 14 days, and the member and the book know about it"""
    module, library = setup()
    Loan = get_class(module, "Loan")
    what, loan = lend(library, "Dune", "Ada", TODAY)
    expect(isinstance(loan, Loan),
           f"{what} gave back {loan!r}. It should give back the new Loan: "
           "loan = Loan(title, ...), then return loan.", see=TASK4)
    due = loan.due
    if due == date.today() + timedelta(days=14) and TODAY != date.today():
        fail(f"{what} gave back {loan!r}: due 14 days from the REAL today. Use the date you were "
             "given, today, not date.today(): then the same call always gives the same answer, "
             "and the checks (and you) can pretend it's any day.", see=DATES)
    expect(not isinstance(due, str),
           f"{what} gave back {loan!r}: the due date is text. Keep it a date: "
           "today + timedelta(days=LOAN_DAYS)", see=DATES)
    expect(due != TODAY,
           f"{what} gave back {loan!r}: due the same day it was lent. Add LOAN_DAYS days: "
           "today + timedelta(days=LOAN_DAYS)", see=DATES)
    expected = make(Loan, "Dune", DUE)
    expect(loan == expected,
           f"{what} should give back {expected!r} (14 days after March 1 is March 15), but it gave "
           f"back {loan!r}.", see=TASK4)
    ada = member(library, "Ada")
    expect(ada.loans != [],
           f"After {what}, Ada's loans are still []. Add the loan to the member's own list: "
           "member.loans.append(loan)", see=HOLDING)
    expect(ada.loans == [expected],
           f"After {what}, Ada's loans should be [{expected!r}], but they're {ada.loans!r}.",
           see=HOLDING)
    expect(member(library, "Grace").loans == [],
           f"After {what}, Grace has loans too: {member(library, 'Grace').loans!r}. Only the "
           "member who borrows the book gets the loan.", see=HOLDING)
    expect(book(library, "Dune").available is False,
           f"After {what}, Dune is still available. Mark the book as lent: book.available = False",
           see=CHANGING)
    expect(book(library, "Emma").available is True,
           f"After {what}, Emma isn't available any more, but only Dune was lent.", see=CHANGING)
    what, second = lend(library, "Emma", "Ada", date(2024, 3, 5))
    expect(ada.loans == [expected, make(Loan, "Emma", date(2024, 3, 19))],
           f"After lending Dune and then Emma to Ada, her loans should be both, in that order, "
           f"but they're {ada.loans!r}.", see=HOLDING)


def lend_fails(module, library, title, name, piece, hint):
    LibraryError = library_error(module)
    what = f"library.lend({shown([title, name, TODAY])})"
    exc = raises(what, method_of(library, "lend"), title, name, TODAY, should="raise LibraryError", see=RAISING,
                 hint=hint)
    expect_library_error(what, exc, LibraryError, [piece], f"LibraryError(\"... {piece} ...\")",
                         see=TASK4)
    return what


def test_lend_refuses_unknown_books_and_members():
    """lend() raises LibraryError for a book or a member that isn't there, and changes nothing"""
    module, library = setup()
    lend_fails(module, library, "Nope", "Ada", "Nope", "Find the book with self.find_book(title).")
    what = lend_fails(module, library, "Dune", "Zed", "Zed",
                      "Find the member with self.find_member(member_name).")
    expect(book(library, "Dune").available is True,
           f"{what} raised an error, but Dune was marked as lent anyway. Check everything first "
           "(find the book, find the member, check the book is available), and only then change "
           "anything.", see=RAISING)
    expect(all(m.loans == [] for m in library.members),
           f"{what} raised an error, but a loan was recorded anyway. Check everything first, "
           "and only then change anything.", see=RAISING)


def test_lend_refuses_a_book_already_on_loan():
    """lend() raises LibraryError for a book that's already on loan"""
    module, library = setup()
    lend(library, "Dune", "Ada", TODAY)
    what = lend_fails(module, library, "Dune", "Grace", "Dune",
                      "Dune is already lent to Ada. Before lending, check the book: if not "
                      "book.available, raise LibraryError(f\"'{title}' is already on loan\").")
    expect(member(library, "Grace").loans == [],
           f"{what} raised an error, but Grace got a loan anyway. Check the book is available "
           "before you change anything.", see=RAISING)
    expect(titles(member(library, "Ada")) == ["Dune"],
           f"{what} changed Ada's loans to {member(library, 'Ada').loans!r}. A refused loan "
           "shouldn't change anything.", see=RAISING)


def test_return_book_takes_the_loan_back():
    """return_book() takes the loan off the member and puts the book back on the shelf"""
    module, library = setup()
    Loan = get_class(module, "Loan")
    lend(library, "Dune", "Ada", TODAY)
    lend(library, "Emma", "Ada", TODAY)
    lend(library, "Hamlet", "Grace", TODAY)
    what = "library.return_book('Dune')"
    try:
        method_of(library, "return_book")("Dune")
    except NotImplementedError as exc:
        not_written(what, exc)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - explained below
        if isinstance(exc, library_error(module)) and "Dune" not in titles(member(library, "Ada")):
            fail(f"{what} crashed with {type(exc).__name__}: {exc}\nBut Dune WAS on loan: "
                 "return_book took the loan off Ada, and then carried on down to the raise at the "
                 "bottom. After book.available = True, add a `return` on its own line, lined up "
                 "with it, so the method stops there.", see=RAISING)
        explain_crash(what, exc)
    ada = member(library, "Ada")
    expect("Dune" not in titles(ada),
           f"After {what}, Ada still has the Dune loan: {ada.loans!r}. Find the member who has "
           "it, and take it off their list: member.loans.remove(loan)", see=HOLDING)
    expect(titles(ada) == ["Emma"],
           f"After {what}, Ada should only have her Emma loan left, but her loans are "
           f"{ada.loans!r}. Remove only the loan for the title being returned.", see=HOLDING)
    expect(book(library, "Dune").available is True,
           f"After {what}, Dune is still not available. Put it back on the shelf: "
           "book.available = True", see=CHANGING)
    expect(book(library, "Emma").available is False and book(library, "Hamlet").available is False,
           f"After {what}, another book became available too. Only Dune came back.", see=CHANGING)
    expect(titles(member(library, "Grace")) == ["Hamlet"],
           f"After {what}, Grace's loans changed to {member(library, 'Grace').loans!r}. Only the "
           "Dune loan should go.", see=HOLDING)
    what, again = lend(library, "Dune", "Grace", TODAY)
    expect(isinstance(again, Loan) and again.title == "Dune",
           f"Once Dune is back, it can be lent again: {what} should give back a new Loan for "
           f"Dune, but it gave back {again!r}.", see=TASK4)


def test_return_book_refuses_a_book_that_is_not_out():
    """return_book() raises LibraryError for a book that isn't on loan, or isn't there"""
    module, library = setup()
    LibraryError = library_error(module)
    for title in ["Dune", "Nope"]:
        what = f"library.return_book({title!r})"
        example = ("LibraryError(\"'Dune' isn't on loan\")" if title == "Dune"
                   else "LibraryError(\"no book called 'Nope'\")")
        hint = ("Nobody has Dune. After looking at every member's loans without finding it, "
                f"raise {example}." if title == "Dune"
                else "Find the book first, with self.find_book(title): it raises for you.")
        exc = raises(what, method_of(library, "return_book"), title, should="raise LibraryError", see=RAISING,
                     hint=hint)
        expect_library_error(what, exc, LibraryError, [title], example, see=TASK4)
