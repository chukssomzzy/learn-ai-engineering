# Modules, packages and uv

Every project so far fitted in one file. Real programs don't: they're split
into many files, each doing one job, and they use code other people wrote.
In this module you'll learn how Python finds and loads code from other files,
how to group files into a **package**, how to describe a project in
`pyproject.toml`, and what the `uv` in `uv run course check` has been doing
for you all along.

You'll take `report_tools.py`, one file of report-card functions, and turn it
into a package called `reportcard`, with a command that prints a report for a
spreadsheet of scores:

```
$ python -m reportcard scores.csv
Ada Lovelace (A.L.): 91, grade A
Alan Turing (A.T.): 78, grade C
Grace Hopper (G.H.): 85, grade B
Katherine Johnson (K.J.): 99, grade A
Charles Babbage (C.B.): 64, grade D
```

Start the module now, so your files are ready while you read:

```bash
uv run course start python-packages
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The line under
  it is what Python shows back.
- Commands like `uv ...`, `python ...` or `git ...` with no `>>>` in front:
  type them in the **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

In a few examples, a line starts with `$ `. That marks a command, in a block
that also shows what it prints. Don't type the `$`.

A few examples need files you haven't built yet (the `reportcard` package, and
`pyproject.toml`). They're marked **Read, don't type yet**, with the task
where you'll run them. Skip those until then: they'd stop with an error now.

Many examples in this module must run **inside the project folder**,
`work/python-packages`. They're written like this:

```bash
(cd work/python-packages && python)
```

*Running a package* explains the brackets. Type them exactly as shown, from
the course folder (the one you run `uv run course check` in).

## What a module is

Every `.py` file is a **module**. Its name is the file's name without `.py`:
`report_tools.py` is the module `report_tools`. **Importing** a module runs
the file and gives you everything it defines. Try it with your starter file:

```bash
(cd work/python-packages && python)
```

```python
>>> import report_tools
>>> report_tools.grade(85)
'B'
>>> report_tools.initials("Ada Lovelace")
'A.L.'
>>> report_tools
<module 'report_tools' from '/workspaces/my-course/work/python-packages/report_tools.py'>
>>> exit()
```

(The start of the path depends on your computer.) `import report_tools`
gave you a **module object**, and the functions in the file are its
attributes: `report_tools.grade` is the `grade` function from that file.

You've used modules since *Files and paths*: `json`, `csv` and `pathlib` are
`.py` files that come with Python. Your own files work exactly the same way.

Python runs a module only **once** per program. A second `import report_tools`
gives back the module it already loaded, without running the file again. That's
why, after you edit a file, you have to restart the prompt to see the change.

## Two ways to import

```python
import report_tools                    # the module: use report_tools.grade(85)
from report_tools import grade         # one name from it: use grade(85)
from report_tools import grade, initials
```

- `import report_tools` gives you **one name**, `report_tools`. Everything in
  the file is reached through it, with a dot: `report_tools.grade(85)`.
- `from report_tools import grade` runs the same file, but gives you `grade`
  itself, so you call it as `grade(85)`. You don't get `report_tools`.

Mixing them up is the classic mistake. After `import names`, calling
`initials("Ada Lovelace")` stops with
`NameError: name 'initials' is not defined`: you have `names`, not
`initials`. Write `names.initials(...)`, or import it with
`from names import initials`.

You'll also see `import module as short_name`, which gives the module a
shorter name: `import report_tools as rt`, then `rt.grade(85)`. Code you read
online does it a lot (`import numpy as np`). It's the same module under a new
name.

Write the module's **name** after `import`, never its file name:
`import report_tools.py` stops with
`ModuleNotFoundError: No module named 'report_tools.py'; 'report_tools' is not a package`.

Imports go at the **top** of a file, below its docstring: anyone reading the
file sees straight away what it uses.

## Where Python looks for modules

When you `import names`, Python looks for `names.py` in a list of folders
called `sys.path`, in order, and uses the first one it finds:

1. **The folder of your program.** For `python work/python-packages/report_tools.py`,
   that's `work/python-packages`, the folder the file is in. For the `>>>`
   prompt and for `python -m ...`, it's the folder you're in: the **current
   folder**. (`sys.path` shows it as `''` at the `>>>` prompt, and as the
   folder's full path with `python -m`.)
2. **Python's own modules**, like `json` and `csv`.
3. **Installed packages**: code other people wrote, installed into your
   project's environment (see *What uv does*).

```python
>>> import sys
>>> sys.path[0]
''
```

![In a pool of lantern light at a cluttered bench of their own, an explorer in a green cloak holds a rough spyglass of rolled paper, while the fine brass spyglass they were looking for hangs on the workshop's great tool rack in the dark beyond, and the crates by the door are darker still: Python looks for a module in a list of places in order, the folder of your program first, and uses the first one it finds with that name, so a file of your own can hide the real one.](images/the-first-one-it-finds.webp)

Two things follow from that list:

- **Where you start Python matters.** Start the prompt in the course folder,
  and `import report_tools` fails: the file is in `work/python-packages`, not
  in the folder you're in. That's why this module's examples `cd` into the
  project folder first.
- **Don't name a file after a module you use.** Your own folder comes first,
  so a file called `csv.py` or `json.py` next to your program hides the real
  one, and `import csv` loads your file instead. The same goes for installed
  packages like `rich`. The error that follows can look odd: for a file
  named `csv.py` you get `AttributeError: partially initialized module 'csv'
  has no attribute 'reader' (most likely due to a circular import)`. It
  mentions a circular import, but the real cause is the file name. To see
  which file Python really loaded, look at the module's `__file__`:
  `import csv`, then `csv.__file__`. If it points at your own folder, rename
  your file.

## Running a file or importing it

The starter `report_tools.py` ends with these lines:

```python
if __name__ == "__main__":
    print(report_line("Ada Lovelace", 91))
    print(report_line("Alan Turing", 78))
