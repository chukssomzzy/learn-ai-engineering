"""Library database: books, members and loans, kept in SQLite.

Each task in the lesson's "Your project" section adds to this file.
Replace each `raise NotImplementedError` with your own code.
Try your functions with:  python -i work/python-sql/solution.py
Check your work with:     uv run course check python-sql

Every function takes `conn`, an open connection to the database, as its first
argument. Use that connection: don't connect to a database yourself, and don't
close it. Dates are text in the form "YYYY-MM-DD", such as "2026-03-15".
"""

import sqlite3
from pathlib import Path

HERE = Path(__file__).parent


# Already written: read it, but you don't need to change it.
def connect(path=":memory:"):
    """Open the database at `path` and return the connection.

    ":memory:" (the default) makes a fresh, empty database that only lasts until you
    exit(), which is just right for trying your functions:
        >>> conn = connect()
        >>> create_tables(conn)
    Rows come back as sqlite3.Row (dict(row) turns one into a dictionary), and
    foreign keys are checked. The checks open their databases exactly like this.
    """
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# Tasks 1, 3 and 5
def create_tables(conn):
    """Create the library's tables, if they aren't there yet. Never delete what's there.

    Task 1: books   (id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL, year INTEGER)
            members (id INTEGER PRIMARY KEY, name TEXT NOT NULL)
    Task 3: loans   (id, book_id, member_id, due): book_id and member_id point at
            books and members (REFERENCES), and a book can only be on loan once (UNIQUE).
    Task 5: an index on loans (member_id).
    """
    raise NotImplementedError


# Task 2
def add_book(conn, title, author, year):
    """Add a book, save it for good, and return its new id.

    add_book(conn, "Dune", "Frank Herbert", 1965) -> 1
    """
    raise NotImplementedError


# Task 2
def add_member(conn, name):
    """Add a member, save it for good, and return their new id.

    add_member(conn, "Ada") -> 1
    """
    raise NotImplementedError


# Task 2
def books_by(conn, author):
    """Return the author's books as a list of dictionaries, oldest first.

    books_by(conn, "Ursula K. Le Guin")
      -> [{"id": 2, "title": "A Wizard of Earthsea", "author": "Ursula K. Le Guin", "year": 1968},
          {"id": 1, "title": "The Dispossessed", "author": "Ursula K. Le Guin", "year": 1974}]
    """
    raise NotImplementedError


# Task 3
def lend(conn, book_id, member_id, due):
    """Lend a book to a member until `due`, save it for good, and return the loan's id.

    An unknown book or member, or a book that's already on loan, raises
    sqlite3.IntegrityError (the database refuses it: let the error through).

    lend(conn, 1, 2, "2026-03-20") -> 1
    """
    raise NotImplementedError


# Task 3
def give_back(conn, book_id):
    """The book has come back: delete its loan (only that one!) and save.

    A book that isn't on loan: nothing happens.
    """
    raise NotImplementedError


# Task 4
def overdue(conn, today):
    """Return the loans due BEFORE `today` as dictionaries, oldest due date first.

    Each dictionary has the member's name, the book's title and the due date:
    overdue(conn, "2026-03-15")
      -> [{"name": "Ada", "title": "Dune", "due": "2026-03-01"},
          {"name": "Grace", "title": "Emma", "due": "2026-03-14"}]
    A book due today isn't overdue yet.
    """
    raise NotImplementedError


# Task 5
def loans_per_member(conn):
    """Return how many books each member has on loan: every member, even with 0.

    Most loans first; members with the same number in name order (A to Z):
    loans_per_member(conn)
      -> [{"name": "Ada", "on_loan": 2}, {"name": "Grace", "on_loan": 1},
          {"name": "Linus", "on_loan": 0}]
    """
    raise NotImplementedError


# Task 6 (optional)
def lend_many(conn, book_ids, member_id, due):
    """Lend every book in book_ids to the member: all of them, or none.

    If any book can't be lent (it's already on loan, or doesn't exist), none of them
    are lent, and the sqlite3.IntegrityError goes up to the caller.

    lend_many(conn, [1, 2, 3], 2, "2026-03-20") -> None (and three new loans)
    """
    raise NotImplementedError
