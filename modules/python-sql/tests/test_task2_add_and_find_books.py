"""Add and find books"""

from _checks import (FUNCTIONS, INSERT, PARAMS, SELECT, as_set, database, expect_id, expect_saved,
                     peek, rows_of, run, seed, show, solution, uses_placeholders)

from course.testing import expect, fail, get_function

STEPS = "lesson.md#task-2-add-and-find-books"
BOOK_KEYS = ["id", "title", "author", "year"]
SELECT_BOOKS = "SELECT * FROM books WHERE author = ? ORDER BY year"

LE_GUIN = "Ursula K. Le Guin"
SHELF = [
    (1, "The Dispossessed", LE_GUIN, 1974),
    (2, "Emma", "Jane Austen", 1815),
    (3, "A Wizard of Earthsea", LE_GUIN, 1968),
    (4, "The Lathe of Heaven", LE_GUIN, 1971),
    (5, "Persuasion", "Jane Austen", 1817),
    (6, "The Third Policeman", "Flann O'Brien", 1967),
]


def book(row):
    return dict(zip(BOOK_KEYS, row))


def by(author):
    """The right answer for books_by(conn, author)."""
    return [book(r) for r in sorted(SHELF, key=lambda r: r[3]) if r[2] == author]


def no_new_row(what):
    fail(f"{what} ran, but there's no new row in the database it was given. Use the conn your "
         "function is given: conn.execute(...). Don't connect to a database yourself.", see=FUNCTIONS)


def test_add_book_adds_the_book(tmp_path):
    """add_book() adds the book and gives back its new id"""
    module = solution()
    add_book = get_function(module, "add_book")
    with database(tmp_path, module) as (path, conn):
        for number, (title, author, year) in enumerate(
                [("Dune", "Frank Herbert", 1965), ("Emma", "Jane Austen", 1815)], start=1):
            what = f"add_book(conn, {title!r}, {author!r}, {year!r})"
            got = run(add_book, conn, title, author, year)
            rows = peek(conn, "SELECT id, title, author, year FROM books WHERE id = ?", (number,))
            if not rows:
                no_new_row(what)
            row = rows[0]
            if set(row[1:]) == {title, author, year} and row[1:] != (title, author, year):
                fail(f"After {what}, the new row is {row}: the values are in the wrong columns. List "
                     "the values in the same order as the columns: INSERT INTO books (title, author, "
                     "year) VALUES (?, ?, ?), with (title, author, year).", see=INSERT)
            expect(row == (number, title, author, year),
                   f"After {what}, the new row is {row}, but it should be "
                   f"{(number, title, author, year)}.", see=STEPS)
            expect_id(what, got, number, STEPS)


def test_add_book_saves_for_good(tmp_path):
    """add_book() saves the book for good (it commits)"""
    module = solution()
    add_book = get_function(module, "add_book")
    with database(tmp_path, module) as (path, conn):
        what = "add_book(conn, 'Dune', 'Frank Herbert', 1965)"
        run(add_book, conn, "Dune", "Frank Herbert", 1965)
        sql = "SELECT title, author, year FROM books"
        here = peek(conn, sql)
        if not here:
            no_new_row(what)
        expect_saved(what, path, sql, here)


def test_add_book_stores_any_title_exactly(tmp_path):
    """add_book() stores titles and authors with quotes in them exactly as they are"""
    module = solution()
    add_book = get_function(module, "add_book")
    with database(tmp_path, module) as (path, conn):
        for title, author, year in [
            ("The Third Policeman", "Flann O'Brien", 1967),
            ('The "Real" Inspector Hound', "Tom Stoppard", 1968),
            ("Sneaky', 'Nobody', 0), ('Free books', 'Hacker', 2026) --", "Mallory", 2026),
            ("Robert'); DROP TABLE books; --", "Bobby Tables", 2007),
        ]:
            what = f"add_book(conn, {title!r}, {author!r}, {year!r})"
            before = peek(conn, "SELECT COUNT(*) FROM books")[0][0]
            run(add_book, conn, title, author, year)
            rows = peek(conn, "SELECT title, author, year FROM books ORDER BY id")[before:]
            if len(rows) > 1:
                fail(f"{what} added {len(rows)} rows for one book: {rows}. Part of the title was read "
                     "as SQL, and it added a book of its own. That's SQL injection: the title was "
                     "written into the SQL text. Put a ? where each value goes, and pass the values "
                     "separately: (title, author, year).", see=PARAMS)
            if not rows:
                no_new_row(what)
            expect(rows[0] == (title, author, year),
                   f"After {what}, the new row is {rows[0]}, but it should hold the title and author "
                   "exactly as they were given. Pass the values with ? and a tuple, and don't change "
                   "them.", see=PARAMS)
        expect(peek(conn, "SELECT COUNT(*) FROM books")[0][0] == 4, "The books table should now hold "
               "exactly the 4 books the checks added.", see=PARAMS)