```

Every module has a variable called `__name__` (two underscores on each side).
Python sets it for you:

- When you **run** the file, `python work/python-packages/report_tools.py`,
  `__name__` is `"__main__"`: this file is the main program.
- When another file **imports** it, `__name__` is the module's name,
  `"report_tools"`.

So the lines under `if __name__ == "__main__":` run when you run the file,
and **not** when you import it. Try both:

```bash
python work/python-packages/report_tools.py
```

```
Ada Lovelace (A.L.): 91, grade A
Alan Turing (A.T.): 78, grade C
```

```bash
(cd work/python-packages && python -c "import report_tools")
```

The second prints nothing. (`python -c "..."` runs the code in the quotes,
as if it were a file.) Without the `if`, **every** file that imports
`report_tools` would print those two lines, the moment it imports it.

The rule: a module's left edge holds imports, functions and constants, which
are safe to run any time. Code that **does** something (prints, reads files,
asks for input) goes inside a function, or under
`if __name__ == "__main__":`. Write it exactly like that: `__name__` without
quotes, `"__main__"` with quotes, two underscores on each side of both.

## Packages: a folder of modules

When a program grows, its modules go in a **package**: a folder of modules
with a file called `__init__.py` in it. Here's the package you'll build:

```
work/python-packages/
├── reportcard/          ← the package
│   ├── __init__.py      ← makes the folder a package
│   ├── grades.py        ← the module reportcard.grades
│   ├── names.py         ← the module reportcard.names
│   └── report.py        ← the module reportcard.report
└── scores.csv
```

A module inside a package is named with a dot: `reportcard/grades.py` is the
module `reportcard.grades`. You import it the same two ways.

**Read, don't type yet:** the `reportcard` folder doesn't exist until Task 2.
Typing these now gives `ModuleNotFoundError: No module named 'reportcard'`. In
Task 2, step 7, you'll run lines like these with
`(cd work/python-packages && python)`.

```python
>>> import reportcard.grades
>>> reportcard.grades.grade(85)
'B'
>>> from reportcard.grades import grade
>>> grade(85)
'B'
```

**`__init__.py` runs when the package is first imported**, before any module
in it. Whatever it imports becomes part of the package itself. So if
`reportcard/__init__.py` holds

```python
"""Report-card tools: initials(), grade() and report_line()."""

from .grades import grade
from .names import initials
from .report import report_line
```

then `from reportcard import grade` works too. That's the package's **public
face**: the people who use your package write `from reportcard import grade`
and never need to know which file `grade` lives in. You're free to move it to
another file later, as long as `__init__.py` still imports it. (The dots in
`from .grades` are explained in the next section.)

`__init__.py` can be empty, too: it still marks the folder as a package.

**Forget `__init__.py`**, and Python still lets you `import reportcard`, but
treats the folder as an empty shell (a "namespace package", meant for rare
cases). `from reportcard import grade` then stops with
`ImportError: cannot import name 'grade' from 'reportcard' (unknown location)`.
"unknown location" is the clue: there's no `__init__.py`. The name must be
exactly `__init__.py`: two underscores, `init`, two underscores, `.py`.

## Imports inside a package

`report.py` needs `grade` from `grades.py`, in the same package. There are two
ways to write that import:

```python
from reportcard.grades import grade     # absolute: the full name, from the top
from .grades import grade               # relative: the dot means "this package"
```

- An **absolute** import names the module in full, starting with the
  package: `reportcard.grades`.
- A **relative** import starts with a dot: `.grades` is "the `grades` module
  in the same package as this file". Two dots, `..grades`, would mean the
  package one level up (you won't need that here).

Both work. This module uses relative imports inside the package: they're
shorter, and they keep working if the package is ever renamed. Outside the
package (in your tests, at the prompt), use the absolute form.

What **doesn't** work inside a package is the import you'd have written
before:

```python
from grades import grade        # ✗ inside reportcard/report.py
```

`grades` with no dot and no `reportcard.` means a module called `grades`
directly in a folder on `sys.path`. Yours isn't there: it's one folder
further in, inside `reportcard`. So the import stops with
`ModuleNotFoundError: No module named 'grades'`. (Or worse, it quietly finds
some other `grades.py` left lying around in your folder.)

**Import from the module that defines the function.** Inside the package,
`report.py` imports `grade` from `.grades`, where it's written. Don't import
it from the package itself (`from reportcard import grade` or
`from . import grade`, inside `report.py`): that can make two files wait for
each other, which is a circular import (see *When an import fails*).

## Running a package

`python -m` runs a module **by its name** instead of by its file's path:

```bash
(cd work/python-packages && python -m reportcard scores.csv)
```

**Read, don't type yet:** this needs the finished package, so it stops with
`No module named reportcard` now. You'll run it in Task 3, step 4.

`-m reportcard` makes Python find `reportcard` the way `import` does,
through `sys.path`, and run it. For a package, it runs the file called
**`__main__.py`** inside it: `reportcard/__main__.py`, which you'll write in
Task 3. Because Python loaded it as part of the package, the relative imports
in it work.

You may have seen `-m` before: `python -m pytest` runs pytest this way.

**Why the brackets?** `python -m` looks in the current folder, so you have to
be **in** `work/python-packages`, the folder that holds `reportcard/`. `cd`
takes you there. The brackets `( ... )` run the commands inside them
separately, so when they finish your terminal is still in the course folder,
ready for `uv run course check`. `&&` means "and then, if that worked".
Without the brackets:

```bash
cd work/python-packages
python -m reportcard scores.csv
cd ../..
```

`cd ../..` goes back up two folders, to the course folder. Forget it, and
`uv run course check` runs in the wrong folder. From the wrong folder,
`python -m reportcard` stops with `No module named reportcard`.

## A main function

A program you run from the terminal needs to know what you typed after its
name. Python puts it in `sys.argv` (from the `sys` module), as a list of
strings: for `python -m reportcard scores.csv`, `sys.argv[1:]` is
`["scores.csv"]`. (`sys.argv[0]` is the program itself, which you rarely
need.) These words are the program's **arguments**.

The usual shape of a command's file is a `main` function that takes those
arguments as a list, called `argv`. This example is for **reading**: there's
no file to make. (The words after `python -m hello` are what a user types.)

```python
"""Say hello: python -m hello Ada"""

import sys


def main(argv):
    if not argv:
        print("usage: python -m hello <name>", file=sys.stderr)
        return 1
    print(f"Hello, {argv[0]}!")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

- **`main(argv)` takes the arguments as a parameter** instead of reading
  `sys.argv` itself. Then you can call it from the prompt or a test,
  `main(["Ada"])`, with any arguments you like, without the terminal.
- **The return value is the exit code.** Every program ends with a number
  for the terminal: **0** means it worked, anything else means it failed.
  Scripts and tools (like GitHub Actions) read it to decide whether to carry
  on. `sys.exit(...)` ends the program with that number. `echo $?` in the
  terminal shows the exit code of the last command.
