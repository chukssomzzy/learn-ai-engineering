"""Create the tables"""

import contextlib
import sqlite3

from _checks import (CREATE, COMMIT, TABLES, columns, comma_note_for_columns, database,
                     expect_saved, peek, run, saved, solution, table_names, write)

from course.testing import expect, fail, get_function

STEPS = "lesson.md#task-1-create-the-tables"
NOT_NULL = {"books": ["title", "author"], "members": ["name"]}


@contextlib.contextmanager
def made(tmp_path):
    """Run the learner's create_tables() on a fresh database; check books and members are there."""
    module = solution()
    create_tables = get_function(module, "create_tables")
    with database(tmp_path, module, tables=()) as (path, conn):
        yield from checked(create_tables, path, conn)


def checked(create_tables, path, conn):
    run(create_tables, conn)
    tables = table_names(conn)
    expect(tables, "create_tables(conn) ran, but the database still has no tables. Run one "
           "conn.execute(\"\"\"CREATE TABLE IF NOT EXISTS ...\"\"\") for each table, with the conn "
           "your function is given.", see=CREATE)
    for table in ("books", "members"):
        if table not in tables:
            close = [t for t in tables if t.lower().rstrip("s") == table.rstrip("s")]
            fail(f"create_tables(conn) didn't make a table called {table}. It made: "
                 f"{', '.join(tables)}." + (f" Check the spelling: {table}, all lowercase and plural."
                                            if close else ""), see=STEPS)
        found = columns(conn, table)
        have = list(found)
        needed = TABLES[table][0]
        missing = [c for c in needed if c not in have]
        if missing:
            comma = comma_note_for_columns(create_tables, table, found, missing)
            fail(f"The {table} table has the columns {', '.join(have)}, but it should have "
                 f"{', '.join(needed)}. Missing: {', '.join(missing)}." + (" " + comma if comma else ""),
                 see=STEPS)
    yield path, conn


def test_create_tables_makes_books_and_members(tmp_path):
    """create_tables() makes the books and members tables, with their columns"""
    with made(tmp_path) as (path, conn):
        there = [name for (name,) in saved(path, "SELECT name FROM sqlite_master WHERE type = 'table'")]
        expect("books" in there and "members" in there,
               "create_tables(conn) made the tables for its own connection, but a second connection "
               "can't see them: they were never committed. Don't start a transaction yourself; "
               "if you did, end it with conn.commit().", see=COMMIT)


def test_ids_number_themselves(tmp_path):
    """id is the primary key, so each new book and member gets the next number"""
    with made(tmp_path) as (path, conn):
        for table, sql, rows in [
            ("books", "INSERT INTO books (title, author, year) VALUES (?, ?, ?)",
             [("Dune", "Frank Herbert", 1965), ("Emma", "Jane Austen", 1815)]),
            ("members", "INSERT INTO members (name) VALUES (?)", [("Ada",), ("Grace",)]),
        ]:
            kind, _, pk = columns(conn, table)["id"]
            expect(pk, f"In the {table} table, id isn't the primary key. Write it as "
                   "id INTEGER PRIMARY KEY.", see=CREATE)
            write(conn, sql, rows)
            ids = [i for (i,) in peek(conn, f"SELECT id FROM {table} ORDER BY rowid")]
            if kind != "INTEGER" and None in ids:
                fail(f"New rows in {table} got no id: it's NULL. In SQLite, only a column written "
                     f"exactly INTEGER PRIMARY KEY numbers itself, and yours says {kind} PRIMARY KEY. "
                     "Write id INTEGER PRIMARY KEY.", see=CREATE)
            expect(ids == [1, 2], f"Two new rows in {table} got the ids {ids}, but they should be "
                   "numbered 1 and 2 by SQLite. Write id INTEGER PRIMARY KEY.", see=CREATE)


def test_required_columns_refuse_empty_values(tmp_path):
    """Every book needs a title and an author, and every member a name (NOT NULL)"""
    with made(tmp_path) as (path, conn):
        for table, column, sql, values in [
            ("books", "title", "INSERT INTO books (author, year) VALUES (?, ?)", ("Jane Austen", 1815)),
            ("books", "author", "INSERT INTO books (title, year) VALUES (?, ?)", ("Emma", 1815)),
            ("members", "name", "INSERT INTO members (id) VALUES (?)", (7,)),
        ]:
            try:
                with conn:
                    conn.execute(sql, values)
            except sqlite3.IntegrityError:
                continue
            fail(f"A row in {table} with no {column} was accepted. Every row needs one: write "
                 f"{column} TEXT NOT NULL.", see=CREATE)
        try:
            with conn:
                conn.execute("INSERT INTO books (title, author) VALUES (?, ?)", ("Beowulf", "Unknown"))
        except sqlite3.IntegrityError:
            fail("A book with no year was refused, but a year may be left empty: some books don't "
                 "have one. Write year INTEGER, without NOT NULL.", see=STEPS)


def test_create_tables_twice_keeps_everything(tmp_path):
    """create_tables() can run again on a database that has rows, and changes nothing"""
    with made(tmp_path) as (path, conn):
        write(conn, "INSERT INTO books (id, title, author, year) VALUES (?, ?, ?, ?)",
              [(1, "Dune", "Frank Herbert", 1965)])
        write(conn, "INSERT INTO members (id, name) VALUES (?, ?)", [(1, "Ada")])
        create_tables = get_function(solution(), "create_tables")
        run(create_tables, conn, label="create_tables(conn), run a second time,")
        books = peek(conn, "SELECT id, title FROM books")
        members = peek(conn, "SELECT id, name FROM members")
        expect(books == [(1, "Dune")] and members == [(1, "Ada")],
               "Running create_tables(conn) a second time deleted the rows that were there. Don't "
               "DROP TABLE: CREATE TABLE IF NOT EXISTS leaves a table that's already there alone, "
               "rows and all.", see=STEPS)
        expect_saved("create_tables(conn), run a second time,", path, "SELECT id, title FROM books",
                     [(1, "Dune")])
