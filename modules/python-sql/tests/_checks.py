"""Shared helpers for this module's task checks (not a test file itself).

Every check opens its own database, a file in pytest's tmp_path, the way the starter's
connect() does: rows as sqlite3.Row, foreign keys on. The checks then:

- seed the rows they need with their own SQL, committed, so a task only depends on
  create_tables() from earlier tasks;
- read results through their own cursor (`peek`), never trusting the learner's
  connection settings, and turn "closed database" into a friendly failure;
- open a SECOND connection only after the learner's call, read, and close it straight
  away (`saved`), to tell "saved for good" apart from "only pending". A reader left open
  would make the learner's next commit wait and fail with "database is locked".
"""

import ast
import contextlib
import inspect
import linecache
import re
import sqlite3
import textwrap

from course.testing import expect, fail, get_function, load_solution, slug

CREATE = "lesson.md#creating-a-table"
INSERT = "lesson.md#adding-rows-insert"
PARAMS = "lesson.md#parameters-never-build-sql-from-strings"
COMMIT = "lesson.md#saving-for-good-commit"
SELECT = "lesson.md#reading-rows-select"
DICTS = "lesson.md#rows-as-dictionaries"
CHANGE = "lesson.md#changing-and-deleting-rows-update-and-delete"
FOREIGN = "lesson.md#linking-tables-foreign-keys"
JOIN = "lesson.md#joining-tables-join"
GROUP = "lesson.md#counting-with-group-by"
INDEXES = "lesson.md#indexes"
TRANSACTIONS = "lesson.md#transactions-all-or-nothing"
DATES = "lesson.md#dates-in-sqlite"
READING = "lesson.md#reading-an-error"
FUNCTIONS = "lesson.md#functions"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-create-the-tables"
TASK3 = "lesson.md#task-3-lend-and-return-books"

# The columns each table must have, and the task that adds the table.
TABLES = {
    "books": (["id", "title", "author", "year"], "Task 1", TASK1),
    "members": (["id", "name"], "Task 1", TASK1),
    "loans": (["id", "book_id", "member_id", "due"], "Task 3", TASK3),
}

CLOSED = ("Your function closed the connection it was given, so nothing else can use it. Don't "
          "call conn.close(): the connection belongs to the code that called your function, which "
          "still needs it. (with conn: is fine: it commits or rolls back, it doesn't close.)")

FSTRING = ("Put a ? where each value goes, with no quotes around it, and pass the values "
           "separately in a tuple: conn.execute(\"SELECT * FROM books WHERE author = ?\", (author,)). "
           "Then a value is never read as SQL.")

ONE_STATEMENT = ("conn.execute() runs one SQL statement, and your SQL had two in it. Give each statement "
                 "its own conn.execute(\"\"\"...\"\"\"): for example, one for CREATE TABLE books and a "
                 "second one for CREATE TABLE members.")

# Crashes a beginner is likely to cause in this module: (error type, text in the error, why, link).
# Matched on the text, not only the type: sqlite3 has changed which type some of these are.
CRASHES = [
    (Exception, "closed database", CLOSED, COMMIT),
    (Exception, "one statement at a time",
     "Your SQL had two statements in it. If a value with a ; in it was written into the SQL text "
     "(with an f-string, + or .format()), it was read as SQL: that's SQL injection. " + FSTRING,
     PARAMS),
    (Exception, "already exists",
     "create_tables() must also work when the tables are already there: the checks call it twice. "
     "Write CREATE TABLE IF NOT EXISTS (and CREATE INDEX IF NOT EXISTS).", CREATE),
    (Exception, "no such table",
     "There's no table with that name in the database. Check the spelling (books, members, loans: "
     "all plural), and that create_tables() makes it.", READING),
    (Exception, "database is locked",
     "Another connection is busy with the same database. Did you open a connection yourself, with "
     "sqlite3.connect() or connect(), inside your function? Use the conn you were given.", READING),
    (Exception, "Error binding parameter",
     "Each ? takes one plain value: text, a number or None. Check the tuple of values: one value "
     "per ?, in the same order.", READING),
    (Exception, "parameters are of unsupported type",
     "The values for the ?s must go in a tuple, and a tuple with one item needs a comma after it: "
     "(book_id,), not (book_id). Without the comma, (book_id) is just the number in brackets, "
     "not a tuple.", READING),
    (Exception, "NOT NULL constraint failed",
     "A column marked NOT NULL got no value. Check that your INSERT names every column it fills in, "
     "with a ? for each, and passes a value for each ?.", CREATE),
    (Exception, "has no attribute 'fetchall'",
     "fetchall() belongs to what execute() gives back: rows = conn.execute(...).fetchall().", SELECT),
    (Exception, "has no attribute 'lastrowid'",
     "lastrowid belongs to the cursor execute() gives back: cur = conn.execute(...), then "
     "return cur.lastrowid.", INSERT),
    (Exception, "incomplete input",
     "The SQL text ends too early: a bracket or a quote is opened and never closed.", READING),
]