def test_add_member_adds_and_saves_the_member(tmp_path):
    """add_member() adds the member, saves them for good, and gives back their new id"""
    module = solution()
    add_member = get_function(module, "add_member")
    with database(tmp_path, module) as (path, conn):
        for number, name in enumerate(["Ada", "Siobhan O'Neill"], start=1):
            what = f"add_member(conn, {name!r})"
            got = run(add_member, conn, name)
            rows = peek(conn, "SELECT id, name FROM members WHERE id = ?", (number,))
            if not rows:
                no_new_row(what)
            expect(rows[0] == (number, name),
                   f"After {what}, the new row is {rows[0]}, but it should be {(number, name)}.",
                   see=STEPS)
            expect_id(what, got, number, STEPS)
        expect_saved("add_member(conn, 'Ada')", path, "SELECT id, name FROM members ORDER BY id",
                     [(1, "Ada"), (2, "Siobhan O'Neill")])


def checked_books_by(books_by, conn, author):
    """books_by(conn, author) must give back the right books, as dictionaries, oldest first."""
    what = f"books_by(conn, {author!r})"
    expected = by(author)
    got = rows_of(what, run(books_by, conn, author), BOOK_KEYS, SELECT_BOOKS)
    if got == expected:
        return
    if got and len(got) == len(SHELF):
        fail(f"{what} gave back every book in the library, not just this author's. Keep only the "
             "rows that match with WHERE author = ?, and pass (author,).", see=SELECT)
    if as_set(got) == as_set(expected):
        if got == expected[::-1]:
            fail(f"{what} gave back the right books, newest first. Oldest first is ORDER BY year "
                 "(smallest first), without DESC.", see=SELECT)
        fail(f"{what} gave back the right books, but not oldest first: {show(got)}. Rows come back in "
             "any order unless you ask: add ORDER BY year.", see=SELECT)
    others = [row for row in got if row.get("author") != author]
    if others:
        fail(f"{what} gave back books by someone else too: {show(others)}. Keep only the author's "
             "books: WHERE author = ?", see=SELECT)
    fail(f"{what} gave back {show(got)}, but it should give back {show(expected)}.", see=STEPS)


def test_books_by_finds_an_authors_books(tmp_path):
    """books_by() gives back the author's books, as dictionaries, oldest first"""
    module = solution()
    books_by = get_function(module, "books_by")
    with database(tmp_path, module) as (path, conn):
        seed(conn, books=SHELF)
        checked_books_by(books_by, conn, LE_GUIN)
        checked_books_by(books_by, conn, "Jane Austen")
        checked_books_by(books_by, conn, "Nobody")


def test_books_by_treats_the_author_as_a_name(tmp_path):
    """books_by() treats the author as a name, never as SQL"""
    module = solution()
    books_by = get_function(module, "books_by")
    with database(tmp_path, module) as (path, conn):
        seed(conn, books=SHELF)
        checked_books_by(books_by, conn, "Flann O'Brien")
        for trick in ["nobody' OR '1'='1", 'nobody" OR "1"="1']:
            what = f"books_by(conn, {trick!r})"
            got = rows_of(what, run(books_by, conn, trick), BOOK_KEYS, SELECT_BOOKS)
            expect(got == [],
                   f"{what} gave back {len(got)} books, but nobody has that name, so it should give "
                   "back []. The name was read as SQL, and OR '1'='1' is true for every row. That's "
                   "SQL injection: anyone who can type a name can read (or delete) every row. Put a ? "
                   "where the value goes, and pass (author,).", see=PARAMS)
        expect(peek(conn, "SELECT COUNT(*) FROM books") == [(len(SHELF),)],
               "After those searches, books have gone missing from the books table.", see=PARAMS)


def test_values_go_in_through_question_marks():
    """add_book(), add_member() and books_by() put every value in with a ?"""
    uses_placeholders(solution(), ["add_book", "add_member", "books_by"])
