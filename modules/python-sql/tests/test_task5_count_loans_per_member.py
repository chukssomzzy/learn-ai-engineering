"""Count loans per member"""

from _checks import (GROUP, INDEXES, JOIN, SELECT, as_set, database, mentions, peek, run, rows_of,
                     seed, show, solution)

from course.testing import expect, fail, get_function

STEPS = "lesson.md#task-5-count-loans-per-member"
KEYS = ["name", "on_loan"]
FIX = "SELECT members.name, COUNT(loans.id) AS on_loan"
INDEX = "CREATE INDEX IF NOT EXISTS loans_by_member ON loans (member_id)"

# Two different members called Ada, and Linus with no loans.
MEMBERS = [(1, "Grace"), (2, "Ada"), (3, "Linus"), (4, "Ada")]
BOOKS = [(n, f"Book {n}", "Someone", 2000 + n) for n in range(1, 6)]
LOANS = [(1, 1, 2, "2026-03-20"), (2, 3, 1, "2026-03-20"), (3, 2, 2, "2026-03-21"),
         (4, 4, 4, "2026-03-22")]
EXPECTED = [{"name": "Ada", "on_loan": 2}, {"name": "Ada", "on_loan": 1},
            {"name": "Grace", "on_loan": 1}, {"name": "Linus", "on_loan": 0}]


def test_loans_per_member_counts_every_member(tmp_path):
    """loans_per_member() counts each member's loans, members with none too, most first"""
    module = solution()
    loans_per_member = get_function(module, "loans_per_member")
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        seed(conn, books=BOOKS, members=MEMBERS, loans=LOANS)
        what = "loans_per_member(conn)"
        got = rows_of(what, run(loans_per_member, conn), KEYS, FIX, see=GROUP)
        if got == EXPECTED:
            return
        if {"name": "Ada", "on_loan": 3} in got:
            fail(f"{what} gave back {show(got)}: the two members called Ada were counted together, as "
                 "one Ada with 3 loans. Two members can share a name, so group by the member's id: "
                 "GROUP BY members.id.", see=GROUP)
        linus = [row for row in got if row["name"] == "Linus"]
        if not linus:
            fail(f"{what} gave back {show(got)}, but Linus is missing: he has no loans, and a plain "
                 "JOIN drops rows with no match. Start FROM members and use LEFT JOIN loans ON "
                 "loans.member_id = members.id, so every member gets a row.", see=JOIN)
        if linus[0]["on_loan"] == 1:
            fail(f"{what} says Linus has 1 loan, but he has none. LEFT JOIN made one row for him, "
                 "with NULL for every loan column, and COUNT(*) counts rows. Count the loans' ids "
                 "instead: COUNT(loans.id) skips the NULLs.", see=GROUP)
        if as_set(got) == as_set(EXPECTED):
            fail(f"{what} gave back the right counts, but in the wrong order: {show(got)}. Most loans "
                 "first, then by name: ORDER BY on_loan DESC, members.name.", see=SELECT)
        fail(f"{what} gave back {show(got)}, but it should give back {show(EXPECTED)}.", see=STEPS)


def test_loans_per_member_counts_in_sql():
    """loans_per_member() does the counting in SQL, with GROUP BY"""
    loans_per_member = get_function(solution(), "loans_per_member")
    expect(mentions(loans_per_member, r"\bgroup\s+by\b"),
           "loans_per_member() doesn't use GROUP BY. Let the database do the counting, in one query: "
           "FROM members LEFT JOIN loans ON loans.member_id = members.id GROUP BY members.id.",
           see=GROUP)


def indexes_on(conn, table):
    """{index name: [its columns]} for a table, leaving out the ones SQLite makes itself."""
    found = {}
    for row in peek(conn, f"PRAGMA index_list({table})"):
        name, origin = row[1], row[3]
        if origin == "c":
            found[name] = [r[2] for r in peek(conn, f"PRAGMA index_info({name})")]
    return found


def test_loans_have_an_index_on_member_id(tmp_path):
    """create_tables() makes an index on loans (member_id)"""
    module = solution()
    with database(tmp_path, module, tables=("books", "members", "loans")) as (path, conn):
        run(get_function(module, "create_tables"), conn, label="create_tables(conn), run a second time,")
        found = indexes_on(conn, "loans")
        if any(cols and cols[0] == "member_id" for cols in found.values()):
            return
        if found:
            name, cols = next(iter(found.items()))
            fail(f"Your index {name} is on loans ({', '.join(cols)}), but the library looks up loans "
                 f"by member. Make it on member_id: {INDEX}", see=INDEXES)
        others = {t: indexes_on(conn, t) for t in ("books", "members")}
        for table, idx in others.items():
            if idx:
                name, cols = next(iter(idx.items()))
                fail(f"Your index {name} is on {table} ({', '.join(cols)}), but the lookups are on the "
                     f"loans table, by member: {INDEX}", see=INDEXES)
        loans_per_member = get_function(module, "loans_per_member")
        try:
            loans_per_member(conn)
        except Exception:  # noqa: BLE001 - the other check explains it
            pass
        if any(cols and cols[0] == "member_id" for cols in indexes_on(conn, "loans").values()):
            fail("The index on loans (member_id) is only made when loans_per_member() runs. An index "
                 "is part of the table, made once: create it in create_tables(), after the loans "
                 "table.", see=INDEXES)
        fail(f"create_tables() doesn't make an index on loans (member_id) yet. After the loans table, "
             f"add: conn.execute(\"{INDEX}\")", see=STEPS)