def solution():
    return load_solution("solution.py")


def shown(args):
    """Arguments the way the learner would type them, with the connection shown as conn."""
    return ", ".join("conn" if isinstance(a, sqlite3.Connection) else repr(a) for a in args)


def error_name(exc):
    kind = type(exc)
    return f"{kind.__module__}.{kind.__name__}" if kind.__module__ == "sqlite3" else kind.__name__


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def not_written(name, exc):
    where = raised_in(exc)
    if where and where != name:
        fail(f"{name}() uses {where}(), which isn't written yet. Write {where}() first: "
             "replace its `raise NotImplementedError` line with your code.", see=PROJECT)
    fail(f"{name}() isn't written yet. Replace the `raise NotImplementedError` line with your code.",
         see=PROJECT)


def value_in_sql(fragment, args):
    """Whether a piece of the SQL from an error message is really part of one of the values."""
    fragment = fragment.strip("'\" ")
    return bool(fragment) and any(isinstance(a, str) and fragment in a for a in args)


def solution_lines(exc):
    """The lines of the learner's file that an error came from (the innermost frame in it)."""
    path, tb = None, exc.__traceback__
    while tb is not None:
        name = tb.tb_frame.f_code.co_filename
        if name.endswith("solution.py"):
            path = name
        tb = tb.tb_next
    return linecache.getlines(path) if path else []


def create_table_blocks(lines):
    """(first, last) line indexes of each CREATE TABLE ( ... ) statement."""
    blocks = []
    for first, line in enumerate(lines):
        if not re.search(r"create\s+table", line, re.IGNORECASE):
            continue
        depth, opened = 0, False
        for last in range(first, len(lines)):
            depth += lines[last].count("(") - lines[last].count(")")
            opened = opened or "(" in lines[last]
            if opened and depth <= 0:
                break
        blocks.append((first, last))
    return blocks


def comma_suspect(lines, name, first=1):
    """(line number, line, the line above it) where a column called `name` starts right after
    a column with no comma at the end of its line, inside a CREATE TABLE statement, or None."""
    starts = re.compile(rf"^\s*{re.escape(name)}\s+[A-Za-z]", re.IGNORECASE)
    for top, bottom in create_table_blocks(lines):
        for number in range(top + 1, bottom + 1):
            if not starts.match(lines[number]):
                continue
            above = next((x.strip() for x in reversed(lines[top:number]) if x.strip()), "")
            if re.match(r"^\w+\s+\w", above) and not above.endswith((",", "(", ":", '"""')):
                return first + number, lines[number].strip(), above
    return None


def comma_note(lines, name, first=1):
    """Why a column called `name` may be glued to the one above it: a missing comma. Or ''."""
    spot = comma_suspect(lines, name, first)
    if not spot:
        return ""
    number, line, above = spot
    return (f"This is probably a missing comma between two columns. Line {number} of "
            f"work/{slug()}/solution.py is `{line}`, but the line above it, `{above}`, doesn't end "
            "with a comma. In CREATE TABLE, every column ends with a comma except the last one.")


def comma_note_for_columns(func, table, have, missing):
    """The same, for a table that was made without a column: the column above swallowed its name
    as part of its type (SQLite reads `title TEXT author TEXT` as one column called title)."""
    swallowed = [name for name in missing if any(name.upper() in kind.split()
                                                  for kind, _, _ in have.values())]
    if not swallowed:
        return ""
    try:
        lines = linecache.getlines(inspect.getsourcefile(func))
    except (OSError, TypeError):
        lines = []
    note = comma_note(lines, swallowed[0])
    return note or (f"This is probably a missing comma: the column above {swallowed[0]} in the {table} "
                    "table has no comma at the end of its line, so SQLite read the next column's name "
                    "as part of its type. In CREATE TABLE, every column ends with a comma except the "
                    "last one.")


