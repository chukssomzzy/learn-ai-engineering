# Files and paths

So far, every value your programs used lived in the program itself, and it was
gone when the program stopped. Real data lives in **files**: notes, logs,
spreadsheets, settings. In this module you'll learn to find files, read them,
and write new ones, including the two formats programs use most to swap data,
**CSV** and **JSON**.

![A cut-away workshop at nightfall: upstairs, the brass machine falls quiet as the last lantern goes out and the glowing pebbles on its tray fade away, while below, a ledger it sent down a chute rests on a cellar shelf, its clasp latched shut, the way a program's variables vanish when it stops but a file it wrote and closed stays on the disk.](images/kept-in-the-cellar.webp)

You'll build a **journal analyser**. It reads a Markdown journal like the one
you kept in *Commits and history*, splits it into entries, and saves a summary:

```json
{
  "entries": 4,
  "words": 77,
  "longest": "Day 3"
}
```

Start the module now, so your files are ready while you read:

```bash
uv run course start python-files
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (run `python` in
  the terminal to get it, and `exit()` to leave). The line under it is what
  Python shows back.
- Commands like `uv ...`, `python ...` or `git ...` with no `>>>` in front:
  type them in the **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

Start `python` **in the course folder** (the one you run `uv run course check`
in) for every example: the examples use paths like
`work/python-files/journal.md`, and *Relative and absolute paths* explains why
the folder matters.

## Paths with pathlib

A **path** says where a file is: the folders to go through, then the file's
name, like `work/python-files/journal.md`. You could keep a path in a string,
but Python's `pathlib` module has something better: a `Path`. Import it first:

```python
>>> from pathlib import Path
>>> journal = Path("work/python-files/journal.md")
>>> journal
PosixPath('work/python-files/journal.md')
```

(On Windows it says `WindowsPath`. Both are a `Path`.) A `Path` knows how
paths work, so it can answer questions about one:

```python
>>> journal.name          # the file's name
'journal.md'
>>> journal.suffix        # the ending, with its dot
'.md'
>>> journal.stem          # the name without the ending
'journal'
>>> journal.parent        # the folder it's in: another Path
PosixPath('work/python-files')
>>> journal.exists()      # is there really a file (or folder) there?
True
>>> Path("work/nope.md").exists()
False
```

`name`, `suffix` and `stem` give back **strings**: just text, not paths.
`parent` gives back a `Path`.

**Joining paths with `/`.** Put `/` between a `Path` and a name to make the
path of something inside it. It's the same `/` as dividing numbers, but
between paths it means "go inside":

```python
>>> folder = Path("work") / "python-files"
>>> folder
PosixPath('work/python-files')
>>> folder / "journal.md"
PosixPath('work/python-files/journal.md')
```

Use `/`, never `+`: `folder + "/journal.md"` crashes with
`TypeError: unsupported operand type(s) for +: 'PosixPath' and 'str'`. And the
left-hand side must be a `Path`: `"work" / "notes.md"` tries to divide two
strings and crashes too. `/` also works on Windows, where folders are written
with `\`: `pathlib` writes them the right way for each computer.

**Reading and writing a whole file at once.** For small files, a `Path` can do
it in one step:

```python
>>> notes = Path("work/python-files/notes.txt")
>>> notes.write_text("Buy milk\nCall Ada\n", encoding="utf-8")
18
>>> notes.read_text(encoding="utf-8")
'Buy milk\nCall Ada\n'
```

`write_text` creates the file, or **replaces everything** in it if it's already
there. It gives back the number of characters it wrote (18 here), which you can
ignore. `read_text` gives back the whole file as one string, newlines and all.
(`encoding="utf-8"` is explained in *Encodings*: always write it.)

A `Path` and a string are different things. A string has no `.read_text()`, so
`"work/python-files/journal.md".read_text()` crashes with
`AttributeError: 'str' object has no attribute 'read_text'`. Turn a string into
a `Path` with `Path(...)` first.

## Relative and absolute paths

An **absolute** path starts at the very top of the computer, like
`/home/ada/course/work/notes.txt` (or `C:\Users\ada\course\...` on Windows).
It means the same file wherever you are.

A **relative** path, like `work/notes.txt`, doesn't start at the top. Python
reads it starting from the **working directory**: the folder the terminal was
in when you started Python. `Path.cwd()` ("current working directory") shows
it, and `.resolve()` shows the absolute path a relative one stands for:

```python
>>> Path.cwd()
PosixPath('/home/ada/course')
>>> Path("work/notes.txt").resolve()
PosixPath('/home/ada/course/work/notes.txt')
```

(Your folder will be different.) So the same relative path finds a different
file, or no file, if you start Python somewhere else. That's why every example
in this module says to start Python in the course folder: run it from inside
`work/`, and `Path("work/python-files/journal.md")` would look for
`work/work/python-files/journal.md`, which doesn't exist. `cd` in the terminal
changes the folder you're in.

![Two explorers in a cut-away workshop follow trails of footprints with the same shape, down one staircase and through a door: the one who starts in the main hall reaches the glowing ledger in the cellar, while the one who starts a floor lower ends up in an empty room below, the way the same relative path finds a different file, or none, depending on the folder you start Python in.](images/same-path-different-start.webp)

A function shouldn't care where it's run from. That's why the functions in your
project take the path as a **parameter**: whoever calls the function says which
file, and the function uses exactly that one.

## Encodings

A file on disk is just numbers (bytes). An **encoding** is the rule that turns
letters into bytes and back again. For plain English letters, nearly every
encoding agrees. For letters like `é`, `ü` or `ł`, and for emoji, they don't.

**UTF-8** is the encoding almost every file uses today, and it can store every
letter in every language. But if you don't say which encoding to use, Python
uses your computer's setting, and on many computers (most Windows ones) that's
not UTF-8. Then the same program that works on your laptop garbles a word like
`café` into `cafÃ©` on someone else's, or crashes with a `UnicodeDecodeError`.

So say it, **every time** you read or write a text file:

```python
path.read_text(encoding="utf-8")
path.write_text(text, encoding="utf-8")
open(path, encoding="utf-8")
open(path, "w", encoding="utf-8")
```

The checks in this module look for it: a file opened without `encoding=...`
gets a ✗, even if it worked on your computer.

## Opening a file with with

`read_text` and `write_text` handle the whole file at once. For anything more,
like reading line by line or writing a CSV, you **open** the file. `open` gives
you a *file object*: your connection to the file.

```python
with open(path, encoding="utf-8") as f:
    text = f.read()          # the whole file, as one string
```

`open` takes the path first. After it you can give the **mode**, a string
saying what you want to do. The example above leaves it out, so it gets `"r"`,
read; `open(path, "r", encoding="utf-8")` means the same thing:

| Mode | Meaning |
|---|---|
| `"r"` | read (the default: what you get when you leave the mode out) |
| `"w"` | write: creates the file, or **empties** it if it's already there |
| `"a"` | append: adds to the end of what's already there |

```python
with open(path, "w", encoding="utf-8") as f:
    f.write("Day 1\n")       # write() doesn't add a newline: put in your own \n
    f.write("Day 2\n")
```

**Why `with`?** A file you open must be **closed** again. Until it is, your
program holds on to it: what you wrote may still be waiting in memory instead of
on the disk, and on some computers other programs can't touch the file. You
could call `f.close()` yourself, but if anything goes wrong before that line,
it never runs.

`with ... as f:` closes the file for you when the indented block ends, whatever
happens inside it. Everything that uses `f` goes inside the block:

```python
def first_line(path):
    with open(path, encoding="utf-8") as f:
        return f.readline()      # returning inside the block is fine: f still gets closed
```

Without `with`, a function like this leaves the file open:

```python
def first_line(path):
    f = open(path, encoding="utf-8")     # ✗ never closed
    return f.readline()
```

`path.read_text()` and `path.write_text()` open and close the file for you, so
they need no `with`.

## Reading line by line

A file object can be looped over, one line at a time. This is how you read a
file too big to hold in memory at once, and how you look at each line in turn:

```python
>>> with open("work/python-files/journal.md", encoding="utf-8") as f:
...     for line in f:
...         print(repr(line))
...         break
...
'# My Git journal\n'
```

(`repr` shows the string with its quotes, the way `>>>` does, so you can see
the `\n`. `break` stops the loop after the first line.) Each line still has its
newline `\n` at the end: remove it with `line.rstrip("\n")`, or `line.strip()`
if spaces at the ends don't matter either.

When you have the whole text in a string, `splitlines()` from *Text
processing* gives you the lines with no `\n` at all:

```python
>>> text = Path("work/python-files/journal.md").read_text(encoding="utf-8")
>>> text.splitlines()[:3]
['# My Git journal', '', 'Write your entries below this line, one commit per entry.']
```

**Grouping lines under headings.** A common job is to collect the lines that
belong under each heading. Here's a shopping list where `Shop:` lines start a
new group:

```
Shop: market
apples
pears
Shop: baker
bread
```

The trick is to remember the group you're **building**: its name, and its
lines so far. When a new heading comes along, save the group you were building
and start a new one. And when the loop ends, the last group is still being
built, so save it **after the loop** too:

```python
def shopping(text):
    groups = []
    shop = None              # no group started yet
    items = []
    for line in text.splitlines():
        if line.startswith("Shop: "):
            if shop is not None:                 # save the group we were building
                groups.append((shop, items))
            shop = line[len("Shop: "):]          # start a new one
            items = []
        elif shop is not None:                   # a line inside a group
            items.append(line)
    if shop is not None:                         # save the last group
        groups.append((shop, items))
    return groups
```

```python
>>> shopping("Shop: market\napples\npears\nShop: baker\nbread\n")
[('market', ['apples', 'pears']), ('baker', ['bread'])]
```

Three details make it work:

- `if shop is not None:` before saving. At the very first heading there's no
  group yet, so there's nothing to save. (`is not None` asks "is there a value
  here at all?")
- `elif shop is not None:` skips the lines before the first heading: they
  don't belong to any group.
- Forget the `if` after the loop, and the **last** group goes missing: nothing
  comes after it to save it.

## Generators: one item at a time

A function that builds a **list** makes every item first, and only then gives
you the list. For a huge file, or a reply that arrives word by word, that's too
slow and too big. A **generator** gives its items out **one at a time**, as you
ask for them.

You make one by writing a function with `yield` in it, where you'd have used
`append` and `return`:

```python
def squares(numbers):
    for n in numbers:
        yield n * n
```

`yield` hands one item to whoever is asking, then **waits**, right there, until
it's asked for the next one. Calling `squares([1, 2, 3])` doesn't run the body
at all. It gives back a generator, and the body runs as you ask for items.
`next()` asks for one:

```python
>>> gen = squares([1, 2, 3])
>>> next(gen)
1
>>> next(gen)
4
```

A `for` loop calls `next()` for you until the items run out, and so does
`list()`, which collects what's left into a list:

```python
>>> list(gen)
[9]
```

Look at that: `gen` had already given out `1` and `4`, so only `9` was left. A
generator is **used up after one pass**. Ask again and there's nothing:

```python
>>> list(gen)
[]
```

No error, just an empty list. If you need the items twice, call the function
again to get a fresh generator, or keep them with `list()` the first time:

```python
>>> list(squares([1, 2, 3]))
[1, 4, 9]
>>> list(squares([1, 2, 3]))
[1, 4, 9]
```

Two mistakes to watch for. `return` in a generator function doesn't hand out
an item: use `yield` for each one. And printing a generator shows something
like `<generator object squares at 0x...>`, not the items: loop over it, or
wrap it in `list()`, to see them.

**With a file.** Here is *Reading line by line* as a generator. It gives out the
lines that aren't blank, one at a time, without ever holding the whole file:

```python
def text_lines(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield line.rstrip("\n")
```

```python
>>> lines = text_lines("work/python-files/journal.md")
>>> next(lines)
'# My Git journal'
>>> next(lines)
'Write your entries below this line, one commit per entry.'
```

The file stays open while the generator waits, and is closed when the loop
over it finishes (that's the `with` block ending).

**In batches.** Some jobs want the items a few at a time, like sending 100
documents to a service at once. `itertools.batched(items, size)` gives tuples of
up to `size` items, and works on generators too. The last tuple can be shorter:

```python
>>> from itertools import batched
>>> list(batched(["a", "b", "c", "d", "e"], 2))
[('a', 'b'), ('c', 'd'), ('e',)]
```

Generators are everywhere in real AI code: a model's answer arrives as a
stream of small pieces, and a program that cleans a big dataset handles one
item at a time. The same `yield` is behind both.

## Finding files with glob

`folder.glob(pattern)` finds the files in a folder whose names match a
pattern. In the pattern, `*` means "anything":

```python
>>> folder = Path("work/python-files")
>>> sorted(folder.glob("*.md"))
[PosixPath('work/python-files/journal.md')]
```

`glob` gives back `Path`s (wrapped in `sorted` here, so they come back as a
list in A to Z order), ready to read. Use it in a loop:

```python
for path in folder.glob("*.md"):
    print(path.name, len(path.read_text(encoding="utf-8")))
```

`"*.md"` only looks **directly** in the folder. `"**/*.md"` (or
`folder.rglob("*.md")`) looks in every folder inside it too.

## CSV

A **CSV** file ("comma-separated values") is a table as plain text: one row per
line, with commas between the columns. Spreadsheet programs open and save it:

```
title,words
Day 1,23
Day 2,12
```

It looks easy to make yourself with `",".join(...)`, but values can have
commas (or quotes, or newlines) in them: the title `Day 2, evening` would
become two columns. The `csv` module handles all of that: a value with a comma
in it gets quotes around it, `"Day 2, evening"`, so it stays in one column.

**Writing.** Open the file you're writing, `out_path` here, with `newline=""`
and hand it to `csv.writer`:

```python
import csv

with open(out_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["title", "words"])        # one row: a list of values
    writer.writerow(["Day 1", 23])
    writer.writerows([["Day 2", 12], ["Day 3", 30]])   # many rows: a list of lists
```

- `writerow` (no s) writes **one** row, from **one** list. `writerows` (with
  an s) writes many rows from a list of lists: given `["title", "words"]`, it
  would treat each **letter** as a value.
- Numbers are fine: they're written as text.
- **`newline=""` matters.** The `csv` module writes its own line endings. On
  Windows, Python adds another one after it unless you say `newline=""`, so
  every row gets a blank line after it. On a Mac or Linux you won't see the
  problem, which is exactly why you must always write it.
- **`"w"`, not `"a"`**, for a file you make from scratch. `"w"` starts it
  again from empty; `"a"` adds to whatever is there, so running your code twice
  leaves two header rows and every row twice.
- Open `out_path`, the file you're making, never the file you're reading:
  `"w"` empties a file the moment it opens it (see the warning in *JSON*).

**Reading.** `csv.reader` gives you each row as a list of **strings**, numbers
included:

```python
with open(path, newline="", encoding="utf-8") as f:
    for row in csv.reader(f):
        print(row)
```

```
['title', 'words']
['Day 1', '23']
['Day 2', '12']
```

`csv.DictReader` uses the first row as the column names and gives you every
other row as a dictionary:

```python
with open(path, newline="", encoding="utf-8") as f:
    for row in csv.DictReader(f):
        print(row["title"], int(row["words"]))
```

```
Day 1 23
Day 2 12
```

## JSON

**JSON** stores lists and dictionaries as text, so another program (or your
program, tomorrow) can read them back. It's how most programs on the internet
swap data. It looks almost like Python:

```python
>>> import json
>>> json.dumps({"title": "Day 1", "words": 23, "done": True, "mood": None})
'{"title": "Day 1", "words": 23, "done": true, "mood": null}'
```

Look closely: JSON writes `true`, `false` and `null` where Python has `True`,
`False` and `None`, and its strings always use double quotes `"`.

There are four functions. The ones ending in **s** work with **s**trings; the
others work with files:

| | to JSON | from JSON |
|---|---|---|
| with a string | `json.dumps(data)` gives back a string | `json.loads(text)` gives back the data |
| with a file | `json.dump(data, f)` writes to the file (and gives back `None`) | `json.load(f)` reads from the file |

```python
>>> json.loads('{"entries": 4, "longest": null}')
{'entries': 4, 'longest': None}
```

**Writing a file.** `json.dump` takes the data first, then the file object.
`indent=2` puts each item on its own line, indented by 2 spaces, so a person
can read it too. Here `out_path` is the file to write:

```python
data = {"entries": 4, "longest": "Day 3"}
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)
```

The file then holds:

```json
{
  "entries": 4,
  "longest": "Day 3"
}
```

Without `indent`, it's all on one line. (`out_path.write_text(json.dumps(data,
indent=2), encoding="utf-8")` writes the same thing in one step.)

In the project the data comes from your `summary` function, so **call** it,
with the path in brackets: `json.dump(summary(path), f, indent=2)`. Without the
brackets, `json.dump(summary, f)` is handed the function itself and stops with
`TypeError: Object of type function is not JSON serializable`.

**Open the file you're writing, never the one you're reading.** In the project,
`write_summary(path, out_path)` reads the journal at `path` and writes the file
at `out_path`. `"w"` empties a file the moment it opens it, so
`open(path, "w", ...)` wipes your journal before anything has read it. If that
happens to the sample journal, copy it back from the course's starter folder.
In the terminal, in the course folder:

```bash
cp modules/python-files/starter/journal.md work/python-files/journal.md
```

**Letters like é.** By default `json.dump` writes them as a code: `Café`
becomes `"Caf\u00e9"` in the file. That's still correct JSON, and `json.load`
turns it back into `Café`. To see the letter itself in the file, add
`ensure_ascii=False`: `json.dump(data, f, indent=2, ensure_ascii=False)`.

**Reading it back:**

```python
with open(out_path, encoding="utf-8") as f:
    data = json.load(f)
```

`str()` of a dictionary is **not** JSON: `str({"entries": 0, "longest": None})`
gives `{'entries': 0, 'longest': None}`, with single quotes and `None`, which
`json.load` can't read. Always let the `json` module write JSON. One more
difference: JSON keys are always strings, so a dictionary like `{1: "a"}`
comes back from JSON as `{'1': 'a'}`.

## When a file isn't there

Open or read a file that doesn't exist, and Python stops with a
`FileNotFoundError`:

```python
>>> Path("work/nope.md").read_text(encoding="utf-8")
Traceback (most recent call last):
  ...
FileNotFoundError: [Errno 2] No such file or directory: 'work/nope.md'
```

The last line names the path Python tried. Check three things: the spelling,
which folder you started Python in (see *Relative and absolute paths*), and
that you used the path you meant: `open("path")`, with quotes, opens a file
called `path`, not the file in your `path` variable.

`path.exists()` asks first, without crashing. Writing (`"w"`) creates a file
that isn't there yet, but not the folders above it: writing to
`work/python-files/reports/summary.json` crashes with `FileNotFoundError` while
there's no `reports` folder. Make the folder first:

```python
>>> out_path = Path("work/python-files/reports/summary.json")
>>> out_path.parent.mkdir(parents=True, exist_ok=True)
```

`out_path.parent` is the folder the file goes in. `parents=True` makes every
missing folder on the way, and `exist_ok=True` means "fine if it's already
there" (without it, `mkdir` stops with a `FileExistsError` the second time).

The next module, on errors, shows how a program can catch an error like this
and carry on.

## Functions

Every task is a function in `work/python-files/solution.py`, written the way
you learned in *Your first Python functions*:

- The `def` line ends with a colon `:`, and the body is indented by 4 spaces.
- `return` gives the value back to the caller. `print()` only shows it on
  the screen: a function that prints instead of returning gives back `None`,
  and so does one that reaches its end without a `return`.
- A function can call any other function in the file. Later tasks call earlier
  ones, so you write each idea once.
- Use the **parameters**. `read_journal(path)` must read the file in `path`,
  whatever file the caller gives it, never a file you typed in.

## Try your function

Before you ask the course to check your work, try your function yourself. Open
the interactive prompt with your file loaded (run this from the course folder,
the same place you run `uv run course check`):

```bash
python -i work/python-files/solution.py
```

`-i` means "run the file, then stay at the `>>>` prompt", so your functions are
ready to call. Your file has a `SAMPLE` path at the top, pointing at the sample
journal `work/python-files/journal.md`, ready to try your functions on:

```python
>>> read_journal(SAMPLE)[:16]
'# My Git journal'
>>> exit()
```

`SAMPLE` is only for trying things at the prompt. Inside your functions, use
the path you're given: the checks pass in journals of their own.

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()` and run the same `python -i` command again to try
the new version. (Press the Up arrow key to bring back the last command.)

Don't leave test calls like `print(entries(SAMPLE))` at the bottom of
`solution.py`. The checks load your whole file, so a stray call to a function
you haven't finished makes **every** check fail.

## Reading an error

When something goes wrong, Python shows an **error**. Read it from the
**bottom** up: the last line says what went wrong, and the lines above it say
where (the file and the line number).

```
>>> read_journal("work/python-files/journal.md")
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
  File "/workspaces/my-course/work/python-files/solution.py", line 26, in read_journal
    return path.read_text(encoding="utf-8")
           ^^^^^^^^^^^^^^
AttributeError: 'str' object has no attribute 'read_text'
```

- The **last line** says what kind of problem it is (`AttributeError`) and
  what went wrong: a string has no `read_text()`.
- The `File` line just above it says where: line 26 of `solution.py`, inside
  `read_journal`, and shows that line. The `^^^^` marks point at the part that
  failed. (The start of the path depends on your computer.)
- The `<stdin>` line is your own typing at the `>>>` prompt.

Here the function is fine: the **call** passed a string. Pass a `Path`:
`read_journal(Path("work/python-files/journal.md"))`, or `read_journal(SAMPLE)`.

Errors you're likely to meet in this module:

- `FileNotFoundError: [Errno 2] No such file or directory: '...'`: there's no
  file at that path. See *When a file isn't there*.
- `AttributeError: 'str' object has no attribute 'read_text'` (or `'glob'`,
  `'name'`, ...): a string where a `Path` should be. Remember that
  `path.name` gives back a string.
- `TypeError: unsupported operand type(s) for +: 'PosixPath' and 'str'`: join
  paths with `/`, not `+`.
- `TypeError: write() argument must be str, not dict`: `write()` only takes
  strings. Write a dictionary with `json.dump(data, f, indent=2)`.
- `UnicodeDecodeError`: the file was read with the wrong encoding. Use
  `encoding="utf-8"`.

Errors are normal. Every programmer sees dozens a day.

## Your project

You'll build a **journal analyser**. Each task adds to the same file,
`work/python-files/solution.py`, and later functions use the earlier ones. A
journal is a Markdown file like `work/python-files/journal.md`:

```markdown
# My Git journal

Write your entries below this line, one commit per entry.

## Day 1
Today I learned what the staging area is for. I staged one file at a time
and ran git status after every step.

## Day 2
Branches are cheap. I made one called add-smoothie and merged it back.
```

Each `## ` line starts an **entry**, and the lines under it are its **body**.
When you're done:

```python
>>> summary(SAMPLE)
{'entries': 4, 'words': 77, 'longest': 'Day 3'}
>>> write_summary(SAMPLE, Path("work/python-files/summary.json"))
>>> write_csv(SAMPLE, Path("work/python-files/entries.csv"))
```

and the two new files are ready for any other program to read.

You started the module at the top of this lesson. (If not, run
`uv run course start python-files` now.)

**First, the quiz.** Answer the questions in `work/python-files/quiz.yaml`,
then check it:

```bash
uv run course check python-files
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Open `work/python-files/solution.py`. Each function
contains `raise NotImplementedError` ("not written yet"): replace that line
with your code, indented by 4 spaces. The docstring under each `def` says what
the function must do. After each task, **save** the file (Ctrl+S, or Cmd+S on a
Mac), **try** your function (see *Try your function*), then **check**:

```bash
uv run course check python-files
```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong. The checks make journals of their
own in a temporary folder and pass their paths to your functions, so your
functions must use the path they're given.

### Task 1: Read the journal

`read_journal(path)` gives back the whole text of the file at `path`, read as
UTF-8.

1. Find `def read_journal(path):` and replace `raise NotImplementedError`.
2. One line is enough: `return` the file's text with `read_text`, saying the
   encoding (see *Paths with pathlib* and *Encodings*).
3. Save, then try it:

   ```bash
   python -i work/python-files/solution.py
   ```

   ```python
   >>> text = read_journal(SAMPLE)
   >>> text[:16]
   '# My Git journal'
   >>> print(text)
   ```

   `print` shows the whole journal, the way it looks in the editor.

4. Run `uv run course check python-files`. Task 1 gets its ✓.

If you'd rather use `open`, that's fine too: read the file inside a
`with open(path, encoding="utf-8") as f:` block, with `f.read()`.

### Task 2: Split the journal into entries

`entries(path)` gives back the journal's entries as a **list of pairs**,
`(title, body)`, in order:

```python
>>> entries(SAMPLE)[1]
('Day 2', 'Branches are cheap. I made one called add-smoothie and merged it back.')
>>> len(entries(SAMPLE))
4
```

- An entry starts at a line that **starts with** `"## "` (two `#`s and a
  space). Its **title** is the rest of that line: `"## Day 2"` gives `"Day 2"`.
- Its **body** is every line after it, up to the next `"## "` line, joined
  with `"\n"` between them and then stripped, so the blank lines between
  entries are gone. A body of two lines is `"first line\nsecond line"`.
- Lines before the first `"## "` line (like `# My Git journal`) aren't part of
  any entry.
- A journal with no `"## "` lines has no entries: `[]`.

Steps (it's `shopping` from *Reading line by line*, with `"## "` headings and
the body joined into one string):

1. Get the text with your `read_journal(path)`. Don't open the file again.
2. Before the loop: `found = []`, `title = None` and `body = []`.
3. Loop over `read_journal(path).splitlines()`. For each line:
   - If `line.startswith("## ")`: if `title is not None`, append
     `(title, "\n".join(body).strip())` to `found`. Then start the new entry:
     `title = line[3:].strip()` (everything after the `"## "`) and `body = []`.
   - `elif title is not None:` append the line to `body`.
4. After the loop, save the last entry the same way (if `title is not None`).
5. Return `found`.
6. Try it: `entries(SAMPLE)`, and `for title, body in entries(SAMPLE): print(title)`.
   Then check.

### Task 3: Summarise the journal as JSON

This task has two functions. First, `summary(path)` gives back a dictionary
with three keys:

- `"entries"`: how many entries there are.
- `"words"`: how many words all the bodies have **together**. Count a body's
  words with `len(body.split())`. Titles and the text before the first entry
  don't count.
- `"longest"`: the **title** of the entry whose body has the most words. If two
  or more tie, the **first** of them. If there are no entries, `None`.

```python
>>> summary(SAMPLE)
{'entries': 4, 'words': 77, 'longest': 'Day 3'}
```

1. Find `def summary(path):`. Get the entries with your `entries(path)` and
   keep them in a variable called `found`: `found = entries(path)`. (The
   `found` inside `entries` belongs to that function: `summary` needs its own.)
2. Before the loop: `words = 0`, `longest = None` and `most = 0` (the most
   words seen so far).
3. Loop: `for title, body in found:`. Inside the loop, work out
   `count = len(body.split())` and add it to the total:
   `words = words + count`. Then, `if longest is None or count > most:`, this
   entry is the longest so far: set `longest = title` and `most = count`.
   (`>`, not `>=`: an entry that only ties with the best so far doesn't replace
   it, so the first one wins.)
4. After the loop (lined up with `for`, not inside it), return
   `{"entries": len(found), "words": words, "longest": longest}`.
5. Try it: `summary(SAMPLE)` should give the dictionary above. Then check: the
   `summary` checks get their ✓ even before `write_summary` is written.

Then `write_summary(path, out_path)` writes `summary(path)` to the file
`out_path` as JSON, indented by 2 spaces. It doesn't need to return anything:
the file is the result.

6. Find `def write_summary(path, out_path):`. Open `out_path` for writing, with
   the encoding, in a `with` block (see *Opening a file with with*):
   `with open(out_path, "w", encoding="utf-8") as f:`. Open `out_path`, not
   `path`: `path` is the journal, and `"w"` would empty it (see *JSON*).
7. Inside the block, indented 4 more spaces,
   `json.dump(summary(path), f, indent=2)` (see *JSON*). Write `summary(path)`,
   with brackets, so `json.dump` gets the dictionary, not the function.
8. Try it:

   ```python
   >>> write_summary(SAMPLE, Path("work/python-files/summary.json"))
   ```

   Open `work/python-files/summary.json` in the editor: you'll see the JSON at
   the top of this lesson. Then check.

### Task 4: Save the entries as CSV

`write_csv(path, out_path)` writes the entries to the file `out_path` as CSV:
a header row `title,words`, then one row per entry, with its title and the
number of words in its body. It doesn't need to return anything.

For the sample journal, the file holds:

```
title,words
Day 1,23
Day 2,12
Day 3,30
Day 4,12
```

1. Find `def write_csv(path, out_path):`. Open `out_path` for writing with
   `newline=""` and the encoding, in a `with` block (see *CSV*):
   `with open(out_path, "w", newline="", encoding="utf-8") as f:`.
2. Inside the block, make `writer = csv.writer(f)` and write the header row
   with `writer.writerow(["title", "words"])`.
3. Still inside the block, loop over the entries,
   `for title, body in entries(path):`, and write one row per entry:
   `writer.writerow([title, len(body.split())])`.
4. Try it, then open `work/python-files/entries.csv` in the editor:

   ```python
   >>> write_csv(SAMPLE, Path("work/python-files/entries.csv"))
   ```

5. Check. The checks also try a title with a comma in it and one with quotes,
   which only `csv.writer` gets right, and act like Windows to make sure you
   used `newline=""`.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-files: complete the journal analyser"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

If you did *Commits and history*, try your analyser on your own Git journal:
`summary(Path("work/git-commits/journal.md"))`.

### Task 5: Summarise a whole folder

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

`summarise_folder(folder)` takes a `Path` to a folder and gives back a
dictionary with one key per `.md` file directly inside it: the file's **name**
(like `"week1.md"`), mapped to `summary()` of that file. Other files, and files
in folders inside it, are left out.

```python
>>> summarise_folder(Path("work/python-files"))
{'journal.md': {'entries': 4, 'words': 77, 'longest': 'Day 3'}}
```

1. Find `def summarise_folder(folder):`. Start with `result = {}`.
2. Loop over `folder.glob("*.md")` (see *Finding files with glob*). Each item
   is a `Path`.
3. For each one, `result[path.name] = summary(path)`. The key is `path.name`,
   a string; `summary` gets the whole `path`.
4. Return `result`.
5. Try it: copy `journal.md` to a second file in the same folder (in the
   Explorer, or with `write_text`), and run it again. Check, then commit and
   push:

   ```bash
   git add -A
   git commit -m "python-files: summarise a whole folder"
   git push
   ```

### Task 6: Stream the entries one at a time

This task is **optional** too: the module is complete without it, and finishing
it earns a ⭐ on your progress page.

`entries(path)` builds the whole list before it gives anything back.
`iter_entries(path)` is the same job as a **generator** (see *Generators: one
item at a time*): it gives out the `(title, body)` pairs one at a time. It must
give the **same pairs, in the same order**, as `entries(path)`:

```python
>>> pairs = iter_entries(SAMPLE)
>>> next(pairs)
('Day 1', 'Today I learned what the staging area is for. I staged one file at a time\nand ran git status after every step.')
>>> [title for title, body in pairs]
['Day 2', 'Day 3', 'Day 4']
```

The last example shows the generator being used up: the loop only got the
entries after the first, because `next(pairs)` had already taken one.

1. Find `def iter_entries(path):`. Copy the steps of `entries` into it: the
   same loop over `read_journal(path).splitlines()`, with `title` and `body`
   kept as before.
2. Where `entries` does `found.append((title, ...))`, do
   `yield (title, "\n".join(body).strip())` instead. Do it in both places: in
   the loop, and after the loop for the last entry.
3. Delete `found = []` and `return found`. A generator has no list to build and
   no `return` to write: the `yield` lines are how the pairs come out.
4. Try it: `next(iter_entries(SAMPLE))` and `list(iter_entries(SAMPLE))`. The
   second should equal `entries(SAMPLE)`. Check, then commit and push:

   ```bash
   git add -A
   git commit -m "python-files: stream the entries"
   git push
   ```

## What you built

![In the cellar archive, a brass reading machine studies a journal marked by four ribbon bookmarks and sends out two new papers, a sealed summary card and a blank table, which an explorer files on a shelf while a machine from a neighbouring workshop reaches in to read them, the way your analyser splits the journal into entries and saves summary.json and entries.csv for any other program to open.](images/what-you-built.webp)

A journal analyser, built one function at a time. `read_journal` takes the
journal down from the shelf, `entries` splits it wherever a `## ` line starts
a new entry, like the ribbons, and `summary` counts the words and finds the
longest entry. Then `write_summary` and `write_csv` save what you found as
two new files, `summary.json` and `entries.csv`, each in a `with` block that
closes the file when the writing is done. When Python exits, everything in
your variables is gone, but those two files stay on the disk: tomorrow's
run, a spreadsheet, or a program someone else wrote can open them and read
them back.

**Something to think about:** `write_summary` opens `summary.json` with
`"w"`, which empties it at once, and only then writes the new summary. If the
power went out between those two moments, the next run would find an empty
or half-written file, and `json.load` would fail on it. Programs that save
their work all day, like a chat history or a model's training progress,
can't afford that. How would you save a file so that whoever reads it only
ever finds the old version or the complete new one, never half of each?
