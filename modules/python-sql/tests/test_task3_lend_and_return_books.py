"""Lend and return books"""

import sqlite3

from _checks import (CHANGE, CREATE, FOREIGN, INSERT, TASK3, columns, comma_note_for_columns,
                     database, expect_id, expect_saved, peek, refuses, run, seed, solution,
                     table_names, uses_placeholders)

from course.testing import expect, fail, get_function

STEPS = TASK3
LOANS = "SELECT id, book_id, member_id, due FROM loans ORDER BY id"
BOOKS = [(1, "Dune", "Frank Herbert", 1965), (2, "Emma", "Jane Austen", 1815),
         (3, "Ulysses", "James Joyce", 1922), (4, "Beloved", "Toni Morrison", 1987)]
MEMBERS = [(1, "Ada"), (2, "Grace")]


def test_create_tables_makes_the_loans_table(tmp_path):
    """create_tables() also makes the loans table, linked to books and members"""
    module = solution()
    with database(tmp_path, module) as (path, conn):
        tables = table_names(conn)
        expect("loans" in tables, "create_tables() doesn't make a loans table yet. Add a third "
               "conn.execute() to it, for CREATE TABLE IF NOT EXISTS loans (...). It made: "
               f"{', '.join(tables)}.", see=STEPS)
        found = columns(conn, "loans")
        have = list(found)
        needed = ["id", "book_id", "member_id", "due"]
        missing = [c for c in needed if c not in have]
        if missing:
            comma = comma_note_for_columns(get_function(module, "create_tables"), "loans", found, missing)
            fail(f"The loans table has the columns {', '.join(have)}, but it should have "
                 f"{', '.join(needed)}. Missing: {', '.join(missing)}." + (" " + comma if comma else ""),
                 see=STEPS)
        links = {fk["from"]: (fk["table"], fk["to"])
                 for fk in (dict(zip(["id", "seq", "table", "from", "to"], row))
                            for row in peek(conn, "PRAGMA foreign_key_list(loans)"))}
        for column, table in [("book_id", "books"), ("member_id", "members")]:
            expect(column in links,
                   f"In the loans table, {column} isn't linked to {table}, so a loan could point at a "
                   f"{table[:-1]} that doesn't exist. Write {column} INTEGER NOT NULL REFERENCES "
                   f"{table} (id).", see=FOREIGN)
            expect(links[column][0] == table and links[column][1] in (None, "id"),
                   f"In the loans table, {column} REFERENCES {links[column][0]} "
                   f"({links[column][1]}), but it should point at {table} (id).", see=FOREIGN)
        seed(conn, books=BOOKS, members=MEMBERS)
        for column, values in [("book_id", (None, 1, "2026-03-20")), ("member_id", (1, None, "2026-03-20")),
                               ("due", (1, 1, None))]:
            try:
                with conn:
                    conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", values)
            except sqlite3.IntegrityError:
                continue
            fail(f"A loan with no {column} was accepted. Every loan needs one: write {column} "
                 + ("TEXT" if column == "due" else "INTEGER") + " NOT NULL ...", see=FOREIGN)
        try:
            with conn:
                conn.executemany("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)",
                                 [(1, 1, "2026-03-20"), (1, 2, "2026-03-21")])
        except sqlite3.IntegrityError:
            return
        fail("The loans table let book 1 be on loan twice at once. A book can only be lent once at a "
             "time: write book_id INTEGER NOT NULL UNIQUE REFERENCES books (id).", see=CREATE)


def test_lend_records_the_loan(tmp_path):
    """lend() records the loan, saves it for good, and gives back its id"""
    module = solution()
    lend = get_function(module, "lend")
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        seed(conn, books=BOOKS, members=MEMBERS, loans=[(1, 3, 1, "2026-03-10")])
        what = "lend(conn, 1, 2, '2026-03-20')"
        got = run(lend, conn, 1, 2, "2026-03-20")
        rows = peek(conn, LOANS)
        expected = [(1, 3, 1, "2026-03-10"), (2, 1, 2, "2026-03-20")]
        if len(rows) == 1:
            fail(f"{what} ran, but there's no new row in the loans table of the database it was "
                 "given. Use the conn your function is given: conn.execute(...).", see=INSERT)
        if rows[1:] == [(2, 2, 1, "2026-03-20")]:
            fail(f"After {what}, the new loan is {rows[1]}: the book and the member are swapped. List "
                 "the values in the same order as the columns: INSERT INTO loans (book_id, member_id, "
                 "due) VALUES (?, ?, ?), with (book_id, member_id, due).", see=INSERT)
        expect(rows == expected, f"After {what}, the loans table holds {rows}, but it should hold "
               f"{expected}.", see=STEPS)
        expect_id(what, got, 2, STEPS)
        expect_saved(what, path, LOANS, expected)