def explain_crash(what, exc, args=(), crashes=()):
    """Fail with the best explanation of an unexpected error."""
    message = str(exc)
    head = f"{what} crashed with {error_name(exc)}: {message}\n"
    # Two statements with no ; in any value you were given: not injection, just two statements.
    if "one statement at a time" in message and not any(isinstance(a, str) and ";" in a for a in args):
        fail(head + ONE_STATEMENT, see=READING)
    for kind, needle, why, see in [*crashes, *CRASHES]:
        if isinstance(exc, kind) and needle in message:
            fail(head + why, see=see)
    near = re.search(r'near "(.*)": syntax error', message) or re.search(r'unrecognized token: "(.*)"', message)
    column = re.search(r"no such column: (.+)", message)
    for match in (near, column):
        if match and value_in_sql(match.group(1), args):
            fail(head + f"{match.group(1)!r} is part of a value you were given, so the value was written "
                 "into the SQL text, and its quotes (or lack of them) broke the SQL. " + FSTRING,
                 see=PARAMS)
    if near:
        comma = comma_note(solution_lines(exc), near.group(1))
        if comma:
            fail(head + comma, see=CREATE)
        fail(head + f"The SQL has a mistake just before {near.group(1)!r}: look for a misspelt keyword, "
             "or a missing comma or bracket, near it.", see=READING)
    if column:
        fail(head + "There's no column with that name. Check the spelling against create_tables(): "
             "books (id, title, author, year), members (id, name), loans (id, book_id, member_id, "
             "due).", see=READING)
    bindings = re.search(r"uses (\d+), and there are (\d+) supplied", message)
    if bindings:
        uses, supplied = int(bindings.group(1)), int(bindings.group(2))
        if uses == 1 and supplied > 1:
            fail(head + "One ? needs a tuple with one value, and a tuple with one item needs a comma "
                 "after it: (name,) or (author,). Without the comma, (name) is just a string in "
                 "brackets, and each letter counts as a separate value.", see=PARAMS)
        fail(head + "The number of ?s in your SQL and the number of values in the tuple must match: one "
             "value per ?, in the same order.", see=PARAMS)
    fail(head + f"Try the same call yourself with `python -i work/{slug()}/solution.py` to see the "
         "full error, and read it from the bottom up.", see=READING)


def run(func, *args, crashes=(), label=None):
    """Call the learner's func(*args), which should return normally, explaining any error."""
    name = getattr(func, "__name__", "function")
    what = label or f"{name}({shown(args)})"
    try:
        return func(*args)
    except NotImplementedError as exc:
        not_written(name, exc)
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained below
        explain_crash(what, exc, args, crashes)


# --- databases -------------------------------------------------------------------------------

def open_db(path):
    """A connection like the starter's connect()."""
    conn = sqlite3.connect(path, timeout=2)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextlib.contextmanager
def database(tmp_path, module=None, tables=("books", "members"), name="library.db"):
    """A fresh database file: yields (path, conn). With `tables`, the learner's create_tables()
    has run and those tables are checked to be there."""
    path = tmp_path / name
    conn = open_db(path)
    try:
        if tables:
            make_tables(conn, module or solution(), tables)
        yield path, conn
    finally:
        conn.close()


def peek(conn, sql, params=()):
    """Read through the checks' own cursor on the learner's connection: sees pending changes."""
    try:
        cur = conn.cursor()
        cur.row_factory = None
        return cur.execute(sql, params).fetchall()
    except sqlite3.ProgrammingError as exc:
        if "closed" in str(exc):
            fail(CLOSED, see=COMMIT)
        raise


def saved(path, sql, params=()):
    """Read through a second, read-only connection: sees only committed changes."""
    other = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=2)
    try:
        return other.execute(sql, params).fetchall()
    finally:
        other.close()


def write(conn, sql, rows):
    """The checks' own seed rows, committed."""
    if not rows:
        return
    if conn.in_transaction:
        conn.rollback()
    try:
        with conn:
            conn.executemany(sql, rows)
    except sqlite3.Error as exc:
        rule = ("\nTwo members may share a name (the checks have two called Ada), so a member's name "
                "can't be UNIQUE: take UNIQUE off name." if "UNIQUE constraint failed: members.name"
                in str(exc) else "")
        fail(f"The checks couldn't add their own example rows to your tables: {error_name(exc)}: "
             f"{exc}{rule}\nThe tables from create_tables() aren't right yet. Get the checks for the "
             "earlier tasks passing first.", see=TASK1)


