"""python-sql: the module's checks, driven through the CLI.

Each mistake variant keeps every other part correct (via python_sql.write), so the check
for the mistaken task is the one that fails and explains itself.
"""

import ast
import re
import sqlite3
import sys

import pytest
from helpers import ROOT, course, load_checks, start
from solutions import python_sql
from solutions.python_sql import BOOKS_AND_MEMBERS, FUNCTIONS, INDEX, LOANS

MODULE = ROOT / "modules/python-sql"

CREATE = FUNCTIONS["create_tables"]
ADD_BOOK = FUNCTIONS["add_book"]
ADD_MEMBER = FUNCTIONS["add_member"]
BOOKS_BY = FUNCTIONS["books_by"]
LEND = FUNCTIONS["lend"]
GIVE_BACK = FUNCTIONS["give_back"]
OVERDUE = FUNCTIONS["overdue"]
PER_MEMBER = FUNCTIONS["loans_per_member"]
MANY = FUNCTIONS["lend_many"]

# The overdue() SQL kept in a variable outside the function: a correct way to write it.
OVERDUE_CONSTANT = '''
OVERDUE_SQL = """
    SELECT members.name, books.title, loans.due
    FROM loans
    JOIN books ON books.id = loans.book_id
    JOIN members ON members.id = loans.member_id
    WHERE loans.due < ?
    ORDER BY loans.due
"""
'''


def check(learner):
    return course(learner, "check", "python-sql")


def fn(signature, body):
    return f"\ndef {signature}:\n" + "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task6_lend_several_books_at_once.py"]


def test_starter_functions_match_the_reference():
    starter = ast.parse((MODULE / "starter/solution.py").read_text())
    names = [n.name for n in starter.body if isinstance(n, ast.FunctionDef)]
    assert names == ["connect", *FUNCTIONS]
    # connect() is given, already written, and identical in behaviour to the reference HEADER.
    assert "def connect(path=\":memory:\"):" in python_sql.HEADER
    assert "conn.row_factory = sqlite3.Row" in (MODULE / "starter/solution.py").read_text()
    assert "PRAGMA foreign_keys = ON" in (MODULE / "starter/solution.py").read_text()


def test_lesson_headings_that_course_testing_links_to_exist():
    lesson = (MODULE / "lesson.md").read_text()
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", lesson, re.MULTILINE), heading


def test_lesson_says_the_module_is_optional_and_what_later_modules_assume():
    lesson = (MODULE / "lesson.md").read_text()
    intro = lesson[:lesson.index("## What a database is")]
    assert "This module is optional" in intro and "## Skip this module?" in intro


def test_lesson_project_examples_are_what_the_reference_gives(tmp_path):
    """The outputs the lesson promises come from the reference solution, run for real."""
    namespace = {"__file__": str(tmp_path / "solution.py")}
    exec(python_sql.SOLUTION, namespace)  # noqa: S102 - our own reference code
    lesson = (MODULE / "lesson.md").read_text()
    g = namespace
    conn = g["connect"]()
    g["create_tables"](conn)
    assert g["add_book"](conn, "The Dispossessed", "Ursula K. Le Guin", 1974) == 1
    assert g["add_book"](conn, "A Wizard of Earthsea", "Ursula K. Le Guin", 1968) == 2
    assert repr(g["books_by"](conn, "Ursula K. Le Guin")) in lesson
    conn = g["connect"]()
    g["create_tables"](conn)
    dune = g["add_book"](conn, "Dune", "Frank Herbert", 1965)
    ada = g["add_member"](conn, "Ada")
    assert g["lend"](conn, dune, ada, "2026-03-01") == 1
    assert repr(g["overdue"](conn, "2026-03-15")) in lesson
    assert repr(g["loans_per_member"](conn)) in lesson
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        g["lend"](conn, 99, ada, "2026-03-20")
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed: loans.book_id"):
        g["lend"](conn, dune, ada, "2026-03-20")


def test_unwritten_functions_are_explained(learner):
    start(learner, "python-sql")
    r = check(learner)
    assert r.returncode == 1 and "isn't written yet" in r.stdout
    assert "Task 1: Create the tables" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-sql")
    python_sql.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 6 (optional): Lend several books at once" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-sql")
    python_sql.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "lend_many() isn't written yet" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-sql")
    python_sql.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "Flann O'Brien" in r.stdout and "?" in r.stdout


