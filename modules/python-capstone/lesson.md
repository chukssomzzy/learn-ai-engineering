# Capstone: study tracker

This module has no new topic. You build one small, real program from scratch,
using what you learned in the earlier modules: a package with a command,
Pydantic, SQLite, tests, CI, a release and (optionally) Docker.

The program is `studytrack`. It gives you a command, `study`, that logs your
study sessions and shows your progress:

```bash
study log Python 45
study report
study streak
```

Each earlier module taught one thing at a time, with most of the code given.
Here you get a **brief**: what the program must do, and the names the checks
look for. How you write it is up to you. The recaps below remind you of each
piece, with links back to the full lesson.

![On a lantern-lit workbench stands the empty shell of a brass machine, with a funnel on top, three clear glass tubes and a row of small dark lamps on its front, and a tiny explorer in a green hooded cloak holds a lantern into its open side and finds nothing inside yet, the way a brief says what a program must do and leaves how it works to you.](images/the-inside-is-yours.webp)

Start the module now, so your files are ready while you read:

```bash
uv run course start python-capstone
```

## How long it takes

This is the biggest project so far. Plan for **2 to 3 sittings**, not one.
Every green check is a safe place to stop: your work is in files, and you
pick it up later by running the check again. Good places to stop:

1. **After Task 5.** The program works: `study log`, `study report` and
   `study streak` do what the brief says.
2. **After Task 6.** Your tests are written, and they catch planted bugs.
   **Task 6 is the longest task**: you write a whole test suite from the
   brief, and the check can come back several times with a bug your tests
   missed. Give it a sitting of its own.
3. **After Task 8.** CI and the 1.0.0 release are done. Task 9 (Docker) is
   an extra, and you can skip it.

## Before you start

You need these modules done (their required tasks):

- *Modules, packages and uv* (`python-packages`): a package with a command.
- *Testing with pytest* (`python-testing`).
- *Type hints and Pydantic* (`python-pydantic`).
- *Tags, releases and CI* (`git-releases`).

*Databases and SQL* (`python-sql`) is optional. If you skipped it, read
*Recap: SQLite from Python* below carefully: it has everything this project
needs. Task 9 is optional too, and needs *Containers with Docker* (`docker`).

All the commands in this lesson run from the **course folder**, the one you
run `uv run course check` in, unless the line starts with
`(cd work/python-capstone && ...)`. That line means: go into the
`work/python-capstone` folder, run the command after the `&&`, and come back.
The brackets keep your terminal in the course folder, so you can paste the
next line straight after it.

## The brief

`studytrack` keeps a list of study sessions. A session is a subject, a
number of minutes, the day it happened, and an optional note. The sessions
are saved in a SQLite database file, so they're still there next time.

There are three commands.

**`study log <subject> <minutes> [--day YYYY-MM-DD] [--note TEXT]`** saves
one session. Without `--day`, the day is today. The input is checked first:

- the subject has the spaces around it removed, and must then be 1 to 40
  characters long. The spaces don't count: `"  Git "` is saved as `Git`, a
  subject of 40 letters with a space on each side is fine, and a subject of
  only spaces is refused;
- the minutes are a whole number from 1 to 600;
- the day is a real date, written like `2026-03-10`, and not in the future:
  today is fine, but a day after **today** is refused (see the example
  below). "Today" is the day `main` was given, as *Recap: dates and today*
  explains.

If anything is wrong, nothing is saved. `study` prints one line per problem,
starting with `error:` and naming the field, and the command returns 1.