def seed(conn, books=(), members=(), loans=()):
    write(conn, "INSERT INTO books (id, title, author, year) VALUES (?, ?, ?, ?)", books)
    write(conn, "INSERT INTO members (id, name) VALUES (?, ?)", members)
    write(conn, "INSERT INTO loans (id, book_id, member_id, due) VALUES (?, ?, ?, ?)", loans)


def table_names(conn):
    rows = peek(conn, "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")
    return [name for (name,) in rows if not name.startswith("sqlite_")]


def columns(conn, table):
    """{name: (type, notnull, pk)} for each column of a table."""
    return {name: (kind.upper(), notnull, pk)
            for _, name, kind, notnull, _, pk in peek(conn, f"PRAGMA table_info({table})")}


def make_tables(conn, module, tables):
    """Run the learner's create_tables(), and check the tables this task needs are there."""
    create_tables = get_function(module, "create_tables")
    try:
        create_tables(conn)
    except NotImplementedError:
        fail("This uses create_tables() from Task 1, which isn't written yet. Finish Task 1 first.",
             see=TASK1)
    except Exception as exc:  # noqa: BLE001 - Task 1's own checks explain it
        near = re.search(r'near "(.*)": syntax error', str(exc))
        comma = comma_note(solution_lines(exc), near.group(1)) if near else ""
        fail(f"This uses create_tables(), which crashed: {error_name(exc)}: {exc}\n"
             + (comma + "\n" if comma else "") + "Get its checks passing first.", see=TASK1)
    for table in tables:
        needed, task, see = TABLES[table]
        have = columns(conn, table)
        if not have:
            if table == "loans":
                fail("create_tables() doesn't make the loans table yet: that's step 1 of Task 3.", see=TASK3)
            fail(f"This uses the {table} table from Task 1, but create_tables() doesn't make it. Get "
                 "Task 1 passing first.", see=TASK1)
        missing = [c for c in needed if c not in have]
        if missing:
            comma = comma_note_for_columns(create_tables, table, have, missing)
            fail(f"This uses the {table} table from {task}, but it has no {', '.join(missing)} column. "
                 + (comma + " " if comma else "") + f"Get {task}'s checks passing first.", see=see)
        kind, _, pk = have["id"]
        if table != "loans" and (kind != "INTEGER" or not pk):
            fail(f"This uses the {table} table from {task}, but its id isn't written "
                 f"INTEGER PRIMARY KEY yet. Get {task}'s checks passing first.", see=see)


# --- results ---------------------------------------------------------------------------------

def rows_of(what, got, keys, fix, see=DICTS):
    """got must be a list of plain dictionaries with exactly these keys.

    `fix` is the SELECT that gives the right columns, for the message about keys."""
    if isinstance(got, sqlite3.Cursor):
        fail(f"{what} gave back the cursor that execute() makes, not the rows. Collect them with "
             "fetchall(): rows = conn.execute(...).fetchall()", see=SELECT)
    if got is None:
        fail(f"{what} gave back None: no `return` line ran. Give back a list of dictionaries, even "
             "when it's empty: return [dict(row) for row in rows]", see=FUNCTIONS)
    if isinstance(got, (sqlite3.Row, dict)) or isinstance(got, tuple) and not all(
            isinstance(item, (tuple, sqlite3.Row, dict)) for item in got):
        fail(f"{what} gave back one row, {show(got)}, but it should give back a list of every "
             "row: fetchall(), not fetchone().", see=SELECT)
    if not isinstance(got, list):
        fail(f"{what} gave back {show(got)}, a {type(got).__name__}. It should give back a list: "
             "return [dict(row) for row in rows]", see=DICTS)
    for item in got:
        if isinstance(item, sqlite3.Row):
            fail(f"{what} gave back a list of sqlite3.Row objects, not dictionaries. A Row prints as "
                 "<sqlite3.Row object ...>, and it never equals a dictionary. Turn each into one: "
                 "return [dict(row) for row in rows]", see=DICTS)
        if isinstance(item, tuple):
            fail(f"{what} gave back a list of tuples, like {item!r}. Give back dictionaries, with the "
                 "column names as keys: return [dict(row) for row in rows]. (The connection you're "
                 "given makes sqlite3.Row rows, so dict(row) works. Don't change conn.row_factory.)",
                 see=DICTS)
        if not isinstance(item, dict):
            fail(f"{what} gave back a list of {type(item).__name__}s, like {item!r}. Each item should "
                 "be a dictionary for one row: return [dict(row) for row in rows]", see=DICTS)
        if set(item) != set(keys):
            extra = [k for k in item if k not in keys]
            more = (f" Yours has an extra key, {', '.join(repr(k) for k in extra)}: if your table has "
                    "another column, list the columns you want after SELECT instead of using SELECT *."
                    if extra and set(keys) <= set(item) else "")
            fail(f"{what} gave back dictionaries like {item!r}. Each should have exactly the keys "
                 f"{', '.join(repr(k) for k in keys)}. The keys are the column names the SELECT "
                 f"gives back, so select exactly those: {fix}{more}", see=see)
    return got


