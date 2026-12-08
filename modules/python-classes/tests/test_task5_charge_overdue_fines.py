"""Charge overdue fines"""

from datetime import date, timedelta

from _checks import (
    method_of,
    CHANGING, DATES, HOLDING, LOOPING, RAISING, TASK4, TASK5, expect_library_error, explain_none,
    library_error, new_library, raises, run_quietly, shown, solution,
)

from course.testing import expect, fail

FINE = 25
# (title, member, day lent): due 14 days later.
LOANS = [("Dune", "Ada", date(2024, 3, 1)),        # due March 15
         ("Emma", "Grace", date(2024, 3, 10)),     # due March 24
         ("Persuasion", "Ada", date(2024, 3, 5))]  # due March 19


def setup():
    """A library with the three LOANS made, using the learner's Task 4 lend()."""
    module = solution()
    library = new_library(module)
    for title, name, day in LOANS:
        try:
            library.lend(title, name, day)
        except NotImplementedError:
            fail("This task uses lend() from Task 4, which isn't written yet. Finish Task 4 "
                 "first.", see=TASK4)
        except Exception:  # noqa: BLE001 - Task 4's own checks explain it
            fail("This task uses lend() from Task 4, which isn't working yet. Get Task 4 passing "
                 "first.", see=TASK4)
    dues = [loan.due for m in library.members for loan in m.loans]
    if len(dues) != len(LOANS) or date(2024, 3, 15) not in dues:
        fail("This task uses lend() from Task 4, which isn't working yet. Get Task 4 passing "
             "first.", see=TASK4)
    return module, library


def owed(today):
    """The right fines on `today`, worked out here, for comparing with the learner's."""
    result = {}
    for title, name, day in LOANS:
        late = (today - (day + timedelta(days=14))).days
        if late > 0:
            result[name] = result.get(name, 0) + late * FINE
    return result


def fines(library, today):
    what = f"library.fines({shown([today])})"
    got, printed = run_quietly(what, method_of(library, "fines"), today)
    explain_none(what, got, printed, "a dictionary of member name -> fine")
    expect(isinstance(got, dict),
           f"{what} gave back {got!r}, but it should give back a dictionary, like "
           "{'Ada': 125}.", see=TASK5)
    return what, got


