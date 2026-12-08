"""Reference solution for python-classes: a library system built in 6 tasks.

Written the way the lesson teaches, so tests can swap in a single mistaken part with
`write(learner, name=code)`. Top-level parts (classes and functions) live in PARTS; the
Library's methods live in METHODS and are assembled into the class body, so one method can
be swapped too.
"""

from pathlib import Path

HEADER = '''
import json
from dataclasses import dataclass, field
from datetime import date, timedelta

LOAN_DAYS = 14
FINE_PER_DAY = 25
'''

PARTS = {
    "Book": '''
@dataclass
class Book:
    """A book in the library."""
    title: str
    author: str
    year: int
    available: bool = True

    def label(self):
        return f"{self.title} by {self.author} ({self.year})"
''',
    "Member": '''
@dataclass
class Member:
    """Someone who can borrow books."""
    name: str
    loans: list = field(default_factory=list)
''',
    "LibraryError": '''
class LibraryError(Exception):
    """Something the library can't do."""
''',
    "Loan": '''
@dataclass
class Loan:
    """One borrowed book, and the day it must come back."""
    title: str
    due: date
''',
}

METHODS = {
    "__init__": '''
    def __init__(self):
        self.books = []
        self.members = []
''',
    "add_book": '''
    def add_book(self, book):
        self.books.append(book)
''',
    "add_member": '''
    def add_member(self, member):
        self.members.append(member)
''',
    "find_by_author": '''
    def find_by_author(self, author):
        found = []
        for book in self.books:
            if book.author == author:
                found.append(book)
        return found
''',
    "find_book": '''
    def find_book(self, title):
        for book in self.books:
            if book.title == title:
                return book
        raise LibraryError(f"no book called '{title}'")
''',
    "find_member": '''
    def find_member(self, name):
        for member in self.members:
            if member.name == name:
                return member
        raise LibraryError(f"no member called '{name}'")
''',
    "lend": '''
    def lend(self, title, member_name, today):
        book = self.find_book(title)
        member = self.find_member(member_name)
        if not book.available:
            raise LibraryError(f"'{title}' is already on loan")
        loan = Loan(title, today + timedelta(days=LOAN_DAYS))
        member.loans.append(loan)
        book.available = False
        return loan
''',
    "return_book": '''
    def return_book(self, title):
        book = self.find_book(title)
        for member in self.members:
            for loan in member.loans:
                if loan.title == title:
                    member.loans.remove(loan)
                    book.available = True
                    return
        raise LibraryError(f"'{title}' isn't on loan")
''',
    "fines": '''
    def fines(self, today):
        owed = {}
        for member in self.members:
            for loan in member.loans:
                days_late = (today - loan.due).days
                if days_late > 0:
                    owed[member.name] = owed.get(member.name, 0) + days_late * FINE_PER_DAY
        return owed
''',
    "settle": '''
    def settle(self, member_name, today):
        member = self.find_member(member_name)
        fine = self.fines(today).get(member_name, 0)
        for loan in list(member.loans):
            self.return_book(loan.title)
        return fine
''',
    "to_dict": '''
    def to_dict(self):
        books = []
        for book in self.books:
            books.append({"title": book.title, "author": book.author,
                          "year": book.year, "available": book.available})
        members = []
        for member in self.members:
            loans = []
            for loan in member.loans:
                loans.append({"title": loan.title, "due": loan.due.isoformat()})
            members.append({"name": member.name, "loans": loans})
        return {"books": books, "members": members}
''',
}

FUNCTIONS = {
    "library_from_dict": '''
def library_from_dict(data):
    library = Library()
    for item in data["books"]:
        library.add_book(Book(item["title"], item["author"], item["year"], item["available"]))
    for item in data["members"]:
        member = Member(item["name"])
        for loan in item["loans"]:
            member.loans.append(Loan(loan["title"], date.fromisoformat(loan["due"])))
        library.add_member(member)
    return library
''',
}

LIBRARY_HEAD = '''

class Library:
    """A library: its books, its members, and who has borrowed what."""
'''

# What the optional task looks like before it's written (as in the starter).
STUBS = {
    "to_dict": '''
    def to_dict(self):
        """Task 6 (optional)."""
        raise NotImplementedError
''',
    "library_from_dict": '''
def library_from_dict(data):
    """Task 6 (optional)."""
    raise NotImplementedError
''',
}


def build(**replace: str) -> str:
    """The reference solution as text, with some parts or methods replaced.

    A replacement can be any code: "" leaves the part out, and `extra=...` adds code at the end.
    """
    parts = {**PARTS, **{k: v for k, v in replace.items() if k in PARTS}}
    methods = {**METHODS, **{k: v for k, v in replace.items() if k in METHODS}}
    functions = {**FUNCTIONS, **{k: v for k, v in replace.items() if k in FUNCTIONS}}
    library = replace.get("Library", LIBRARY_HEAD + "".join(methods.values()))
    return (HEADER + "".join(parts.values()) + library + "".join(functions.values())
            + replace.get("extra", ""))


SOLUTION = build()


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some parts replaced."""
    (learner / "work/python-classes/solution.py").write_text(build(**replace))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional one is still the starter stub."""
    write(learner, **STUBS)


def break_it(learner: Path) -> None:
    """A wrong solution: find_by_author() prints the books instead of returning them."""
    write(learner, find_by_author='''
    def find_by_author(self, author):
        for book in self.books:
            if book.author == author:
                print(book)
''')
