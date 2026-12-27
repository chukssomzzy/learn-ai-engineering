# Databases and SQL

> **This module is optional.** If you already know SQL, skip it: it doesn't
> count toward your module total, and finishing it earns a ⭐. Later modules
> assume you can do everything in *Skip this module?* below, so read that list
> first and decide.

In *Classes and dataclasses* you built a small library system: books, members,
and loans with due dates, kept in Python objects and maybe saved to a JSON
file. That's fine for a handful of books. In this module you'll move the
library into a **database**, and learn **SQL**, the language almost every
database speaks. You'll build a **library database** that answers questions
like this:

```
>>> overdue(conn, "2026-03-15")
[{'name': 'Ada', 'title': 'Dune', 'due': '2026-03-01'}, {'name': 'Grace', 'title': 'Emma', 'due': '2026-03-14'}]
```

Everything here uses **SQLite**, a database that comes with Python. There's no
server to install, nothing to sign up for, and it works offline.

Start the module now, so your files are ready while you read:

```bash
uv run course start python-sql
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (run `python` in
  the terminal to get it, and `exit()` to leave). The lines under it are what
  Python shows back. Lines starting with `...` are the rest of a block: Python
  shows the `...` for you, and you press Enter on an empty `...` line to run
  the block.
- Commands like `uv ...`, `python ...` or `git ...` with no `>>>` in front:
  type them in the **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

The examples build on each other, so type them at **one** `>>>` prompt, in
order, from *Opening a database from Python* onwards. If you `exit()` by
mistake, or a typo leaves you out of step, don't retype everything: see *Lost
your session? Paste this*.

## Skip this module?

Later modules (the Python capstone saves study sessions in a database, and the
Docker Compose, vector database and deployment modules run a Postgres database)
assume you can already:

- create a table with `CREATE TABLE`, a primary key and column types;
- add, read, change and delete rows with `INSERT`, `SELECT ... WHERE ... ORDER BY`,
  `UPDATE` and `DELETE`;
- link two tables with a foreign key, and combine them with `JOIN`;
- count with `GROUP BY` and `COUNT`;
- run SQL from Python with `?` parameters (never f-strings), and `commit()`.

If all of that is familiar, skip to the next module. If any of it isn't, stay.

## Lost your session? Paste this

The practice database lives in memory, so `exit()` wipes it. To get back to
where you were, save this as `practice.py` in the course folder:

```python
import sqlite3

conn = sqlite3.connect(":memory:")
conn.execute("""
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        year INTEGER
    )
""")
conn.executemany(
    "INSERT INTO books (title, author, year) VALUES (?, ?, ?)",
    [("Dune", "Frank Herbert", 1965),
     ("Emma", "Jane Austen", 1815),
     ("Persuasion", "Jane Austen", 1817),
     ("The Hobbit", "J.R.R. Tolkien", 1937),
     ("Pride and Prejudice", "Jane Austen", 1813)],
)
conn.commit()
```

Then run `python -i practice.py`. You get a `>>>` prompt with `conn` ready and
five books in it: the state you have at the start of *Reading rows: SELECT*
(and *Changing and deleting rows*).

If you were further on, also add these lines to the end of `practice.py`. They
repeat *Changing and deleting rows* and *Linking tables*, so use them from
*Joining tables* onwards:

```python
with conn:
    conn.execute("UPDATE books SET year = ? WHERE title = ?", (1966, "Dune"))
    conn.execute("DELETE FROM books WHERE id = ?", (5,))
conn.execute("PRAGMA foreign_keys = ON")
conn.execute("CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
conn.execute("""
    CREATE TABLE IF NOT EXISTS loans (
        id INTEGER PRIMARY KEY,
        book_id INTEGER NOT NULL REFERENCES books (id),
        member_id INTEGER NOT NULL REFERENCES members (id),
        due TEXT NOT NULL
    )
""")
with conn:
    conn.executemany("INSERT INTO members (name) VALUES (?)", [("Ada",), ("Grace",), ("Linus",)])
    conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (1, 1, "2026-03-01"))
    conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (2, 2, "2026-03-20"))
    conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (4, 1, "2026-03-10"))
