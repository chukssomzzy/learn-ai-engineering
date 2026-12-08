"""A library system: books, members, loans and overdue fines.

Each task in the lesson's "Your project" section adds to this file.
Write each class where its comment says, and replace each `raise NotImplementedError`
with your own code.
Try your code with:   python -i work/python-classes/solution.py
Check your work with: uv run course check python-classes
"""

import json
from dataclasses import dataclass, field
from datetime import date, timedelta

# How many days a member may keep a book (Task 4).
LOAN_DAYS = 14

# The fine for each day a book is late, in cents (Task 5).
FINE_PER_DAY = 25


# Task 1: write the Book dataclass here.


# Task 2: write the Member dataclass here.


# Task 3: write the LibraryError class here.


# Task 4: write the Loan dataclass here.


class Library:
    """A library: its books, its members, and who has borrowed what."""

    # Task 2
    def __init__(self):
        """Start with no books and no members: self.books and self.members, two empty lists."""
        raise NotImplementedError

    # Task 2
    def add_book(self, book):
        """Add a Book to self.books. Gives back nothing."""
        raise NotImplementedError

    # Task 2
    def add_member(self, member):
        """Add a Member to self.members. Gives back nothing."""
        raise NotImplementedError

    # Task 2
    def find_by_author(self, author):
        """Return a NEW list of the Book objects by `author`, in the order they were added.

        library.find_by_author("Jane Austen") -> [Book(title='Emma', ...), Book(title='Persuasion', ...)]
        library.find_by_author("Nobody") -> []
        """
        raise NotImplementedError

    # Task 3
    def find_book(self, title):
        """Return the Book with this title, or raise LibraryError:

        library.find_book("Emma") -> Book(title='Emma', author='Jane Austen', year=1815, available=True)
        library.find_book("Nope") -> LibraryError: no book called 'Nope'
        """
        raise NotImplementedError

    # Task 3
    def find_member(self, name):
        """Return the Member with this name, or raise LibraryError:

        library.find_member("Ada") -> Member(name='Ada', loans=[])
        library.find_member("Zed") -> LibraryError: no member called 'Zed'
        """
        raise NotImplementedError

    # Task 4
    def lend(self, title, member_name, today):
        """Lend a book to a member. `today` is a date. Return the new Loan.

        The Loan is due LOAN_DAYS days after today. Add it to the member's loans, and mark the
        book as not available. Raise LibraryError (and change nothing) if the book or the member
        doesn't exist, or if the book is already on loan:
            LibraryError: 'Dune' is already on loan

        library.lend("Dune", "Ada", date(2024, 3, 1)) -> Loan(title='Dune', due=datetime.date(2024, 3, 15))
        """
        raise NotImplementedError

    # Task 4
    def return_book(self, title):
        """A book comes back: take its Loan off the member who has it, and mark it available.

        Raise LibraryError if there's no such book, or if it isn't on loan:
            LibraryError: 'Dune' isn't on loan
        Gives back nothing.
        """
        raise NotImplementedError

    # Task 5
    def fines(self, today):
        """Return a dictionary of member name -> fine in cents, for loans still out after their due date.

        Each day late costs FINE_PER_DAY. A book due today isn't late yet. Leave out members who owe nothing.

        library.fines(date(2024, 3, 20)) -> {"Ada": 125}     (Dune was due on March 15: 5 days late)
        """
        raise NotImplementedError

    # Task 5
    def settle(self, member_name, today):
        """The member returns every book they have. Return the fine they owe (0 if none).

        library.settle("Ada", date(2024, 3, 20)) -> 125, and Ada has no loans left.
        """
        raise NotImplementedError

    # Task 6 (optional)
    def to_dict(self):
        """Return the whole library as plain dictionaries and lists, ready for json.dumps():

        {"books": [{"title": "Dune", "author": "Frank Herbert", "year": 1965, "available": False}, ...],
         "members": [{"name": "Ada", "loans": [{"title": "Dune", "due": "2024-03-15"}]}, ...]}
        """
        raise NotImplementedError


# Task 6 (optional)
def library_from_dict(data):
    """Build a new Library from a dictionary made by to_dict(): the same books, members and loans.

    Each due date comes back as a date, not text.
    """
    raise NotImplementedError