Those error lines, and the usage line further down, are **messages about the
run**, so they go to **stderr**: `print(..., file=sys.stderr)`. What the
command **produces** (the `Logged` line, the report, the streak) goes to
**stdout**, with a plain `print(...)`. That's the rule from *Modules,
packages and uv*: [data to stdout, messages to stderr](../python-packages/lesson.md#messages-data-and-logs).

**`study report`** shows the total minutes per subject: the biggest total
first, and subjects with the same total in name order. A `Total` line comes
last. **`study report --week`** does the same, for the last 7 days only,
today included.

**`study streak`** counts the days in a row with at least one session,
ending today. If there's nothing today yet, the streak ends yesterday
instead: the day isn't over. If there's nothing yesterday either, the
streak is 0.

The sessions are saved in the file the environment variable `STUDY_DB` names.
If it isn't set, they go in `study.db`, in the folder you run `study` from.

Say today is 10 March 2026. Here's a short session at the terminal:

```bash
study log SQL 20 --day 2026-03-01
study log Python 60 --day 2026-03-09
study log "  Git " 45 --note "rebase and bisect"
study log Python 30
study report
study report --week
study streak
```

It prints:

```text
Logged 20 min of SQL on 2026-03-01.
Logged 60 min of Python on 2026-03-09.
Logged 45 min of Git on 2026-03-10.
Logged 30 min of Python on 2026-03-10.
Python   90 min
Git      45 min
SQL      20 min
Total   155 min
Python   90 min
Git      45 min
Total   135 min
Streak: 2 days
```

`study report --week` leaves out SQL: 1 March is more than 6 days ago.

And some bad input:

```bash
study log Python 0
study log "" lots
study
study log Python 30 --day 2026-03-11
study report weekly
```

```text
error: minutes: Input should be greater than or equal to 1
error: subject: Value error, subject must be 1 to 40 characters
error: minutes: Input should be a valid integer, unable to parse string as an integer
usage: study log <subject> <minutes> [--day YYYY-MM-DD] [--note TEXT] | study report [--week] | study streak
error: day: 2026-03-11 is in the future
usage: study log <subject> <minutes> [--day YYYY-MM-DD] [--note TEXT] | study report [--week] | study streak
```

Each of those returns 1. The terminal shows stdout and stderr together, so
this looks like one list. The exact wording of an error doesn't matter, as
long as each line starts with `error:` and names the field. The rest of the
output, above, is exactly what the checks look for.

## How it fits together

The checks call your functions directly, and they run your tests against
their own copy of `studytrack`. So the file names, the function names, their
parameters and their results must be exactly these:

| File in `work/python-capstone/studytrack/` | What's in it |
| --- | --- |
| `__init__.py` | Nothing needed (a docstring is nice). It makes the folder a package. |
| `__main__.py` | `main(argv=None, today=None)`: runs one command and **returns** its exit code, 0 or 1. Its `error:` and usage lines go to stderr, everything else to stdout. `argv` is the words after `study`, like `["log", "Python", "45"]`; with `None`, it reads `sys.argv[1:]`. `today` is a `date`; with `None`, it's `date.today()`. Ends with `if __name__ == "__main__": sys.exit(main())`. |
| `models.py` | `Session`, a Pydantic model: `subject: str`, `minutes: int`, `day: date` (today if it's left out), `note: str \| None = None`, with the brief's rules. |
| `db.py` | `connect(path)` opens the database, makes the table if it isn't there, and returns the connection. `add_session(conn, session)` saves a `Session` for good. `totals(conn, since=None)` returns a list of `(subject, minutes)` tuples, in the report's order; with a `since` date, only sessions on that day or later count. `study_days(conn)` returns a set of the `date`s that have a session. |
| `reports.py` | `week_start(today)` returns the first day of the last 7 days: 6 days before `today`. `streak(days, today)` takes a set of dates and returns the streak as an `int`. `report_lines(rows)` takes `totals()`'s list and returns the report's lines, as a list of strings, `Total` line included. |

The table in the database is exactly this:

```sql
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    subject TEXT NOT NULL,
    minutes INTEGER NOT NULL,
    day TEXT NOT NULL,
    note TEXT
)
```

The report's lines:

- each subject's line is the subject, padded with spaces on the right to the
  width of the longest name (the word `Total` counts as a name), then two
  spaces, then the minutes, padded on the **left** to the number of digits
  in the total, then ` min`;
- the last line is the same, with `Total` and the total;
- with no sessions at all (or none in the week), `study report` prints just
  `No sessions yet.`

`study streak` prints `Streak: 1 day` for 1, and `Streak: N days` for
anything else (`Streak: 0 days` too).

Bad input and a wrong command print their lines (to stderr) and return 1.
With no words at all, `study` prints the usage line, which starts with
`usage: study`. A word that isn't a command prints
`error: unknown command <word>`, then the usage line. Extra words after
`report` (or `report --week`) or after `streak`, like `study report weekly`,
are a mistake too: the usage line, and 1. Every good command returns 0.

The rest is yours: helper functions, how `main` reads the options, the
wording of the errors.

## Trying it out

Run your package with `uv run python`, from the `work/python-capstone`
folder (the `(cd work/python-capstone && ...)` lines below do that). `uv run`
makes sure the packages your project needs (Pydantic, here) are installed,
then runs Python with them, in any terminal. Plain `python` only has Pydantic
when the course's environment is switched on, so don't count on it:

```bash
(cd work/python-capstone && uv run python -m studytrack log Python 45)
(cd work/python-capstone && uv run python -m studytrack report)
```

The first time, `uv run` needs the internet, and it makes two things in
`work/python-capstone`:

- `.venv`, a folder with a Python of its own and the packages `studytrack`
  needs. Git ignores it (your `.gitignore` leaves it out), and uv can always
  make it again.
- `uv.lock`, a file with the exact version of every package uv installed. You
  commit this one in Task 7. Until then, `uv run course check` lists it under
  "Not committed yet": that's fine.

You may also see the harmless `VIRTUAL_ENV ... will be ignored` warning
that [uv.lock](../python-packages/lesson.md#uvlock) in *Modules, packages and
uv* explains. The command still runs.

Got `ModuleNotFoundError: No module named 'pydantic'`? Plain `python` doesn't
have Pydantic in your terminal. Put `uv run` in front: `uv run python ...`.

The first command saves to `work/python-capstone/study.db` (Git ignores `*.db`
files there: it's your data, not code). To try things on a database you can
throw away, set `STUDY_DB` for one command, in front of it:

```bash
(cd work/python-capstone && STUDY_DB=/tmp/try.db uv run python -m studytrack report)
```

If you change the table in `CREATE TABLE`, delete the old database file:
`CREATE TABLE IF NOT EXISTS` keeps the old table.

Or call `main` yourself at the `>>>` prompt, with any day you like as today.
This one uses a database file of its own, empty at first, so the streak is 0:

```bash
(cd work/python-capstone && STUDY_DB=/tmp/prompt.db uv run python)
```

```text
>>> from datetime import date
>>> from studytrack.__main__ import main
>>> main(["streak"], today=date(2026, 3, 10))
Streak: 0 days
0
```

The `0` at the end is what `main` returned. After editing a file, leave the
prompt (`exit()`) and start it again, so Python reads your new code.

## Recap: a package with a command

From *Modules, packages and uv*:

- A **package** is a folder of modules with an `__init__.py`. Inside it,
  modules import each other with a dot: `from .models import Session`
  ([Imports inside a package](../python-packages/lesson.md#imports-inside-a-package)).
- `python -m studytrack` runs `studytrack/__main__.py`
  ([Running a package](../python-packages/lesson.md#running-a-package)).
- `main` takes the arguments as a list and **returns** the exit code, and
  the bottom of `__main__.py` passes it to `sys.exit`
  ([A main function](../python-packages/lesson.md#a-main-function)).
- `pyproject.toml` describes the project. `[project.scripts]` makes a
  command: `study = "studytrack.__main__:main"` means "the `study` command
  calls `main` in `studytrack/__main__.py`". The command calls `main()` with
  nothing in the brackets, so `argv` needs the default `None`
  ([Commands: entry points](../python-packages/lesson.md#commands-entry-points)).
- A usage line or an error is a message about the run, so it goes to stderr:
  `print("usage: ...", file=sys.stderr)`, with `import sys` at the top. What
  the program produces goes to stdout, with a plain `print(...)`
  ([Messages, data and logs](../python-packages/lesson.md#messages-data-and-logs)).

A function that returns its exit code is easy to test: call it, and look at
what it returned.

## Recap: a Pydantic model

From *Type hints and Pydantic*. A model lists its fields with their
types. `Field(...)` adds rules, and Pydantic turns text like `"412"` into
the type you asked for, if it safely can
([Rules with Field](../python-pydantic/lesson.md#rules-with-field)):

```python
>>> from pydantic import BaseModel, Field, ValidationError, field_validator
>>> class Book(BaseModel):
...     title: str = Field(min_length=1, max_length=60)
...     pages: int = Field(ge=1, le=2000)
...
>>> Book(title="Dune", pages="412")
Book(title='Dune', pages=412)
>>> Book.model_validate({"title": "Emma", "pages": "300"})
Book(title='Emma', pages=300)
```

`model_validate` makes a model from a dictionary: handy when you collect
the fields one by one first.

Bad input raises `ValidationError`. Its `.errors()` is a list with one
dictionary per problem. `"loc"` says where (a tuple of field names), and
`"msg"` says what's wrong
([Reading a ValidationError](../python-pydantic/lesson.md#reading-a-validationerror)):

```python
>>> try:
...     Book(title="", pages=0)
... except ValidationError as err:
...     for problem in err.errors():
...         where = ".".join([str(part) for part in problem["loc"]])
...         print(f"error: {where}: {problem['msg']}")
...
error: title: String should have at least 1 character
error: pages: Input should be greater than or equal to 1
```

(Here the lines are printed at the prompt. In `study`, they're messages about
the run, so you'll print them with `file=sys.stderr`, as the brief says.)

A rule types can't express goes in a validator. It gets the value, and
returns it (changed, if you like), or raises `ValueError`
([Rules of your own: validators](../python-pydantic/lesson.md#rules-of-your-own-validators)):

```python
>>> class Tag(BaseModel):
...     name: str
...     @field_validator("name")
...     @classmethod
...     def lower_case(cls, value: str) -> str:
...         if "#" in value:
...             raise ValueError("no # in a tag")
...         return value.lower()
...
>>> Tag(name="Python").name
'python'
```

A validator like this runs **after** the type and `Field` rules. So a rule
about the **stripped** text can't be a `Field` rule: `Field(max_length=8)`
counts the spaces too. Strip first, then check the length, both in the
validator:

```python
>>> class Nick(BaseModel):
...     name: str
...     @field_validator("name")
...     @classmethod
...     def tidy(cls, value: str) -> str:
...         value = value.strip()
...         if not 1 <= len(value) <= 8:
...             raise ValueError("name must be 1 to 8 characters")
...         return value
...
>>> Nick(name=" Ada ").name
'Ada'
>>> Nick(name=" " + "x" * 8).name
'xxxxxxxx'
>>> try:
...     Nick(name="   ")
... except ValidationError as err:
...     print(err.errors()[0]["msg"])
...
Value error, name must be 1 to 8 characters
```

That's the shape of `Session`'s `subject`: no `Field` rule at all, just
`subject: str` and one validator that strips, then checks 1 to 40 characters.

### A default worked out each time: `default_factory`

`day` is today when it's left out. The obvious way has a bug:

```python
from datetime import date

from pydantic import BaseModel


class Visit(BaseModel):
    day: date = date.today()    # worked out ONCE
```

`date.today()` runs once, when Python reads the class. A program that keeps
running past midnight would still use yesterday. (Your tests might run on a
different day from when the module was imported, too.)

`Field(default_factory=...)` takes a **function**, without brackets, and
calls it each time a model is made without that field:

```python
>>> from datetime import date
>>> class Visit(BaseModel):
...     day: date = Field(default_factory=date.today)
...
>>> Visit().day == date.today()
True
>>> Visit(day="2026-03-04").day
datetime.date(2026, 3, 4)
```

## Recap: SQLite from Python

This is all the SQL this project needs. *Databases and SQL* has the full
story, if you want it.

A SQLite database is one file. `sqlite3.connect(path)` opens it (it's
created if it isn't there), and gives back a **connection**. `":memory:"`
is a database that only lives while the program runs: good for trying
things. `conn.execute(sql)` runs one SQL statement.

`CREATE TABLE IF NOT EXISTS` makes a table, unless it's already there. So
it's safe to run every time you open the database
([Creating a table](../python-sql/lesson.md#creating-a-table)).

`INSERT` adds a row. Put a `?` where each value goes, and pass the values
separately, as a tuple or a list. **Never** paste values into the SQL text
with an f-string: a subject like `x'); DROP TABLE sessions; --` would become
part of your SQL
([Parameters: never build SQL from strings](../python-sql/lesson.md#parameters-never-build-sql-from-strings)).
Changes only stay in the file after `conn.commit()`
([Saving for good: commit](../python-sql/lesson.md#saving-for-good-commit)).

`SELECT` reads rows, and `.fetchall()` gives them as a list of tuples.
`GROUP BY` makes one row per group, and `SUM(...)` adds up a column in each
group. `ORDER BY total DESC` puts the biggest first, and a second column
after a comma breaks ties
([Counting with GROUP BY](../python-sql/lesson.md#counting-with-group-by)).

Here it is in one file, with books instead of study sessions:

```python
import sqlite3

conn = sqlite3.connect(":memory:")
conn.execute("""
    CREATE TABLE IF NOT EXISTS reads (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        pages INTEGER NOT NULL,
        day TEXT NOT NULL
    )
""")
reads = [("Emma", 30, "2026-03-01"), ("Dune", 40, "2026-03-02"), ("Emma", 25, "2026-03-03")]
for title, pages, day in reads:
    conn.execute("INSERT INTO reads (title, pages, day) VALUES (?, ?, ?)", (title, pages, day))
conn.commit()

sql = "SELECT title, SUM(pages) AS total FROM reads GROUP BY title ORDER BY total DESC, title"
print(conn.execute(sql).fetchall())

sql = "SELECT title, SUM(pages) AS total FROM reads WHERE day >= ? GROUP BY title ORDER BY total DESC, title"
print(conn.execute(sql, ["2026-03-02"]).fetchall())

print(conn.execute("SELECT DISTINCT title FROM reads ORDER BY title").fetchall())
conn.close()
```

It prints:

```text
[('Emma', 55), ('Dune', 40)]
[('Dune', 40), ('Emma', 25)]
[('Dune',), ('Emma',)]
```

`WHERE` keeps only the rows that match, and comes before `GROUP BY`.
`SELECT DISTINCT` gives each value once. Each row is a tuple, even with one
column: `('Dune',)`.

### Dates in the database

SQLite has no date type. Save a date as text, the way `isoformat()` writes
it: `"2026-03-04"`. Year, then month, then day, with leading zeros, so text
order is date order, and `day >= ?` works on the text
([Dates in SQLite](../python-sql/lesson.md#dates-in-sqlite)):

```python
>>> from datetime import date
>>> date(2026, 3, 4).isoformat()
'2026-03-04'
>>> date.fromisoformat("2026-03-04")
datetime.date(2026, 3, 4)
>>> "2026-03-04" >= "2026-02-28"
True
```

So: `.isoformat()` on the way in, `date.fromisoformat()` on the way out.

To turn the days a query gives back into a **set** of dates (what `study_days`
returns), start with an empty `set()` and `.add` each one. Each row is a
tuple with one value, so the text is `row[0]`, and a day that comes twice
goes in once:

```python
>>> rows = [("2026-03-04",), ("2026-03-05",), ("2026-03-05",)]
>>> days = set()
>>> for row in rows:
...     days.add(date.fromisoformat(row[0]))
...
>>> days == {date(2026, 3, 4), date(2026, 3, 5)}
True
```

## Recap: reading the command line

From *Modules, packages and uv*: Python puts the words typed after a
command in `sys.argv`. `sys.argv[0]` is the program itself, so the words
you want are `sys.argv[1:]`. For `study log Python 45`, that's
`["log", "Python", "45"]`. They're always strings: Pydantic turns `"45"`
into `45` for you.

The terminal splits on spaces, except inside quotes. `study log "Data
science" 30` gives `["log", "Data science", "30"]`.

The first word picks the command. The options, like `--day 2026-03-04`,
can come anywhere after it, so take them out first: walk through the words
with an index, and when a word is an option, take the next word as its
value and skip both. You know `while` loops and lists; here's the idea with
one option, `--note`:

```python
>>> def split_note(args):
...     words = []
...     note = None
...     i = 0
...     while i < len(args):
...         if args[i] == "--note":
...             note = args[i + 1]
...             i = i + 2
...         else:
...             words.append(args[i])
...             i = i + 1
...     return words, note
...
>>> split_note(["Python", "--note", "chapter 3", "45"])
(['Python', '45'], 'chapter 3')
```

Yours needs `--day` too. And think about `study log Python 45 --day`, with
nothing after `--day`: `args[i + 1]` would raise `IndexError`. That's bad
input, so print an error and return 1. An option you don't know, like
`--days`, is bad input too.

There's no `argparse` here: the course hasn't taught it, and the brief
needs very little.

An **environment variable** is a setting given to a program by the
terminal it runs in. `STUDY_DB=/tmp/try.db uv run python -m studytrack report`
sets `STUDY_DB` for that one command. Python reads it with
`os.environ.get`, which takes a default for when it isn't set:

```python
>>> import os
>>> os.environ.get("COURSE_CAPSTONE_EXAMPLE", "study.db")
'study.db'
```

**Careful:** read `STUDY_DB` when a command runs (inside a function), not
once at the top of the file. Python runs the top of a file **once, when the
file loads**: before a test (or a check) has set `STUDY_DB`. A value read
there is stuck:

```python
import os

DB = os.environ.get("STUDY_DB", "study.db")  # read ONCE, when the file loads


def database():
    return os.environ.get("STUDY_DB", "study.db")  # read each time it's called
```

Write it the second way. With the first, `DB` is `study.db` every time,
whatever `STUDY_DB` says when the command runs.

## Recap: dates and today

From *Classes and dataclasses*: `date` is a day, and `timedelta` is a length of
time. A date minus a timedelta is another date
([Dates](../python-classes/lesson.md#dates)):

```python
>>> from datetime import date, timedelta
>>> today = date(2026, 3, 10)
>>> today - timedelta(days=1)
datetime.date(2026, 3, 9)
>>> today - timedelta(days=6)
datetime.date(2026, 3, 4)
>>> date(2026, 3, 9) in {date(2026, 3, 9), date(2026, 3, 8)}
True
```

"The last 7 days, today included" is 4, 5, 6, 7, 8, 9 and 10 March: it
starts 6 days before today, not 7. Count them on your fingers once.

A **set** answers "is this day in it?" quickly, which is all `streak`
needs: start at today (or yesterday), and step back one day at a time while
the day is in the set.

Code that calls `date.today()` deep inside is hard to test: the answer
changes every day. So, as in *Classes and dataclasses*, today is passed in.
`main(argv=None, today=None)` uses `date.today()` only when it's given
`None`, and passes `today` on to whatever needs it. A test can then say
"today is 10 March 2026" with `main(["streak"], today=date(2026, 3, 10))`,
and get the same answer every day.

## Recap: lining up a table

From *Text processing*: inside an f-string, `:<10` pads on the right to 10
characters (left-aligned), and `:>4` pads on the left (right-aligned). The
width can be a variable, in its own braces
([Lining things up with f-strings](../python-text/lesson.md#lining-things-up-with-f-strings)):

```python
>>> rows = [("Python", 120), ("Git", 45)]
>>> width = max(len(name) for name, minutes in rows)
>>> for name, minutes in rows:
...     print(f"{name:<{width}}  {minutes:>4} min")
...
Python   120 min
Git       45 min
```

The brief's report works the same way. Its name width counts the word
`Total` too, and its minutes width is the number of digits in the total:
`len(str(total))`.

## Recap: tests that catch bugs

From *Testing with pytest*:

- A test is a function whose name starts with `test_`, in a file whose name
  starts with `test_` (pytest also reads files that end in `_test.py`). It
  checks with `assert`
  ([Your first test file](../python-testing/lesson.md#your-first-test-file)).
- `with pytest.raises(ValidationError):` passes only if the code inside
  raises that error
  ([Testing that an error is raised](../python-testing/lesson.md#testing-that-an-error-is-raised)).
- `@pytest.mark.parametrize` runs one test with many values
  ([Many cases at once: parametrize](../python-testing/lesson.md#many-cases-at-once-parametrize)).
- The `tmp_path` fixture gives each test its own empty folder: a fresh
  database is `connect(tmp_path / "test.db")`
  ([Temporary files: the tmp_path fixture](../python-testing/lesson.md#temporary-files-the-tmp_path-fixture)).
- A fixture of your own is a function marked `@pytest.fixture`. A test asks
  for it by name and gets a fresh value. Fixtures shared by many tests go in
  `conftest.py`, and `yield` lets a fixture clean up afterwards
  ([Your own fixtures](../python-testing/lesson.md#your-own-fixtures)).
- Good test values sit right at the edges: 1 and 600 are fine, 0 and 601
  aren't. Bugs live at the edges
  ([Edge cases](../python-testing/lesson.md#edge-cases)).

A test of the database saves a few sessions, then checks what comes back:

```python
from datetime import date

from studytrack.db import add_session, connect, totals
from studytrack.models import Session


def test_totals_add_up_the_minutes(tmp_path):
    conn = connect(tmp_path / "test.db")
    add_session(conn, Session(subject="Python", minutes=30, day=date(2026, 3, 9)))
    add_session(conn, Session(subject="Python", minutes=15, day=date(2026, 3, 10)))
    assert totals(conn) == [("Python", 45)]
```

(Read, don't run yet: that's a test file for Task 6.)

### Testing the command: main, monkeypatch and capsys

Testing the pieces is not enough. The `log` command also reads the words,
picks the day, opens the database and prints a line, and a bug can hide in
that glue. So call `main` in a few tests too, the way the command would.

`main` **returns** its exit code, so a test can look at it. Two more things
need handling, and pytest has a fixture for each. Like `tmp_path`, you ask for
a fixture by putting its name in the test's brackets:

- **Where it saves.** `main` saves to the file `STUDY_DB` names. In a test,
  you want a file in `tmp_path`, not your real `study.db`.
  `monkeypatch.setenv("STUDY_DB", "some/file.db")` sets the variable for this
  one test, and pytest puts it back afterwards. (This is why *Recap: reading
  the command line* says to read `STUDY_DB` when the command runs.)
- **What it prints.** `capsys` keeps what the code prints during the test.
  `capsys.readouterr()` hands it over in two parts: `.out` is everything
  printed to stdout, and `.err` everything printed to `sys.stderr`, each as
  one string, with a `\n` at the end of each line. So read the stream the
  line was printed to: `.out` for the `Logged` line, the report and the
  streak, `.err` for an `error:` line or the usage line. (Call
  `readouterr()` once per check and keep the result, `captured =
  capsys.readouterr()`: the second call starts again from nothing.)

Every test of `main` also needs the same setup: point `STUDY_DB` at a new file,
and open that database to see what was saved. Writing those lines in each test
repeats them again and again. Put them in a **fixture of your own** instead, in a
file called `conftest.py` in your `tests` folder. pytest reads `conftest.py` by
itself, and every test next to it can ask for what it holds.

```python
import pytest

from studytrack.db import connect


@pytest.fixture
def db(tmp_path, monkeypatch):
    """A new, empty database for one test. STUDY_DB points at it, so main() saves there too."""
    path = tmp_path / "test.db"
    monkeypatch.setenv("STUDY_DB", str(path))
    conn = connect(path)
    yield conn
    conn.close()
```

(Read, don't run yet: this is the whole of `tests/conftest.py`, a file of its
own, for Task 6.)

- `db` asks for `tmp_path` and `monkeypatch` in its brackets, as a test would.
- It sets `STUDY_DB` to a file in this test's own folder, and opens that file
  with `connect`, which makes the empty database.
- `yield conn` hands the connection to the test. The line after it,
  `conn.close()`, runs when the test is over.

Now a test only asks for `db` (see
[Your own fixtures](../python-testing/lesson.md#your-own-fixtures)):

```python
from datetime import date

from studytrack.__main__ import main
from studytrack.db import study_days, totals


def test_log_saves_the_session(db, capsys):
    code = main(["log", "Python", "45", "--day", "2026-03-01"], today=date(2026, 3, 10))
    assert code == 0
    assert capsys.readouterr().out == "Logged 45 min of Python on 2026-03-01.\n"
    assert totals(db) == [("Python", 45)]
    assert study_days(db) == {date(2026, 3, 1)}


def test_log_refuses_bad_input_and_saves_nothing(db, capsys):
    code = main(["log", "Python", "0"], today=date(2026, 3, 10))
    assert code == 1
    assert capsys.readouterr().err.startswith("error:")
    assert totals(db) == []
```

(Read, don't run yet: put it in the same file as the other tests, with the
`import` lines at the top.)

Each test gets its own new `db`, so the second test can't see the session the
first one saved. `main` saves in the file `STUDY_DB` names, which the fixture
set. `db` is a connection to that same file, so `totals(db)` reads back what
`main` saved.

The first test uses `--day`, so it checks that the day is the one asked for,
not today. It reads back what was saved with `totals` and `study_days`: the
functions the brief promises. The second test checks the code, the `error:`
start (on `.err`, where error lines go) and that nothing was saved. (`connect`
makes an empty database, so `totals` gives `[]`.) Your tests of `totals`,
`study_days` and the week can ask for `db` too, and save their sessions with
`add_session(db, ...)`.

### Test only what the brief promises

How do the checks know your tests are good? They plant bugs. They make
copies of a correct `studytrack`, each with one small bug in it, the kind
people really write: a week of 8 days, a total that counts sessions instead
of adding minutes, a subject that keeps its spaces. Then they run **your**
tests on each copy. A good test fails when there's a bug. If your tests
still pass on a copy, that bug would slip past them.

So your tests run on code that isn't yours. They may only use what *How it
fits together* promises: those file and function names, their parameters
and their results, the `Session` rules, the report's exact lines and the
streak rules. Not your helper functions, and not the wording of your error
messages: the checks' copy doesn't have them. (A test of an error or usage
line reads `.err`, where those lines go. If it reads `.out` while your code
prints to `.err`, it fails on your own code.)

Test the pieces (`Session`, `totals`, `week_start`, `streak`,
`report_lines`) directly. They're quicker to test than `main`, and a failing
test says exactly which piece is wrong. Then add a few tests that call `main`
for the `log` command (see *Testing the command*): the checks plant bugs in
that glue too.

Every test must really run, on every copy. So the checks refuse a test that
is skipped (`pytest.skip`, `@pytest.mark.skip`) or switched off on some
copies (`@pytest.mark.skipif`), and one marked `xfail`, which pytest counts
as fine even when it fails. A skipped test never catches a bug. If a test is
wrong, mend it or delete it.

## Recap: CI, versions and tags

From *Tags, releases and CI*:

- A **workflow** is a YAML file in `.github/workflows/`. GitHub runs it on
  the events under `on:`, such as a push, or a pushed tag
  ([A workflow file](../git-releases/lesson.md#a-workflow-file)). `paths:`
  limits it to pushes that change certain files
  ([Only when the package changes: paths](../git-releases/lesson.md#only-when-the-package-changes-paths)),
  and `working-directory:` says where the `run:` commands run
  ([Where the commands run: working-directory](../git-releases/lesson.md#where-the-commands-run-working-directory)).
- `uv add --dev pytest` adds pytest as a **dev dependency**: needed to work
  on the package, not to use it. GitHub's runner installs it from `uv.lock`.
- A version is `MAJOR.MINOR.PATCH`. `1.0.0` says "this is ready to use":
  from now on, a change that breaks how people use it bumps the major
  number ([Versions: semantic versioning](../git-releases/lesson.md#versions-semantic-versioning)).
- A changelog says what changed in each version, newest first
  ([A changelog](../git-releases/lesson.md#a-changelog)).
- `uv.lock` records your package's own version, so run `uv lock` after
  changing it, and commit the lock with the release.
- A release is one commit, marked with an **annotated** tag
  (`git tag -a`), pushed by name
  ([Lightweight and annotated tags](../git-releases/lesson.md#lightweight-and-annotated-tags)).
- A release workflow runs on a pushed tag, builds the package with
  `uv build`, and makes a GitHub release with `gh release create`. It needs
  `permissions: contents: write`
  ([Permissions and the token](../git-releases/lesson.md#permissions-and-the-token)).

### Two packages in one repository

Your repository now holds two packages that make releases: `reportcard`
from *Tags, releases and CI*, and `studytrack`. They never mix:

| | reportcard | studytrack |
| --- | --- | --- |
| Folder | `work/python-packages` | `work/python-capstone` |
| Changelog and `uv.lock` | in that folder | in that folder |
| Tests workflow | `reportcard-tests.yml` | `studytrack-tests.yml` |
| Release workflow | `reportcard-release.yml` | `studytrack-release.yml` |
| Tags | `reportcard-v0.2.0`, ... | `studytrack-v1.0.0`, ... |

Each package's tags start with its own name
([Tags in a monorepo](../git-releases/lesson.md#tags-in-a-monorepo)), and
each release workflow only runs on its own tags. Each tests workflow only
runs when its own folder changes, thanks to `paths:`. The checks work the
same way: this module's checks only look at `studytrack` files and tags,
and *Tags, releases and CI*'s only at `reportcard`'s. Leave the
`reportcard` files as they are.

## Recap: a container with a volume

Only for the optional Task 9. From *Containers with Docker*:

- A `Dockerfile` installs the package into an image with uv: copy in
  `pyproject.toml`, `uv.lock` and the package folder, then
  `RUN uv sync --frozen --no-editable --no-dev` (`--no-dev` leaves out the
  dev dependencies, like pytest: the image only needs to run the package),
  then put `/app/.venv/bin` on the `PATH` ([Installing your package with uv](../docker/lesson.md#installing-your-package-with-uv)).
- `ENTRYPOINT ["study"]`, in exec form, is a command that stays: the words
  after the image's name in `docker run` are added to it. So
  `docker run studytrack report` runs `study report`
  ([CMD: exec form and shell form](../docker/lesson.md#cmd-exec-form-and-shell-form)).
- A container's files are thrown away with it. `-v folder:/data` mounts a
  folder from your computer at `/data` inside the container: what the
  program saves there stays on your computer
  ([Folders: -v](../docker/lesson.md#folders--v)).
- `ENV NAME=value` sets an environment variable in the image.
- `.dockerignore` keeps files out of the build
  ([The build context and .dockerignore](../docker/lesson.md#the-build-context-and-dockerignore)).

## Your project

You'll build `studytrack` in `work/python-capstone/`, test it, release
version 1.0.0 with CI and a tag, and (optionally) put it in an image. It's
nine tasks, and each one has its own check. Plan for 2 to 3 sittings (see
*How long it takes*); Task 6 is the longest:

1. **Set up the package:** the folder, `pyproject.toml`, and a `study`
   command that prints its usage line.
2. **The Session model:** one study session, with the brief's rules.
3. **Save and log:** save a session in SQLite, and the `study log` command.
4. **Totals, the week and the streak:** the functions that add up the
   minutes, find the start of the week, and count the streak.
5. **The report and streak commands:** `study report`,
   `study report --week` and `study streak`.
6. **Test it:** your own tests, which must catch planted bugs.
7. **CI on every push:** GitHub runs your tests each time you push.
8. **Release 1.0.0:** a version, a changelog, a lock file, a release
   workflow and an annotated tag.
9. *(optional)* **Containerise it:** put `study` in a Docker image.

You started the module at the top of this lesson. (If not, run
`uv run course start python-capstone` now.) The starter is nearly empty:
a `README.md` with the layout, and a `.gitignore`.

**First, the quiz.** Answer the questions in
`work/python-capstone/quiz.yaml`, then check it:

```bash
uv run course check python-capstone
```

The project is only graded once the quiz passes. Wrong answers come with a
link to the section to re-read.

Check after every task:

```bash
uv run course check python-capstone
```

If a check fails, it says what it tried and what it got. Try the same thing
yourself (see *Trying it out*), and read any error from the bottom up.

### Task 1: Set up the package

1. Make `work/python-capstone/pyproject.toml`:

   ```toml
   [project]
   name = "studytrack"
   version = "0.1.0"
   description = "Log study sessions and see your progress."
   requires-python = ">=3.12"
   dependencies = ["pydantic>=2"]

   [project.scripts]
   study = "studytrack.__main__:main"

   [build-system]
   requires = ["hatchling"]
   build-backend = "hatchling.build"
   ```

   Pydantic is listed as a dependency: `studytrack` needs it to run.
2. Make the `studytrack` folder in `work/python-capstone`, with an
   `__init__.py` (a docstring is enough) and a `__main__.py`.
3. In `__main__.py`, write `main(argv=None)`, as in *Recap: a package with
   a command*. With no words, it prints the usage line, to stderr
   (`print(..., file=sys.stderr)`, as the brief says), and returns 1:

   ```text
   usage: study log <subject> <minutes> [--day YYYY-MM-DD] [--note TEXT] | study report [--week] | study streak
   ```

   For now, any other word prints `error: unknown command ...` and the
   usage line (both to stderr), and returns 1. End the file with
   `if __name__ == "__main__":` and `sys.exit(main())`.
4. Try it: `(cd work/python-capstone && uv run python -m studytrack)` prints
   the usage line (see *Trying it out* for what `uv run` makes the first
   time). Then check.

### Task 2: The Session model

1. In `models.py`, write the `Session` model from *How it fits together*,
   with the brief's rules. For the subject, use a plain `subject: str` and
   one validator: strip the spaces, then refuse the result unless it's 1 to
   40 characters long. (Not `Field(min_length=..., max_length=...)`: it runs
   first, and counts the spaces.) Use `Field(ge=1, le=600)` for the minutes
   and `Field(default_factory=date.today)` for the day.
2. Try it at the `>>>` prompt (see *Trying it out*). Start with
   `from studytrack.models import Session`, then make a few sessions with
   good and bad values, like `Session(subject="  Git ", minutes=45)` and
   `Session(subject="Git", minutes=0)`. Then check.

### Task 3: Save and log

1. In `db.py`, write `connect(path)` (with the `CREATE TABLE` from *How it
   fits together*) and `add_session(conn, session)`. Save the day with
   `.isoformat()`, and use `?` for every value.
2. In `__main__.py`, give `main` a second parameter, `today=None`, as in
   *Recap: dates and today*. Then add the `log` command:
   - take the options out of the words (*Recap: reading the command line*).
     An option the command doesn't know (anything starting with `--` other
     than `--day` and `--note`, like `--days`), or `--day` or `--note` with
     nothing after it, is bad input: print an `error:` line and return 1;
   - you need exactly two words left, the subject and the minutes; if not,
     print the usage line and return 1;
   - put the fields in a dictionary, with `today` as the day if there's no
     `--day`, and make a `Session` with `Session.model_validate(...)`;
   - on `ValidationError`, print one `error:` line per problem, as in
     *Recap: a Pydantic model*, and return 1, **before** opening the
     database;
   - the day must not be after `today` (the `today` your `main` was given,
     not `date.today()`: `Session` can't know it, so check it in `log`, once
     the `Session` is made). If it is, print
     `error: day: 2026-03-11 is in the future` (with that day) and return 1,
     before opening the database. Today itself is fine;
   - every `error:` line and the usage line goes to stderr:
     `print(..., file=sys.stderr)` (`import sys` at the top);
   - otherwise open the database at `os.environ.get("STUDY_DB", "study.db")`,
     save the session, close the connection, print
     `Logged 45 min of Python on 2026-03-10.` (with the session's own
     values) and return 0.
   - Every other word is still `error: unknown command ...`: the report
     and streak commands come in Task 5.
3. Try it with good and bad input, on a throwaway database (see *Trying it
   out*). The `report` command only comes in Task 5, so to see what was
   saved until then, ask the database yourself:

   ```bash
   (cd work/python-capstone && uv run python -c "import sqlite3; print(sqlite3.connect('study.db').execute('SELECT * FROM sessions').fetchall())")
   ```

   (Use the same file the command saved to: `study.db`, or the one `STUDY_DB`
   named.) Then check.

### Task 4: Totals, the week and the streak

1. In `db.py`, write `totals(conn, since=None)` and `study_days(conn)`.
   For `since`, add `WHERE day >= ?` to the SQL only when `since` isn't
   `None` (build the SQL text in steps, and the list of values with it).
2. In `reports.py`, write `week_start(today)`, `streak(days, today)` and
   `report_lines(rows)`.
3. Try each function at the `>>>` prompt (see *Trying it out*): save a few
   sessions on different days with `add_session` and call `totals` and
   `study_days`; call `week_start`, `streak` and `report_lines` with values
   of your own. Then check. The checks call each function directly, so a
   message names the one that's wrong. The commands that use them come in
   Task 5.

### Task 5: The report and streak commands

1. In `__main__.py`, add the commands:
   - `report`: with no more words, every session; with `--week`,
     `since=week_start(today)`; anything else (`--month`, or an extra word
     like `study report weekly`) prints the usage line (to stderr) and
     returns 1. Print `report_lines(...)`, one per line, or
     `No sessions yet.` when there are no rows. (This is the command's
     output, so a plain `print`: stdout.)
   - `streak`: print `Streak: 1 day` or `Streak: N days`. It takes no more
     words: `study streak now` prints the usage line (to stderr) and returns 1.
   - Everything else is still `error: unknown command ...`.
2. Try it on a throwaway database with a few sessions on different days.
   Try `main(["streak"], today=date(...))` with a few different todays.
   Then check.

### Task 6: Test it

This is the longest task: plan a sitting for it (see *How long it takes*).
It's also where most of the learning is. Write the tests a few at a time,
run them (step 4), and only then check: the check answers more slowly than
the earlier ones, because it runs your tests many times.

1. Make the folder `work/python-capstone/tests`, with two files in it:
   `test_studytrack.py` for your tests, and `conftest.py` with the `db`
   fixture from *Testing the command: main, monkeypatch and capsys*.
2. Add this to `work/python-capstone/pyproject.toml`, at the end. It tells
   pytest to import `studytrack` from `work/python-capstone`:

   ```toml
   [tool.pytest.ini_options]
   pythonpath = ["."]
   ```

3. Write tests for the brief, as in *Recap: tests that catch bugs*. Import
   from `studytrack.models`, `studytrack.db` and `studytrack.reports`. Cover
   each rule at its edges:
   - **validation:** a subject keeps no spaces around it; a subject of only
     spaces, and one of 41 characters, are refused; a subject of 40
     characters is accepted, even with spaces around it; 0 and 601 minutes
     are refused, and 1 and 600 are accepted;
   - **totals:** minutes are added up, the biggest total comes first, and
     equal totals are in name order;
   - **the week:** it starts 6 days before today, and `totals(conn, since)`
     counts a session saved on the `since` day;
   - **the streak:** it may end yesterday, and it stops at a missing day;
   - **the report's lines:** call `report_lines` with a few rows and compare
     the whole list: every subject padded to the same width, the minutes
     lined up on the right, and the `Total` line last. Include a case where
     `Total` is the longest name (a subject like `Go`), since the word
     counts toward the width;
   - **the `log` command:** call `main(["log", ...], today=...)` in a test
     that asks for the `db` fixture, which sets `STUDY_DB` to a file in
     `tmp_path` (see *Testing the command: main, monkeypatch and capsys*). A
     good `log` returns 0, prints the `Logged`
     line (on `capsys.readouterr().out`), and saves the right minutes on the
     day from `--day`. A bad one returns 1, prints an `error:` line (on
     `.err`) and saves nothing.

   Don't skip any test (`skip`, `skipif` or `xfail`): the checks refuse them.
4. Run them:

   ```bash
   uv run pytest work/python-capstone/tests
   ```

   They must all pass on your code.
5. Check. The checks run your tests on their own correct `studytrack`
   (they must pass there too), then on copies with planted bugs (see *Test
   only what the brief promises*). A message says what slipped past your
   tests, and how to test for it.

### Task 7: CI on every push

Tests you only run by hand get forgotten. Make GitHub run them every time
you push. Read *Two packages in one repository* first.

1. Add pytest as a dev dependency. This adds it to `pyproject.toml` and
   updates `work/python-capstone/uv.lock` (`uv run` made that file already;
   if it's missing, this makes it):

   ```bash
   (cd work/python-capstone && uv add --dev pytest)
   ```

   Then run the tests the way GitHub will, in the package's own environment:

   ```bash
   (cd work/python-capstone && uv run pytest)
   ```

   You may see the harmless `VIRTUAL_ENV ... will be ignored` warning.
2. Make the tests workflow below.
3. Commit your package, its tests, the lock file and the workflow, and push:

   ```bash
   git add .github/workflows/studytrack-tests.yml work/python-capstone
   git commit -m "studytrack: CI on every push"
   git push
   ```

   `git add work/python-capstone` adds your code, tests and lock.
   `.gitignore` keeps `study.db`, `.venv` and `dist` out.
4. On GitHub's **Actions** tab, watch *studytrack tests* run. When it's
   green, GitHub has run your tests on its own computer.

The checks read the workflow file; they don't wait for GitHub's run. If
GitHub's run is red, open it and read the failing step from the bottom up.
Then check.

#### The tests workflow

Make `.github/workflows/studytrack-tests.yml`:

```yaml
name: studytrack tests

on:
  push:
    paths:
      - "work/python-capstone/**"
      - ".github/workflows/studytrack-tests.yml"
  pull_request:
    paths:
      - "work/python-capstone/**"
      - ".github/workflows/studytrack-tests.yml"

jobs:
  test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: work/python-capstone
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
      - name: Run the tests
        run: uv run pytest
```

It's *Tags, releases and CI*'s tests workflow, for this folder. `paths:`
also lists the workflow file itself, so a change to the workflow is tested
too. It runs `uv run pytest` in the package's own environment, which only
has what `pyproject.toml` asks for: that's why step 1 added pytest as a dev
dependency.

Keep the test step as it is. Adding `|| true` or `continue-on-error: true` to
it would make GitHub call failing tests a pass, so the check refuses them.

### Task 8: Release 1.0.0

Time for version 1.0.0: a changelog, a lock file, a release workflow and an
annotated tag. The tests workflow is already in your Task 7 commit.

Do all of this on the `main` branch: the checks look for the release there.
`git branch --show-current` prints the branch you're on. If it isn't `main`,
run `git switch main` first.

1. Make the release workflow below.
2. Make the release commit and its tag, as in *The release commit and its
   tag*.
3. Check. Then commit and push anything `git status` still lists.

#### The release workflow

Make `.github/workflows/studytrack-release.yml`:

```yaml
name: studytrack release

on:
  push:
    tags:
      - "studytrack-v*"

permissions:
  contents: write

jobs:
  release:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: work/python-capstone
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
      - name: Run the tests
        run: uv run pytest
      - name: Build the package
        run: uv build
      - name: Create the GitHub release
        run: gh release create "$GITHUB_REF_NAME" dist/* --title "$GITHUB_REF_NAME" --notes "See work/python-capstone/CHANGELOG.md for what changed."
        env:
          GH_TOKEN: ${{ github.token }}
```

It runs only on `studytrack-v*` tags. It tests first, so a broken version is
never released. `dist/*` is relative to the `working-directory`.

#### The release commit and its tag

GitHub runs the workflows as they are in the **tagged** commit. So the
release workflow goes in the release commit, with the version, the changelog
and the lock. (The tests workflow is in your Task 7 commit, which comes
before it: that's fine.)

1. In `work/python-capstone/pyproject.toml`, set `version = "1.0.0"`.
2. Make `work/python-capstone/CHANGELOG.md`, with today's date in the 1.0.0
   heading (`date +%F` prints it: the example's `2026-03-10` is only an
   example), and your own lines under `### Added`:

   ```markdown
   # Changelog

   All notable changes to studytrack are written down here.
   The format is based on Keep a Changelog, and studytrack uses Semantic Versioning.

   ## [Unreleased]

   ## [1.0.0] - 2026-03-10

   ### Added

   - `study log` saves a study session, checked by Pydantic, to SQLite.
   - `study report` and `study report --week` show the minutes per subject.
   - `study streak` counts the days in a row you studied.
   ```

3. Update the lock file to 1.0.0:

   ```bash
   (cd work/python-capstone && uv lock)
   ```

4. Commit it all as one release commit, and push:

   ```bash
   git add .github/workflows/studytrack-release.yml work/python-capstone
   git commit -m "studytrack: release 1.0.0"
   git push
   ```

   This commit holds the release workflow and the three changes above: the
   version, the changelog and the lock.
5. Tag the release commit, annotated, and push the tag by name:

   ```bash
   git tag -a studytrack-v1.0.0 -m "studytrack 1.0.0"
   git push origin studytrack-v1.0.0
   ```

6. On GitHub's **Actions** tab, watch *studytrack release* run. When it's
   green, open **Releases**: `studytrack-v1.0.0` is there, with the package
   files.

The checks read the release workflow; they don't wait for GitHub's run. If
GitHub's run is red, open it and read the failing step from the bottom up.

That's every required task: the capstone is done. If `git status` lists
changes (your quiz answers, for example), commit and push them.

### Task 9: Containerise it

This task is **optional**: the module is complete without it, and finishing
it earns a ⭐ on your progress page. It needs Docker (see *Is Docker
ready?* in *Containers with Docker*).

Put `study` in an image, with the sessions saved in a folder you mount, so
they outlive each container.

1. Make `work/python-capstone/Dockerfile`:

   ```dockerfile
   FROM python:3.12-slim
   RUN pip install --no-cache-dir uv==0.9.27
   WORKDIR /app
   COPY pyproject.toml uv.lock ./
   COPY studytrack ./studytrack
   RUN uv sync --frozen --no-editable --no-dev
   ENV PATH="/app/.venv/bin:$PATH"
   ENV STUDY_DB=/data/study.db
   ENTRYPOINT ["study"]
   ```

   `--no-dev` leaves out the dev dependencies: the image runs `study`, not
   the tests. `STUDY_DB` points into `/data`, the folder you'll mount.
2. Make `work/python-capstone/.dockerignore`, so your `.venv`, caches and
   your own `study.db` stay out of the build:

   ```text
   .venv
   **/__pycache__
   *.db
   ```

3. Build it, and log two sessions with two containers, mounting the same
   folder:

   ```bash
   docker build -t studytrack work/python-capstone
   mkdir -p work/python-capstone/data
   docker run --rm -v "$PWD/work/python-capstone/data:/data" studytrack log Python 30
   docker run --rm -v "$PWD/work/python-capstone/data:/data" studytrack log Git 15
   docker run --rm -v "$PWD/work/python-capstone/data:/data" studytrack report
   ```

   The report shows both sessions: each container is new, but the database
   is in your folder. (`*.db` in `.gitignore` keeps it out of Git.)
4. Check. The checks build your image, then log sessions and print the
   report with containers of their own.
5. Commit and push the two new files (the checks' "Not committed yet" note
   lists them, until you do):

   ```bash
   git add work/python-capstone/Dockerfile work/python-capstone/.dockerignore
   git commit -m "studytrack: a Dockerfile"
   git push
   ```

   `work/python-capstone/data` stays out: `*.db` in `.gitignore` covers the
   database in it.

## What you built

![Seen from outside for the first time, the workshop glows on its hilltop at dusk: through its open doors the explorer's machine stays on the bench, its three glass tubes of sand at three heights and its lamps lit, beside a row of level balances with teal lamps, while the explorer in a green cloak raises a hand on the grass and a courier in a teal cloak wheels a handcart with one ribbon-tied, tagged crate down the lantern-lit path towards the far-off windows of a village, the way studytrack 1.0.0 went out tested and tagged while your own sessions stay with you.](images/what-you-built.webp)

`studytrack`, built from a brief: this time nobody handed you the inside. The
machine on the bench is the program. The hopper is `study log`, where a
session is checked by `Session` and saved by `add_session`. The three tubes
are `study report`, biggest total first, from `totals` and `report_lines`,
and the row of lamps is `study streak`. The balances are your own tests: they
tipped on every copy the checks planted a bug in, and GitHub runs them again
every time you push a change. The crate on the cart is the release: the
commit you tagged `studytrack-v1.0.0`, built into package files on your
**Releases** page. It carries your code, not your sessions: those stay on
your bench, in `study.db`. If you did Task 9, the same `study` runs from a
Docker image too, with its sessions in a folder you mount.

**Something to think about:** the crate carries your code, and every
`study.db` stays with whoever made it. Suppose version 1.1.0 should also
record where you studied: one more column in the `sessions` table. On your
own computer you can delete `study.db` and start again, as *Trying it out*
says. Someone who has logged a year of sessions with 1.0.0 can't, and
`CREATE TABLE IF NOT EXISTS` leaves their old table as it is. What would the
new `studytrack` have to do the first time it opens an old file? And would
you call that release 1.1.0, or 2.0.0?