def test_fines_for_late_books():
    """fines() charges 25 cents for each day a book is late"""
    module, library = setup()
    for today in [date(2024, 3, 18), date(2024, 3, 25), date(2024, 4, 1)]:
        what, got = fines(library, today)
        expected = owed(today)
        if got == owed(date.today()) and today != date.today():
            fail(f"{what} gave back {got!r}: the fines for the REAL today. Use the date you were "
                 "given, today, not date.today(): then the checks (and you) can ask about any "
                 "day.", see=DATES)
        days = {name: cents // FINE for name, cents in expected.items()}
        if got == days:
            fail(f"{what} gave back {got!r}: that's the number of days late. Multiply by "
                 f"FINE_PER_DAY to get the fine in cents: {expected!r}.", see=TASK5)
        if got.get("Ada") == (today - date(2024, 3, 19)).days * FINE and expected["Ada"] != got["Ada"]:
            fail(f"{what} gave back {got!r}: Ada has TWO late books, but only one fine counted. "
                 "owed[name] = fine replaces what was there. Add to it instead: "
                 "owed[name] = owed.get(name, 0) + fine", see=TASK5)
        expect(got == expected,
               f"{what} should give back {expected!r}, but it gave back {got!r}. Each loan is "
               "(today - loan.due).days late, and each day late costs FINE_PER_DAY.", see=TASK5)


def test_no_fine_on_the_due_date():
    """a book due today isn't late, and members who owe nothing are left out"""
    module, library = setup()
    what, got = fines(library, date(2024, 3, 15))
    expect(got != {"Ada": FINE},
           f"{what} gave back {got!r}, but Dune is due on March 15, so it isn't late yet. Charge "
           "only when the number of days late is more than 0: if days_late > 0", see=DATES)
    expect(all(v != 0 for v in got.values()),
           f"{what} gave back {got!r}. Leave out members who owe nothing: only add a member to "
           "the dictionary when a loan is late.", see=TASK5)
    expect(got == {}, f"{what} should give back {{}} (nothing is late yet), but it gave back "
           f"{got!r}.", see=TASK5)
    what, got = fines(library, date(2024, 3, 16))
    expect(got == {"Ada": FINE},
           f"{what} should give back {{'Ada': 25}} (Dune is one day late), but it gave back "
           f"{got!r}.", see=TASK5)
    loans = {m.name: len(m.loans) for m in library.members}
    expect(loans == {"Ada": 2, "Grace": 1},
           f"After {what}, the loans changed: {loans!r}. Working out fines shouldn't change "
           "anything.", see=CHANGING)


def settle(library, name, today):
    what = f"library.settle({shown([name, today])})"
    got, printed = run_quietly(what, method_of(library, "settle"), name, today)
    explain_none(what, got, printed, "the fine the member owes, a number of cents (0 if none)")
    return what, got


def test_settle_returns_everything_and_charges():
    """settle() returns all of a member's books and gives back their fine"""
    module, library = setup()
    today = date(2024, 3, 25)
    what, got = settle(library, "Ada", today)
    ada = next(m for m in library.members if m.name == "Ada")
    if ada.loans and len(ada.loans) < 2:
        fail(f"After {what}, Ada still has {ada.loans!r}: one book was skipped. Your loop goes "
             "over member.loans while return_book() takes loans off that same list. Each removal "
             "shifts the rest of the list left by one, so the loop jumps over the next loan. "
             "Loop over a copy instead: for loan in list(member.loans):", see=LOOPING)
    expect(ada.loans == [],
           f"After {what}, Ada should have no loans left, but she has {ada.loans!r}. Return each "
           "one with self.return_book(loan.title).", see=HOLDING)
    lent = [b.title for b in library.books if not b.available]
    expect(lent == ["Emma"],
           f"After {what}, only Emma (Grace's book) should still be out, but these books are "
           f"marked as lent: {lent!r}. Return each book with self.return_book(loan.title), which "
           "also puts it back on the shelf.", see=CHANGING)
    if isinstance(got, dict):
        fail(f"{what} gave back {got!r}: everyone's fines. Give back just this member's: "
             "self.fines(today).get(member_name, 0)", see=TASK5)
    expected = owed(today)["Ada"]
    expect(got != 0,
           f"{what} gave back 0, but Ada owes {expected}. Work the fine out BEFORE returning "
           "the books: once they're back, there's nothing late left to charge for.", see=TASK5)
    expect(got == expected, f"{what} should give back {expected} (Dune is 10 days late and "
           f"Persuasion 6), but it gave back {got!r}.", see=TASK5)
    grace = next(m for m in library.members if m.name == "Grace")
    expect(len(grace.loans) == 1,
           f"After {what}, Grace's loans changed to {grace.loans!r}. Settling Ada shouldn't touch "
           "anyone else's loans.", see=HOLDING)


def test_settle_with_nothing_late():
    """settle() gives back 0 when nothing is late, and raises LibraryError for a stranger"""
    module, library = setup()
    what, got = settle(library, "Grace", date(2024, 3, 20))
    expect(got == 0, f"{what} should give back 0 (Emma isn't due until March 24), but it gave "
           f"back {got!r}. If Grace isn't in the fines, use .get(member_name, 0).", see=TASK5)
    LibraryError = library_error(module)
    what = f"library.settle({shown(['Zed', date(2024, 3, 20)])})"
    exc = raises(what, method_of(library, "settle"), "Zed", date(2024, 3, 20), should="raise LibraryError",
                 see=RAISING, hint="Find the member first, with self.find_member(member_name): "
                                   "it raises for you.")
    expect_library_error(what, exc, LibraryError, ["Zed"],
                         "LibraryError(\"no member called 'Zed'\")", see=TASK5)