```

(Lost after *Counting with GROUP BY*? Type its `fines` lines again too.)
Press Ctrl+D or type `exit()` to leave, as always.

## What a database is

A **database** is a program that stores data for other programs, and answers
questions about it. You've already stored data in JSON files. Why not keep
doing that?

- **A JSON file is all or nothing.** To find one book, you read the whole file.
  To change one loan, you write the whole file back. With a million loans,
  that's slow. A database reads and writes only what it needs.
- **A crash can ruin a JSON file.** If the program stops halfway through writing,
  the file is half old, half new, and maybe not valid JSON at all. A database
  makes every change **all or nothing**: it happens completely, or not at all.
- **A JSON file has no rules.** Nothing stops a loan for a book that doesn't
  exist, or a book with no title. A database checks rules you give it, every
  time, whichever program writes the data.
- **Two programs can't share a JSON file safely.** If both write at once, one
  overwrites the other. A database lets them take turns.
- **Questions need code.** "Which members have overdue books?" is a loop you
  write by hand over a JSON file. A database answers it from one line of SQL.

Most databases, such as **Postgres** (which you'll meet in later modules), run
as a separate server. **SQLite** is different: the whole database is one
ordinary file (or lives in memory), and Python's `sqlite3` module reads and
writes it directly. The SQL you learn here works almost unchanged in Postgres.

## Tables, rows and columns

A database keeps data in **tables**. A table looks like a spreadsheet:

| id | title | author | year |
|---|---|---|---|
| 1 | Dune | Frank Herbert | 1965 |
| 2 | Emma | Jane Austen | 1815 |
| 3 | Persuasion | Jane Austen | 1817 |

- Each **column** has a name (`title`) and a type of value (text). Every row has
  the same columns.
- Each **row** is one thing: one book. It's like one dictionary in a list of
  dictionaries, where every dictionary has the same keys.
- The **primary key** (`id` here) is a column whose value is different in every
  row, so it names exactly one row: "book 2" is the row with `id` 2, even if
  there are two books called *Emma*. (If you delete the newest row, SQLite can
  give its number to the next new row. So don't keep an `id` after you delete
  its row.)

A library database has several tables: `books`, `members` and `loans`. Each
holds one kind of thing.

![In a lantern-lit workshop room, one tall board holds only small books and another holds only hooded figurines, each on its own ledge, and on the desk between them stands one candle with two glowing cords, one pegged in beside a book and the other, with an explorer's hand still on its peg, beside a figurine: a database keeps each kind of thing in a table of its own, and a loan copies neither the book nor the member, it only points at one of each and keeps its due date.](images/a-loan-is-two-cords.webp)

## Opening a database from Python

Start `python` and connect to a database:

```python
>>> import sqlite3
>>> conn = sqlite3.connect(":memory:")
```

`sqlite3.connect()` opens a database and gives back a **connection**, `conn`:
everything you do to the database goes through it. `":memory:"` is a special
name: a brand-new, empty database that lives in memory and disappears when you
`exit()`. Perfect for practising. `sqlite3.connect("library.db")` would use a
file instead, and create it if it isn't there. (If you ever use a file, add
`*.db` to your `.gitignore` so it isn't committed, and call `conn.close()` when
you're done with it.)

You send SQL to the database with `conn.execute()`, which takes the SQL as a
string. SQL keywords such as `SELECT` are written in capitals by habit, to tell
them apart from table and column names, but SQLite doesn't mind either way.

## Creating a table

`CREATE TABLE` makes a table. You name it and list its columns, each with a
type and any rules:

```python
>>> conn.execute("""
...     CREATE TABLE IF NOT EXISTS books (
...         id INTEGER PRIMARY KEY,
...         title TEXT NOT NULL,
...         author TEXT NOT NULL,
...         year INTEGER
...     )
... """)
<sqlite3.Cursor object at 0x7f3a2c1e5b40>
```

(`execute()` gives back a **cursor**, and the prompt shows it. You'll use it in
a moment; for now, ignore it. The number in it changes every time.)

The SQL is long, so it's in a triple-quoted string, which can run over several
lines. Line by line:

- `CREATE TABLE IF NOT EXISTS books`: make a table called `books`, unless
  there's one already. Without `IF NOT EXISTS`, running it a second time
  crashes with `table books already exists`.
- `id INTEGER PRIMARY KEY`: the primary key. In SQLite, a column written
  exactly `INTEGER PRIMARY KEY` fills itself in: each new row gets the next
  number (1, 2, 3...), so you never choose ids yourself. (`INT PRIMARY KEY`
  looks the same but doesn't do this: write `INTEGER`.)
- `title TEXT NOT NULL`: a text column. `NOT NULL` means every row must have a
  title. **NULL** is SQL's "no value", like Python's `None`.
- `year INTEGER`: a whole number, which may be left empty.

A column can have more rules. `UNIQUE` means no two rows may have the same
value in that column, such as an email address:

```sql
email TEXT NOT NULL UNIQUE
```

Each rule is checked every time a row is added or changed. A row that breaks
one is refused with an `IntegrityError`, and the table is left as it was:

```
sqlite3.IntegrityError: NOT NULL constraint failed: books.author
sqlite3.IntegrityError: UNIQUE constraint failed: members.email
```

To delete a whole table, and every row in it, there's `DROP TABLE books`.
Careful: there's no undo.

## Types in SQLite

SQLite has only a few types:

| Type | Holds | In Python |
|---|---|---|
| `INTEGER` | whole numbers | `int` |
| `REAL` | numbers with a point | `float` |
| `TEXT` | text | `str` |
| `BLOB` | raw bytes, such as an image | `bytes` |
| `NULL` | no value | `None` |

There's no date type and no true/false type. Store dates as text (see *Dates
in SQLite*), and true/false as `1` and `0`.

SQLite is relaxed about types: a column's type is a preference, not a rule. It
turns `"42"` into `42` for an `INTEGER` column if it can, but it would store
`"abc"` there without complaint. Other databases, such as Postgres, refuse it.
So give each column the type of value you mean to store, and store only that.

## Adding rows: INSERT

`INSERT` adds a row. Name the columns, then give a value for each, in the same
order:

```python
>>> cur = conn.execute("INSERT INTO books (title, author, year) VALUES ('Dune', 'Frank Herbert', 1965)")
>>> cur.lastrowid
1
```

In SQL, text goes in **single** quotes: `'Dune'`. Numbers don't need quotes.
There's no `id` in the list, so SQLite chose one, and the cursor's `lastrowid`
says which: `1`.

To see what's in the table, ask for every row with `SELECT * FROM books`, and
collect the answer with `fetchall()`:

```python
>>> conn.execute("SELECT * FROM books").fetchall()
[(1, 'Dune', 'Frank Herbert', 1965)]
```

Each row comes back as a **tuple**: like a list in round brackets, that can't
be changed. The values are in the columns' order.

Writing the values into the SQL by hand works for a fixed example. But in a
program, the values come from variables, and that needs care.

## Parameters: never build SQL from strings

Your program has a title in a variable. The obvious way to put it in the SQL is
an f-string. **Don't.** Here's why:

```python
>>> author = "Flann O'Brien"
>>> conn.execute(f"SELECT * FROM books WHERE author = '{author}'")
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
sqlite3.OperationalError: near "Brien": syntax error
```

The f-string built the SQL `... WHERE author = 'Flann O'Brien'`. The quote in
`O'Brien` ended the text early, and SQLite tried to read `Brien'` as SQL.
That's a crash for a perfectly good name. Worse, someone can **choose** a value
that is valid SQL. Here's a function that finds books, built with an f-string:

```python
>>> def find_books(conn, author):
...     return conn.execute(f"SELECT title FROM books WHERE author = '{author}'").fetchall()
...
>>> find_books(conn, "Jane Austen")
[]
>>> find_books(conn, "nobody' OR '1'='1")
[('Dune',)]
```

The second "author" made the SQL `WHERE author = 'nobody' OR '1'='1'`, and
`'1'='1'` is true for every row, so it gives back **every book** (there's only
*Dune* so far). Now imagine it's a `DELETE` (see *Changing and deleting rows*),
or a search that should only show your own data: one well-chosen value deletes
every row, or shows everyone's. This is **SQL injection**, one of the most
common security holes on the web.