# Each entry: (parts to replace, message(s) that must be shown[, message(s) that must not]).
MISTAKES = {
    # Task 1
    "create_no_if_not_exists": (
        dict(create_tables=CREATE.replace("IF NOT EXISTS ", "")),
        ("run a second time, crashed", "Write CREATE TABLE IF NOT EXISTS"),
    ),
    "create_two_statements_in_one_execute": (
        dict(create_tables='''
def create_tables(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, title TEXT NOT NULL,
                                          author TEXT NOT NULL, year INTEGER);
        CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
    """)
'''),
        ("Give each statement its own conn.execute", "one for CREATE TABLE books"),
        ("SQL injection", "f-string"),
    ),
    "create_drops_tables": (
        dict(create_tables=swap(CREATE, "def create_tables(conn):\n",
                                "def create_tables(conn):\n    conn.execute(\"DROP TABLE IF EXISTS loans\")\n"
                                "    conn.execute(\"DROP TABLE IF EXISTS books\")\n"
                                "    conn.execute(\"DROP TABLE IF EXISTS members\")\n")),
        "deleted the rows that were there",
    ),
    "create_int_primary_key": (
        dict(create_tables=CREATE.replace("id INTEGER PRIMARY KEY", "id INT PRIMARY KEY")),
        "only a column written exactly INTEGER PRIMARY KEY numbers itself",
    ),
    "create_id_not_primary": (
        dict(create_tables=CREATE.replace("id INTEGER PRIMARY KEY", "id INTEGER")),
        "id isn't the primary key",
    ),
    "create_title_nullable": (
        dict(create_tables=swap(CREATE, "title TEXT NOT NULL", "title TEXT")),
        "A row in books with no title was accepted",
    ),
    "create_year_not_null": (
        dict(create_tables=swap(CREATE, "year INTEGER", "year INTEGER NOT NULL")),
        "a year may be left empty",
    ),
    "create_singular_table": (
        dict(create_tables=CREATE.replace("books", "book").replace("REFERENCES book ", "REFERENCES book ")),
        "Check the spelling: books",
    ),
    "create_missing_column": (
        dict(create_tables=swap(CREATE, "            author TEXT NOT NULL,\n", "")),
        "Missing: author",
    ),
    "create_not_written": (
        dict(create_tables=fn("create_tables(conn)", "raise NotImplementedError")),
        "create_tables() isn't written yet",
    ),
    # Task 2
    "add_book_fstring": (
        dict(add_book=fn("add_book(conn, title, author, year)", '''
with conn:
    cur = conn.execute(f"INSERT INTO books (title, author, year) VALUES ('{title}', '{author}', {year})")
return cur.lastrowid''')),
        ("'Brien' is part of a value you were given", "builds its SQL text with an f-string"),
    ),
    "add_book_fstring_double_quotes": (
        dict(add_book=fn("add_book(conn, title, author, year)", '''
with conn:
    cur = conn.execute(f'INSERT INTO books (title, author, year) VALUES ("{title}", "{author}", {year})')
return cur.lastrowid''')),
        "'Real' is part of a value you were given",
    ),
    "add_book_escapes_quotes_by_hand": (
        dict(add_book=fn("add_book(conn, title, author, year)", '''
title = title.replace("'", "''")
author = author.replace("'", "''")
with conn:
    cur = conn.execute("INSERT INTO books (title, author, year) VALUES ('" + title + "', '" + author + "', " + str(year) + ")")
return cur.lastrowid''')),
        "builds its SQL text with +",
    ),
    "add_book_no_commit": (
        dict(add_book=swap(ADD_BOOK, '''    with conn:
        cur = conn.execute(
            "INSERT INTO books (title, author, year) VALUES (?, ?, ?)",
            (title, author, year),
        )''', '''    cur = conn.execute(
        "INSERT INTO books (title, author, year) VALUES (?, ?, ?)",
        (title, author, year),
    )''')),
        "a second connection to the same database can't see it",
    ),
    "add_book_no_return": (
        dict(add_book=swap(ADD_BOOK, "    return cur.lastrowid\n", "")),
        "return cur.lastrowid (the id SQLite chose",
    ),
    "add_book_returns_cursor": (
        dict(add_book=swap(ADD_BOOK, "return cur.lastrowid", "return cur")),
        "gave back the cursor itself",
    ),
    "add_book_swapped_columns": (
        dict(add_book=swap(ADD_BOOK, "(title, author, year),", "(author, title, year),")),
        "the values are in the wrong columns",
    ),
    "add_book_own_connection": (
        dict(add_book=fn("add_book(conn, title, author, year)", '''
own = sqlite3.connect("library.db")
own.execute("CREATE TABLE IF NOT EXISTS books (id INTEGER PRIMARY KEY, title, author, year)")
with own:
    cur = own.execute("INSERT INTO books (title, author, year) VALUES (?, ?, ?)", (title, author, year))
return cur.lastrowid''')),
        "Use the conn your function is given",
    ),
    "add_book_closes_connection": (
        dict(add_book=swap(ADD_BOOK, "    return cur.lastrowid", "    conn.close()\n    return cur.lastrowid")),
        "closed the connection it was given",
    ),
    "add_member_missing_comma": (
        dict(add_member=swap(ADD_MEMBER, "(name,)", "(name)")),
        "a tuple with one item needs a comma",
    ),
    "books_by_fstring": (
        dict(books_by=python_sql.FUNCTIONS["books_by"].replace(
            '"SELECT * FROM books WHERE author = ? ORDER BY year", (author,)',
            "f\"SELECT * FROM books WHERE author = '{author}' ORDER BY year\"")),
        ("'Brien' is part of a value you were given",),
    ),
    "books_by_fstring_double_quotes": (
        dict(books_by=swap(BOOKS_BY, '"SELECT * FROM books WHERE author = ? ORDER BY year", (author,)',
                           "f'SELECT * FROM books WHERE author = \"{author}\" ORDER BY year'")),
        "That's SQL injection: anyone who can type a name",
    ),
    "books_by_rows": (
        dict(books_by=swap(BOOKS_BY, "return [dict(row) for row in rows]", "return rows")),
        "a list of sqlite3.Row objects, not dictionaries",
    ),
    "books_by_tuples": (
        dict(books_by=swap(BOOKS_BY, "return [dict(row) for row in rows]", "return [tuple(row) for row in rows]")),
        "a list of tuples",
    ),
    "books_by_cursor": (
        dict(books_by=fn("books_by(conn, author)",
                         'return conn.execute("SELECT * FROM books WHERE author = ? ORDER BY year", (author,))')),
        "gave back the cursor that execute() makes",
    ),
    "books_by_fetchone": (
        dict(books_by=fn("books_by(conn, author)", '''
row = conn.execute("SELECT * FROM books WHERE author = ? ORDER BY year", (author,)).fetchone()
return dict(row)''')),
        "fetchall(), not fetchone()",
    ),
    "books_by_no_order": (
        dict(books_by=swap(BOOKS_BY, " ORDER BY year", "")),
        "Rows come back in any order unless you ask",
    ),
    "books_by_newest_first": (
        dict(books_by=swap(BOOKS_BY, "ORDER BY year", "ORDER BY year DESC")),
        "newest first",
    ),
    "books_by_no_where": (
        dict(books_by=fn("books_by(conn, author)", '''
rows = conn.execute("SELECT * FROM books ORDER BY year").fetchall()
return [dict(row) for row in rows]''')),
        "gave back every book in the library",
    ),
    "books_by_some_columns": (
        dict(books_by=swap(BOOKS_BY, "SELECT * FROM", "SELECT title, year FROM")),
        "Each should have exactly the keys 'id', 'title', 'author', 'year'",
    ),
    "books_by_changes_row_factory": (
        dict(books_by=fn("books_by(conn, author)", '''
conn.row_factory = None
rows = conn.execute("SELECT * FROM books WHERE author = ? ORDER BY year", (author,)).fetchall()
return rows''')),
        "Don't change conn.row_factory",
    ),
    # Task 3
    "loans_no_references": (
        dict(create_tables="\ndef create_tables(conn):" + BOOKS_AND_MEMBERS + swap(
            LOANS, "UNIQUE REFERENCES books (id)", "UNIQUE") + INDEX),
        "book_id isn't linked to books",
    ),
    "loans_not_unique": (
        dict(create_tables=CREATE.replace("NOT NULL UNIQUE REFERENCES", "NOT NULL REFERENCES")),
        "let book 1 be on loan twice at once",
    ),
    "loans_missing": (
        dict(create_tables="\ndef create_tables(conn):" + BOOKS_AND_MEMBERS),
        ("create_tables() doesn't make a loans table yet", "that's step 1 of Task 3"),
    ),
    "lend_swallows_errors": (
        dict(lend=fn("lend(conn, book_id, member_id, due)", '''
try:
    with conn:
        cur = conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (book_id, member_id, due))
except sqlite3.IntegrityError:
    return None
return cur.lastrowid''')),
        "your code caught it and hid it",
    ),
    "lend_swapped": (
        dict(lend=swap(LEND, "(book_id, member_id, due),", "(member_id, book_id, due),")),
        "the book and the member are swapped",
    ),
    "lend_no_commit": (
        dict(lend=swap(LEND, '''    with conn:
        cur = conn.execute(
            "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
            (book_id, member_id, due),
        )''', '''    cur = conn.execute(
        "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
        (book_id, member_id, due),
    )''')),
        "the change was never committed",
    ),
    "give_back_no_where": (
        dict(give_back=fn("give_back(conn, book_id)", '''
with conn:
    conn.execute("DELETE FROM loans")''')),
        "A DELETE without a WHERE deletes every row",
    ),
    "give_back_loan_id": (
        dict(give_back=swap(GIVE_BACK, "WHERE book_id = ?", "WHERE id = ?")),
        "WHERE id = ? compares the loan's own id",
    ),
    "give_back_deletes_the_book": (
        dict(give_back=swap(GIVE_BACK, "DELETE FROM loans WHERE book_id = ?", "DELETE FROM books WHERE id = ?")),
        "give_back() should delete the loan, from the loans table",
    ),
    "give_back_no_commit": (
        dict(give_back=fn("give_back(conn, book_id)", 'conn.execute("DELETE FROM loans WHERE book_id = ?", (book_id,))')),
        "the change was never committed",
    ),
    # Task 4
    "overdue_on_the_day": (
        dict(overdue=swap(OVERDUE, "loans.due < ?", "loans.due <= ?")),
        "it's due today, so it isn't late yet",
    ),
    "overdue_wrong_way_round": (
        dict(overdue=swap(OVERDUE, "loans.due < ?", "loans.due > ?")),
        "isn't due until after",
    ),
    "overdue_no_order": (
        dict(overdue=swap(OVERDUE, "        ORDER BY loans.due\n", "")),
        "Add ORDER BY loans.due",
    ),
    "overdue_wrong_on": (
        dict(overdue=swap(OVERDUE, "members.id = loans.member_id", "members.id = loans.book_id")),
        "that's not a real loan",
    ),
    "overdue_no_on": (
        dict(overdue=swap(OVERDUE, "JOIN books ON books.id = loans.book_id", "JOIN books")),
        "A JOIN without ON pairs every loan with every row",
    ),
    "overdue_wrong_keys": (
        dict(overdue=swap(OVERDUE, "SELECT members.name, books.title, loans.due",
                          "SELECT members.name AS member, books.title, loans.due")),
        "Each should have exactly the keys 'name', 'title', 'due'",
    ),
    "overdue_rows": (
        dict(overdue=swap(OVERDUE, "return [dict(row) for row in rows]", "return rows")),
        "a list of sqlite3.Row objects",
    ),
    "overdue_fstring": (
        dict(overdue=swap(OVERDUE, '''        WHERE loans.due < ?
        ORDER BY loans.due
    """, (today,))''', '''        WHERE loans.due < '{today}'
        ORDER BY loans.due
    """.format(today=today))''')),
        "overdue() builds its SQL text with .format()",
    ),
    "overdue_in_python": (
        dict(overdue=fn("overdue(conn, today)", '''
result = []
for loan in conn.execute("SELECT * FROM loans ORDER BY due").fetchall():
    if loan["due"] < today:
        book = conn.execute("SELECT title FROM books WHERE id = ?", (loan["book_id"],)).fetchone()
        member = conn.execute("SELECT name FROM members WHERE id = ?", (loan["member_id"],)).fetchone()
        result.append({"name": member["name"], "title": book["title"], "due": loan["due"]})
return result''')),
        "overdue() doesn't use JOIN",
    ),
    # Task 5
    "per_member_inner_join": (
        dict(loans_per_member=swap(PER_MEMBER, "LEFT JOIN", "JOIN")),
        "Linus is missing",
    ),
    "per_member_count_star": (
        dict(loans_per_member=swap(PER_MEMBER, "COUNT(loans.id)", "COUNT(*)")),
        "COUNT(*) counts rows",
    ),
    "per_member_group_by_name": (
        dict(loans_per_member=swap(PER_MEMBER, "GROUP BY members.id", "GROUP BY members.name")),
        "the two members called Ada were counted together",
    ),
    "per_member_no_order": (
        dict(loans_per_member=swap(PER_MEMBER, "        ORDER BY on_loan DESC, members.name\n", "")),
        "ORDER BY on_loan DESC, members.name",
    ),
    "per_member_wrong_key": (
        dict(loans_per_member=swap(PER_MEMBER, "AS on_loan", "AS loans").replace("ORDER BY on_loan", "ORDER BY loans")),
        "Each should have exactly the keys 'name', 'on_loan'",
    ),
    "per_member_in_python": (
        dict(loans_per_member=fn("loans_per_member(conn)", '''
result = []
for member in conn.execute("SELECT * FROM members").fetchall():
    count = conn.execute("SELECT COUNT(*) FROM loans WHERE member_id = ?", (member["id"],)).fetchone()[0]
    result.append({"name": member["name"], "on_loan": count})
return sorted(result, key=lambda r: (-r["on_loan"], r["name"]))''')),
        "loans_per_member() doesn't use GROUP BY",
    ),
    "no_index": (
        dict(create_tables="\ndef create_tables(conn):" + BOOKS_AND_MEMBERS + LOANS),
        "create_tables() doesn't make an index on loans (member_id) yet",
    ),
    "index_wrong_column": (
        dict(create_tables=CREATE.replace("ON loans (member_id)", "ON loans (due)")),
        "Your index loans_by_member is on loans (due)",
    ),
    "index_no_if_not_exists": (
        dict(create_tables=CREATE.replace("CREATE INDEX IF NOT EXISTS", "CREATE INDEX")),
        "index loans_by_member already exists",
    ),
    "index_made_while_counting": (
        dict(create_tables="\ndef create_tables(conn):" + BOOKS_AND_MEMBERS + LOANS,
             loans_per_member=swap(PER_MEMBER, "def loans_per_member(conn):\n",
                                   "def loans_per_member(conn):\n" + INDEX.lstrip("\n"))),
        "only made when loans_per_member() runs",
    ),
    # A missing comma in CREATE TABLE: a syntax error, or a type that swallows the next column.
    "create_missing_comma_after_not_null": (
        dict(create_tables=swap(CREATE, "title TEXT NOT NULL,", "title TEXT NOT NULL")),
        ("This is probably a missing comma between two columns", "`author TEXT NOT NULL,`",
         "doesn't end with a comma"),
        "look for a misspelt keyword",
    ),
    "create_missing_comma_after_primary_key": (
        dict(create_tables=swap(CREATE, "id INTEGER PRIMARY KEY,\n            name TEXT NOT NULL",
                                "id INTEGER PRIMARY KEY\n            name TEXT NOT NULL")),
        ("This is probably a missing comma between two columns", "`name TEXT NOT NULL`"),
    ),
    "create_missing_comma_in_loans": (
        dict(create_tables=swap(CREATE, "REFERENCES books (id),", "REFERENCES books (id)")),
        ("This is probably a missing comma between two columns", "`member_id INTEGER NOT NULL"),
    ),
    "create_missing_comma_swallowed_by_type": (
        dict(create_tables=swap(CREATE, "title TEXT NOT NULL,\n            author TEXT NOT NULL,",
                                "title TEXT\n            author TEXT NOT NULL,")),
        ("Missing: author", "This is probably a missing comma between two columns", "`author TEXT NOT NULL,`"),
    ),
    "create_missing_comma_swallowed_in_loans": (
        dict(create_tables=swap(CREATE, "member_id INTEGER NOT NULL REFERENCES members (id),\n            due TEXT NOT NULL",
                                "member_id INTEGER\n            due TEXT NOT NULL")),
        ("Missing: due", "This is probably a missing comma between two columns", "`due TEXT NOT NULL`"),
    ),
    # Task 1 again: rules that are in the lesson
    "loans_book_id_nullable": (
        dict(create_tables=swap(CREATE, "book_id INTEGER NOT NULL UNIQUE", "book_id INTEGER UNIQUE")),
        "A loan with no book_id was accepted",
    ),
    "loans_due_nullable": (
        dict(create_tables=swap(CREATE, "due TEXT NOT NULL", "due TEXT")),
        "A loan with no due was accepted",
    ),
    # A syntax error that is not a missing comma between columns gets the general message.
    "overdue_where_without_value": (
        dict(overdue=swap(OVERDUE, "loans.due < ?", "loans.due <")),
        "The SQL has a mistake just before 'ORDER'",
        "This is probably a missing comma",
    ),
    # Task 2: values in the wrong shape, and SQL kept in a variable
    "give_back_missing_comma": (
        dict(give_back=swap(GIVE_BACK, "(book_id,)", "(book_id)")),
        ("(book_id,), not (book_id)", "a tuple with one item needs a comma"),
    ),
    "books_by_variable_percent": (
        dict(books_by=fn("books_by(conn, author)", '''
sql = "SELECT * FROM books WHERE author = '%s' ORDER BY year"
rows = conn.execute(sql % author).fetchall()
return [dict(row) for row in rows]''')),
        "builds its SQL text with %",
    ),
    "books_by_variable_plus_equals": (
        dict(books_by=fn("books_by(conn, author)", '''
sql = "SELECT * FROM books WHERE author = '"
sql += author
sql += "' ORDER BY year"
rows = conn.execute(sql).fetchall()
return [dict(row) for row in rows]''')),
        "builds its SQL text with +=",
    ),
    "books_by_variable_reassigned": (
        dict(books_by=fn("books_by(conn, author)", '''
sql = "SELECT * FROM books WHERE author = "
sql = sql + '"' + author + '"'
rows = conn.execute(sql).fetchall()
return [dict(row) for row in rows]''')),
        "builds its SQL text with +",
    ),
    "books_by_variable_format": (
        dict(books_by=fn("books_by(conn, author)", '''
sql = "SELECT * FROM books WHERE author = '{}' ORDER BY year"
rows = conn.execute(sql.format(author)).fetchall()
return [dict(row) for row in rows]''')),
        "builds its SQL text with .format()",
    ),
    "books_by_variable_in_fstring": (
        dict(books_by=fn("books_by(conn, author)", '''
start = "SELECT * FROM books"
rows = conn.execute(f"{start} WHERE author = '{author}' ORDER BY year").fetchall()
return [dict(row) for row in rows]''')),
        "builds its SQL text with an f-string",
    ),
    # Task 3: a plain INSERT that quietly skips the bad row
    "lend_or_ignore": (
        dict(lend=swap(LEND, "INSERT INTO loans", "INSERT OR IGNORE INTO loans")),
        ("Your SQL says OR IGNORE, OR REPLACE or ON CONFLICT", "Write a plain INSERT"),
        "your code caught it and hid it",
    ),
    # Task 4: the day sneaks into the SQL in a way the code check can't see
    "overdue_question_mark_replaced": (
        dict(overdue=fn("overdue(conn, today)", '''
sql = """
    SELECT members.name, books.title, loans.due
    FROM loans
    JOIN books ON books.id = loans.book_id
    JOIN members ON members.id = loans.member_id
    WHERE loans.due < ?
    ORDER BY loans.due
"""
rows = conn.execute(sql.replace("?", "'" + today + "'")).fetchall()
return [dict(row) for row in rows]''')),
        "The day was read as SQL",
        "builds its SQL text",
    ),
    # Task 5: rules in create_tables that break the checks' own example rows
    "members_name_unique": (
        dict(create_tables=swap(CREATE, "name TEXT NOT NULL", "name TEXT NOT NULL UNIQUE")),
        "take UNIQUE off name",
    ),
    "books_by_extra_column": (
        dict(create_tables=swap(CREATE, "year INTEGER\n", "year INTEGER,\n            notes TEXT\n")),
        ("Yours has an extra key, 'notes'", "list the columns you want after SELECT"),
    ),
}


