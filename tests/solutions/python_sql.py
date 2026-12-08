"""Reference solution for python-sql: a library database built in 6 tasks.

Written the way the lesson teaches, so tests can swap in a single mistaken
function with `write(learner, name=code)`. `connect()` is in HEADER because the
starter gives it to the learner already written.
"""

from pathlib import Path

HEADER = '''
import sqlite3
from pathlib import Path

HERE = Path(__file__).parent


def connect(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
'''

# The three statements create_tables() runs at the end of Task 1, Task 3 and Task 5.
BOOKS_AND_MEMBERS = '''
    conn.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            year INTEGER
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL
        )
    """)
'''
LOANS = '''
    conn.execute("""
        CREATE TABLE IF NOT EXISTS loans (
            id INTEGER PRIMARY KEY,
            book_id INTEGER NOT NULL UNIQUE REFERENCES books (id),
            member_id INTEGER NOT NULL REFERENCES members (id),
            due TEXT NOT NULL
        )
    """)
'''
INDEX = '''
    conn.execute("CREATE INDEX IF NOT EXISTS loans_by_member ON loans (member_id)")
'''

FUNCTIONS = {
    "create_tables": "\ndef create_tables(conn):" + BOOKS_AND_MEMBERS + LOANS + INDEX,
    "add_book": '''
def add_book(conn, title, author, year):
    with conn:
        cur = conn.execute(
            "INSERT INTO books (title, author, year) VALUES (?, ?, ?)",
            (title, author, year),
        )
    return cur.lastrowid
''',
    "add_member": '''
def add_member(conn, name):
    with conn:
        cur = conn.execute("INSERT INTO members (name) VALUES (?)", (name,))
    return cur.lastrowid
''',
    "books_by": '''
def books_by(conn, author):
    rows = conn.execute(
        "SELECT * FROM books WHERE author = ? ORDER BY year", (author,)
    ).fetchall()
    return [dict(row) for row in rows]
''',
    "lend": '''
def lend(conn, book_id, member_id, due):
    with conn:
        cur = conn.execute(
            "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
            (book_id, member_id, due),
        )
    return cur.lastrowid
''',
    "give_back": '''
def give_back(conn, book_id):
    with conn:
        conn.execute("DELETE FROM loans WHERE book_id = ?", (book_id,))
''',
    "overdue": '''
def overdue(conn, today):
    rows = conn.execute("""
        SELECT members.name, books.title, loans.due
        FROM loans
        JOIN books ON books.id = loans.book_id
        JOIN members ON members.id = loans.member_id
        WHERE loans.due < ?
        ORDER BY loans.due
    """, (today,)).fetchall()
    return [dict(row) for row in rows]
''',
    "loans_per_member": '''
def loans_per_member(conn):
    rows = conn.execute("""
        SELECT members.name, COUNT(loans.id) AS on_loan
        FROM members
        LEFT JOIN loans ON loans.member_id = members.id
        GROUP BY members.id
        ORDER BY on_loan DESC, members.name
    """).fetchall()
    return [dict(row) for row in rows]
''',
    "lend_many": '''
def lend_many(conn, book_ids, member_id, due):
    with conn:
        for book_id in book_ids:
            conn.execute(
                "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
                (book_id, member_id, due),
            )
''',
}

# What the optional task looks like before it's written (as in the starter).
STUBS = {
    "lend_many": '''
def lend_many(conn, book_ids, member_id, due):
    """Lend every book in book_ids to the member: all of them, or none."""
    raise NotImplementedError
''',
}

SOLUTION = HEADER + "".join(FUNCTIONS.values())


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some parts replaced."""
    parts = {**FUNCTIONS, **replace}
    (learner / "work/python-sql/solution.py").write_text(HEADER + "".join(parts.values()))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional one is still the starter stub."""
    write(learner, **STUBS)


def break_it(learner: Path) -> None:
    """A wrong solution: books_by() builds its SQL with an f-string."""
    write(learner, books_by='''
def books_by(conn, author):
    rows = conn.execute(f"SELECT * FROM books WHERE author = '{author}' ORDER BY year").fetchall()
    return [dict(row) for row in rows]
''')