The fix is **parameters**. Write a `?` in the SQL where each value goes, with
**no quotes** around it, and pass the values separately, as a tuple:

```python
>>> title, author, year = "Emma", "Jane Austen", 1815
>>> cur = conn.execute(
...     "INSERT INTO books (title, author, year) VALUES (?, ?, ?)",
...     (title, author, year),
... )
>>> cur.lastrowid
2
```

The SQL and the values reach SQLite separately, so a value is **never** read as
SQL. `O'Brien` is stored as `O'Brien`, and `nobody' OR '1'='1` is just an odd
name that matches nobody. It's also easier to write: no quotes to get right,
and numbers stay numbers.

- One `?` per value, and the values in the same order as the `?`s.
- `?` works for **values** only: not for table or column names, or keywords.
- One value still needs a tuple, and a tuple with one item needs a comma:
  `(author,)`. Without the comma, `(author)` is just `author` in brackets, a
  string, and `sqlite3` takes each letter as a separate value:

  ```
  sqlite3.ProgrammingError: Incorrect number of bindings supplied. The current statement uses 1, and there are 11 supplied.
  ```

`executemany()` runs the same SQL once per tuple in a list:

```python
>>> conn.executemany(
...     "INSERT INTO books (title, author, year) VALUES (?, ?, ?)",
...     [("Persuasion", "Jane Austen", 1817),
...      ("The Hobbit", "J.R.R. Tolkien", 1937),
...      ("Pride and Prejudice", "Jane Austen", 1813)],
... )
<sqlite3.Cursor object at 0x7f3a2c1e5c40>
```

You may also see named parameters, `VALUES (:title, :author, :year)` with a
dictionary instead of a tuple. They're just as safe. The rule is the same:
**the values never go into the SQL string.**

## Saving for good: commit

There's a surprise waiting. If this were a database file (not `":memory:"`), and
you opened it again from another program, or after an `exit()`, the books you
just added wouldn't be there.

When you change data with `INSERT`, `UPDATE` or `DELETE`, `sqlite3` starts a
**transaction**: a set of changes that are only **pending**. Your own
connection sees them, but nobody else does, and they're thrown away if the
program ends. `conn.commit()` makes them permanent, all at once:

```python
>>> conn.commit()
```

Forgetting to commit is the most common database bug. It hides well: the
function that added a row can read it back, so it looks fine, but any other
connection (another program, or the same program tomorrow) never sees it.

The tidy way is a `with conn:` block. When the block ends normally, it commits.
If an error happens inside it, it **rolls back** instead: every pending change
is undone, and the error carries on up as usual.

```python
with conn:
    conn.execute("INSERT INTO books (title, author, year) VALUES (?, ?, ?)", (title, author, year))
```

Careful: `with conn:` does **not** close the connection, unlike `with open(...)`
for a file. It only commits or rolls back. The connection stays open, ready for
more. (`conn.close()` closes it. A function that's given a connection should
never close it: the caller still needs it.)

`CREATE TABLE` doesn't need a commit in Python's `sqlite3`: it's saved straight
away.

## Reading rows: SELECT

`SELECT` asks a question. You've seen `SELECT *`, where `*` means "every
column". Name the columns you want instead, and add a `WHERE` to keep only the
rows that match:

```python
>>> conn.execute("SELECT title, year FROM books WHERE author = ?", ("Jane Austen",)).fetchall()
[('Emma', 1815), ('Persuasion', 1817), ('Pride and Prejudice', 1813)]
```

Rows come back in whatever order the database finds them. If the order
matters, say so with `ORDER BY`. It sorts smallest first; add `DESC` for
largest first:

```python
>>> conn.execute("SELECT title, year FROM books WHERE author = ? ORDER BY year", ("Jane Austen",)).fetchall()
[('Pride and Prejudice', 1813), ('Emma', 1815), ('Persuasion', 1817)]
>>> conn.execute("SELECT title, year FROM books ORDER BY year DESC LIMIT 2").fetchall()
[('Dune', 1965), ('The Hobbit', 1937)]
```

`LIMIT 2` keeps only the first two rows of the answer, after sorting. To sort
by two things, list both: `ORDER BY author, year` sorts by author, and books by
the same author by year.

A `WHERE` can compare with `=`, `!=`, `<`, `<=`, `>`, `>=`, and combine
conditions with `AND` and `OR`, like an `if` in Python. Note that SQL's "equal"
is a single `=`:

```python
>>> conn.execute("SELECT title FROM books WHERE year < 1900 AND author != ?", ("Jane Austen",)).fetchall()
[]
```

To check for "no value", write `IS NULL` (or `IS NOT NULL`), not `= NULL`.

There are three ways to collect the answer:

- `fetchall()` gives back a list of every row: `[]` if none matched.
- `fetchone()` gives back the first row, or `None` if none matched.
- `for row in conn.execute(...):` loops over the rows one by one.

```python
>>> conn.execute("SELECT title FROM books WHERE year > ?", (1900,)).fetchone()
('Dune',)
>>> conn.execute("SELECT title FROM books WHERE year > 3000").fetchone()
>>> conn.execute("SELECT COUNT(*) FROM books WHERE year < 1950").fetchone()
(4,)
```

(The middle one gave back `None`, so the prompt shows nothing.) `COUNT(*)`
counts the rows that match, instead of giving them back. More on counting in
*Counting with GROUP BY*.

## Rows as dictionaries

Tuples are short, but `row[2]` doesn't say what it is. Set the connection's
`row_factory` to `sqlite3.Row`, and each row can be read by column name too:

```python
>>> conn.row_factory = sqlite3.Row
>>> row = conn.execute("SELECT * FROM books WHERE id = ?", (1,)).fetchone()
>>> row
<sqlite3.Row object at 0x7f3a2c1d9e10>
>>> row["title"]
'Dune'
>>> dict(row)
{'id': 1, 'title': 'Dune', 'author': 'Frank Herbert', 'year': 1965}
```

A `sqlite3.Row` isn't a dictionary: it prints as `<sqlite3.Row object ...>`,
and it can't be compared with one. `dict(row)` turns it into a real
dictionary, with the column names as keys. For a list of rows, use a list
comprehension:

