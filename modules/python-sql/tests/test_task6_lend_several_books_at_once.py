"""Lend several books at once"""

import sqlite3

from _checks import (TRANSACTIONS, database, error_name, expect_saved, explain_crash, mentions,
                     not_written, peek, run, saved, seed, show, shown, solution, uses_placeholders)

from course.testing import expect, fail, get_function

OPTIONAL = True
STEPS = "lesson.md#task-6-lend-several-books-at-once"
LOANS = "SELECT book_id, member_id, due FROM loans ORDER BY book_id"
BOOKS = [(n, f"Book {n}", "Someone", 2000 + n) for n in range(1, 5)]
MEMBERS = [(1, "Ada"), (2, "Grace")]
ON_LOAN = [(1, 2, 1, "2026-03-10")]  # book 2 is already on loan, to Ada
BEFORE = [(2, 1, "2026-03-10")]


def test_lend_many_lends_every_book(tmp_path):
    """lend_many() lends every book in the list, and saves them for good"""
    module = solution()
    lend_many = get_function(module, "lend_many")
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        seed(conn, books=BOOKS, members=MEMBERS, loans=ON_LOAN)
        what = "lend_many(conn, [1, 3, 4], 2, '2026-03-20')"
        run(lend_many, conn, [1, 3, 4], 2, "2026-03-20")
        expected = sorted(BEFORE + [(b, 2, "2026-03-20") for b in (1, 3, 4)])
        rows = peek(conn, LOANS)
        expect(rows == expected, f"After {what}, the loans are {rows}, but they should be {expected}: "
               "one new loan for each book in the list.", see=STEPS)
        expect_saved(what, path, LOANS, expected)


def test_lend_many_is_all_or_nothing(tmp_path):
    """If one book can't be lent, lend_many() lends none of them, and the error goes up"""
    module = solution()
    lend_many = get_function(module, "lend_many")
    calls_lend = mentions(lend_many, r"\blend\s*\(")
    for books, problem in [([1, 2, 3], "book 2 is already on loan"), ([1, 3, 99], "there's no book 99")]:
        with database(tmp_path, module, tables=("books", "members", "loans"),
                      name=f"library{books[-1]}.db") as (path, conn):
            seed(conn, books=BOOKS, members=MEMBERS, loans=ON_LOAN)
            args = (conn, books, 2, "2026-03-20")
            what = f"lend_many({shown(args)})"
            got = None
            try:
                got = lend_many(*args)
            except NotImplementedError as exc:
                not_written("lend_many", exc)
            except sqlite3.IntegrityError:
                raised = True
            except Exception as exc:  # noqa: BLE001 - explained below
                if isinstance(exc, (ValueError, RuntimeError, LookupError)) and not isinstance(
                        exc, sqlite3.Error):
                    fail(f"{what} raised {error_name(exc)}: {exc}\nThe database's own refusal is a "
                         "sqlite3.IntegrityError: don't catch it or swap it for another error. "
                         "Let it go up as it is.", see=TRANSACTIONS)
                explain_crash(what, exc, args)
            else:
                raised = False
            committed = saved(path, LOANS)
            pending = peek(conn, LOANS)
            lent_all = all((b, 2, "2026-03-20") in pending for b in books)
            if not raised and lent_all:
                fail(f"{what} lent every book, but {problem}, so the database should have refused. "
                     "That's the loans table from Task 3: book_id needs UNIQUE and REFERENCES books "
                     "(id). Get Task 3's checks passing first.", see=TRANSACTIONS)
            if committed != BEFORE:
                lent = [row[0] for row in committed if row not in BEFORE]
                fail(f"{problem}, so {what} should lend none of the books. But book {lent[0]} was "
                     "lent, and saved for good. "
                     + ("Your lend_many() calls lend(), which commits each loan as soon as it's "
                        "made, so a later failure can't undo it. "
                        if calls_lend else "Each loan was committed on its own. ")
                     + "Run every INSERT inside ONE with conn: block, and nothing that commits "
                     "inside it: then one failure rolls back them all.", see=TRANSACTIONS)
            if pending != BEFORE:
                if conn.in_transaction:
                    conn.rollback()
                fail(f"{problem}, so {what} should lend none of the books. The earlier loans weren't "
                     "saved, but they weren't undone either: they're still pending, and the next "
                     "commit would save them. Put the loop inside a with conn: block. When an INSERT "
                     "fails, it rolls back every change in the block.", see=TRANSACTIONS)
            expect(raised, f"{problem}, so {what} rightly lent nothing, but it gave back {show(got)} "
                   "instead of raising the IntegrityError. Don't catch it: let it go up, so the code "
                   "that called lend_many() knows no books were lent.", see=TRANSACTIONS)


def test_lend_many_uses_question_marks():
    """lend_many() puts every value in with a ?"""
    uses_placeholders(solution(), ["lend_many"])
