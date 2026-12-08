"""python-classes: the module's checks, driven through the CLI.

Each mistake variant keeps every other part correct (via python_classes.write), so the check
for the mistaken task is the one that fails and explains itself.
"""

import ast
import re
import textwrap

import pytest
from helpers import ROOT, course, start
from solutions import python_classes
from solutions.python_classes import FUNCTIONS, METHODS, PARTS

MODULE = ROOT / "modules/python-classes"

BOOK = PARTS["Book"]
MEMBER = PARTS["Member"]
LEND = METHODS["lend"]
RETURN = METHODS["return_book"]
FINES = METHODS["fines"]
SETTLE = METHODS["settle"]
TO_DICT = METHODS["to_dict"]
FROM_DICT = FUNCTIONS["library_from_dict"]


def check(learner):
    return course(learner, "check", "python-classes")


def method(signature, body):
    """A Library method: `def` indented by 4, its body by 8."""
    return (f"\n    def {signature}:\n"
            + "".join(f"        {line}\n" if line else "\n" for line in body.strip("\n").split("\n")))


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_starter_matches_the_reference():
    starter = ast.parse((MODULE / "starter/solution.py").read_text())
    # The learner writes Book, Member, LibraryError and Loan: the starter only has Library.
    classes = [n for n in starter.body if isinstance(n, ast.ClassDef)]
    assert [c.name for c in classes] == ["Library"]
    names = [n.name for n in classes[0].body if isinstance(n, ast.FunctionDef)]
    assert names == list(METHODS)
    functions = [n.name for n in starter.body if isinstance(n, ast.FunctionDef)]
    assert functions == list(FUNCTIONS)
    for part in ("Book", "Member", "LibraryError", "Loan"):
        assert f"write the {part} " in (MODULE / "starter/solution.py").read_text(), part


def test_lesson_headings_that_course_testing_links_to_exist():
    lesson = (MODULE / "lesson.md").read_text()
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", lesson, re.MULTILINE), heading


def test_lesson_examples_match_the_reference():
    """The project examples in the lesson are what the reference solution really gives."""
    namespace = {}
    exec(python_classes.SOLUTION, namespace)  # noqa: S102 - our own reference code
    Book, Member, Library, date = (namespace[n] for n in ("Book", "Member", "Library", "date"))
    lesson = (MODULE / "lesson.md").read_text()
    library = Library()
    for title, author, year in [("Emma", "Jane Austen", 1815), ("Dune", "Frank Herbert", 1965),
                                ("Persuasion", "Jane Austen", 1817)]:
        library.add_book(Book(title, author, year))
    library.add_member(Member("Ada"))
    library.add_member(Member("Grace"))
    assert repr(library.find_by_author("Jane Austen")) in lesson
    assert repr(library.lend("Dune", "Ada", date(2024, 3, 1))) in lesson
    assert f"\n{library.fines(date(2024, 3, 20))!r}\n" in lesson
    assert repr(library.to_dict()["members"]) in lesson
    assert Book("Dune", "Frank Herbert", 1965).label() in lesson


def test_unwritten_starter_is_explained(learner):
    start(learner, "python-classes")
    r = check(learner)
    assert r.returncode == 1
    assert "I can't find a class called Book in your file. Task 1 asks you to write it" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-classes")
    python_classes.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 6 (optional): Save and load the library" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-classes")
    python_classes.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "Library.to_dict() isn't written yet" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-classes")
    python_classes.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "printed" in r.stdout and "gave back None" in r.stdout


PLAIN_BOOK = '''
class Book:
    def __init__(self, title, author, year, available=True):
        self.title = title
        self.author = author
        self.year = year
        self.available = available

    def label(self):
        return f"{self.title} by {self.author} ({self.year})"
'''