```python
>>> rows = conn.execute("SELECT title, year FROM books WHERE author = ? ORDER BY year", ("Jane Austen",)).fetchall()
>>> [dict(row) for row in rows]
[{'title': 'Pride and Prejudice', 'year': 1813}, {'title': 'Emma', 'year': 1815}, {'title': 'Persuasion', 'year': 1817}]
```

The rest of the examples are easier to read as tuples, so switch back:

```python
>>> conn.row_factory = None
```

## Changing and deleting rows: UPDATE and DELETE

`UPDATE` changes rows that are already there. `SET` says what to change, and
`WHERE` says **which rows**:

```python
>>> with conn:
...     cur = conn.execute("UPDATE books SET year = ? WHERE title = ?", (1966, "Dune"))
...
>>> cur.rowcount
1
```

`DELETE` removes rows. Again, `WHERE` says which. First, see what's in the
table, so you know which book has id 5:

```python
>>> conn.execute("SELECT id, title FROM books").fetchall()
[(1, 'Dune'), (2, 'Emma'), (3, 'Persuasion'), (4, 'The Hobbit'), (5, 'Pride and Prejudice')]
```

Now delete book 5, *Pride and Prejudice*:

```python
>>> with conn:
...     cur = conn.execute("DELETE FROM books WHERE id = ?", (5,))
...
>>> cur.rowcount
1
>>> conn.execute("SELECT id, title FROM books").fetchall()
[(1, 'Dune'), (2, 'Emma'), (3, 'Persuasion'), (4, 'The Hobbit')]
```

`rowcount` says how many rows were changed or deleted.

> **Warning: never forget the WHERE.** `UPDATE books SET year = 1966`, with no
> `WHERE`, changes **every** book's year. `DELETE FROM books`, with no `WHERE`,
> deletes **every** book. SQLite won't ask "are you sure?". Write the `WHERE`
> first, and say exactly which row you mean: `WHERE id = ?` is safest, because
> the primary key names one row.

## Linking tables: foreign keys

A loan joins a book to a member. It doesn't copy the book's title or the
member's name: it stores their **ids**. Make a `members` table, and a `loans`
table whose columns point at the other two:

```python
>>> conn.execute("PRAGMA foreign_keys = ON")
<sqlite3.Cursor object at 0x7f3a2c1e5d40>
>>> conn.execute("CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
<sqlite3.Cursor object at 0x7f3a2c1e5e40>
>>> conn.execute("""
...     CREATE TABLE IF NOT EXISTS loans (
...         id INTEGER PRIMARY KEY,
...         book_id INTEGER NOT NULL REFERENCES books (id),
...         member_id INTEGER NOT NULL REFERENCES members (id),
...         due TEXT NOT NULL
...     )
... """)
<sqlite3.Cursor object at 0x7f3a2c1e5f40>
```

`book_id INTEGER NOT NULL REFERENCES books (id)` is a **foreign key**: every
`book_id` must be the `id` of a row in `books`. Now add some members and loans:

```python
>>> with conn:
...     conn.executemany("INSERT INTO members (name) VALUES (?)", [("Ada",), ("Grace",), ("Linus",)])
...     conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (1, 1, "2026-03-01"))
...     conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (2, 2, "2026-03-20"))
...     conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (4, 1, "2026-03-10"))
...
<sqlite3.Cursor object at 0x7f3a2c1e6040>
<sqlite3.Cursor object at 0x7f3a2c1e6140>
<sqlite3.Cursor object at 0x7f3a2c1e6240>
<sqlite3.Cursor object at 0x7f3a2c1e6340>
>>> conn.execute("SELECT * FROM loans").fetchall()
[(1, 1, 1, '2026-03-01'), (2, 2, 2, '2026-03-20'), (3, 4, 1, '2026-03-10')]
```

Ada (member 1) has *Dune* (book 1) and *The Hobbit* (book 4); Grace has *Emma*.
A loan for book 99, which doesn't exist, is refused:

```python
>>> with conn:
...     conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (99, 1, "2026-03-20"))
...
Traceback (most recent call last):
  File "<stdin>", line 2, in <module>
sqlite3.IntegrityError: FOREIGN KEY constraint failed
```

So is deleting book 1 while a loan still points at it. Why store ids, not
names? Because a name can change, and two members can share one. If Ada
changes her name, it changes in one row of `members`, and every loan still
points at her.