def test_lend_lets_the_database_refuse_impossible_loans(tmp_path):
    """lend() lets the database refuse an unknown book or member, or a book already on loan"""
    module = solution()
    lend = get_function(module, "lend")
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        seed(conn, books=BOOKS, members=MEMBERS, loans=[(1, 3, 1, "2026-03-10")])
        swallowed = ("The database refused the loan with an IntegrityError, and your code caught it "
                     "and hid it.")
        count = "SELECT COUNT(*) FROM loans"
        refuses(lend, (conn, 99, 1, "2026-03-20"),
                "there's no book 99, but the loan was stored anyway. Link book_id to books in "
                "create_tables(): book_id INTEGER NOT NULL UNIQUE REFERENCES books (id). (The checks "
                "turn foreign keys on, as connect() does.)", swallowed, FOREIGN, count, conn)
        refuses(lend, (conn, 1, 99, "2026-03-20"),
                "there's no member 99, but the loan was stored anyway. Link member_id to members in "
                "create_tables(): member_id INTEGER NOT NULL REFERENCES members (id).",
                swallowed, FOREIGN, count, conn)
        refuses(lend, (conn, 3, 2, "2026-03-20"),
                "book 3 is already on loan, but it was lent again. A book can only be lent once at a "
                "time: write book_id INTEGER NOT NULL UNIQUE REFERENCES books (id) in create_tables().",
                swallowed, CREATE, count, conn)


GIVE_BACK_CRASHES = [
    (sqlite3.IntegrityError, "FOREIGN KEY constraint failed",
     "That's the database refusing to delete a book that a loan still points at. give_back() should "
     "delete the loan, from the loans table: the book stays in the library. "
     "DELETE FROM loans WHERE book_id = ?", CHANGE),
]


def test_give_back_ends_only_that_loan(tmp_path):
    """give_back() deletes that book's loan, and only that one, for good"""
    module = solution()
    give_back = get_function(module, "give_back")
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        loans = [(1, 3, 1, "2026-03-10"), (2, 1, 2, "2026-03-20"), (3, 2, 1, "2026-03-25")]
        seed(conn, books=BOOKS, members=MEMBERS, loans=loans)
        what = "give_back(conn, 1)"
        run(give_back, conn, 1, crashes=GIVE_BACK_CRASHES)
        rows = peek(conn, LOANS)
        expected = [loans[0], loans[2]]
        expect(rows, f"{what} deleted every loan, not just book 1's. A DELETE without a WHERE deletes "
               "every row in the table. Say which row: DELETE FROM loans WHERE book_id = ?",
               see=CHANGE)
        if rows == [loans[1], loans[2]]:
            fail(f"{what} deleted loan 1, which is for book 3. Book 1's loan has a different id (2): "
                 "WHERE id = ? compares the loan's own id. Compare the book: WHERE book_id = ?",
                 see=CHANGE)
        expect(len(peek(conn, "SELECT id FROM books")) == len(BOOKS),
               f"{what} deleted a book from the books table. The book stays in the library: delete "
               "its loan, from loans.", see=CHANGE)
        expect(rows != loans, f"After {what}, book 1's loan is still in the loans table. Delete it: "
               "DELETE FROM loans WHERE book_id = ?", see=STEPS)
        expect(rows == expected, f"After {what}, the loans table holds {rows}, but it should hold "
               f"{expected}: only book 1's loan should be gone.", see=CHANGE)
        expect_saved(what, path, LOANS, expected)


def test_give_back_a_book_not_on_loan_changes_nothing(tmp_path):
    """give_back() for a book that isn't on loan changes nothing"""
    module = solution()
    give_back = get_function(module, "give_back")
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        loans = [(1, 3, 1, "2026-03-10"), (2, 1, 2, "2026-03-20")]
        seed(conn, books=BOOKS, members=MEMBERS, loans=loans)
        run(give_back, conn, 4, crashes=GIVE_BACK_CRASHES)
        rows = peek(conn, LOANS)
        expect(rows == loans, f"give_back(conn, 4) should change nothing (book 4 isn't on loan), but "
               f"the loans table went from {loans} to {rows}. Delete only the rows WHERE book_id = ?",
               see=CHANGE)


def test_values_go_in_through_question_marks():
    """lend() and give_back() put every value in with a ?"""
    uses_placeholders(solution(), ["lend", "give_back"])