def show(value):
    """A short repr: sqlite3.Row objects as the dictionary they hold."""
    if isinstance(value, sqlite3.Row):
        return f"<sqlite3.Row {dict(value)!r}>"
    text = repr(value)
    return text if len(text) < 300 else text[:300] + "..."


def as_set(rows):
    """Rows as a sorted list of item tuples, to compare ignoring the order."""
    return sorted(tuple(sorted(row.items())) for row in rows)


def expect_id(what, got, expected, see):
    """An add/lend function must give back the new row's id, as a number."""
    if isinstance(got, sqlite3.Cursor):
        fail(f"{what} gave back the cursor itself. Give back the new row's id: return cur.lastrowid",
             see=INSERT)
    expect(got is not None, f"{what} gave back None: no `return` line ran. After the INSERT, "
           "return cur.lastrowid (the id SQLite chose for the new row).", see=INSERT)
    expect(got == expected and isinstance(got, int),
           f"{what} gave back {show(got)}, but the new row's id is {expected}. Store the cursor, "
           "cur = conn.execute(...), and return cur.lastrowid.", see=INSERT)


def expect_saved(what, path, sql, expected):
    """What the learner's connection already shows must be visible from a second connection."""
    there = saved(path, sql)
    expect(there == expected,
           f"{what} worked for its own connection, but a second connection to the same database "
           "can't see it: the change was never committed, so it's thrown away when the program "
           "ends. Put the change in a with conn: block (or call conn.commit() after it).",
           see=COMMIT)


def refuses(func, args, accepted, swallowed, see, count_sql, conn):
    """func(*args) must let the database's IntegrityError through.

    `accepted` explains a row that got in anyway (the table is missing a rule); `swallowed`
    explains an error that was caught and hidden."""
    name = func.__name__
    what = f"{name}({shown(args)})"
    before = peek(conn, count_sql)
    try:
        got = func(*args)
    except NotImplementedError as exc:
        not_written(name, exc)
    except sqlite3.IntegrityError:
        if conn.in_transaction:
            conn.rollback()
        return
    except Exception as exc:  # noqa: BLE001 - explained below
        explain_crash(what, exc, args)
    after = peek(conn, count_sql)
    if conn.in_transaction:
        conn.rollback()
    if after != before:
        fail(f"{what} was accepted: {accepted}", see=see)
    if re.search(r"\bor\s+(ignore|replace)\b|\bon\s+conflict\b", source(func), re.IGNORECASE):
        swallowed = ("Your SQL says OR IGNORE, OR REPLACE or ON CONFLICT, which tells SQLite to skip "
                     "(or overwrite) the row it doesn't like without an error. Write a plain INSERT.")
        fail(f"{what} gave back {show(got)} instead of raising sqlite3.IntegrityError. {swallowed} "
             f"Then {name}() lets the error go up to the code that called it, so it knows the change "
             "didn't happen.", see=see)
    fail(f"{what} gave back {show(got)} instead of raising sqlite3.IntegrityError. {swallowed} "
         "Don't catch the error: let it go up to the code that called "
         f"{name}(), so it knows the change didn't happen.", see=see)


# --- the learner's code ----------------------------------------------------------------------

def source(func):
    try:
        return textwrap.dedent(inspect.getsource(func))
    except (OSError, TypeError):
        return ""


# Words that make a piece of text look like SQL. "update" or "delete" alone could be plain English
# (f"can't delete {name}"), so those two need the words that always follow them.
SQL_WORDS = re.compile(r"\bselect\b|\binsert\s+into\b|\bupdate\s+\w+\s+set\b|\bdelete\s+from\b"
                       r"|\bwhere\b|\bvalues\s*\(", re.IGNORECASE)