`PRAGMA foreign_keys = ON` is a SQLite quirk: it only checks foreign keys if
you ask, once per connection, straight after connecting. (A `PRAGMA` is a
SQLite setting.) Without it, `REFERENCES` is written down but never checked.
Other databases always check. The `PRAGMA` does nothing in the middle of a
transaction (after an `INSERT` that isn't committed yet), so run it first.

## Joining tables: JOIN

The `loans` table is all ids: `(1, 1, 1, '2026-03-01')` doesn't say much. To
see the names and titles, **join** the tables. `JOIN` puts the row of one
table next to the matching row of another, and `ON` says what "matching" means:

```python
>>> conn.execute("""
...     SELECT members.name, books.title, loans.due
...     FROM loans
...     JOIN books ON books.id = loans.book_id
...     JOIN members ON members.id = loans.member_id
...     ORDER BY loans.due
... """).fetchall()
[('Ada', 'Dune', '2026-03-01'), ('Ada', 'The Hobbit', '2026-03-10'), ('Grace', 'Emma', '2026-03-20')]
```

Read it as: "start from `loans`; for each loan, find the book whose `id` is the
loan's `book_id`, and the member whose `id` is the loan's `member_id`". Each
loan becomes one row, with columns from all three tables. With several tables,
write `table.column` (`books.title`, `loans.due`), so it's clear which table
each column comes from: `id` alone could be any of the three.

The `ON` matters. Without it, `JOIN` pairs **every** loan with **every** book:

```python
>>> len(conn.execute("SELECT * FROM loans JOIN books").fetchall())
12
```

That's 3 loans × 4 books, mostly nonsense. Compare the wrong columns, and
you get pairs that don't belong together:

```python
>>> conn.execute("SELECT books.title, loans.due FROM loans JOIN books ON books.id = loans.member_id").fetchall()
[('Dune', '2026-03-01'), ('Emma', '2026-03-20'), ('Dune', '2026-03-10')]
```

That matched each loan's **member** id with a book id, so Ada's *Hobbit* shows
up as *Dune*. Each `ON` should compare a foreign key with the id it points at.

A plain `JOIN` keeps only rows that have a match. Linus has no loans, so
starting from `members` he disappears:

```python
>>> conn.execute("""
...     SELECT members.name, books.title
...     FROM members
...     JOIN loans ON loans.member_id = members.id
...     JOIN books ON books.id = loans.book_id
...     ORDER BY members.name, books.title
... """).fetchall()
[('Ada', 'Dune'), ('Ada', 'The Hobbit'), ('Grace', 'Emma')]
```

A `LEFT JOIN` keeps **every** row of the table on its left (the one before it),
match or not, and fills the missing columns with `NULL`:

```python
>>> conn.execute("""
...     SELECT members.name, books.title
...     FROM members
...     LEFT JOIN loans ON loans.member_id = members.id
...     LEFT JOIN books ON books.id = loans.book_id
...     ORDER BY members.name, books.title
... """).fetchall()
[('Ada', 'Dune'), ('Ada', 'The Hobbit'), ('Grace', 'Emma'), ('Linus', None)]
```

Use `JOIN` when you only want rows that have a match (loans with their books),
and `LEFT JOIN` when every row on the left must appear (every member, even
those with no loans).

## Counting with GROUP BY

`COUNT(*)` counted all the matching rows at once. `GROUP BY` splits the rows
into groups, one per value, and counts each group:

```python
>>> conn.execute("SELECT author, COUNT(*) AS books FROM books GROUP BY author ORDER BY books DESC, author").fetchall()
[('Jane Austen', 2), ('Frank Herbert', 1), ('J.R.R. Tolkien', 1)]
```

`AS books` gives the count a name, so you can sort by it (and so it's the key
when the row becomes a dictionary). Each group becomes **one row** of the
answer.

`SUM` adds up a column for each group. Say the library charges fines, in cents:

```python
>>> conn.execute("CREATE TABLE IF NOT EXISTS fines (id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members (id), amount INTEGER NOT NULL)")
<sqlite3.Cursor object at 0x7f3a2c1e6440>
>>> with conn:
...     conn.executemany("INSERT INTO fines (member_id, amount) VALUES (?, ?)", [(1, 50), (2, 30), (1, 120)])
...
<sqlite3.Cursor object at 0x7f3a2c1e6540>
>>> conn.execute("""
...     SELECT members.name, SUM(fines.amount) AS total
...     FROM fines
...     JOIN members ON members.id = fines.member_id
...     GROUP BY members.id
...     ORDER BY total DESC
... """).fetchall()
[('Ada', 170), ('Grace', 30)]
```

Group by `members.id`, not `members.name`: two different members can have the
same name, and grouping by name would add their fines together.

To count every member's loans, **including** members with none, combine
`LEFT JOIN` and `GROUP BY`. But watch what you count:

```python
>>> conn.execute("""
...     SELECT members.name, COUNT(*) AS on_loan
...     FROM members
...     LEFT JOIN loans ON loans.member_id = members.id
...     GROUP BY members.id
... """).fetchall()
[('Ada', 2), ('Grace', 1), ('Linus', 1)]
```

Linus has no loans, but `COUNT(*)` says 1. The `LEFT JOIN` made one row for
him, with `NULL` in every loan column, and `COUNT(*)` counts rows. Count a
column instead: `COUNT(loans.id)` counts only the values that aren't `NULL`.

```python
>>> conn.execute("""
...     SELECT members.name, COUNT(loans.id) AS on_loan
...     FROM members
...     LEFT JOIN loans ON loans.member_id = members.id
...     GROUP BY members.id
... """).fetchall()
[('Ada', 2), ('Grace', 1), ('Linus', 0)]
```

`MIN`, `MAX` and `AVG` work the same way as `SUM`.

## Indexes

To find Ada's loans, `WHERE member_id = 1`, SQLite reads **every** row of
`loans` and checks each one. With three loans, that's nothing. With three
million, it's slow. `EXPLAIN QUERY PLAN` shows how SQLite will answer a question:

```python
>>> conn.execute("EXPLAIN QUERY PLAN SELECT * FROM loans WHERE member_id = ?", (1,)).fetchall()
[(2, 0, 216, 'SCAN loans')]
```

`SCAN loans` means "read the whole table". An **index** fixes that. It's like
the index at the back of a book: a sorted list of one column's values, each
pointing at its rows, so SQLite can jump straight to them:

```python
>>> conn.execute("CREATE INDEX IF NOT EXISTS loans_by_member ON loans (member_id)")
<sqlite3.Cursor object at 0x7f3a2c1e6640>
>>> conn.execute("EXPLAIN QUERY PLAN SELECT * FROM loans WHERE member_id = ?", (1,)).fetchall()
[(3, 0, 61, 'SEARCH loans USING INDEX loans_by_member (member_id=?)')]
```

`CREATE INDEX` takes a name for the index (any name you like, unique in the
database), then the table and the column. `SEARCH ... USING INDEX` means SQLite
now jumps straight to the rows. The answer is exactly the same: an index only
makes it faster. (Don't worry about the numbers in the plan.)

Indexes aren't free: each one takes space, and every `INSERT`, `UPDATE` and
`DELETE` has to update it too. So add one when:

- you often search, join or sort by that column (`WHERE member_id = ?`, or
  `ON loans.member_id = members.id`), and
- the table is, or will be, big.

You don't need one on a primary key, or on a `UNIQUE` column: SQLite makes
those itself. To see a table's indexes:

```python
>>> conn.execute("PRAGMA index_list(loans)").fetchall()
[(0, 'loans_by_member', 0, 'c', 0)]
```

## Transactions: all or nothing

Remember that changes are pending until a commit. That's not just a nuisance:
it's what lets several changes happen **all together, or not at all**. Lend
*Persuasion* (book 3) and book 99 to Linus in one `with conn:` block:

```python
>>> try:
...     with conn:
...         conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (3, 3, "2026-03-20"))
...         conn.execute("INSERT INTO loans (book_id, member_id, due) VALUES (?, ?, ?)", (99, 3, "2026-03-20"))
... except sqlite3.IntegrityError as err:
...     print("Nothing was lent:", err)
...
<sqlite3.Cursor object at 0x7f3a2c1e6740>
Nothing was lent: FOREIGN KEY constraint failed
>>> conn.execute("SELECT COUNT(*) FROM loans").fetchone()
(3,)
```

The first `INSERT` worked. The second was refused, so `with conn:` **rolled
back** the whole block, first `INSERT` included: there are still 3 loans, not
4. A half-done change, such as money taken from one account but never added to
the other, can't happen.

This only works if nothing commits **inside** the block. A function that
commits its own change (with its own `with conn:` or `conn.commit()`) saves it
for good there and then, and a later rollback can't undo it. So to make several
changes all or nothing, do them in **one** `with conn:` block, and don't call
anything inside it that commits.

## Dates in SQLite

SQLite has no date type, so store dates as text, written **year-month-day**
with two digits for the month and day: `"2026-03-01"`. That's the ISO format,
and it has a lovely property: text in this form sorts in date order, so `<` and
`>` compare dates correctly:

```python
>>> conn.execute("""
...     SELECT books.title, loans.due
...     FROM loans JOIN books ON books.id = loans.book_id
...     WHERE loans.due < ?
... """, ("2026-03-10",)).fetchall()
[('Dune', '2026-03-01')]
```

*The Hobbit* is due on `2026-03-10` itself, so it isn't **before** that date.
Think about the edge: "due before today" is `<`, "due today or before" is `<=`.
They differ by exactly one day, a classic bug.

Without the leading zeros, it breaks: as text, `"2026-3-9"` comes **after**
`"2026-3-10"`, because `"9"` comes after `"1"`. Python's `date` gives you the
right text: `date(2026, 3, 9).isoformat()` is `'2026-03-09'`.

## Functions

Every task is a function in `work/python-sql/solution.py`, written the way you
learned in *Your first Python functions*:

- The `def` line ends with a colon `:`, and the body is indented by 4 spaces.
- `return` gives the value back to the caller. `print()` only shows it on the
  screen, and a function that reaches its end without a `return` gives back
  `None`.
- Every function takes `conn`, an open connection, as its first argument.
  **Use that connection**: don't connect to a database yourself, and don't
  close it. The checks give each function a connection to a fresh database
  (sometimes a file, so they can check from a second connection what you
  saved), opened exactly like `connect()` at the top of your file: rows come
  back as `sqlite3.Row`, and foreign keys are on.
- Functions that change data save it for good before they return (see *Saving
  for good: commit*). Functions that read data give back plain dictionaries,
  not `sqlite3.Row` objects (see *Rows as dictionaries*).
- Every value goes in through a `?` (see *Parameters: never build SQL from
  strings*). The checks try names like `O'Brien` on purpose.
- A function can call any other function in the file.

## Reading an error

When SQL goes wrong, the error comes from `sqlite3`, and the traceback ends on
the line in your file that called `execute()`:

```
>>> books_by(conn, "Frank Herbert")
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
  File "/workspaces/my-course/work/python-sql/solution.py", line 74, in books_by
    rows = conn.execute("SELECT * FROM book WHERE author = ?", (author,)).fetchall()
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
sqlite3.OperationalError: no such table: book
```

Read it from the **bottom up**, as always: the last line says **what** (there's
no table called `book`: it's `books`), and the `File` line above it says
**where**. Then look at the SQL on that line. The errors you'll meet most:

| The last line says | What it usually means |
|---|---|
| `OperationalError: no such table: book` | A typo in the table name, or the table was never created in **this** database. |
| `OperationalError: no such column: titel` | A typo in a column name. |
| `OperationalError: near "Brien": syntax error` | The SQL is broken just before that word. If the word is part of your **data**, you put a value into the SQL text: use `?`. |
| `OperationalError: near "author": syntax error`, in a `CREATE TABLE` | Probably a missing comma at the end of the line above it. Every column ends with a comma except the last. |
| `OperationalError: table books already exists` | `CREATE TABLE` ran twice: write `CREATE TABLE IF NOT EXISTS`. |
| `ProgrammingError: Incorrect number of bindings supplied. The current statement uses 1, and there are 13 supplied.` | The number of values doesn't match the number of `?`s. "13 supplied" for one `?` means a string where a tuple should be: `(author,)`, with the comma. |
| `ProgrammingError: parameters are of unsupported type` | One value went in on its own: `(book_id)` is just the number in brackets. A tuple with one item needs a comma: `(book_id,)`. |
| `ProgrammingError: Error binding parameter 1` | A value that isn't text, a number or `None` (a list, say) went in for a `?`. |
| `OperationalError: database is locked` | Two connections to one database file are busy at once. Use the `conn` you were given, and close connections you open yourself. |
| `ProgrammingError: You can only execute one statement at a time.` | Two statements in one `execute()`: one `execute()` per statement. |
| `ProgrammingError: Cannot operate on a closed database.` | Something called `conn.close()`. |
| `IntegrityError: NOT NULL constraint failed: books.author` | No value for a `NOT NULL` column. |
| `IntegrityError: UNIQUE constraint failed: loans.book_id` | That value is already in a `UNIQUE` column. |
| `IntegrityError: FOREIGN KEY constraint failed` | A `REFERENCES` column points at a row that doesn't exist, or you deleted a row that something still points at. |

An `IntegrityError` isn't a bug in the database: it's the database refusing to
break one of your rules. Often that's exactly what you want.

## Try your function

Before you ask the course to check your work, try your function yourself. Open
the interactive prompt with your file loaded (run this from the course folder,
the same place you run `uv run course check`):

```bash
python -i work/python-sql/solution.py
```

`-i` means "run the file, then stay at the `>>>` prompt", so your functions are
ready to call. `connect()`, at the top of your file, is already written: it
opens a fresh database in memory, set up the way the checks set theirs up.

```python
>>> conn = connect()
>>> create_tables(conn)
>>> [row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
['books', 'members']
>>> exit()
```

`sqlite_master` is SQLite's own table of everything in the database, so that
line lists your tables (after Task 3, `loans` too). Each `connect()` makes a
**new**, empty database, so start each session with `conn = connect()` and
`create_tables(conn)`.

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()` and run the same `python -i` command again to try
the new version. (Press the Up arrow key to bring back the last command.)

Don't leave test calls like `print(books_by(conn, "Jane Austen"))` at the
bottom of `solution.py`. The checks load your whole file, so a stray call to a
function you haven't finished makes **every** check fail.

## Your project

You'll build a **library database**: books, members, and loans with due dates.
Each task adds to the same file, `work/python-sql/solution.py`. When you're
done, it can do this:

```
>>> conn = connect()
>>> create_tables(conn)
>>> dune = add_book(conn, "Dune", "Frank Herbert", 1965)
>>> ada = add_member(conn, "Ada")
>>> lend(conn, dune, ada, "2026-03-01")
1
>>> overdue(conn, "2026-03-15")
[{'name': 'Ada', 'title': 'Dune', 'due': '2026-03-01'}]
>>> loans_per_member(conn)
[{'name': 'Ada', 'on_loan': 1}]
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-sql` now.)

**First, the quiz.** Answer the questions in `work/python-sql/quiz.yaml`,
then check it:

```bash
uv run course check python-sql
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Open `work/python-sql/solution.py`. Each function
contains `raise NotImplementedError` ("not written yet"): replace that line
with your code, indented by 4 spaces. The docstring under each `def` says what
the function must do. After each task, **save** the file (Ctrl+S, or Cmd+S on a
Mac), **try** your function (see *Try your function*), then **check**:

```bash
uv run course check python-sql
```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Create the tables

`create_tables(conn)` creates the library's first two tables, `books` and
`members`, if they aren't there yet:

| Table | Columns |
|---|---|
| `books` | `id INTEGER PRIMARY KEY`, `title TEXT NOT NULL`, `author TEXT NOT NULL`, `year INTEGER` |
| `members` | `id INTEGER PRIMARY KEY`, `name TEXT NOT NULL` |

1. Find `def create_tables(conn):` and replace `raise NotImplementedError`.
2. The `books` table is the one in *Creating a table*: copy that
   `conn.execute("""...""")` into your function, indented by 4 spaces. Leave
   off the `>>> ` and `... ` at the start of each line, and the
   `<sqlite3.Cursor ...>` line.
3. Add a second `conn.execute()` for `members`, the same way.
4. Write `CREATE TABLE IF NOT EXISTS` for both. The checks call
   `create_tables()` twice, on a database that already has books in it: the
   second call must change nothing. (So no `DROP TABLE`.)
5. Save, try it as in *Try your function*, then check. Task 1 gets its ✓.

### Task 2: Add and find books

Three functions this time. `add_book(conn, title, author, year)` adds a book,
saves it for good, and gives back its new `id`. `add_member(conn, name)` does
the same for a member. `books_by(conn, author)` gives back that author's books,
as dictionaries, oldest first:

```
>>> add_book(conn, "The Dispossessed", "Ursula K. Le Guin", 1974)
1
>>> add_book(conn, "A Wizard of Earthsea", "Ursula K. Le Guin", 1968)
2
>>> add_member(conn, "Ada")
1
>>> books_by(conn, "Ursula K. Le Guin")
[{'id': 2, 'title': 'A Wizard of Earthsea', 'author': 'Ursula K. Le Guin', 'year': 1968}, {'id': 1, 'title': 'The Dispossessed', 'author': 'Ursula K. Le Guin', 'year': 1974}]
>>> books_by(conn, "Nobody")
[]
```

1. In `add_book`, run the `INSERT` from *Parameters: never build SQL from
   strings*, with a `?` for each value and `(title, author, year)` as the
   tuple. Do it inside a `with conn:` block, so it's committed (see *Saving for
   good: commit*), and store the cursor: `cur = conn.execute(...)`.
2. After the block, `return cur.lastrowid`.
3. `add_member` is the same, with one column. Its tuple has one value, so it
   needs the comma: `(name,)`.
4. In `books_by`, `SELECT *` the books `WHERE author = ?`, `ORDER BY year`, and
   `fetchall()` them. Then give back `[dict(row) for row in rows]` (see *Rows
   as dictionaries*). Reading doesn't need `with conn:`.
5. Never put a value into the SQL text with an f-string, `+` or `.format()`.
   The checks add a book by `Flann O'Brien`, and look for
   `books_by(conn, "nobody' OR '1'='1")`: it must find nothing, and the
   `books` table must still be there afterwards.
6. Try the examples above, then `add_book(conn, "The Third Policeman", "Flann O'Brien", 1967)`
   and `books_by(conn, "Flann O'Brien")`. Check.

### Task 3: Lend and return books

Now the `loans` table, and the two functions that change it.
`lend(conn, book_id, member_id, due)` records a loan and gives back its `id`.
`give_back(conn, book_id)` deletes that book's loan when it comes back. The
database itself refuses impossible loans. Book 1 and member 1 must exist
first, so the examples start by adding them:

```
>>> conn = connect()
>>> create_tables(conn)
>>> add_book(conn, "Dune", "Frank Herbert", 1965)
1
>>> add_member(conn, "Ada")
1
>>> lend(conn, 1, 1, "2026-03-20")
1
>>> lend(conn, 99, 1, "2026-03-20")       # sqlite3.IntegrityError: FOREIGN KEY constraint failed
>>> lend(conn, 1, 1, "2026-03-20")        # sqlite3.IntegrityError: UNIQUE constraint failed: loans.book_id
>>> give_back(conn, 1)
>>> lend(conn, 1, 1, "2026-03-20")
1
```

The second and third calls raise the error shown in the comment: book 99
doesn't exist, and book 1 is already on loan.

1. In `create_tables`, add a third `conn.execute()` for `loans`, like the one
   in *Linking tables: foreign keys*: `id INTEGER PRIMARY KEY`, `book_id` and
   `member_id` with `INTEGER NOT NULL REFERENCES`, and `due TEXT NOT NULL`.
2. A book can only be on loan once at a time, so `book_id` gets `UNIQUE` too
   (see *Creating a table*): `book_id INTEGER NOT NULL UNIQUE REFERENCES books (id)`.
   `CREATE TABLE IF NOT EXISTS` won't change a table that's already there, so
   in a database you made before this step, the new rule won't appear. Each
   `connect()` is a fresh database, so that's only a problem if you saved one
   to a file.
3. `lend` is like `add_book`: an `INSERT` with three `?`s, in `with conn:`,
   giving back `cur.lastrowid`. Don't catch the `IntegrityError`: let it go up
   to the caller, who needs to know the loan didn't happen.
4. `give_back` deletes the loan: `DELETE FROM loans WHERE book_id = ?`, in
   `with conn:`. Make sure it's `book_id`, not `id`: the loan's own `id` is a
   different number. And never forget the `WHERE` (see *Changing and deleting
   rows: UPDATE and DELETE*): the checks make sure the other loans survive.
5. Try the examples above, then check.

### Task 4: Find overdue loans

`overdue(conn, today)` lists the loans due **before** `today`: the member's
name, the book's title and the due date, oldest due date first. `today` is text
such as `"2026-03-15"`. Here it is with two books lent out (it needs your
`add_book`, `add_member` and `lend` from Tasks 2 and 3):

```
>>> conn = connect()
>>> create_tables(conn)
>>> add_book(conn, "Dune", "Frank Herbert", 1965)
1
>>> add_book(conn, "Emma", "Jane Austen", 1815)
2
>>> add_member(conn, "Ada")
1
>>> add_member(conn, "Grace")
2
>>> lend(conn, 1, 1, "2026-03-01")
1
>>> lend(conn, 2, 2, "2026-03-14")
2
>>> overdue(conn, "2026-03-15")
[{'name': 'Ada', 'title': 'Dune', 'due': '2026-03-01'}, {'name': 'Grace', 'title': 'Emma', 'due': '2026-03-14'}]
```

A book due on `2026-03-15` itself isn't overdue yet on that day.

1. Follow the three-table `JOIN` in *Joining tables: JOIN*: start `FROM loans`,
   `JOIN books ON books.id = loans.book_id`, and
   `JOIN members ON members.id = loans.member_id`.
2. `SELECT members.name, books.title, loans.due`, so the dictionaries have the
   keys `name`, `title` and `due`.
3. Keep the overdue ones with `WHERE loans.due < ?`, and pass `(today,)`. It's
   `<`, not `<=` (see *Dates in SQLite*).
4. `ORDER BY loans.due`, `fetchall()`, and give back a list of dictionaries,
   as in Task 2.
5. To try it, add a few books and members, lend them with different due
   dates, and call `overdue` with different days. Check.

### Task 5: Count loans per member

`loans_per_member(conn)` says how many books each member has on loan. It lists
**every** member, even those with none, most loans first, and members with the
same number in name order:

```
>>> loans_per_member(conn)
[{'name': 'Ada', 'on_loan': 2}, {'name': 'Grace', 'on_loan': 1}, {'name': 'Linus', 'on_loan': 0}]
```

Asking for a member's loans, `WHERE member_id = ?` or a join on it, is
something a library does all day, so `loans.member_id` also gets an index.

1. In `create_tables`, after the `loans` table, create the index from
   *Indexes*: `CREATE INDEX IF NOT EXISTS loans_by_member ON loans (member_id)`.
   `IF NOT EXISTS` matters here too: the checks call `create_tables()` twice.
2. In `loans_per_member`, follow the last example in *Counting with GROUP BY*:
   `FROM members LEFT JOIN loans ON loans.member_id = members.id`, and
   `SELECT members.name, COUNT(loans.id) AS on_loan`.
3. `GROUP BY members.id`, not `members.name`: the checks have two members
   called Ada.
4. `ORDER BY on_loan DESC, members.name`, and give back a list of dictionaries.
5. Try it with a member who has no loans, then check.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-sql: complete the library database"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

### Task 6: Lend several books at once

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

A member often borrows a pile of books at once. `lend_many(conn, book_ids,
member_id, due)` lends every book in the list, **all or nothing**: if any one
can't be lent (it's already on loan, or doesn't exist), none of them are, and
the `IntegrityError` goes up to the caller:

```
>>> conn = connect()
>>> create_tables(conn)
>>> for title in ["Dune", "Emma", "Persuasion"]:
...     add_book(conn, title, "Various", 1900)
...
1
2
3
>>> for name in ["Ada", "Grace"]:
...     add_member(conn, name)
...
1
2
>>> lend(conn, 2, 1, "2026-03-20")
1
>>> lend_many(conn, [1, 2, 3], 2, "2026-03-20")   # sqlite3.IntegrityError: UNIQUE constraint failed: loans.book_id
>>> [row["book_id"] for row in conn.execute("SELECT book_id FROM loans")]
[2]
>>> lend_many(conn, [1, 3], 2, "2026-03-20")
>>> [row["book_id"] for row in conn.execute("SELECT book_id FROM loans ORDER BY book_id")]
[1, 2, 3]
```

Book 2 was already on loan, so books 1 and 3 weren't lent either.

1. Find `def lend_many(conn, book_ids, member_id, due):`. Open **one**
   `with conn:` block, and inside it loop over `book_ids`, running the
   `INSERT` from `lend` for each one (see *Transactions: all or nothing*).
2. Don't call your `lend()` in the loop: it commits each loan as soon as it's
   made, so a later failure can't undo the earlier ones.
3. Don't catch the error. When an `INSERT` fails, `with conn:` rolls back
   every loan in the block, then the error carries on up.
4. Try the examples above, then check, commit and push:

   ```bash
   git add -A
   git commit -m "python-sql: lend several books at once"
   git push
   ```

## What you built

Your library, moved into a database. `create_tables` put up the two boards,
`books` and `members`, and gave every row an id of its own: that is what
tells apart two copies of *Dune*, or two members called Ada. `loans` is the
desk between them. A loan copies nothing: it points at one book and one
member and keeps its due date, like a candle with its two cords. `lend` sets
a candle down and pegs its cords in, and the database itself refuses one for
a book that isn't there or is already out; `give_back` takes it away again.
`overdue` finds the candles that burned down before today and follows both
cords, to a name and a title. `loans_per_member` counts the cords at every
member, and still lists the member who has none. And if you did it,
`lend_many` sets down a whole pile of loans, or none of them.

**Something to think about:** `give_back` deletes the loan, so your library
forgets it ever happened: it can't say which book is borrowed most, or who
had *Dune* last. Suppose you kept every returned loan in the table instead,
with the day the book came back. What becomes of the rule that a book can be
on loan only once? And is there anything a library should forget on purpose?
