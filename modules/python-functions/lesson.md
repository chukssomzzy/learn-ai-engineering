# Your first Python functions

Python is the language you'll use for the rest of this course, all the way to
building AI applications. In this module you'll write six small functions and
learn to try them out yourself, the way programmers do every day.

Start the module now, so your files are ready while you read:

```bash
uv run course start python-functions
```

## Running Python

Python runs in two ways.

**1. The interactive prompt.** Type `python` in the terminal and press Enter.
You'll see `>>>`. That's Python waiting for you. Type something and press Enter
to see the result straight away:

```python
>>> 2 + 3
5
>>> "Ada" + " " + "Lovelace"
'Ada Lovelace'
```

In this lesson, a line starting with `>>>` is what **you type** (don't type the
`>>>` itself), and the line under it is what Python shows back. Type `exit()` to
leave the prompt.

This lesson has three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt.
- Blocks marked `bash` (commands like `cd`, `python`, `uv`, `git`): type them in
  the **terminal**, not at the Python prompt. If you see `>>>`, type `exit()`
  first to get back to the terminal.
- Other code blocks: Python code for a file.

You can also type file code at the
prompt too: after a line ending in `:` the prompt changes to `...`, you type the
4 spaces of indentation yourself, and you press Enter on an empty line to finish:

```python
>>> def add(a, b):
...     return a + b
...
>>> add(2, 3)
5
```

A function only exists after its `def` has been typed (or loaded from a file).
Calling `add(2, 3)` on a fresh prompt gives `NameError: name 'add' is not defined`.

**2. Running a file.** For anything longer, you write code in a `.py` file and
run it with `python <file>`.

## Comments

Anything after a `#` on a line is a **comment**: a note for humans that Python
ignores.

```python
price = 10   # in pounds
```

## Values and types

Every value has a **type**:

| Example | Type | What it is |
|---|---|---|
| `42`, `-7` | `int` | whole numbers |
| `3.5` | `float` | numbers with a decimal point |
| `"hello"`, `'hi'` | `str` | text (a *string*). Single or double quotes both work |
| `True`, `False` | `bool` | yes / no |
| `["a", "b"]` | `list` | an ordered collection of values (see *Lists* below) |
| `None` | `NoneType` | "nothing here" |

`"42"` (with quotes) is a string, not a number: `"42" + "1"` is `"421"`.

Arithmetic: `+ - * /`. `/` always gives a float (`6 / 2` is `3.0`). `//` divides
and rounds down to a whole number (`7 // 2` is `3`), and `%` gives the
*remainder* (`7 % 2` is `1`, because 7 = 3×2 + **1**).

## Variables

A variable is a name for a value. `=` means "store this value under this name":

```python
name = "Ada"
year = 1815
```

You can store a new value in a variable that already has one. This is how you
count or build things up:

```python
count = 0
count = count + 1   # count is now 1
```

## Strings

```python
>>> name = "ada lovelace"
>>> len(name)          # number of characters
12
>>> name.upper()       # all capitals
'ADA LOVELACE'
>>> "Hello".lower()    # all small letters
'hello'
>>> name.title()       # capital at the start of each word
'Ada Lovelace'
>>> name[0]            # the first character (counting starts at 0)
'a'
>>> name[0].upper()    # the first character, in capitals
'A'
>>> f"Hi, {name}!"     # an f-string puts values inside text
'Hi, ada lovelace!'
```

`.upper()`, `.lower()` and `.title()` are **methods**: actions a value can do.
You write the value, a dot, the method name and brackets.

A string method gives you back a **new** string. It never changes the original:

```python
>>> name = "ada lovelace"
>>> name.upper()
'ADA LOVELACE'
>>> name                 # unchanged!
'ada lovelace'
```

To keep the result, store it (`name = name.upper()`) or use it straight away
(`for letter in name.upper():`). A line that just says `name.upper()` on its own
does nothing useful.

Strings can be joined with `+`, so you can build one up piece by piece,
starting from the empty string `""`:

```python
result = ""
result = result + "A"
result = result + "."   # result is now "A."
```

`in` checks whether one string is inside another: `"e" in "hey"` is `True`.
Comparisons are case-sensitive, so `"E" in "hey"` is `False`. When case
shouldn't matter, compare against the lower-case version:
`text = text.lower()`, then check.

## Lists

A **list** holds several values in order, inside square brackets:

```python
>>> words = ["ada", "grace", "linus"]
>>> words[0]                   # first item
'ada'
>>> len(words)                 # how many items
3
>>> words.append("alan")       # add to the end
>>> "Ada Lovelace".split()     # .split() breaks a string into a list of words
['Ada', 'Lovelace']
```

## Functions

A **function** is a named, reusable piece of code. You give it inputs
(*parameters*) and it gives back an output (its *return value*):

```python
def add(a, b):
    return a + b
```

- `def` starts a function definition, followed by its name and parameters.
- The line ends with a colon `:`.
- The body is **indented** by 4 spaces. Indentation is how Python knows which
  lines belong to the function. Getting it wrong is an error.

**Calling** a function means running it, by writing its name with values in
brackets:

```python
>>> add(2, 3)
5
```

## Return vs print

This is the #1 beginner mix-up.