- **The `if __name__ == "__main__":` line** calls `main` only when the file
  is run as a program, so other code can import `main` without running it.
- **No arguments, or a mistake the user can fix? Say so, don't crash.** A
  user should see `usage: ...` or `error: can't find nope.csv`, not a
  traceback. Check `if not argv:` before you use `argv[0]`, and catch the one
  error you expect, as in *Errors and exceptions*.
- **`file=sys.stderr`** sends the usage line to a different place from the
  greeting. The next section says why.

## Messages, data and logs

A program has two places to print to:

- **stdout** ("standard output") is for what the program **produces**: the
  report, the data, the answer.
- **stderr** ("standard error") is for **messages** about the run: usage
  lines, errors, progress.

In the terminal you see both, so they look the same. The difference shows when
the output goes somewhere else. `>` sends a command's stdout into a file (or
into another program, with `|`), and `2>` does the same for stderr. Here
`/dev/null` is a place that throws away whatever it's given:

```bash
python -c "import sys; print('the data'); print('a message', file=sys.stderr)" > /dev/null
```

It prints `a message`: only stdout was thrown away. Swap `>` for `2>`:

```bash
python -c "import sys; print('the data'); print('a message', file=sys.stderr)" 2> /dev/null
```

Now it prints `the data`. Say a program writes its report to a file with `>`,
and then can't find the input. If it printed `error: can't find nope.csv` to
stdout, the error would be hidden inside the report file, and the next program
that reads the file would take it for a line of data. On stderr, you still see
the error on screen, and the file holds only real data.

`print` writes to stdout unless you say otherwise. `file=sys.stderr` sends one
line to stderr (`import sys` first, as in the `hello` example above). The rule:
**data to stdout, messages to stderr.**

**Logging.** Bigger programs, like a web service or a tool that calls an AI
model, write many more messages: what they're doing, how long it took, what
went wrong. You want lots of detail while you hunt a bug, and very little when
the program runs for real. With `print`, that means editing every line. Python's
built-in `logging` module does it for you. Try it at the Python prompt (run
`python` in the terminal):

```python
>>> import logging
>>> logging.basicConfig(level=logging.INFO)
>>> logger = logging.getLogger(__name__)
>>> logger.debug("not shown: DEBUG is below INFO")
>>> logger.info("read 5 rows")
INFO:__main__:read 5 rows
>>> logger.warning("one score is missing")
WARNING:__main__:one score is missing
>>> logger.error("can't read marks.csv")
ERROR:__main__:can't read marks.csv
```

Type `exit()` when you're done. Each line starts with the **level**, then the
logger's name, then your message.

- **Every message has a level**, how serious it is, from low to high:
  `logger.debug(...)` for details you only want while hunting a bug,
  `logger.info(...)` for normal progress, `logger.warning(...)` for something
  odd that the program can carry on after, and `logger.error(...)` for
  something that failed.
- **`logger = logging.getLogger(__name__)`** goes at the top of a file, under
  the imports. `__name__` is the module's name, like `reportcard.report`, so
  each line says where it came from. (At the prompt it's `__main__`.)
- **`logging.basicConfig(level=logging.INFO)`** turns logging on, and sets the
  lowest level to show. Here INFO and above, so the `debug` line was hidden.
  Change it to `logging.DEBUG` and you see everything. Call it **once**, at the
  start of `main`, never in a module that only defines functions. It sends the
  lines to **stderr**, so logs never get mixed into your data.

**Logging an error with its traceback.** Inside an `except` block,
`logger.exception(...)` logs at the ERROR level and adds the traceback, so you
lose nothing. **Read, don't type:**

```python
try:
    score = int("abc")
except ValueError:
    logger.exception("bad score")
```

It prints `ERROR:__main__:bad score`, then the traceback, ending in
`ValueError: invalid literal for int() with base 10: 'abc'`.

**Never log secrets.** Log lines get copied into files, chat messages and
dashboards. Don't write an API key into one, and don't log a whole prompt or a
user's message either. Log what helps you debug: which model, how many
messages, how long it took.

Libraries log through this same module. Later in the course you'll use `httpx`
to call web APIs and AI models. At `logging.INFO` it logs a line for every
request it sends, and at `logging.DEBUG` more detail about each connection. The
one `basicConfig` line in your `main` turns those on too.

Your `reportcard` is small, so it doesn't log. Its usage and `error:` lines are
plain `print(..., file=sys.stderr)`.

## Project layouts: flat and src

The folder that holds a project's package, its `pyproject.toml` (next
section) and its tests is the **project folder**. There are two common ways
to arrange it:

```
flat layout                     src layout
work/python-packages/           my-project/
├── pyproject.toml              ├── pyproject.toml
├── reportcard/                 ├── src/
│   ├── __init__.py             │   └── reportcard/
│   └── ...                     │       ├── __init__.py
└── tests/                      │       └── ...
                                └── tests/
