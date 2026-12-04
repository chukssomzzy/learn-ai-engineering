# Your first Python functions

Python is the language you'll use for the rest of this course, all the way to
building AI applications. This module covers just enough to write small,
useful functions, and to check them with tests like a professional does.

## Running Python

Open a terminal in your Codespace and type `python`. You get a prompt `>>>`
where you can try things out. Type `exit()` to leave.

```python
>>> 2 + 3
5
>>> "Ada" + " " + "Lovelace"
'Ada Lovelace'
```

For anything longer than one line, write a `.py` file and run it:
`python work/python-functions/solution.py`.

## Values and types

Every value has a **type**:

| Example | Type | What it is |
|---|---|---|
| `42`, `-7` | `int` | whole numbers |
| `3.5` | `float` | numbers with a decimal point |
| `"hello"`, `'hi'` | `str` | text (a *string*). Single or double quotes both work |
| `True`, `False` | `bool` | yes / no |

`"42"` (with quotes) is a string, not a number: `"42" + "1"` is `"421"`.

Arithmetic: `+ - * /`, plus `//` (whole-number division) and `%` (the
*remainder*: `7 % 2` is `1`, because 7 = 3×2 + **1**).

## Variables

A variable is a name for a value:

```python
name = "Ada"
year = 1815
```

## Strings

```python
name = "ada lovelace"
len(name)            # 12: the number of characters
name.upper()         # 'ADA LOVELACE'
name.title()         # 'Ada Lovelace'
name.split()         # ['ada', 'lovelace']: a list of words
name[0]              # 'a': the first character (counting starts at 0)
f"Hi, {name}!"       # 'Hi, ada lovelace!': an f-string puts values inside text
```

## Functions

A **function** is a named, reusable piece of code. You give it inputs
(*parameters*) and it gives back an output (its *return value*):

```python
def add(a, b):
    return a + b

add(2, 3)   # 5
```

- `def` starts a function definition, followed by its name and parameters.
- The line ends with a colon `:`.
- The body is **indented** (4 spaces). Indentation is how Python knows which
  lines belong to the function. Getting it wrong is an error.

## Return vs print

This is the #1 beginner mix-up.

- `print(x)` **shows** `x` on the screen. The function still gives back nothing
  (`None`).
- `return x` **gives `x` back** to whoever called the function, so they can use it.

```python
def bad_double(n):
    print(n * 2)       # shows 10, but returns None

def double(n):
    return n * 2       # returns 10

double(5) + 1          # 11
bad_double(5) + 1      # error: None + 1
```

Tests (and other code) can only see what you **return**.

## Making decisions: if

```python
def describe(n):
    if n > 0:
        return "positive"
    elif n < 0:
        return "negative"
    else:
        return "zero"
```

Comparisons give a `bool`: `==` (equal; note *two* `=`), `!=`, `<`, `>`, `<=`, `>=`.

## Repeating: for loops

```python
total = 0
for number in [1, 2, 3]:
    total = total + number
# total is now 6

for letter in "hey":
    print(letter)      # h, then e, then y
```

`x in y` checks membership: `"e" in "hey"` is `True`.

## Your project

```bash
uv run course start python-functions
```

Open `work/python-functions/solution.py`. It has five functions that each
`raise NotImplementedError`. Replace that line in each one with working code.
The docstring (the text in triple quotes) says what each must do.

Check as often as you like. Each function has its own checks, so you can
finish them one at a time:

```bash
uv run course check python-functions
```

Then answer the quiz, check again, commit and push.