- `print(x)` **shows** `x` on the screen. The function still gives back nothing
  (`None`).
- `return x` **gives `x` back** to whoever called the function, so they can use it.

```python
def bad_double(n):
    print(n * 2)       # shows 10, but gives back None

def double(n):
    return n * 2       # gives back 10
```

```python
>>> double(5) + 1
11
>>> bad_double(5) + 1
10
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
TypeError: unsupported operand type(s) for +: 'NoneType' and 'int'
```

`bad_double` printed `10`, then gave back `None`, and Python can't add `None + 1`.

Tests (and other code) can only see what you **return**. A function that
finishes without reaching a `return` line gives back `None`.

## Making decisions: if

```python
def describe(n):
    if n > 0:
        return "positive"
    elif n < 0:          # "else if": checked only when every condition above was False
        return "negative"
    else:                # runs when nothing above was True
        return "zero"
```

Comparisons give a `bool`: `==` (equal; note *two* `=`), `!=` (not equal), `<`,
`>`, `<=`, `>=`.

You can have as many `elif` lines as you need. Python checks them **top to
bottom**, runs the first one that's `True`, and skips the rest. So when
conditions overlap, order matters:

```python
def size(n):
    if n >= 100:
        return "huge"
    elif n >= 10:        # only reached when n is under 100
        return "big"
    elif n >= 1:
        return "small"
    else:
        return "none"
```

If `n >= 1` came first, `size(500)` would return `"small"`, because 500 ≥ 1 is
`True` and Python would stop there. Put the strictest condition first.

Watch out: without the `else`, `describe(0)` would reach the end of the function
without a `return`, and give back `None`.

A comparison is already `True` or `False`, so you can return it directly:

```python
def is_adult(age):
    return age >= 18
```

## Repeating: for loops

A `for` loop runs its indented lines once for each item:

```python
for letter in "hey":
    print(letter)      # h, then e, then y

for word in ["ada", "grace"]:
    print(word)
```

Loops and `if` work together inside a function. Here is the pattern you'll use
most: start a result, update it inside the loop, and return it **after** the loop.

```python
def count_big(numbers):
    count = 0                  # 1. start the result
    for n in numbers:          # 2. look at each item
        if n > 10:
            count = count + 1  # 3. update the result
    return count               # 4. return it AFTER the loop (not indented under for)
```

```python
>>> count_big([5, 20, 30])
2
```

## Return ends the function

`return` gives back a value **and stops the function immediately**. Any lines
after it don't run, and neither do any more rounds of a loop. So if `return` is
indented inside the loop, the function stops after the first item:

```python
def count_big_wrong(numbers):
    count = 0
    for n in numbers:
        if n > 10:
            count = count + 1
        return count           # ✗ inside the loop: stops after the first number
```

`count_big_wrong([5, 20, 30])` gives `0`, because it stopped after looking at `5`.
If your function only seems to handle the first word or letter, check where
your `return` is.

## Try your function

Before you ask the course to check your work, try your function yourself.
Open the interactive prompt with your file loaded:

```bash
python -i work/python-functions/solution.py
```

Run this from the course folder (the same place you run `uv run course check`).

`-i` means "run the file, then stay at the `>>>` prompt", so your functions are
ready to call:

```python
>>> greet("Ada")
'Hello, Ada!'
>>> exit()
```

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()` and run the same `python -i` command again to try
the new version. (Press the Up arrow key to bring back the last command.)

Don't leave test calls like `print(greet("Ada"))` at the bottom of
`solution.py`. The checks load your whole file, so a stray call to a function
you haven't finished makes **every** check fail.

## Reading an error

When something goes wrong, Python shows an **error**. Read it from the
**bottom** up:

```
  File "solution.py", line 12, in initials
    result = result + word[0].upper + "."
TypeError: can only concatenate str (not "builtin_function_or_method") to str
```

- The **last line** says what kind of problem it is and what went wrong.
- The lines above say **where**: the file and the line number.

Here, `.upper` is missing its brackets `()`, so Python got the method itself
instead of the capital letter.

Errors are normal. Every programmer sees dozens a day.

## Your project

You started the module at the top of this lesson. (If not, run
`uv run course start python-functions` now.) Your files are in
`work/python-functions/`.

1. **Answer the quiz** in `work/python-functions/quiz.yaml`, then check it:

   ```bash
   uv run course check python-functions
   ```

   The project is only graded once the quiz passes, so do this first. Wrong
   answers come with a link to the section to re-read.

2. **Write the functions** in `work/python-functions/solution.py`, one at a
   time. Each starts with `raise NotImplementedError`, Python's way of saying
   "not written yet": replace that line with your code. The text in triple
   quotes under each `def` (a *docstring*) says what the function must do.

3. After each function, **try it** (see *Try your function*), then **check**:

   ```bash
   uv run course check python-functions
   ```

   Each function has its own check, so you'll see them turn green one by one.

4. The last one, `grade`, has no `def` line yet. You write the whole function
   yourself, at the bottom of the file, with `def` at the very left edge (not
   indented).

5. When every check passes, commit and push:

   ```bash
   git add -A
   git commit -m "python-functions: complete the project"
   git push
   ```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.