```

- **Flat**: the package sits right in the project folder. Run Python there
  and `import reportcard` just works, because the current folder is on
  `sys.path`. Your project uses this layout, so it runs without installing
  anything.
- **src**: the package sits in a folder called `src`. Python never finds it
  by accident: it has to be **installed** into the project's environment
  first (uv does that for you). That's the point: your tests then run against
  the package as users will get it, not against whatever files happen to be
  lying around. `uv init --package` makes this layout, and many big projects
  use it. (The course's own code is in `src/course/`.)

## pyproject.toml

`pyproject.toml` describes a project: its name, its version, and what it
needs. Tools like uv and pip read it. It sits in the project folder, next to
the package (not inside it). It's written in **TOML**, a simple format for
settings:

```toml
[project]
name = "reportcard"
version = "0.1.0"
description = "Report-card tools"
requires-python = ">=3.12"
dependencies = []
```

- `[project]` starts a **table**: a group of settings. Everything below it,
  up to the next `[...]` line, belongs to it.
- Each setting is `key = value`. Text **must** be in double quotes:
  `name = "reportcard"`. Lists use square brackets, like Python.
- `name` is the project's name, and `version` its version, as text: `"0.1.0"`.
- `requires-python` says which Pythons can run it: `">=3.12"` is 3.12 or newer.
- `dependencies` lists the other people's packages the project needs, like
  `["requests>=2.31"]`. Yours needs none: `[]`. (`uv add` fills this in for
  you: see *What uv does*.)

Python can read TOML with its `tomllib` module, which turns it into
dictionaries. Try it now, on a small piece of TOML written right in the
example. Start Python in the terminal:

```bash
python
```

Then type:

```python
>>> import tomllib
>>> text = """
... [project]
... name = "reportcard"
... version = "0.1.0"
... """
>>> data = tomllib.loads(text)
>>> data["project"]["name"]
'reportcard'
>>> data
{'project': {'name': 'reportcard', 'version': '0.1.0'}}
```

(Python shows the `...` for you while the text is unfinished. Type the lines
without them, and press Enter after the closing `"""`.) `data` is a
dictionary, with one key for each table.

Later, you'll read your own file the same way. **Read, don't type yet:** it
doesn't exist until Task 5, step 1, so this stops with `FileNotFoundError`
now. In Task 5, step 3, you'll start plain `python` in the course folder (**not**
inside the brackets: the path starts with `work/`) and type:

```python
>>> import tomllib
>>> from pathlib import Path
>>> data = tomllib.loads(Path("work/python-packages/pyproject.toml").read_text(encoding="utf-8"))
>>> data["project"]["name"]
'reportcard'
```

TOML is strict. `version = 0.1.0` (no quotes) stops `tomllib` with
`Expected newline or end of document after a statement (at line 3, column 14)`,
and `name = reportcard` with `Invalid value (at line 2, column 8)`. The line
and column say where to look. Table names are exact too: `[Project]` or
`[projects]` is a different table, which tools ignore.

## Commands: entry points

A pyproject.toml can also create **commands**, so users type `report
scores.csv` instead of `python -m reportcard scores.csv`. Each command is a
line in a table called `[project.scripts]`:

```toml
[project.scripts]
report = "reportcard.__main__:main"
```

On the left, the command's name. On the right, in quotes, **where its function
is**: the module's name with dots, then a colon `:`, then the function's name.
No `.py`, no slashes, no brackets. Here, the function `main` in the module
`reportcard.__main__`. This is called an **entry point**.

When the project is **installed** (uv does it when you `uv run` a project), a
tiny program called `report` is written into its environment. It does roughly
this:

```python
import sys
from reportcard.__main__ import main
sys.exit(main())
```

Look at the last line: it calls `main()` with **nothing** in the brackets.
So `main` needs a default for `argv`, and has to read `sys.argv` itself when
it's given nothing.

A **default** is a value a parameter gets when the caller leaves it out:

```python
>>> def hi(name="world"):
...     return "Hello, " + name
...
>>> hi()
'Hello, world'
>>> hi("Ada")
'Hello, Ada'
```

(Python shows the `...` for you while you type the function. Press Enter on the
empty line to finish it.) `None` is Python's "nothing was given", so
`argv=None` means "no list was passed". Then `if argv is None:` reads
`sys.argv` instead:

```python
def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    ...
```

Now `main(["scores.csv"])` still works for tests, and `main()` works for the
`report` command. The line at the bottom of `__main__.py` becomes
`sys.exit(main())`.

There's one more table. **Installing** needs a tool that turns your folder
into a package an installer can use, called the **build backend**. The
`[build-system]` table names it:

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

Hatchling is a common one (the course itself uses it). Without this table, uv
treats the folder as a project to run, but not a package to install, so it
can't make the `report` command.

## What uv does

### Virtual environments

Projects need different packages, and sometimes different **versions** of
the same package. If every project installed into one shared Python, they'd
fight: upgrading a package for one project could break another.

So each project gets its own **virtual environment**: a folder, usually
called `.venv`, holding a Python and the packages installed for that project
only. Your course folder has one: uv made `.venv` when your Codespace was
set up, and installed pytest and the course's own code into it. Nobody edits
`.venv` by hand, and it's never committed (`.gitignore` leaves it out): it can
always be made again from `pyproject.toml` and `uv.lock`.

![Two glass-walled workrooms stand side by side, each with its own door, its own bench and its own shelf for deliveries; a single crate glows on the shelf of the empty room on the left, and in the room on the right an explorer in a green cloak rests a hand on the glass and looks across at it, the shelf in that room bare, the way each project gets its own virtual environment, with only its own packages in it.](images/a-room-of-its-own.webp)

### uv init, uv add, uv run

uv manages projects and their environments:

| Command | What it does |
|---|---|
| `uv init hello` | makes a new project folder `hello`, with a `pyproject.toml` |
| `uv add rich` | adds `rich` to `dependencies` in `pyproject.toml`, writes `uv.lock`, and installs it into `.venv` |
| `uv remove rich` | the opposite |
| `uv run <command>` | makes sure `.venv` matches `pyproject.toml` and `uv.lock`, then runs the command with the project's environment |
| `uv sync` | only makes `.venv` match, without running anything |

That's what `uv run course check` and `uv run pytest` have been doing: making
sure the course's environment is ready, then running `course` or `pytest`
from it. uv finds the project by looking for a `pyproject.toml` in the folder
you're in, then in the folders above it. That's why you run course commands
from the course folder.

Some packages are only for **you**, the developer, not for the people who use
your project. Test tools like pytest are the usual case. They go in a
separate list, called a **dependency group**:

```bash
uv add --dev pytest
```

Instead of `dependencies`, uv writes pytest into a table called
`[dependency-groups]` in `pyproject.toml`:

```toml
[dependency-groups]
dev = [
    "pytest>=8",
]
```

`dependencies` is what a user of your package needs to run it. The `dev` group
is what you need to work on it. `uv run` and `uv sync` install both. (You
won't run this command in this module: pytest is already in the course's
environment. Task 6 says more.)

You may see `pip install rich` in tutorials. pip installs into whichever
Python runs it, and doesn't write anything in `pyproject.toml`, so the next
person to get your project doesn't know they need `rich`. `uv add` records it
and installs it in one step. (You'll still meet pip in other projects: see
*Without uv: venv, pip and requirements.txt*, below.)

### uv.lock

`pyproject.toml` says what the project **needs**: `"rich>=13"`, "any 13 or
newer". `uv.lock` records exactly what it **got**: `rich` 13.9.4, plus every
package `rich` itself needs, with their exact versions. Commit it. Then
everyone who runs `uv sync` or `uv run`, on any computer, gets exactly the
same versions, and "it works on my machine" stops being a problem. uv writes
it: never edit it by hand.

**Try it, outside the course folder.** `uv init` and `uv add` change the
project they're run in, and in the course folder that project is the course
itself. So open a **new terminal** (the `+` in the terminal panel) and work in
your home folder (it needs internet, and none of this is graded):

```bash
cd ~
uv init hello-uv
cd hello-uv
uv add rich
uv run python -c "import rich; rich.print('[bold green]Hello from rich![/bold green]')"
```

Use `uv run python`, not plain `python`, in `hello-uv`. Plain `python` is
still the course's Python, which doesn't have `rich`. `uv run` always uses
the environment of the project you're in.

Open `~/hello-uv/pyproject.toml` (File, Open File...): `rich` is in its
`dependencies` now, and `uv.lock` is next to it. Keep that terminal open for
*Without uv: venv, pip and requirements.txt*, below.

You may see a warning like ``warning: `VIRTUAL_ENV=...` does not match the
project environment path `.venv` and will be ignored``. It is harmless. Your
Codespace has the course's `.venv` switched on, and uv is telling you it will
use the project's own `.venv` instead, which is what you want. Nothing is
broken.

### Without uv: venv, pip and requirements.txt

Many projects you'll meet don't use uv. They come with a file called
**`requirements.txt`**: a plain list of the packages the project needs, one per
line, like `rich>=13`. You make the environment yourself and install with
**pip**, Python's own installer. Online notebooks like Colab only have pip too.

**Try it** in the same terminal, in a new folder next to `hello-uv` (it needs
internet, and none of this is graded):

```bash
cd ~
mkdir hello-pip
cd hello-pip
python -m venv .venv
source .venv/bin/activate
which python
echo "rich>=13" > requirements.txt
python -m pip install -r requirements.txt
python -c "import rich; rich.print('[bold green]Hello from pip![/bold green]')"
deactivate
python -c "import rich"
```

- `python -m venv .venv` makes a virtual environment in a folder called
  `.venv`, the same kind of folder uv makes. One difference: `python -m venv`
  puts **pip** in it, and uv doesn't. That's why `python -m pip` works in
  this walkthrough, but not in a uv project's `.venv` (use `uv pip install`
  there).
- `source .venv/bin/activate` **switches it on** for this terminal. The prompt
  starts with `(.venv)`, and `python` now means the Python inside `.venv`.
- `which python` shows which Python runs when you type `python`. Here the path
  ends in `hello-pip/.venv/bin/python`.
- `echo "rich>=13" > requirements.txt` makes the file, with one line in it.
- `python -m pip install -r requirements.txt` installs every package the file
  lists. Write `python -m pip`, not just `pip`: it uses the Python you're
  running, so the packages land in the right place. pip may print a notice that
  a newer pip exists. It's harmless.
- `deactivate` switches the environment off. Now `python` is the course's
  Python again, and the last line stops with this error:

  ```
  ModuleNotFoundError: No module named 'rich'
  ```

  `rich` is installed, but in a different environment from the one running
  your code.

That is the classic error: "I installed it, but Python can't find it." The
package and the Python must belong to the same environment, and `which python`
tells you which Python you have.

**Moving between pip and uv.** `pip freeze > requirements.txt` writes down
every installed package with its exact version. That helps, but it is **not** a
lock file like `uv.lock`: it doesn't record the Python version, or check that
each download is the same file. In a uv project, `uv add -r requirements.txt`
adds every package in the file to `pyproject.toml`, as if you'd run `uv add`
for each one. `uv pip install -r requirements.txt` only installs them into
`.venv`, like pip, and doesn't write anything down.

Close that terminal when you're done.

## When an import fails

### ModuleNotFoundError

`ModuleNotFoundError: No module named 'names'` means Python looked in every
folder on `sys.path` and found no `names.py` (and no `names` package). Check:

- **The spelling**, exactly. File names are case-sensitive: `Names.py` is not
  `names`. And `name.py` is not `names.py`.
- **The folder you started Python in** (see *Where Python looks for
  modules*). From the wrong folder, `python -m reportcard` can't find your
  package.
- **The dot inside a package.** In `reportcard/report.py`,
  `from names import initials` looks for a top-level `names.py`. Write
  `from .names import initials` (see *Imports inside a package*).
- **A misspelled module in a dotted name.** `No module named 'reportcard.grade'`
  means `reportcard` was found, but there's no `grade.py` in it. You meant
  `grades`.
- **Someone else's package that isn't installed.** `No module named 'rich'`
  in a uv project means it isn't in the project's environment: `uv add rich`.
- **Installed, but still not found?** It went into a different environment
  from the one running your code. Run `which python` to see which Python you
  have, then install into **that** environment, with the tool that made it:
  - In a uv project, like `hello-uv` from *uv.lock*, use `uv add rich` (it
    also writes `rich` into `pyproject.toml`) or `uv pip install rich` (it
    only installs). uv made that `.venv`, and **a venv made by uv has no
    pip**: `python -m pip` there stops with `No module named pip`. The
    course's own `.venv` is one of these.
  - In a venv you made yourself with `python -m venv`, use
    `python -m pip install rich`.

  Don't install into the course's `.venv` to try something out, and don't run
  `uv add` in the course folder: that changes the course's own
  `pyproject.toml`. Try it in a project of your own. See *Without uv: venv,
  pip and requirements.txt*.

A related error names the module but not the function:
`ImportError: cannot import name 'initial' from 'reportcard.names'` means the
module was found, but has nothing called `initial`. Recent Pythons even add
`Did you mean: 'initials'?`.

### Circular imports

Say `grades.py` imports something from `names.py`, and `names.py` imports
`grade` from `grades.py`. Python starts running `grades.py`, reaches its
import, and starts running `names.py`. That file wants `grade` from
`grades.py`, which hasn't got that far yet. Python stops:

```
  File "/workspaces/my-course/work/python-packages/reportcard/grades.py", line 1, in <module>
    from .names import initials
  File "/workspaces/my-course/work/python-packages/reportcard/names.py", line 1, in <module>
    from .grades import grade
ImportError: cannot import name 'grade' from partially initialized module 'reportcard.grades' (most likely due to a circular import) (/workspaces/my-course/work/python-packages/reportcard/grades.py)
```

"Partially initialized" means "still loading". The `File` lines show the
circle: `grades.py` imports `names.py`, which imports `grades.py`. To fix it:

- **Import from the module that defines the function.** The most common
  circle in a package is a module importing from the package itself:
  `from reportcard import grade`, or `from . import grade`, inside
  `report.py`. `__init__.py` is still running when `report.py` loads, so
  `grade` may not be there yet. Write `from .grades import grade`.
- **Make imports go one way.** `report.py` uses `grades.py` and `names.py`;
  they shouldn't need anything back from it. If two modules really need each
  other, move what they share into a third module that both import.

### No known parent package

Run a file from inside a package directly, and its relative imports fail:

```
$ python work/python-packages/reportcard/report.py
Traceback (most recent call last):
  File "/workspaces/my-course/work/python-packages/reportcard/report.py", line 3, in <module>
    from .grades import grade
ImportError: attempted relative import with no known parent package
```

`python reportcard/report.py` runs `report.py` as a file on its own, the main
program, not as part of the `reportcard` package. So `.grades`, "`grades` in
this file's package", means nothing: there's no package. The code is fine;
the way it was run isn't. Run it **by name** with `-m`, from the folder that
holds the package, so Python loads the package first. (**Read, don't type
yet:** it needs the package from Task 2.)

```bash
(cd work/python-packages && python -m reportcard.report)
```

The same error comes up if you write a relative import in a file that isn't
in a package at all, like `report_tools.py`: there, write
`from names import initials`, without the dot.

## Functions

In this project, the functions are already written: you **move** them into
new files and connect them with imports. Moving a function means cutting the
**whole** `def`, from the `def` line to the end of its body, docstring
included, and pasting it into the new file:

- The `def` line goes at the very **left edge** of the new file, and the body
  stays indented by 4 spaces. A `def` pasted with spaces in front of it
  becomes part of whatever is above it.
- Leave one function in one place. If you copy instead of cut, there are two
  `initials` functions, and one day someone fixes only one of them.
- Imports go at the top of the file, below the docstring. Code that runs
  something (a `print`, a call to `main`) goes under
  `if __name__ == "__main__":` at the bottom, never at the left edge.

The one function you write yourself, `main(argv)` in Task 3, follows the
rules you know: the `def` line ends with a colon, `return` gives a value
back, and it uses its parameter, `argv`, not a file name you typed in.

## Try your function

Before you ask the course to check your work, try it yourself. For Task 1,
run the file:

```bash
python work/python-packages/report_tools.py
```

From Task 2 on, open the prompt **in the project folder**, so `reportcard` can
be found:

```bash
(cd work/python-packages && python)
```

```python
>>> from reportcard import report_line
>>> report_line("Ada Lovelace", 91)
'Ada Lovelace (A.L.): 91, grade A'
>>> exit()
```

The prompt loads each module **once**. After you edit and save a file, type
`exit()` and run the same command again to try the new version. (Press the Up
arrow key to bring back the last command.)

From Task 3 on, run the whole package:

```bash
(cd work/python-packages && python -m reportcard scores.csv)
```

Don't leave test calls like `print(grade(85))` at the left edge of a file in
your package. Every import runs them, and the checks import your package to
test it: a stray print shows up where it shouldn't, and a stray call to
something unfinished breaks every check.

## Reading an error

When something goes wrong, Python shows an **error**. Read it from the
**bottom** up: the last line says what went wrong, and the `File` lines above
it say where.

```
$ python -m reportcard scores.csv
Traceback (most recent call last):
  File "<frozen runpy>", line 189, in _run_module_as_main
  File "<frozen runpy>", line 148, in _get_module_details
  File "<frozen runpy>", line 112, in _get_module_details
  File "/workspaces/my-course/work/python-packages/reportcard/__init__.py", line 5, in <module>
    from .report import report_line
  File "/workspaces/my-course/work/python-packages/reportcard/report.py", line 4, in <module>
    from names import initials
ModuleNotFoundError: No module named 'names'
```

- The **last line** says what: there's no module called `names` on
  `sys.path`.
- The `File` line just above it says where: line 4 of `report.py`, and shows
  it: `from names import initials`. The missing dot: it should be
  `from .names import initials`.
- The `File` line above that shows **how Python got there**: line 5 of
  `__init__.py` imported `report.py`. An import error often shows a chain like
  this, one `File` line per import.
- `<frozen runpy>` lines are Python's own machinery for `python -m`. Skip
  them.

Errors you're likely to meet in this module:

- `ModuleNotFoundError: No module named '...'`: see *ModuleNotFoundError*.
  `No module named 'report_tools'` means a file still imports from
  `report_tools.py` after you split it up.
- `ImportError: cannot import name '...' from partially initialized module`:
  see *Circular imports*.
- `ImportError: attempted relative import with no known parent package`: see
  *No known parent package*.
- `ImportError: cannot import name 'grade' from 'reportcard' (unknown location)`:
  there's no `__init__.py` (see *Packages: a folder of modules*).
- `NameError: name 'initials' is not defined`: the file uses `initials`
  without importing it, or imported the module (`import names`) instead of
  the function (see *Two ways to import*).
- `IndentationError` after moving a function: the `def` line isn't at the
  left edge, or the body lost its 4 spaces (see *Functions*).

Errors are normal. Every programmer sees dozens a day.

## Your project

You'll turn `work/python-packages/report_tools.py` into a package,
`reportcard`, that prints a report for a CSV file of names and scores, like
`work/python-packages/scores.csv`:

```
name,score
Ada Lovelace,91
Alan Turing,78
Grace Hopper,85
Katherine Johnson,99
Charles Babbage,64
```

Each line of the report comes from `report_line`:
`report_line("Ada Lovelace", 91)` is `"Ada Lovelace (A.L.): 91, grade A"`.
Read `report_tools.py` now: three short functions, and the demo lines at the
bottom. You won't change what they do, only where they live.

When you're done, the project folder looks like this:

```
work/python-packages/
├── pyproject.toml
├── reportcard/
│   ├── __init__.py
│   ├── __main__.py
│   ├── grades.py
│   ├── names.py
│   └── report.py
└── scores.csv
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-packages` now.)

**First, the quiz.** Answer the questions in `work/python-packages/quiz.yaml`,
then check it:

```bash
uv run course check python-packages
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Make the files the task asks for (in the Explorer,
right-click a folder and choose **New File...** or **New Folder...**; or in
the terminal, `touch work/python-packages/names.py` makes an empty file), save
them, **try** your work (see *Try your function*), then **check**, from the
course folder:

```bash
uv run course check python-packages
```

Each task gets a ✓ when its checks pass. The checks run your package in a
fresh Python, the way `python -m reportcard` does, with CSV files of their
own.

### Task 1: Move initials() into its own module

Start small: move one function into a module of its own, and import it back.

1. In `work/python-packages`, make a new file called `names.py`.
2. In `report_tools.py`, **cut** the whole `def initials` function, docstring
   included, and paste it into `names.py`, at the left edge. (The new file
   may start with a one-line docstring of its own, like
   `"""Names: initials()."""`. It's a good habit, but the check doesn't need
   one.)
3. Back in `report_tools.py`, below the docstring at the top, write
   `from names import initials`. `report_line` calls `initials(name)` just as
   before: now it's the function from `names.py`.
4. Save both files, then run the program:

   ```bash
   python work/python-packages/report_tools.py
   ```

   It prints the same two lines as before. Python found `names.py` because
   it's in the same folder as the file you ran.

5. Run `uv run course check python-packages`. Task 1 gets its ✓.

No dot in this import: `report_tools.py` isn't in a package, so
`from .names import initials` fails here with "no known parent package".

### Task 2: Turn the tools into a package

Now all three functions move into a package, one module each.

1. In `work/python-packages`, make a new **folder** called `reportcard`. In
   the terminal, from the course folder:

   ```bash
   mkdir work/python-packages/reportcard
   ```

2. Move `names.py` into it. In the Explorer, drag it. In the terminal,
   `mv` moves a file:

   ```bash
   mv work/python-packages/names.py work/python-packages/reportcard/names.py
   ```

   (Or make `reportcard/names.py` and move the code.)
3. Make `reportcard/grades.py`, and move `def grade` from `report_tools.py`
   into it. Like `names.py`, it may start with a one-line docstring, but the
   check doesn't need one.
4. Make `reportcard/report.py`, and move `def report_line` into it.
   `report_line` uses `initials` and `grade`, so at the top of `report.py`,
   import them, with relative imports (see *Imports inside a package*):

   ```python
   from .grades import grade
   from .names import initials
   ```

5. Make `reportcard/__init__.py`. Give it a docstring and import the three
   public functions, so `from reportcard import grade` works (see *Packages:
   a folder of modules*):

   ```python
   """Report-card tools: initials(), grade() and report_line()."""

   from .grades import grade
   from .names import initials
   from .report import report_line
   ```

6. Delete `report_tools.py`: its functions have all moved, and Task 3 replaces
   the demo lines at its bottom. In the Explorer, right-click it and choose
   **Delete**. In the terminal, `rm` removes a file for good (there's no
   undo):

   ```bash
   rm work/python-packages/report_tools.py
   ```

   Make sure there's no `names.py` left next to the `reportcard` folder
   either. Leftover copies hide mistakes: an import you forgot to change
   would quietly keep using them. `ls work/python-packages` lists what's in
   the folder.
7. Try it (see *Try your function*):

   ```bash
   (cd work/python-packages && python)
   ```

   ```python
   >>> from reportcard import grade, initials, report_line
   >>> report_line("Grace Hopper", 85)
   'Grace Hopper (G.H.): 85, grade B'
   ```

8. Check.

### Task 3: Print the report with python -m

Make `python -m reportcard scores.csv` print one report line for each row of
the CSV file it's given.

1. Make `reportcard/__main__.py`. At the top, a docstring, then the imports
   it needs: `import csv`, `import sys`, and `from .report import report_line`.
2. Write `def main(argv):`. `argv` is the list of arguments, like
   `["scores.csv"]` (see *A main function*). Inside it:
   - Open the file `argv[0]` for reading, with `newline=""` and `encoding="utf-8"`,
     in a `with` block, and loop over `csv.DictReader(f)`, as in *Files and
     paths*. Each `row` is a dictionary like `{"name": "Ada Lovelace", "score": "91"}`.
   - For each row, `print(report_line(row["name"], int(row["score"])))`. The
     CSV gives every value as text: `int(...)` makes the score a number, so
     `grade` can compare it with 90.
   - After the loop, `return 0`.
3. At the bottom of the file, at the left edge:

   ```python
   if __name__ == "__main__":
       sys.exit(main(sys.argv[1:]))
   ```

4. Try it:

   ```bash
   (cd work/python-packages && python -m reportcard scores.csv)
   ```

   You get the five lines from the top of this lesson. Try `main` at the
   prompt too: `(cd work/python-packages && python)`, then
   `from reportcard.__main__ import main` and `main(["scores.csv"])`. After
   the five lines, Python shows a lone `0`: that's what `main` returned, the
   exit code for "it worked".

5. Check. The checks run your command on CSV files of their own, so read the
   file named in `argv`, never `"scores.csv"`.

### Task 4: Handle a missing file name

Right now, a missing file name crashes `main` with a traceback. Make it tell
the user what went wrong instead (see *A main function*).

Both messages are about the run, not the report, so they go to stderr: print
them with `file=sys.stderr` (see *Messages, data and logs*).

1. At the start of `main`: `if not argv:`, print
   `usage: python -m reportcard <scores.csv>` to stderr, and `return 1`.
2. Put the `with` block, loop and all, inside a `try:`. Add
   `except FileNotFoundError:` that prints `error: can't find nope.csv` to
   stderr, with the file name the user gave (`argv[0]`) in place of
   `nope.csv`, and `return 1`. Catch only `FileNotFoundError`, as in *Errors
   and exceptions*: anything else is a bug that should still show its
   traceback. Don't write a bare `except:` or `except Exception:`. They catch
   every error, so a bug like a score that isn't a number would be hidden
   behind your message, and the check refuses them.

   **Read, don't type.** Here's the shape of `main`. The `...` stand for the
   lines you already have, or write in this task. The whole `with` block
   moves in **one more level** (4 more spaces), loop included. `try:` and
   `except` line up with each other, and `return 0` stays at the left of
   them, after both:

   ```python
   def main(argv):
       if not argv:
           ...
       try:
           with open(argv[0], newline="", encoding="utf-8") as f:
               ...
       except FileNotFoundError:
           ...
       return 0
   ```
3. Try both, then look at each exit code with `echo $?`:

   ```bash
   (cd work/python-packages && python -m reportcard)
   echo $?
   (cd work/python-packages && python -m reportcard nope.csv)
   echo $?
   ```

   Each prints its message, and `echo $?` prints `1`. Run it with
   `scores.csv` again: the report, and `0`.

4. Throw stdout away, to see the two streams apart:

   ```bash
   (cd work/python-packages && python -m reportcard nope.csv > /dev/null)
   (cd work/python-packages && python -m reportcard scores.csv > /dev/null)
   ```

   The first still shows the error: it went to stderr. The second shows
   nothing: the report is data, on stdout, and it was thrown away.

5. Check.

### Task 5: Describe the project in pyproject.toml

Make the package a project, with a `report` command (see *pyproject.toml* and
*Commands: entry points*).

1. Make `work/python-packages/pyproject.toml`, **next to** the `reportcard`
   folder (not inside it):

   ```toml
   [project]
   name = "reportcard"
   version = "0.1.0"
   description = "Report-card tools"
   requires-python = ">=3.12"
   dependencies = []

   [project.scripts]
   report = "reportcard.__main__:main"

   [build-system]
   requires = ["hatchling"]
   build-backend = "hatchling.build"
   ```

2. The `report` command calls `main()` with nothing in the brackets. In
   `__main__.py`, change the `def` line to `def main(argv=None):`, and make
   these the first lines of `main`:

   ```python
   if argv is None:
       argv = sys.argv[1:]
   ```

   Then change the bottom line to `sys.exit(main())`.

3. Read your file back with `tomllib`, as in *pyproject.toml*. Now the file
   exists. Start Python in the course folder (plain `python`, **not** inside
   the brackets this time: the path below starts with `work/`):

   ```bash
   python
   ```

   Then type:

   ```python
   >>> import tomllib
   >>> from pathlib import Path
   >>> data = tomllib.loads(Path("work/python-packages/pyproject.toml").read_text(encoding="utf-8"))
   >>> data["project"]["scripts"]
   {'report': 'reportcard.__main__:main'}
   ```

4. Check. The checks read your `pyproject.toml` the same way, then call the
   function your entry point names, the way the `report` command would.
   Nothing is installed.

5. **See it for real (optional, not graded).** uv can install the project
   into an environment of its own and run the command:

   ```bash
   (cd work/python-packages && uv run report scores.csv)
   ```

   The first time, uv makes `work/python-packages/.venv` (which git ignores)
   and `work/python-packages/uv.lock` (which you can commit), and may download
   hatchling. Then it prints your report. Run it from inside the brackets, as
   shown: in the project folder, `uv run` means **your** project, not the
   course.

   You may see the same harmless `VIRTUAL_ENV ... will be ignored` warning
   as in *uv.lock*. The report still prints.

That's every required task. Commit and push your work. If you did step 5,
`git add -A` also adds the new `uv.lock`. That's fine: it's meant to be
committed (see *uv.lock*). `.venv` stays out, because `.gitignore` leaves it
out.

```bash
git add -A
git commit -m "python-packages: package the report-card tools"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

### Task 6: Test your package

This task is **optional**: the module is complete without it, and finishing
it earns a ⭐ on your progress page.

Write pytest tests for your package, as in *Testing with pytest*, in a
`tests` folder of the project.

1. Make the folder `work/python-packages/tests` and, in it, the file
   `test_reportcard.py`. Start it with the absolute import
   `from reportcard import grade, initials, report_line`.
2. Write tests, one behaviour each. At least one for `grade`, at the
   boundaries (90 is an `"A"`, 89 a `"B"`), and one for `report_line`, like
   `report_line("Grace Hopper", 85) == "Grace Hopper (G.H.): 85, grade B"`.
   Work out every expected value from the rules in the docstrings of
   `reportcard/grades.py` and `reportcard/report.py`, not by running the code.
3. Run them, from the course folder:

   ```bash
   uv run pytest work/python-packages/tests
   ```

   (pytest is already in the course's environment, so this works with no
   setup. A project on its own would declare it first, with
   `uv add --dev pytest`: see *uv init, uv add, uv run*.)

   They fail with `ModuleNotFoundError: No module named 'reportcard'`. pytest
   puts the **test file's** folder, `tests`, on `sys.path`, not the project
   folder that holds `reportcard`. Tell it where to look: add this to the end
   of `pyproject.toml`:

   ```toml
   [tool.pytest.ini_options]
   pythonpath = ["."]
   ```

   pytest finds the nearest `pyproject.toml` with a `[tool.pytest.ini_options]`
   table, and `"."` means "the folder this `pyproject.toml` is in". Run the
   tests again: all green.

4. Check. The checks run your tests, and then run them again on two copies of
   your package with a bug planted in each: one where `grade` gives every score
   an `"A"`, and one where `report_line` leaves out the grade. Your tests must
   catch both. Then commit and push:

   ```bash
   git add -A
   git commit -m "python-packages: test the package"
   git push
   ```

## What you built

![The same workshop with every lantern lit: on the cleared bench an explorer in a green cloak sets the last of three brass tools into its own hollow in an open wooden chest with a blank card tied to its handle, a visitor at the ledge at its front holds a small fan of finished cards, no paper spyglass is left to hide the brass one shining at the top of the tool rack, and the crates by the door stay tied shut, the way your three functions moved into a package with one front, which uses Python's own modules and needs nothing installed.](images/what-you-built.webp)

Your report-card tools, packed into a package. The chest is `reportcard`, and
its three tools are the modules you made, `grades.py`, `names.py` and
`report.py`: each function was moved, not copied, so it lives in exactly one
place. `__init__.py` is the ledge at the front: anyone can write
`from reportcard import report_line` without knowing which file it's in.
`__main__.py` makes the whole chest something you can run,
`python -m reportcard scores.csv`, on any CSV file it's handed, and it tells
the user what went wrong instead of crashing. The card on the handle is
`pyproject.toml`: the project's name, its version, its `report` command and
what it needs, which is nothing, so the crates by the door stay shut. Python's
own `csv` and `sys` were enough, and with no old `report_tools.py` or
`names.py` left lying on the bench, every import finds the real thing. If you
ran `uv run report scores.csv`, uv gave the project a room of its own too: its
own `.venv`.

**Something to think about:** `reportcard` needs nothing but Python itself.
Most projects you'll work on need dozens of other people's packages, and each
of those needs more: code written by people you'll never meet, which runs
with everything your own code can reach. One day a job will be twenty lines
to write yourself, or one line of `uv add`. How will you decide? And a year
later, when it breaks, which would you rather be reading?