def as_tuple(text):
    """One string, or a tuple of them, as a tuple."""
    return (text,) if isinstance(text, str) else text


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message, *wrong = MISTAKES[name]
    start(learner, "python-sql")
    python_sql.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for m in as_tuple(message):  # one message, or several that must all be shown
        assert m in r.stdout, r.stdout
    for w in as_tuple(wrong[0]) if wrong else ():
        assert w not in r.stdout, r.stdout


@pytest.mark.parametrize("old, new, column", [
    ("title TEXT NOT NULL,", "title TEXT NOT NULL", "author TEXT NOT NULL,"),   # syntax error
    ("title TEXT NOT NULL,\n            author TEXT NOT NULL,",
     "title TEXT\n            author TEXT NOT NULL,", "author TEXT NOT NULL,"),   # swallowed by the type
])
def test_missing_comma_names_the_line_it_is_on(learner, old, new, column):
    start(learner, "python-sql")
    python_sql.write(learner, create_tables=swap(CREATE, old, new))
    r = check(learner)
    lines = (learner / "work/python-sql/solution.py").read_text().splitlines()
    number = next(i for i, line in enumerate(lines, 1) if line.strip() == column)
    assert f"Line {number} of work/python-sql/solution.py is `{column}`" in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the functions must pass too.
    dict(create_tables=fn("create_tables(conn)", '''
with conn:
    conn.execute("create table if not exists books (id integer primary key autoincrement, title text not null, author text not null, year integer)")
    conn.execute("create table if not exists members (id integer primary key, name text not null)")
    conn.execute("""create table if not exists loans (
        id integer primary key,
        book_id integer not null unique,
        member_id integer not null,
        due text not null,
        foreign key (book_id) references books,
        foreign key (member_id) references members (id))""")
    conn.execute("create index if not exists idx_loans_member_due on loans (member_id, due)")''')),
    dict(add_book=fn("add_book(conn, title, author, year)", '''
cur = conn.cursor()
cur.execute("INSERT INTO books (title, author, year) VALUES (:title, :author, :year)",
            {"title": title, "author": author, "year": year})
conn.commit()
return cur.lastrowid''')),
    dict(add_member=fn("add_member(conn, name)", '''
with conn:
    return conn.execute("INSERT INTO members (name) VALUES (?)", [name]).lastrowid''')),
    dict(books_by=fn("books_by(conn, author)", '''
sql = "SELECT * FROM books " + "WHERE author = ? " + "ORDER BY year"
return [dict(row) for row in conn.execute(sql, (author,)).fetchall()]''')),
    dict(books_by=fn("books_by(conn, author)", '''
books = []
for row in conn.execute("SELECT id, title, author, year FROM books WHERE author = ? ORDER BY year ASC", (author,)):
    books.append({"id": row["id"], "title": row["title"], "author": row["author"], "year": row["year"]})
return books''')),
    dict(lend=fn("lend(conn, book_id, member_id, due)", '''
cur = conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (book_id, member_id, due))
conn.commit()
return cur.lastrowid''')),
    dict(overdue=fn("overdue(conn, today)", '''
rows = conn.execute("""
    SELECT m.name AS name, b.title AS title, l.due AS due
    FROM members m
    INNER JOIN loans l ON l.member_id = m.id
    INNER JOIN books b ON l.book_id = b.id
    WHERE l.due < :today
    ORDER BY l.due ASC
""", {"today": today}).fetchall()
return [dict(r) for r in rows]''')),
    dict(loans_per_member=fn("loans_per_member(conn)", '''
sql = """
    SELECT members.name AS name, COUNT(loans.member_id) AS on_loan
    FROM members LEFT OUTER JOIN loans ON members.id = loans.member_id
    GROUP BY members.id, members.name
    ORDER BY COUNT(loans.member_id) DESC, members.name ASC
"""
return [dict(row) for row in conn.execute(sql).fetchall()]''')),
    dict(overdue=OVERDUE_CONSTANT + fn("overdue(conn, today)", '''
return [dict(row) for row in conn.execute(OVERDUE_SQL, (today,)).fetchall()]''')),
    dict(books_by=fn("books_by(conn, author)", '''
sql = "SELECT * FROM books WHERE author = ?"
sql += " ORDER BY year"
if not author:
    raise ValueError(f"can't delete or update a book with no author: {author!r}")
return [dict(row) for row in conn.execute(sql, (author,)).fetchall()]''')),
    dict(books_by=fn("books_by(conn, author)", '''
rows = conn.execute("SELECT * FROM books WHERE author = ? ORDER BY year", (author,)).fetchall()
label = f"found {len(rows)} in {rows}"
count = len(rows) + 1
return [dict(row) for row in rows + []]''')),
    dict(lend_many=fn("lend_many(conn, book_ids, member_id, due)", '''
with conn:
    conn.executemany(
        "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
        [(book_id, member_id, due) for book_id in book_ids],
    )''')),
], ids=["create_lowercase_table_constraints", "add_book_named_params_commit", "add_member_list_param",
        "books_by_split_sql_text", "books_by_loop", "lend_commit", "overdue_aliases_named", "per_member_outer_join",
        "overdue_sql_in_a_module_constant", "books_by_sql_built_from_constants_and_prose_fstring",
        "books_by_names_that_hold_query_results",
        "lend_many_executemany"])
