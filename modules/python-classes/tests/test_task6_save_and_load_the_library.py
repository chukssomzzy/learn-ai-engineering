"""Save and load the library"""

import json
from datetime import date

from _checks import (
    method_of,
    DATES, HOLDING, TASK4, TASK6, explain_crash, explain_none, get_class, make, new_library, run,
    run_quietly, solution,
)

from course.testing import expect, fail, get_function

OPTIONAL = True

EXPECTED = {
    "books": [
        {"title": "Dune", "author": "Frank Herbert", "year": 1965, "available": False},
        {"title": "Emma", "author": "Jane Austen", "year": 1815, "available": True},
        {"title": "Hamlet", "author": "William Shakespeare", "year": 1603, "available": True},
        {"title": "Persuasion", "author": "Jane Austen", "year": 1817, "available": True},
    ],
    "members": [
        {"name": "Ada", "loans": [{"title": "Dune", "due": "2024-03-15"}]},
        {"name": "Grace", "loans": []},
    ],
}


def setup():
    module = solution()
    library = new_library(module)
    try:
        library.lend("Dune", "Ada", date(2024, 3, 1))
    except NotImplementedError:
        fail("This task uses lend() from Task 4, which isn't written yet. Finish Task 4 first.",
             see=TASK4)
    except Exception:  # noqa: BLE001 - Task 4's own checks explain it
        fail("This task uses lend() from Task 4, which isn't working yet. Get Task 4 passing "
             "first.", see=TASK4)
    return module, library


def as_json(what, data):
    """data must survive json.dumps(): explain the crash if it doesn't."""
    try:
        return json.dumps(data)
    except (TypeError, ValueError) as exc:
        explain_crash(f"json.dumps({what})", exc)


def test_to_dict_gives_plain_data():
    """to_dict() gives back the library as dictionaries and lists json.dumps() can save"""
    module, library = setup()
    what = "library.to_dict()"
    got, printed = run_quietly(what, method_of(library, "to_dict"))
    explain_none(what, got, printed, "a dictionary with \"books\" and \"members\"")
    expect(isinstance(got, dict) and set(got) == {"books", "members"},
           f"{what} gave back {got!r}. It should give back a dictionary with two keys, \"books\" "
           "and \"members\", each a list of dictionaries.", see=TASK6)
    as_json(what, got)
    expect(got == EXPECTED,
           f"{what} should give back\n{EXPECTED!r}\nbut it gave back\n{got!r}", see=TASK6)


def test_library_from_dict_builds_the_same_library():
    """library_from_dict() builds a Library with the same books, members and loans"""
    module, library = setup()
    Book, Member, Loan, Library = (get_class(module, n) for n in ("Book", "Member", "Loan", "Library"))
    from_dict = get_function(module, "library_from_dict")
    data = json.loads(json.dumps(EXPECTED))
    what = "library_from_dict(data)"
    got, printed = run_quietly(what, from_dict, data)
    explain_none(what, got, printed, "a new Library")
    expect(isinstance(got, Library),
           f"{what} gave back {got!r}, but it should give back a new Library: "
           "library = Library(), add everything to it, then return library.", see=TASK6)
    books = [make(Book, b["title"], b["author"], b["year"], b["available"]) for b in EXPECTED["books"]]
    if got.books == [make(Book, b["title"], b["author"], b["year"]) for b in EXPECTED["books"]]:
        fail(f"{what} made every book available, but Dune is on loan. Pass the saved available "
             "value to Book too: Book(item[\"title\"], item[\"author\"], item[\"year\"], "
             "item[\"available\"])", see=TASK6)
    expect(got.books == books,
           f"{what} should have these books:\n{books!r}\nbut it has\n{got.books!r}", see=TASK6)
    ada = next((m for m in got.members if getattr(m, "name", None) == "Ada"), None)
    expect(ada is not None and isinstance(ada, Member),
           f"{what} should have a Member called Ada, but its members are {got.members!r}.",
           see=TASK6)
    expect(ada.loans != [],
           f"{what} has Ada, but without her loan. For each saved loan, append "
           "Loan(title, date.fromisoformat(due)) to member.loans.", see=HOLDING)
    due = getattr(ada.loans[0], "due", None)
    if isinstance(due, str):
        fail(f"{what} gave Ada a loan due {due!r}: that's text. Turn it back into a date with "
             "date.fromisoformat(...), or fines() can't do sums with it.", see=DATES)
    members = [make(Member, "Ada", [make(Loan, "Dune", date(2024, 3, 15))]), make(Member, "Grace")]
    expect(got.members == members,
           f"{what} should have these members:\n{members!r}\nbut it has\n{got.members!r}",
           see=TASK6)


def test_saving_and_loading_changes_nothing():
    """a library saved and loaded again works exactly like the original"""
    module, library = setup()
    from_dict = get_function(module, "library_from_dict")
    saved = as_json("library.to_dict()", run("library.to_dict()", method_of(library, "to_dict")))
    loaded = run("library_from_dict(json.loads(saved))", from_dict, json.loads(saved))
    again = run("loaded.to_dict()", method_of(loaded, "to_dict"))
    expect(again == library.to_dict(),
           "Saving the library, loading it with library_from_dict() and saving it again should "
           f"give the same data, but it gave\n{again!r}\ninstead of\n{library.to_dict()!r}",
           see=TASK6)
    today = date(2024, 3, 20)
    fines = run("loaded.fines(date(2024, 3, 20))", method_of(loaded, "fines"), today)
    expect(fines == library.fines(today),
           f"The loaded library's fines on March 20 should be {library.fines(today)!r}, like the "
           f"original's, but they're {fines!r}.", see=TASK6)