def builds_sql_from_strings(func):
    """How func puts values into SQL text ("an f-string", "+", ...), or None if it doesn't.

    SQL held in a variable counts: sql = "SELECT ... WHERE a = '"; sql += author; or
    conn.execute(sql % author), or a module-level constant, are found like inline SQL."""
    try:
        tree = ast.parse(source(func))
    except SyntaxError:
        return None
    outside = getattr(func, "__globals__", {})

    # Every value each name is given, in this function.
    given = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    given.setdefault(target.id, []).append(node.value)
        elif isinstance(node, (ast.AugAssign, ast.AnnAssign)) and isinstance(node.target, ast.Name):
            if node.value is not None:
                given.setdefault(node.target.id, []).append(node.value)

    def constant_text(node, plain):
        """Whether node is text made only of constants (and of names that hold only constants)."""
        if isinstance(node, ast.Constant):
            return isinstance(node.value, str)
        if isinstance(node, ast.Name):
            if node.id in given:
                return node.id in plain
            return isinstance(outside.get(node.id), str)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return constant_text(node.left, plain) and constant_text(node.right, plain)
        return False

    plain = set(given)  # shrinks to the names that only ever hold constant text
    while True:
        gone = {name for name in plain if not all(constant_text(v, plain) for v in given[name])}
        if not gone:
            break
        plain -= gone

    def has_sql(node):
        """Whether node builds SQL text: a constant, a chain of them, an f-string, .format()
        (not the result of a call such as conn.execute(...).fetchall())."""
        if isinstance(node, ast.Constant):
            return isinstance(node.value, str) and bool(SQL_WORDS.search(node.value))
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
            return has_sql(node.left) or has_sql(node.right)
        if isinstance(node, ast.JoinedStr):
            return any(has_sql(v) for v in node.values)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
            return has_sql(node.func.value)
        return False

    held = {name for name, values in given.items() if any(has_sql(v) for v in values)}

    def sql_text(node):
        if isinstance(node, ast.Constant):
            return isinstance(node.value, str) and bool(SQL_WORDS.search(node.value))
        if isinstance(node, ast.Name):
            return node.id in held or (isinstance(outside.get(node.id), str)
                                       and bool(SQL_WORDS.search(outside[node.id])))
        return False

    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            made = [v for v in node.values if isinstance(v, ast.FormattedValue)]
            if any(not constant_text(v.value, plain) for v in made) and any(
                    sql_text(v) or isinstance(v, ast.FormattedValue) and sql_text(v.value)
                    for v in node.values):
                return "an f-string"
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod) and sql_text(node.left):
            return "%"
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            # Only a chain that mixes SQL text with a value: "SELECT ... " + "WHERE ..." is fine.
            parts, todo = [], [node]
            while todo:
                part = todo.pop()
                if isinstance(part, ast.BinOp) and isinstance(part.op, ast.Add):
                    todo += [part.left, part.right]
                else:
                    parts.append(part)
            if any(sql_text(p) for p in parts) and not all(constant_text(p, plain) for p in parts):
                return "+"
        if isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Add) and sql_text(node.target):
            if not constant_text(node.value, plain):
                return "+="
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "format" and sql_text(node.func.value)):
            return ".format()"
    return None


def written(func):
    """Static checks only make sense once the starter's `raise NotImplementedError` is gone."""
    if re.search(r"^\s*raise NotImplementedError", source(func), re.MULTILINE):
        fail(f"{func.__name__}() isn't written yet. Replace the `raise NotImplementedError` line with "
             "your code.", see=PROJECT)


def uses_placeholders(module, names):
    """Every value must go in through a ?, never into the SQL text."""
    for name in names:
        func = get_function(module, name)
        written(func)
        how = builds_sql_from_strings(func)
        expect(how is None,
               f"{name}() builds its SQL text with {how}, putting values into it. Even where that "
               "works, a value with a quote in it breaks the SQL, and a value someone chose on "
               "purpose becomes SQL: that's SQL injection. " + FSTRING, see=PARAMS)


def mentions(func, pattern):
    """Whether the learner's code for func matches a regular expression (case-insensitive).

    Text constants the function uses from outside it (SQL kept in a module-level variable) count."""
    written(func)
    text = source(func) + "".join(
        "\n" + value for name in func.__code__.co_names
        if isinstance(value := getattr(func, "__globals__", {}).get(name), str))
    return re.search(pattern, text, re.IGNORECASE) is not None