def test_other_correct_solutions_pass(learner, code):
    start(learner, "python-sql")
    python_sql.write(learner, **code)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "many_calls_lend": (fn("lend_many(conn, book_ids, member_id, due)", '''
for book_id in book_ids:
    lend(conn, book_id, member_id, due)'''), "Your lend_many() calls lend(), which commits each loan"),
    "many_commit_each": (fn("lend_many(conn, book_ids, member_id, due)", '''
for book_id in book_ids:
    with conn:
        conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (book_id, member_id, due))'''),
                         "Each loan was committed on its own"),
    "many_no_rollback": (fn("lend_many(conn, book_ids, member_id, due)", '''
for book_id in book_ids:
    conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (book_id, member_id, due))
conn.commit()'''), "they're still pending"),
    "many_swallows": (swap(MANY, '''    with conn:
        for book_id in book_ids:
            conn.execute(
                "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
                (book_id, member_id, due),
            )''', '''    try:
        with conn:
            for book_id in book_ids:
                conn.execute(
                    "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
                    (book_id, member_id, due),
                )
    except sqlite3.IntegrityError:
        return False'''), "instead of raising the IntegrityError"),
    "many_skips_bad_books": (fn("lend_many(conn, book_ids, member_id, due)", '''
for book_id in book_ids:
    try:
        lend(conn, book_id, member_id, due)
    except sqlite3.IntegrityError:
        pass'''), "should lend none of the books"),
    "many_value_error": (swap(MANY, '''    with conn:
        for book_id in book_ids:
            conn.execute(
                "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
                (book_id, member_id, due),
            )''', '''    try:
        with conn:
            for book_id in book_ids:
                conn.execute(
                    "INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
                    (book_id, member_id, due),
                )
    except sqlite3.IntegrityError as err:
        raise ValueError(f"can't lend those books: {err}") from err'''),
                         "don't catch it or swap it for another error"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    code, message = OPTIONAL_MISTAKES[name]
    start(learner, "python-sql")
    python_sql.write(learner, lend_many=code)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert message in r.stdout, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout, r.stdout


def checks_module():
    """Import the module's _checks.py, for the fast checks that don't need the CLI."""
    return load_checks(MODULE)


def crash_message(c, args):
    """What explain_crash tells the learner for a 'one statement at a time' error."""
    exc = sqlite3.ProgrammingError("You can only execute one statement at a time.")
    with pytest.raises(AssertionError) as caught:
        c.explain_crash("add_book(conn, ...)", exc, args)
    return caught.value.friendly, caught.value.see


def test_two_statements_with_no_semicolon_in_a_value_are_not_called_injection():
    c = checks_module()
    for args in [("conn",), ("conn", "Dune", "Frank Herbert", 1965)]:
        message, see = crash_message(c, args)
        assert "Give each statement its own conn.execute" in message
        assert "injection" not in message
        assert see == "lesson.md#reading-an-error"


def test_two_statements_with_a_semicolon_in_a_value_are_still_called_injection():
    c = checks_module()
    message, see = crash_message(c, ("conn", "Robert'); DROP TABLE books; --", "Bobby Tables", 2007))
    assert "SQL injection" in message
    assert see == "lesson.md#parameters-never-build-sql-from-strings"


def test_crash_links_point_at_real_lesson_headings():
    c = checks_module()
    lesson = (MODULE / "lesson.md").read_text()
    slugs = {re.sub(r"[^a-z0-9 -]", "", h.lower()).strip().replace(" ", "-")
             for h in re.findall(r"^#{2,3} (.+)$", lesson, re.MULTILINE)}
    for kind, needle, why, see in c.CRASHES:
        assert see.removeprefix("lesson.md#") in slugs, (needle, see)
