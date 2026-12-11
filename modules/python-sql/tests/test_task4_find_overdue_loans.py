"""Find overdue loans"""

from _checks import (DATES, JOIN, PARAMS, SELECT, as_set, database, mentions, rows_of, run, seed,
                     show, solution, uses_placeholders)

from course.testing import expect, fail, get_function

STEPS = "lesson.md#task-4-find-overdue-loans"
KEYS = ["name", "title", "due"]
FIX = "SELECT members.name, books.title, loans.due FROM loans JOIN books ON ... JOIN members ON ..."

# Member ids and book ids deliberately don't line up, so joining on the wrong column pairs
# loans with the wrong people or books.
MEMBERS = [(1, "Grace"), (2, "Ada"), (3, "Linus")]
BOOKS = [(1, "Dune", "Frank Herbert", 1965), (2, "Emma", "Jane Austen", 1815),
         (3, "Ulysses", "James Joyce", 1922), (4, "Beloved", "Toni Morrison", 1987),
         (5, "Middlemarch", "George Eliot", 1871)]
# Stored out of date order, so a missing ORDER BY shows.
LOANS = [(1, 3, 2, "2026-03-15"), (2, 2, 1, "2026-03-14"), (3, 1, 2, "2026-03-01"),
         (4, 4, 3, "2026-04-01")]


def joined():
    """Every loan as the dictionary overdue() gives back, oldest due date first."""
    names, titles = dict(MEMBERS), {b[0]: b[1] for b in BOOKS}
    return sorted(({"name": names[m], "title": titles[b], "due": due} for _, b, m, due in LOANS),
                  key=lambda row: row["due"])


def expected_for(today):
    return [row for row in joined() if row["due"] < today]


def checked(overdue, conn, today):
    what = f"overdue(conn, {today!r})"
    expected = expected_for(today)
    got = rows_of(what, run(overdue, conn, today), KEYS, FIX, see=JOIN)
    if got == expected:
        return
    if as_set(got) == as_set(expected):
        fail(f"{what} gave back the right loans, but not oldest due date first: {show(got)}. Add "
             "ORDER BY loans.due.", see=SELECT)
    real = as_set(joined())
    if len(got) > len(LOANS) or len(as_set(got)) != len(set(as_set(got))):
        fail(f"{what} gave back {len(got)} rows, but there are only {len(LOANS)} loans in the "
             "library, so some loans came back more than once, paired with the wrong books or "
             "people. A JOIN without ON pairs every loan with every row of the other table. Give each "
             "JOIN its ON: JOIN books ON books.id = loans.book_id and JOIN members ON members.id = "
             "loans.member_id.", see=JOIN)
    wrong = [row for row in got if tuple(sorted(row.items())) not in real]
    if wrong:
        fail(f"{what} gave back {show(wrong[0])}, but that's not a real loan: that member doesn't "
             "have that book. An ON compares the wrong columns. Each ON should compare a foreign key "
             "with the id it points at: books.id = loans.book_id, members.id = loans.member_id.",
             see=JOIN)
    on_the_day = [row for row in got if row["due"] == today]
    if on_the_day:
        fail(f"{what} counted {show(on_the_day[0])} as overdue, but it's due today, so it isn't late "
             "yet. Overdue means due BEFORE today: WHERE loans.due < ?, not <=.", see=DATES)
    later = [row for row in got if row["due"] > today]
    if later:
        fail(f"{what} gave back {show(later[0])}, which isn't due until after {today}. Overdue means "
             "due before today: WHERE loans.due < ?, with (today,).", see=DATES)
    missing = [row for row in expected if row not in got]
    fail(f"{what} gave back {show(got)}, but it should give back {show(expected)}"
         + (f": {show(missing[0])} is missing." if missing else "."), see=STEPS)


def test_overdue_lists_the_late_loans(tmp_path):
    """overdue() gives back each late loan's member, title and due date, oldest first"""
    module = solution()
    overdue = get_function(module, "overdue")
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        seed(conn, books=BOOKS, members=MEMBERS, loans=LOANS)
        checked(overdue, conn, "2026-03-15")


def test_overdue_depends_on_the_day(tmp_path):
    """overdue() uses the day it's given: early, late, and before any loan is due"""
    module = solution()
    overdue = get_function(module, "overdue")
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        seed(conn, books=BOOKS, members=MEMBERS, loans=LOANS)
        for today in ["2026-03-02", "2026-05-01", "2026-01-01"]:
            checked(overdue, conn, today)


def test_overdue_treats_the_day_as_a_value_never_as_sql(tmp_path):
    """overdue() treats the day as a plain value, never as SQL"""
    module = solution()
    overdue = get_function(module, "overdue")
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        seed(conn, books=BOOKS, members=MEMBERS, loans=LOANS)
        trick = "2000-01-01' OR '1'='1"
        what = f"overdue(conn, {trick!r})"
        got = rows_of(what, run(overdue, conn, trick), KEYS, FIX, see=JOIN)
        expect(got == [], f"{what} gave back {len(got)} loans, but nothing is due before that day, so "
               "it should give back []. The day was read as SQL, and OR '1'='1' is true for every row. "
               "That's SQL injection. Put a ? where the day goes, and pass (today,): even when the SQL "
               "text is kept in a variable first.", see=PARAMS)


def test_overdue_joins_in_sql():
    """overdue() joins the tables in SQL, and puts today in with a ?"""
    module = solution()
    uses_placeholders(module, ["overdue"])
    overdue = get_function(module, "overdue")
    expect(mentions(overdue, r"\bjoin\b"), "overdue() doesn't use JOIN. Let the database put each "
           "loan next to its book and member: FROM loans JOIN books ON books.id = loans.book_id "
           "JOIN members ON members.id = loans.member_id.", see=JOIN)