MISTAKES = {
    # Task 1
    "book_no_dataclass": (dict(Book=BOOK.replace("@dataclass\n", "")), "Put @dataclass on the line right above class Book"),
    "book_plain_class": (dict(Book=PLAIN_BOOK), "A plain class compares objects by identity"),
    "book_no_default": (dict(Book=BOOK.replace("available: bool = True", "available: bool")),
                        "available needs a default"),
    "book_default_first": (dict(Book=BOOK.replace("    title: str\n", "").replace(
        "available: bool = True", "available: bool = True\n    title: str")),
        "fields with a default value must come AFTER"),
    "book_wrong_order": (dict(Book=BOOK.replace("    author: str\n    year: int", "    year: int\n    author: str")),
                         "the values went into the wrong fields"),
    "label_no_self": (dict(Book=BOOK.replace("def label(self):", "def label():")),
                      "needs self as its first parameter"),
    "label_bare_names": (dict(Book=BOOK.replace("{self.title}", "{title}")), "self.title, not title"),
    "label_print": (dict(Book=BOOK.replace("return f\"", "print(f\"").replace("({self.year})\"", "({self.year})\")")),
                    "printed 'Dune by Frank Herbert (1965)' and gave back None"),
    "label_no_f": (dict(Book=BOOK.replace("return f\"", "return \"")), "the curly brackets are still there"),
    "label_outside_class": (dict(Book=BOOK.replace("    def label(self):\n        return", "def label(self):\n    return")),
                            "Book has no label() method"),
    # Task 2
    "member_list_default": (dict(Member=MEMBER.replace("field(default_factory=list)", "[]")),
                            "loans: list = field(default_factory=list)", "Delete"),
    "member_no_default": (dict(Member=MEMBER.replace(" = field(default_factory=list)", "")),
                          "A new member has no loans yet"),
    "member_none_default": (dict(Member=MEMBER.replace("field(default_factory=list)", "None")),
                            "Member('Ada').loans is None"),
    "member_plain_shared": (dict(Member='''
class Member:
    def __init__(self, name, loans=[]):
        self.name = name
        self.loans = loans
'''), "share ONE loans list"),
    "library_class_lists": (dict(__init__="\n    books = []\n    members = []\n"),
                            "books belongs to the Library class itself"),
    "library_default_lists": (dict(__init__=method("__init__(self, books=[], members=[])",
                                                   "self.books = books\nself.members = members")),
                              "Did you write def __init__(self, books=[])"),
    "library_no_self_in_init": (dict(__init__=method("__init__(self)", "books = []\nmembers = []")),
                                "write self.books = [] and self.members = []"),
    "add_book_no_self": (dict(add_book=method("add_book(book)", "self.books.append(book)")),
                         "add_book needs self as its first parameter"),
    "add_book_bare_name": (dict(add_book=method("add_book(self, book)", "books.append(book)")),
                           "self.books, not books"),
    "add_book_replaces": (dict(add_book=method("add_book(self, book)", "self.books = [book]")),
                          "only the last one"),
    "find_by_author_prints": (dict(find_by_author=method("find_by_author(self, author)", '''
for book in self.books:
    if book.author == author:
        print(book)''')), "printed"),
    "find_by_author_titles": (dict(find_by_author=METHODS["find_by_author"].replace("found.append(book)", "found.append(book.title)")),
                              "the titles"),
    "find_by_author_return_in_loop": (dict(find_by_author=METHODS["find_by_author"].replace(
        "                found.append(book)\n        return found", "                found.append(book)\n                return found")),
        "only the first book"),
    "find_by_author_is": (dict(find_by_author=METHODS["find_by_author"].replace("book.author == author", "book.author is author")),
                          "You compared with `is`"),
    "find_by_author_no_return": (dict(find_by_author=METHODS["find_by_author"].replace("        return found\n", "")),
                                 "no `return` line ran"),
    # Task 3
    "error_missing": (dict(LibraryError="\n"), "I can't find LibraryError in your file"),
    "error_no_base": (dict(LibraryError="\nclass LibraryError:\n    pass\n"), "must be an error class"),
    "find_book_early_raise": (dict(find_book=method("find_book(self, title)", '''
for book in self.books:
    if book.title == title:
        return book
    else:
        raise LibraryError(f"no book called '{title}'")''')), "an else: inside the loop raises"),
    "find_book_returns_none": (dict(find_book=METHODS["find_book"].replace(
        "raise LibraryError(f\"no book called '{title}'\")", "return None")), "gave back None instead of raising"),
    "find_book_prints": (dict(find_book=METHODS["find_book"].replace("raise LibraryError(", "print(")),
                         "printed \"no book called 'Nope'\" and carried on"),
    "find_book_returns_title": (dict(find_book=METHODS["find_book"].replace("return book", "return book.title")),
                                "the text you passed in"),
    "find_book_is": (dict(find_book=METHODS["find_book"].replace("book.title == title", "book.title is title")),
                     "You compared with `is`"),
    "find_book_value_error": (dict(find_book=METHODS["find_book"].replace("raise LibraryError(", "raise ValueError(")),
                              "It should raise your own LibraryError"),
    "find_book_no_f": (dict(find_book=METHODS["find_book"].replace("LibraryError(f\"", "LibraryError(\"")),
                       "The curly brackets are still in the message"),
    "find_member_index_error": (dict(find_member=method("find_member(self, name)", '''
found = []
for member in self.members:
    if member.name == name:
        found.append(member)
return found[0]''')), "Python's own IndexError"),
    # Task 4
    "loan_missing": (dict(Loan="\n"), "I can't find a class called Loan"),
    "lend_date_today": (dict(lend=LEND.replace("today + timedelta", "date.today() + timedelta")), "the REAL today",
                        "A refused loan shouldn't change anything"),
    "lend_due_today": (dict(lend=LEND.replace("today + timedelta(days=LOAN_DAYS)", "today")), "due the same day it was lent"),
    "lend_plus_int": (dict(lend=LEND.replace("timedelta(days=LOAN_DAYS)", "LOAN_DAYS")), "Add a timedelta"),
    "lend_no_member_loan": (dict(lend=LEND.replace("        member.loans.append(loan)\n", "")), "Ada's loans are still []"),
    "lend_stays_available": (dict(lend=LEND.replace("        book.available = False\n", "")), "Dune is still available"),
    "lend_no_return": (dict(lend=LEND.replace("        return loan\n", "")), "no `return` line ran"),
    "lend_calls_class": (dict(lend=LEND.replace("self.find_book(title)", "Library.find_book(title)")),
                         "Did you call the method on the class, Library.find_book(...)?"),
    "lend_bare_call": (dict(lend=LEND.replace("self.find_book(title)", "find_book(title)")),
                       "call it through self: self.find_book(...)"),
    "lend_changes_first": (dict(lend=LEND.replace("        book = self.find_book(title)\n",
                                                  "        book = self.find_book(title)\n        book.available = False\n")
                                .replace("        if not book.available:\n            raise LibraryError(f\"'{title}' is already on loan\")\n", "")),
                           "Dune was marked as lent anyway"),
    "lend_no_check": (dict(lend=LEND.replace("        if not book.available:\n            raise LibraryError(f\"'{title}' is already on loan\")\n", "")),
                      "Dune is already lent to Ada"),
    "return_keeps_loan": (dict(return_book=method("return_book(self, title)", '''
book = self.find_book(title)
if book.available:
    raise LibraryError(f"'{title}' isn't on loan")
book.available = True''')), "Ada still has the Dune loan"),
    "return_not_available": (dict(return_book=RETURN.replace("                    book.available = True\n", "")),
                             "Dune is still not available"),
    "return_does_not_stop": (dict(return_book=RETURN.replace("                    book.available = True\n                    return\n",
                                                             "                    book.available = True\n")),
                             "But Dune WAS on loan: return_book took the loan off Ada"),
    "return_no_raise": (dict(return_book=RETURN.replace("        raise LibraryError(f\"'{title}' isn't on loan\")\n", "")),
                        "library.return_book('Dune') gave back None instead of raising"),
    # Task 5
    "fines_date_today": (dict(fines=FINES.replace("(today - loan.due)", "(date.today() - loan.due)")), "the fines for the REAL today"),
    "fines_overwrite": (dict(fines=FINES.replace("owed.get(member.name, 0) + ", "")), "only one fine counted"),
    "fines_days_not_cents": (dict(fines=FINES.replace(" * FINE_PER_DAY", "")), "that's the number of days late"),
    "fines_timedelta": (dict(fines=FINES.replace("(today - loan.due).days", "today - loan.due")), "Its .days is the number of days"),
    "fines_due_day_counts": (dict(fines=FINES.replace("days_late > 0", "days_late >= 0")), "Leave out members who owe nothing"),
    # A Library method has no loans or due of its own: they belong to a Member and a Loan, so
    # the advice must not be "use self.loans" (which then crashes with an AttributeError).
    "fines_bare_loans": (dict(fines=FINES.replace("for loan in member.loans:", "for loan in loans:")),
                         "loans isn't the library's own data: it belongs to a Member, "
                         "so self.loans wouldn't work either",
                         "Inside a method, the object's own data is reached through self"),
    "fines_bare_due": (dict(fines=FINES.replace("loan.due", "due")),
                       "due isn't the library's own data: it belongs to a Loan, so "
                       "self.due wouldn't work either. Reach it through that object: loan.due",
                       "Inside a method, the object's own data is reached through self"),
    "fines_self_loans": (dict(fines=FINES.replace("for loan in member.loans:", "for loan in self.loans:")),
                         "The library doesn't have loans of its own: loans belongs to a Member. "
                         "Reach it through that object: member.loans",
                         "Library has no loans() method"),
    "fines_self_due": (dict(fines=FINES.replace("loan.due", "self.due")),
                       "The library doesn't have due of its own: due belongs to a Loan. Reach it "
                       "through that object: loan.due"),
    "lend_bare_name": (dict(lend=LEND.replace("self.find_member(member_name)", "self.find_member(name)")),
                       "name isn't the library's own data: it belongs to a Member"),
    "settle_bare_title": (dict(settle=SETTLE.replace("loan.title", "title")),
                          "title isn't the library's own data: it belongs to a Book or a Loan",
                          "Inside a method, the object's own data is reached through self"),
    "library_init_not_written": (dict(__init__=method("__init__(self)", "raise NotImplementedError")),
                                 "Library()'s __init__ method isn't written yet", "uses Library() and its"),
    "settle_loops_over_loans": (dict(settle=SETTLE.replace("list(member.loans)", "member.loans")), "one book was skipped"),
    "settle_fine_after": (dict(settle=method("settle(self, member_name, today)", '''
member = self.find_member(member_name)
for loan in list(member.loans):
    self.return_book(loan.title)
return self.fines(today).get(member_name, 0)''')), "Work the fine out BEFORE returning the books"),
    "settle_gives_all_fines": (dict(settle=SETTLE.replace("return fine", "return self.fines(today)").replace(
        "fine = self.fines(today).get(member_name, 0)", "fines = self.fines(today)")), "everyone's fines"),
    "settle_extra_value": (dict(settle=SETTLE.replace("self.return_book(loan.title)", "self.return_book(loan.title, today)")),
                           "return_book() was called with more values than it takes",
                           "needs self as its first parameter"),
    "settle_not_in_class": (dict(settle=textwrap.dedent(SETTLE)),  # at the left edge, body 4 spaces in
                            "Library has no settle() method"),
    # Task 6
    "to_dict_keeps_dates": (dict(to_dict=TO_DICT.replace("loan.due.isoformat()", "loan.due")),
                            "Turn each due date into text first"),
    "to_dict_keeps_books": (dict(to_dict=TO_DICT.replace('''            books.append({"title": book.title, "author": book.author,
                          "year": book.year, "available": book.available})''', "            books.append(book)")),
                            "json.dumps() doesn't know what a Book object is"),
    "from_dict_due_text": (dict(library_from_dict=FROM_DICT.replace("date.fromisoformat(loan[\"due\"])", "loan[\"due\"]")),
                           "that's text"),
    "from_dict_loses_available": (dict(library_from_dict=FROM_DICT.replace(", item[\"available\"])", ")")),
                                  "made every book available"),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message, *wrong = MISTAKES[name]
    start(learner, "python-classes")
    python_classes.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1 or name.startswith(("to_dict", "from_dict")), r.stdout
    assert message in r.stdout, r.stdout
    for w in wrong:
        assert w not in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the parts must pass too.
    dict(Member='''
@dataclass
class Member:
    name: str
    loans: list[Loan] = field(default_factory=list)
''', Loan=""),
    dict(find_by_author=method("find_by_author(self, author)",
                               "return [book for book in self.books if book.author == author]")),
    dict(find_book=method("find_book(self, title)", '''
for book in self.books:
    if book.title == title:
        break
else:
    raise LibraryError(f"there's no book called {title!r} here")
return book''')),
    dict(lend=method("lend(self, title, member_name, today)", '''
book = self.find_book(title)
if not book.available:
    raise LibraryError(f"{title} is already on loan")
member = self.find_member(member_name)
due = today + timedelta(days=LOAN_DAYS)
book.available = False
member.loans.append(Loan(title=title, due=due))
return member.loans[-1]''')),
    dict(return_book=method("return_book(self, title)", '''
book = self.find_book(title)
if book.available:
    raise LibraryError(f"'{title}' isn't on loan")
for member in self.members:
    member.loans = [loan for loan in member.loans if loan.title != title]
book.available = True''')),
    dict(settle=method("settle(self, member_name, today)", '''
member = self.find_member(member_name)
fine = self.fines(today).get(member.name, 0)
while member.loans:
    self.return_book(member.loans[0].title)
return fine''')),
    dict(to_dict=method("to_dict(self)", '''
from dataclasses import asdict
members = []
for member in self.members:
    members.append({"name": member.name,
                    "loans": [{"title": l.title, "due": str(l.due)} for l in member.loans]})
return {"books": [asdict(book) for book in self.books], "members": members}''')),
])
def test_other_correct_solutions_pass(learner, code):
    if "Loan" in code and code["Loan"] == "":
        # Member's type note names Loan, so Loan must come first.
        code = dict(code, Book=PARTS["Book"] + PARTS["Loan"])
    start(learner, "python-classes")
    python_classes.write(learner, **code)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout
