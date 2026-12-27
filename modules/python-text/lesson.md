# Text processing

Most data that reaches a program is text, and most text is messy: spaces in
odd places, random capitals, commas where you don't expect them. In this module
you'll learn Python's tools for cleaning and arranging text, and build a
**contact-list cleaner** that turns lines like this one:

```
  ada LOVELACE ,ADA@Example.COM , +44 20 7946 0000
```

into a tidy table:

```
Name                 Email                                Phone
---------------------------------------------------------------
Ada Lovelace         ada@example.com           +44 20 7946 0000
```

Start the module now, so your files are ready while you read:

```bash
uv run course start python-text
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (run `python` in
  the terminal to get it, and `exit()` to leave). The line under it is what
  Python shows back.
- Commands like `uv ...`, `python ...` or `git ...` with no `>>>` in front:
  type them in the **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Strings so far

You already know a lot about strings: `len(text)`, `text.upper()`,
`text.lower()`, `text.title()`, `text[0]`, f-strings, `"e" in text`, and
`text.split()`. Slicing from the lists module works on strings too:

```python
>>> name = "Lovelace"
>>> name[:4]
'Love'
>>> name[4:]
'lace'
```

At the `>>>` prompt, Python shows a string with quotes around it. The quotes
show exactly where the string starts and ends, which is how you spot stray
spaces: `'Ada '` has a space at the end, `'Ada'` doesn't.

## Trimming spaces: strip

`strip()` removes spaces from **both ends** of a string. Spaces in the middle
stay:

```python
>>> raw = "   Ada Lovelace  "
>>> raw.strip()        # both ends
'Ada Lovelace'
>>> raw.lstrip()       # the left end (the start) only
'Ada Lovelace  '
>>> raw.rstrip()       # the right end (the end) only
'   Ada Lovelace'
```

`strip()` also removes tabs and newlines. Inside a string, Python writes a tab
as `\t` and a newline as `\n`. Each is one character, and both count as
*whitespace*, like a space:

```python
>>> "\tGrace Hopper\n".strip()
'Grace Hopper'
```

Messy data almost always has spaces at both ends, so `strip()` is the one you
want most of the time.

## Changing case

```python
>>> name = "ada LOVELACE"
>>> name.lower()          # all small letters
'ada lovelace'
>>> name.upper()          # all capitals
'ADA LOVELACE'
>>> name.title()          # a capital at the start of EVERY word, the rest small
'Ada Lovelace'
>>> name.capitalize()     # a capital at the start of the whole string only
'Ada lovelace'
```

`title()` is good enough for most names, but not perfect: `"mcdonald".title()`
is `'Mcdonald'`, and `"ada's".title()` is `"Ada'S"`. Real names are hard! In
this module the names are simple ones like `"ada lovelace"`, so `title()` is
fine.

`lower()` is how you compare text when case shouldn't matter. Email addresses
are a good example: `ADA@Example.COM` and `ada@example.com` reach the same
person, so it's common to store every email in lower case.

## A method gives back a new string

A string can never be changed. Every string method gives you back a **new**
string and leaves the original alone:

```python
>>> raw = "  Ada  "
>>> raw.strip()
'Ada'
>>> raw           # unchanged!
'  Ada  '
```

![At a lantern-lit workbench, an explorer threads a new strand of glowing beads beneath an old strand that stays whole on its hooks: the same amber and teal beads in the same order, with the clear bead between them kept, but the clear beads at both ends left off, the way strip gives back a new string and leaves the original alone.](images/a-thread-of-beads.webp)

To keep the result, store it (`raw = raw.strip()`, or `clean = raw.strip()`)
or use it straight away. You can chain methods: each one works on the result of
the one before it.

```python
>>> "  ada LOVELACE ".strip().title()
'Ada Lovelace'
```

A line that just says `text.strip()` on its own does nothing useful:

```python
def shout(text):
    text.strip()             # ✗ the stripped string is thrown away
    return text.upper()
```

`shout("  hi ")` gives `'  HI '`: the spaces are still there. Write
`text = text.strip()`, or `return text.strip().upper()`.

## Finding text

```python
>>> email = "ada@example.com"
>>> "@" in email                 # is it there? True or False
True
>>> email.find("@")              # WHERE is it? The index of the first match
3
>>> email.find("#")              # not there: -1
-1
>>> email.count(".")             # how many times is it there?
1
>>> email.startswith("ada")
True
>>> email.endswith(".com")
True
>>> email.replace("example", "lovelace")    # swap every match
'ada@lovelace.com'
>>> "555-0100".replace("-", "")             # replace with "" to delete
'5550100'
```

Use `in` for a yes/no question, and `find` only when you need the position:
`find` never gives back `True` or `False`, only a number.

A position from `find` works with slicing. Everything after the `@` starts one
character after it:

```python
>>> at = email.find("@")
>>> email[:at]           # before the @
'ada'
>>> email[at + 1:]       # after the @
'example.com'
```

All of these are case-sensitive: `"ADA@X.COM".startswith("ada")` is `False`.
Use `lower()` first when case shouldn't matter.

## Splitting and joining

`split` breaks a string into a **list** of pieces. With nothing in the
brackets, it splits at whitespace. With a **separator** in the brackets, it
splits at that exact text instead:

```python
>>> "Ada Lovelace".split()                          # at spaces
['Ada', 'Lovelace']
>>> "ada,ada@example.com,555-0100".split(",")       # at each comma
['ada', 'ada@example.com', '555-0100']
```

The separator itself disappears, but spaces next to it stay with the pieces.
So with messy data, split first, then strip each piece:

```python
>>> parts = " ada lovelace , ada@example.com ".split(",")
>>> parts
[' ada lovelace ', ' ada@example.com ']
>>> parts[0].strip()
'ada lovelace'
>>> parts[1].strip()
'ada@example.com'
```

Three traps:

- `split()` with nothing in the brackets splits at the **spaces**, not the
  commas, so a two-word name falls apart:
  `"ada lovelace,ada@example.com".split()` is
  `['ada', 'lovelace,ada@example.com']`.
- Splitting at `", "` (a comma **and** a space) breaks when a line has no
  space after a comma: `"ada,ada@example.com".split(", ")` is
  `['ada,ada@example.com']`, one piece. Split at `","` and strip the pieces.
- `parts.strip()` crashes with
  `AttributeError: 'list' object has no attribute 'strip'`. A list has no
  `strip()`: strip each piece (`parts[0].strip()`).

Each separator makes one more piece, even when there's nothing between two of
them: `"a,,b".split(",")` is `['a', '', 'b']`, three pieces with an empty one in
the middle. So two commas always give three pieces, and `line.count(",") + 1`
is how many fields a line has.

`split` can also stop early: a number after the separator (*maxsplit*) says how
many splits to make at most, and the rest stays in the last piece:

```python
>>> "note: Ada: the first programmer".split(":", 1)
['note', ' Ada: the first programmer']
```

**`join` is the opposite of `split`.** It glues a list of strings into one
string, with a separator between them:

```python
>>> words = ["Ada", "Lovelace"]
>>> " ".join(words)
'Ada Lovelace'
>>> ", ".join(["ada", "grace", "linus"])
'ada, grace, linus'
>>> "".join(["5", "5", "5"])                # nothing between them
'555'
>>> "\n".join(["first line", "second line"])
'first line\nsecond line'
```

The separator goes **between** the items, never after the last one. Notice the
shape: `join` belongs to the **separator**, and the list goes in the brackets:
`"sep".join(items)`. Writing it the other way round crashes:

```python
>>> words.join(" ")
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
AttributeError: 'list' object has no attribute 'join'
```

Every item must be a string: `", ".join([1, 2])` crashes with
`TypeError: sequence item 0: expected str instance, int found`.

A handy cleaning trick puts both together: `split()` then `" ".join(...)`
squeezes any run of spaces down to one:

```python
>>> " ".join("ada     lovelace".split())
'ada lovelace'
```

![On a long workbench one explorer lays three short new strands of beads under a long strand that stays whole, one under each run of colour and nothing under its two coral separator beads, while a second explorer threads three short strands into one new strand with a brass bead between each pair and none at the end, the way split breaks text into pieces at a separator that disappears and join puts a separator only between the pieces.](images/split-and-join.webp)

## Many lines of text

Three quotes (`"""` or `'''`) start a string that can span several lines. Each
line break inside it is a `\n` character:

```python
>>> text = """ada,ada@example.com
... grace,grace@navy.mil"""
>>> text
'ada,ada@example.com\ngrace,grace@navy.mil'
>>> print(text)
ada,ada@example.com
grace,grace@navy.mil
```

Typing just `text` shows the string the way Python stores it, with quotes and
`\n`. `print(text)` shows it the way a person reads it, with real line breaks.
To see a table you've built, `print` it.

`splitlines()` gives you a list of the lines:

```python
>>> text.splitlines()
['ada,ada@example.com', 'grace,grace@navy.mil']
```

`text.split("\n")` nearly does the same, but if the text ends with a newline
you get an extra empty string at the end: `"a\nb\n".split("\n")` is
`['a', 'b', '']`, while `"a\nb\n".splitlines()` is `['a', 'b']`.

**Numbering lines.** Editors number lines from 1. `enumerate` gives you each
item together with its number, and `start=1` makes it count from 1 (without
it, counting starts at 0):

```python
>>> for number, line in enumerate(text.splitlines(), start=1):
...     print(number, line)
...
1 ada,ada@example.com
2 grace,grace@navy.mil
```

**Blank lines.** A line that looks empty may still hold spaces. After
`strip()`, both `""` and `"   "` become `""`, so `line.strip() == ""` is `True`
for any blank line. To skip a line, use `continue`: it ends this pass of the
loop straight away and moves on to the next item:

```python
>>> for line in ["ada", "   ", "grace"]:
...     if line.strip() == "":
...         continue          # blank: skip the rest of this pass
...     print(line)
...
ada
grace
```

## Checking characters

These methods answer a yes/no question about **every** character in a string:

```python
>>> "2024".isdigit()          # all digits 0-9?
True
>>> "+44".isdigit()           # + isn't a digit
False
>>> "Ada".isalpha()           # all letters?
True
>>> "Ada Lovelace".isalpha()  # the space isn't a letter
False
>>> "   ".isspace()           # all whitespace?
True
>>> "".isdigit()              # an empty string: always False
False
```

Loop over a string to look at one character at a time. This keeps only the
letters, collecting them in a list and joining them at the end:

```python
def letters_only(text):
    kept = []
    for ch in text:
        if ch.isalpha():
            kept.append(ch)
    return "".join(kept)
```

```python
>>> letters_only("R2-D2")
'RD'
```

## Lining things up with f-strings

In an f-string, a colon after the value inside `{}` starts a **format spec**:
instructions for how to show it. A number there is a **width**: the value is
padded with spaces to at least that many characters. `<`, `>` and `^` say where
the value sits in that space:

```python
>>> name = "Ada"
>>> f"[{name:<10}]"      # left-aligned in 10 characters
'[Ada       ]'
>>> f"[{name:>10}]"      # right-aligned
'[       Ada]'
>>> f"[{name:^10}]"      # centred
'[   Ada    ]'
>>> f"[{name:*^10}]"     # pad with * instead of spaces
'[***Ada****]'
```

The square brackets are only there so you can see the spaces. The width is a
minimum: longer text is never cut, so `f"[{'Lovelace':<4}]"` is
`'[Lovelace]'`.

Numbers have their own specs:

```python
>>> price = 3.14159
>>> f"{price:.2f}"        # 2 digits after the point
'3.14'
>>> f"{1234567:,}"        # a comma between thousands
'1,234,567'
>>> f"{1234.5:,.2f}"      # both
'1,234.50'
>>> f"{42:>6}"            # numbers can be padded too
'    42'
>>> f"{7:03}"             # pad with zeros to 3 characters
'007'
```

To make **columns**, use the same widths on every line, so each column starts
at the same place:

```python
>>> prices = {"tea": 2.5, "cake": 12.0}
>>> for item in prices:
...     cost = prices[item]
...     print(f"{item:<8}{cost:>7.2f}")
...
tea        2.50
cake      12.00
```

Every line is 8 + 7 = 15 characters wide. To draw a line under a header that
fits exactly, add up the widths and the spaces between columns, and multiply a
string by that number: `"-" * 15` is 15 dashes.

Put a value in a variable before you format it (`cost = prices[item]` above):
the f-string stays short and easy to read.

Watch out: without the `f`, nothing is filled in. `"{name:<10}"` is just the
text `'{name:<10}'`.

## Giving back two values

A function can give back two values at once: write them after `return` with a
comma between them. On the calling side, put two names before the `=` to
**unpack** them, in the same order:

```python
def split_email(email):
    at = email.find("@")
    return email[:at], email[at + 1:]
```

```python
>>> split_email("ada@example.com")
('ada', 'example.com')
>>> user, domain = split_email("ada@example.com")
>>> user
'ada'
>>> domain
'example.com'
```

The round brackets show that Python packed the two values into a **tuple**,
which is like a list that can't be changed. Unpacking works on lists too,
as long as the numbers match: `first, last = "Ada Lovelace".split()`. If they
don't match, Python stops with a `ValueError`: `too many values to unpack` when
there are more values than names, or `not enough values to unpack` when there
are fewer.

## Cleaning messy input, step by step

Cleaning text is a recipe. Try each step at the `>>>` prompt and look at the
quotes before you write the function:

1. **Split** the line into fields, at the separator.
2. **Check** you got the number of fields you expected.
3. **Strip** each field.
4. **Fix the case** where it matters.
5. **Check** the values make sense.

Here it is on a book list, where each line is `title; author; year`:

```python
>>> line = "  the HOBBIT ;  J.R.R. Tolkien;1937 "
>>> parts = line.split(";")                   # 1. split
>>> parts
['  the HOBBIT ', '  J.R.R. Tolkien', '1937 ']
>>> len(parts)                                # 2. three fields?
3
>>> parts[0].strip().title()                  # 3 and 4. strip, fix the case
'The Hobbit'
>>> year = parts[2].strip()
>>> year.isdigit() and len(year) == 4         # 5. does the year make sense?
True
```

Then put the steps in a function, which gives back the clean fields as a
dictionary:

```python
def clean_book(line):
    parts = line.split(";")
    title = parts[0].strip().title()
    author = parts[1].strip()
    year = parts[2].strip()
    return {"title": title, "author": author, "year": year}
```

```python
>>> clean_book("  the HOBBIT ;  J.R.R. Tolkien;1937 ")
{'title': 'The Hobbit', 'author': 'J.R.R. Tolkien', 'year': '1937'}
```

The author is only stripped: `title()` would turn an author like
`Anne McCaffrey` into `Anne Mccaffrey`. Only change what you need to.

A line with too few fields would crash `clean_book` with
`IndexError: list index out of range` (there's no `parts[2]`), so check step
2 **before** calling it:

```python
def clean_books(text):
    books = []
    for line in text.splitlines():
        if line.count(";") == 2:
            books.append(clean_book(line))
    return books
```

## Regular expressions

String methods look for **exact** text. A **regular expression** (*regex*)
describes a **pattern** of text instead, like "a `[`, then some digits, then a
`]`". Python's `re` module uses them. You'll need one for the optional
Task 6, and in real AI work you'll use them often: to pull a number or a
`[1]` marker out of a model's answer, or to split text at its headings.

A pattern is written in a **raw string**: an ordinary string with an `r` before
the quote. Without the `r`, Python reads `\d` and `\s` as its own escapes
before `re` ever sees them.

**Finding the first match.** `re.search(pattern, text)` looks through the text
and gives back a **match**, or `None` if the pattern isn't there:

```python
>>> import re
>>> m = re.search(r"\d+", "Room 12, floor 3")
>>> m.group()
'12'
>>> print(re.search(r"\d+", "no numbers here"))
None
```

Always handle the `None`: `m.group()` on a `None` stops with
`AttributeError: 'NoneType' object has no attribute 'group'`.

```python
>>> m = re.search(r"\d+", "no numbers here")
>>> if m:
...     print("found", m.group())
... else:
...     print("nothing")
nothing
```

**The pieces of a pattern.** Most characters just match themselves. These
have a special meaning:

| Piece | Matches |
|---|---|
| `\d` | one digit |
| `\s` | one whitespace character (a space, a tab, a newline) |
| `\w` | one letter, digit or `_` |
| `.` | any one character |
| `[abc]` | one of `a`, `b` or `c` |
| `+` | one or more of the thing before it |
| `*` | zero or more of the thing before it |
| `?` | zero or one of the thing before it (so it's optional) |
| `{3}` | exactly 3 of the thing before it |
| `( )` | a **group**: a part you can take out later |
| `\.` `\[` `\(` | a real dot, `[` or `(`: a backslash turns the special meaning off |

The last row matters. A dot means "any character", so `v1.2` also matches
`v1x2`. To match a real dot, write `\.`. The same goes for `[`, `(`, `?`,
`+` and `*`:

```python
>>> re.findall(r"v1.2", "v1.2 and v1x2")
['v1.2', 'v1x2']
>>> re.findall(r"v1\.2", "v1.2 and v1x2")
['v1.2']
```

**Groups.** Round brackets in a pattern mark a part you want to take out of
the match. `m.group(1)` is the first group, `m.group(2)` the second, and
`m.group()` is the whole match:

```python
>>> m = re.search(r"Room (\d+), floor (\d+)", "Room 12, floor 3")
>>> m.group(1), m.group(2)
('12', '3')
>>> m.group()
'Room 12, floor 3'
```

**All the matches: `findall`.** `re.findall(pattern, text)` gives back a list
of **strings**, one for every match, in order. Digits come back as text, so
turn them into numbers with `int()` when you need numbers. If the pattern has
one group, you get only what the group matched:

```python
>>> re.findall(r"\d+", "Room 12, floor 3")
['12', '3']
>>> re.findall(r"floor (\d+)", "floor 3 and floor 10")
['3', '10']
>>> re.findall(r"(\w+)=(\d+)", "a=1 b=22")
[('a', '1'), ('b', '22')]
```

With two or more groups, each match is a tuple of the groups. When nothing
matches, `findall` gives `[]`, not `None`.

**Replacing: `sub`.** `re.sub(pattern, replacement, text)` replaces every
match. Like a string method, it gives back a **new** string and leaves
the old one alone (see *A method gives back a new string*):

```python
>>> re.sub(r"\d+", "#", "Room 12, floor 3")
'Room #, floor #'
>>> re.sub(r"\s+", " ", "too    many     spaces")
'too many spaces'
>>> re.sub(r"[aeiou]", "*", "education")
'*d*c*t**n'
```

**Flags.** A flag changes how the whole pattern works. `re.IGNORECASE` ignores
capital letters:

```python
>>> re.findall(r"error", "Error: disk full. error: retry")
['error']
>>> re.findall(r"error", "Error: disk full. error: retry", re.IGNORECASE)
['Error', 'error']
```

**Greedy and non-greedy.** `+` and `*` are **greedy**: they take as much as
they can. Here `.+` runs on to the last `>`, so the match swallows everything
between the first `<` and the last `>`. Put a `?` after the `+` and it takes
as little as it can:

```python
>>> text = "<b>bold</b> and <i>italic</i>"
>>> re.findall(r"<.+>", text)
['<b>bold</b> and <i>italic</i>']
>>> re.findall(r"<.+?>", text)
['<b>', '</b>', '<i>', '</i>']
```

**The whole text, or just a part?** `re.search` finds the pattern **anywhere**
in the text. `re.fullmatch` is only happy if the **whole** text fits the
pattern:

```python
>>> bool(re.search(r"\d{3}-\d{4}", "call 555-0100 now"))
True
>>> bool(re.fullmatch(r"\d{3}-\d{4}", "call 555-0100 now"))
False
```

**Test a pattern on tricky text.** A pattern that works on one example often
fails on the next. Before you trust a pattern, try it on text that should
match, text that should not, and an empty string. Here is `\d{3}-\d{4}`, for
numbers like `555-0100`, on six texts:

```python
>>> for text in ["555-0100", "555-010", "5555-0100", "555 0100", "555-01OO", ""]:
...     print(repr(text), bool(re.fullmatch(r"\d{3}-\d{4}", text)))
'555-0100' True
'555-010' False
'5555-0100' False
'555 0100' False
'555-01OO' False
'' False
```

Each `False` is a check that the pattern is not too loose. (`555-01OO` has
the letter `O` where a zero should be.) If one of them said `True`, you'd fix
the pattern before using it on real data.

**When not to use a regex.** Regular expressions are powerful but hard to read,
and easy to get subtly wrong (checking emails with one is famously tricky).
Use a string method when one does the job: `"@" in email`, `line.split(",")`
and `text.replace("a", "b")` are all clearer. Reach for `re` when the text
follows a pattern, not exact words. Write a comment above each pattern saying
what it matches.

## Functions

Every task is a function in `work/python-text/solution.py`, written the way you
learned in *Your first Python functions*:

- The `def` line ends with a colon `:`, and the body is indented by 4 spaces.
- `return` gives the value back to the caller. `print()` only shows it on
  the screen: a function that prints instead of returning gives back `None`,
  and so does one that reaches its end without a `return`.
- A function can call any other function in the file. Later tasks call earlier
  ones, so you write each idea once.

## Try your function

Before you ask the course to check your work, try your function yourself. Open
the interactive prompt with your file loaded (run this from the course folder,
the same place you run `uv run course check`):

```bash
python -i work/python-text/solution.py
```

`-i` means "run the file, then stay at the `>>>` prompt", so your functions are
ready to call:

```python
>>> clean_name("  ada LOVELACE ")
'Ada Lovelace'
>>> exit()
```

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()` and run the same `python -i` command again to try
the new version. (Press the Up arrow key to bring back the last command.)

Your file has a `SAMPLE` string of messy lines at the top, ready to try your
functions on. Use `print(...)` to see a table the way a person would.

Don't leave test calls like `print(clean_name("ada"))` at the bottom of
`solution.py`. The checks load your whole file, so a stray call to a function
you haven't finished makes **every** check fail.

## Reading an error

When something goes wrong, Python shows an **error**. Read it from the
**bottom** up: the last line says what went wrong, and the lines above it say
where (the file and the line number).

```
>>> parse_line("ada, ada@example.com, 555-0100")
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
  File "/workspaces/my-course/work/python-text/solution.py", line 39, in parse_line
    parts = line.split(",").strip()
            ^^^^^^^^^^^^^^^^^^^^^
AttributeError: 'list' object has no attribute 'strip'
```

- The **last line** says what kind of problem it is (`AttributeError`) and
  what went wrong: a list has no `strip()`.
- The `File` line just above it says where: line 39 of `solution.py`, inside
  `parse_line`, and shows that line. The `^^^^` marks point at the part that
  failed. (The start of the path depends on your computer.)
- The `<stdin>` line is your own typing at the `>>>` prompt.

Here, `split(",")` gave back a list, and `.strip()` was called on the whole
list instead of on each piece.

A `SyntaxError` looks different: Python couldn't read the file at all, so no
function ran. It shows the line and a `^` where it gave up:

```
  File "/workspaces/my-course/work/python-text/solution.py", line 21
    def clean_name(raw)
                       ^
SyntaxError: expected ':'
```

Errors you're likely to meet in this module:

- `AttributeError: 'list' object has no attribute 'join'` (or `'strip'`): you
  called a string method on a list. `split()` gives back a list, so strip each
  piece, and write joins as `"sep".join(items)`.
- `IndexError: list index out of range`: you asked for a piece that isn't
  there, such as `parts[2]` when the line only split into two pieces. Check
  the separator you split at, and how many fields the line really has.
- `SyntaxError: expected ':'`: Python couldn't even read the file. Look at the
  line it names, and the one just before it, for a missing colon after `def`,
  `if`, `elif`, `else` or `for`, or a missing bracket or quote.

Errors are normal. Every programmer sees dozens a day.

## Your project

You'll build a **contact-list cleaner**. Each task adds to the same file,
`work/python-text/solution.py`, and later functions use the earlier ones. When
you're done:

```python
>>> contacts, skipped = parse_all(SAMPLE)
>>> print(format_table(contacts))
Name                 Email                                Phone
---------------------------------------------------------------
Ada Lovelace         ada@example.com           +44 20 7946 0000
Grace Hopper         grace@navy.mil                    555-0100
Katherine Johnson    katherine@nasa.gov                555-0161
>>> skipped
[4, 5]
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-text` now.)

**First, the quiz.** Answer the questions in `work/python-text/quiz.yaml`,
then check it:

```bash
uv run course check python-text
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Open `work/python-text/solution.py`. Each function
contains `raise NotImplementedError` ("not written yet"): replace that line
with your code, indented by 4 spaces. The docstring under each `def` says what
the function must do. After each task, **save** the file (Ctrl+S, or Cmd+S on a
Mac), **try** your function (see *Try your function*), then **check**:

```bash
uv run course check python-text
```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Tidy up a name

`clean_name(raw)` trims the spaces from both ends of a name and gives every
word a capital letter: `clean_name("  ada LOVELACE ")` is `"Ada Lovelace"`.

1. Find `def clean_name(raw):` and replace `raise NotImplementedError`.
2. One line is enough: `return` the name with `strip()` and `title()` chained,
   like the `"  ada LOVELACE ".strip().title()` example in *A method gives back
   a new string*.
3. Save, then try it:

   ```bash
   python -i work/python-text/solution.py
   ```

   ```python
   >>> clean_name("  ada LOVELACE ")
   'Ada Lovelace'
   >>> clean_name("\tGRACE hopper\n")
   'Grace Hopper'
   >>> exit()
   ```

4. Run `uv run course check python-text`. Task 1 gets its ✓.

### Task 2: Split a line into fields

`parse_line(line)` takes one line of the form `name, email, phone` and gives
back a **dictionary** with the keys `"name"`, `"email"` and `"phone"`:

```python
>>> parse_line("  ada LOVELACE ,ADA@Example.COM , +44 20 7946 0000 ")
{'name': 'Ada Lovelace', 'email': 'ada@example.com', 'phone': '+44 20 7946 0000'}
```

- The **name** is tidied by your `clean_name()` from Task 1.
- The **email** has its spaces trimmed and is all lower case.
- The **phone** has its spaces trimmed from both ends, and is otherwise kept
  as it is.

Steps (it's `clean_book` from *Cleaning messy input, step by step*, with
commas):

1. Split the line at `","` (not `", "`, and not `split()` with nothing in the
   brackets: see *Splitting and joining*).
2. Make the name with `clean_name(parts[0])`. Don't copy its code in here.
3. Make the email from `parts[1]`: strip it, then lower it.
4. Make the phone from `parts[2]`: strip it.
5. Return `{"name": name, "email": email, "phone": phone}`.
6. Try it on the example above, and on
   `"Grace Hopper,grace@navy.mil,555-0100"`, then check.

### Task 3: Line the contacts up in a table

This task has two functions. First, `format_row(name, email, phone)` builds
one line of the table: the **name left-aligned in 20** characters, a space,
the **email left-aligned in 25** characters, a space, and the **phone
right-aligned in 16** characters. When the values fit in their widths (they
always do in the checks), every row is 20 + 1 + 25 + 1 + 16 = 63 characters
long:

```python
>>> format_row("Grace Hopper", "grace@navy.mil", "555-0100")
'Grace Hopper         grace@navy.mil                    555-0100'
```

1. Find `def format_row(name, email, phone):`. Return one f-string with three
   `{}`, each with a format spec from *Lining things up with f-strings*:
   `<20` for the name, `<25` for the email and `>16` for the phone, with one
   space between each `{}`.
2. Try it, and count: `len(format_row("Grace Hopper", "grace@navy.mil", "555-0100"))`
   should be `63`.

Then `format_table(contacts)` takes a list of contact dictionaries (like the
ones `parse_line` makes) and gives back the whole table as **one string**: a
header row, a line of 63 dashes, then one row per contact.

```python
>>> ada = parse_line("ada lovelace, ada@example.com, +44 20 7946 0000")
>>> grace = parse_line("grace hopper, grace@navy.mil, 555-0100")
>>> print(format_table([ada, grace]))
Name                 Email                                Phone
---------------------------------------------------------------
Ada Lovelace         ada@example.com           +44 20 7946 0000
Grace Hopper         grace@navy.mil                    555-0100
```

3. Find `def format_table(contacts):`. Start a list of lines with the header
   and the dashes: `lines = [format_row("Name", "Email", "Phone"), "-" * 63]`.
   Reusing `format_row` for the header lines it up with the rows for free.
4. Loop over the contacts. For each one, append
   `format_row(contact["name"], contact["email"], contact["phone"])` to
   `lines`.
5. After the loop, return the lines joined with newlines: `"\n".join(lines)`.
   (Not `lines.join(...)`: see *Splitting and joining*.) Joining puts a
   newline **between** the lines, so there is none after the last row, which
   is what the checks expect.
6. Try it with `print(format_table(...))` as above, and with an empty list:
   `print(format_table([]))` shows just the header and the dashes. Then check.

### Task 4: Clean a whole contact list

This task has two functions too. First, `valid_email(email)` returns `True`
only when the email follows **all four** rules, and `False` otherwise:

1. It has exactly one `@`.
2. It has no spaces.
3. There is at least one character before the `@`.
4. The part **after** the `@` has a dot in it, but doesn't start or end with
   a dot.

```python
>>> valid_email("ada@example.com")
True
>>> valid_email("linus at example dot com")
False
>>> valid_email("ada.lovelace@examplecom")   # the only dot is BEFORE the @
False
```

1. Find `def valid_email(email):`. Check rules 1 and 2 first:
   `if email.count("@") != 1 or " " in email:` return `False`.
2. Now there is exactly one `@`, so `email.split("@")` gives exactly two
   pieces: the part before it and the part after it. Unpack them:
   `before, after = email.split("@")` (see *Giving back two values*).
3. Return `True` only if `before` isn't empty, `"." in after`, and `after`
   doesn't start or end with `"."` (use `startswith` and `endswith` from
   *Finding text*, combined with `and` and `not`).
4. Try it on the three examples above, then check: the `valid_email` checks
   get their ✓ even before `parse_all` is written.

Then `parse_all(text)` cleans a whole multi-line text. It gives back **two
values**: the list of contacts, and the list of line numbers it skipped.

- Number every line from 1, the way an editor does, counting blank lines too.
- **Blank lines** (empty, or only spaces) are ignored: not a contact, and not
  reported.
- A line is **skipped**, and its number reported, if it doesn't have exactly
  3 fields (2 commas) or if its email isn't valid.
- Every other line becomes a contact, made by your `parse_line()`.

```python
>>> contacts, skipped = parse_all(SAMPLE)
>>> len(contacts)
3
>>> skipped
[4, 5]
```

Line 2 of `SAMPLE` is blank, so it's ignored. Line 4 has an invalid email and
line 5 has no commas, so they're reported.

5. Find `def parse_all(text):`. Start two empty lists: `contacts = []` and
   `skipped = []`.
6. Loop over the lines with their numbers:
   `for number, line in enumerate(text.splitlines(), start=1):` (see
   *Many lines of text*).
7. Inside the loop, use `if` / `elif` / `else`:
   - `if line.strip() == "":` the line is blank: `continue` (see
     *Many lines of text*).
   - `elif line.count(",") != 2:` append `number` to `skipped`.
   - `else:` make `contact = parse_line(line)`. If
     `valid_email(contact["email"])`, append `contact` to `contacts`;
     otherwise append `number` to `skipped`.
8. After the loop, `return contacts, skipped`.
9. Try it on `SAMPLE`, then `print(format_table(contacts))` to see your whole
   cleaner at work. Check.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-text: complete the contact-list cleaner"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

### Task 5: Flag duplicate emails

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

The same person often ends up in a contact list twice. `find_duplicates(contacts)`
returns the emails that appear **more than once**, each listed **once**, sorted
A to Z. If there are none, it returns an empty list.

```python
>>> contacts, skipped = parse_all(SAMPLE + "Ada Lovelace, ada@example.com, 555-0123\n")
>>> find_duplicates(contacts)
['ada@example.com']
```

1. Find `def find_duplicates(contacts):`. Start two empty **sets**: `seen` (the
   emails you've met so far) and `duplicates`.
2. Loop over the contacts. If the contact's email is already in `seen`, add it
   to `duplicates`; otherwise add it to `seen`. A set keeps each value only
   once, so an email that appears three times is still listed once.
3. After the loop, return `sorted(duplicates)`: `sorted` gives back a list.
4. Try it, check, then commit and push:

   ```bash
   git add -A
   git commit -m "python-text: flag duplicate emails"
   git push
   ```

### Task 6: Find and remove citation markers

This task is **optional** too. It uses a regular expression (see *Regular
expressions*). An AI's answer often has **citation markers** like `[1]`, which
point at the sources it used. A marker is a `[`, then one or more digits, then
a `]`. Anything else is not a marker: `[a]`, `[]`, `[ 7 ]` and `[4x]` are not,
and neither is `(5)`.

This task has two functions. First, `find_citations(text)` gives back the
numbers in the markers, as a list of **integers**, in the order they appear. A
number that appears twice is listed twice. If there are no markers, it gives
back `[]`:

```python
>>> note = "Water boils at 100 C [1]. Ice melts at 0 C [2]. Both facts [1][12]."
>>> find_citations(note)
[1, 2, 1, 12]
```

The `100` and the `0` are not in brackets, so they are not in the answer.

1. Check that `import re` is at the top of `work/python-text/solution.py`, under
   the first lines in quotes. Add it if it's missing.
2. Find `def find_citations(text):`. The pattern is `r"\[(\d+)\]"`: `\[` is a
   real `[`, `(\d+)` is one or more digits, kept in a group, and `\]` is a real
   `]`. `re.findall(r"\[(\d+)\]", text)` gives back the digits as **strings**:
   `['1', '2', '1', '12']`.
3. Make an empty list, `numbers = []`. Loop over the strings from `findall`
   and append `int(digits)` for each one. Return `numbers`.
4. Try it with `note` and with `find_citations("")` (it should give `[]`).

Then `strip_citations(text)` gives back the text with every marker removed,
**and the spaces just before it**, so no gap is left behind. Everything else
stays exactly as it was:

```python
>>> strip_citations(note)
'Water boils at 100 C. Ice melts at 0 C. Both facts.'
```

5. Find `def strip_citations(text):`. Use `re.sub` (see *Regular expressions*).
   The pattern is the marker, with any spaces before it: `r" *\[\d+\]"`. (The
   `*` after the space means "any number of spaces, even none".)
6. Replace each match with an empty string, `""`, and `return` the result of
   `re.sub(r" *\[\d+\]", "", text)`.
7. Try it with `note`, and with a text with no markers, which should come back
   unchanged. Check, then commit and push:

   ```bash
   git add -A
   git commit -m "python-text: find and remove citation markers"
   git push
   ```

## What you built

![At a long lantern-lit bench, messy strands of beads stay coiled in a basket while an explorer lays clean new strands into a tray of rows, the first two columns pushed left and the last pushed right so every column lines up, and two strands that did not fit, one knotted and one never divided, wait in a dish, the way your cleaner turns messy contact lines into a tidy table and sets bad lines aside.](images/what-you-built.webp)

Your contact-list cleaner, bead by bead. `parse_all` went through `SAMPLE`
line by line, passing over the blank one. Every line with three fields was
split at its commas by `parse_line`, its ends trimmed, the name tidied by
`clean_name` and the email put in lower case, and became a contact: a row of
the tray. The line with no commas and the line whose email `valid_email`
turned down went into the dish, as the numbers in `skipped`. `format_row` laid
each contact into the same three widths, so the columns line up, and
`format_table` joined the rows with newlines. Through all of it, `SAMPLE`
never changed: every step gave back a new string.

**Something to think about:** you chose where to cut each line, at the commas,
because you knew a contact has three fields. Before a language model reads any
text, it cuts it into small pieces too, called tokens, without knowing which
piece is a name or an email. If the text could be anything, a poem, a line of
code, a word nobody has written before, where would you cut?
