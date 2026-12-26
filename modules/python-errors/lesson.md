# Errors and exceptions

Real programs meet real mess: a file that isn't there, a settings file with a
typo in it, the text `"abc"` where a number should be. A good program doesn't
just fall over with a page of red text: it says clearly what's wrong and where.
In this module you'll learn to read Python's errors, to catch the ones you
expect, and to raise clear ones of your own. You'll build a **safe settings
loader** that turns this:

```
json.decoder.JSONDecodeError: Expecting ',' delimiter: line 3 column 3 (char 25)
```

into this:

```
SettingsError: settings.json is not valid JSON (line 3)
```

Start the module now, so your files are ready while you read:

```bash
uv run course start python-errors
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

## Errors so far

You've met plenty of errors already: `KeyError` when a key isn't in a
dictionary, `IndexError` when a list is too short, `AttributeError` when you
call a string method on a list. Each one stopped your program.

An error that stops the program is called an **exception**, and Python
**raises** it. So far you've only fixed your code so the exception didn't
happen. But some exceptions aren't your code's fault: the user typed `"abc"`,
or the file really is missing. For those, you'll learn to **catch** the
exception and decide what happens next, and to **raise** your own exceptions
with clear messages.

![A three-floor workshop tower where a brass machine on the bottom floor meets a lumpy wrong pebble, stops and rings its bell, and a glass tube with a lamp lit at each floor runs up to a net on the top floor, where an explorer lifts out the one glowing capsule with a note inside: an exception stops the work and travels up until something catches it, and the traceback shows the path it took.](images/an-error-travels-up.webp)

## Reading an error

Here's a small program, `prices.py`, that adds up some prices:

```python
def parse_price(text):
    return float(text)


def total(lines):
    result = 0
    for line in lines:
        result = result + parse_price(line)
    return result


print(total(["2.50", "1.20", "free"]))
```

`"free"` isn't a number, so it crashes:

```
Traceback (most recent call last):
  File "/workspaces/my-course/prices.py", line 12, in <module>
    print(total(["2.50", "1.20", "free"]))
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/workspaces/my-course/prices.py", line 8, in total
    result = result + parse_price(line)
                      ^^^^^^^^^^^^^^^^^
  File "/workspaces/my-course/prices.py", line 2, in parse_price
    return float(text)
           ^^^^^^^^^^^
ValueError: could not convert string to float: 'free'
```

This is a **traceback**. Read it from the **bottom up**:

1. The **last line** says what went wrong: the kind of error (`ValueError`),
   a colon, then the message: the text `'free'` can't become a number.
2. The `File` line just above it says **where**: line 2 of `prices.py`,
   inside `parse_price`, and shows that line. The `^^^^` marks point at the
   part that failed. (The start of the path depends on your computer.)
3. Each `File` line further up is a step further back: `parse_price` was
   called by `total` on line 8, and `total` was called on line 12. `<module>`
   means "the file itself, outside any function". "Most recent call last" at
   the top means the bottom `File` line is where it actually broke.

So you always know three things: **what** (the last line), **where** (the
`File` line above it), and **how the program got there** (the rest).

Sometimes the `File` lines nearest the bottom are in Python's own files, with
paths like `.../lib/python3.12/pathlib.py`. The problem is almost never there.
Read upwards until you reach the first line in **your** file: that's the line
to look at.

A `SyntaxError` looks different: Python couldn't read the file at all, so
nothing ran. It shows the line and a `^` where it gave up:

```
  File "/workspaces/my-course/work/python-errors/solution.py", line 21
    def parse_port(text)
                        ^
SyntaxError: expected ':'
```

Look at that line, and the one just before it, for a missing colon, bracket or
quote.

## Common exception types

The name on the last line tells you what kind of problem it is. These are the
ones you'll meet most:

| Exception | Example that raises it | What it means |
|---|---|---|
| `ValueError` | `int("12a")` | The right type of value (text), but the wrong content. |
| `TypeError` | `"5" + 3` | The wrong type of value for this operation. |
| `KeyError` | `{"a": 1}["b"]` | That key isn't in the dictionary. |
| `IndexError` | `[1, 2, 3][5]` | The list has no item at that position. |
| `FileNotFoundError` | `Path("nope.txt").read_text()` | There's no file with that name. |
| `ZeroDivisionError` | `10 / 0` | You divided by zero. |
| `json.JSONDecodeError` | `json.loads('{"a": 1 "b": 2}')` | The text isn't valid JSON. |

And here's what each one says:

```
ValueError: invalid literal for int() with base 10: '12a'
TypeError: can only concatenate str (not "int") to str
KeyError: 'b'
IndexError: list index out of range
FileNotFoundError: [Errno 2] No such file or directory: 'nope.txt'
ZeroDivisionError: division by zero
json.decoder.JSONDecodeError: Expecting ',' delimiter: line 1 column 9 (char 8)
```

`JSONDecodeError` belongs to the `json` module, so its full name is
`json.JSONDecodeError` (the traceback shows the longer
`json.decoder.JSONDecodeError`, which is the same thing).

Exceptions come in **families**. A `JSONDecodeError` is a kind of
`ValueError` (bad content again: the text isn't JSON), and a
`FileNotFoundError` is a kind of `OSError` (a problem talking to the
computer's files). And every one of them is a kind of `Exception`.

## Catching an error: try and except

`try` and `except` let you say "try this, and if that error happens, do this
instead":

```python
>>> text = "12a"
>>> try:
...     age = int(text)
...     print("got", age)
... except ValueError:
...     print("that's not a number")
...
that's not a number
```

Here's how it runs:

- Python runs the lines in the `try` block, one by one.
- If a line raises a `ValueError`, the **rest of the `try` block is skipped**
  (`print("got", age)` never ran) and the `except ValueError:` block runs
  instead. Then the program carries on after the whole `try` / `except`, as if
  nothing had happened.
- If nothing goes wrong, the `except` block is skipped.
- If a **different** error happens, say a `TypeError`, this `except` doesn't
  match it, so it crashes the program as usual.

Only the lines **inside** `try` are protected. An error on a line before or
after it isn't caught. Keep the `try` block small: just the line that might
fail, so you know exactly which error you're catching.

You can have several `except` blocks, one per kind of error. Python uses the
first one that matches:

```python
try:
    text = path.read_text()
    data = json.loads(text)
except FileNotFoundError:
    print("there's no such file")
except json.JSONDecodeError:
    print("the file isn't valid JSON")
```

## The error object: as err

An error is an object with information in it. To use it, give it a name with
`as`:

```python
>>> import json
>>> try:
...     json.loads('{"a": 1 "b": 2}')
... except json.JSONDecodeError as err:
...     print("message:", err)
...     print("line:", err.lineno)
...
message: Expecting ',' delimiter: line 1 column 9 (char 8)
line: 1
```

`err` is the error that was raised. `str(err)`, or just printing it, gives its
message. A `JSONDecodeError` also knows which line of the text it broke on:
`err.lineno`. The name `err` is a habit, not a rule (`e` and `exc` are common
too), and it only exists inside that `except` block.

## Catch only the errors you expect

You might be tempted to catch **everything**, with a bare `except:` (no error
named) or with `except Exception:`. Don't. Look what it does to this function,
which has a typo: `txt` instead of `text`.

```python
def parse_age(text):
    try:
        return int(txt)
    except:
        return 0
```

```python
>>> parse_age("42")
0
```

`42` is a perfectly good age, but the answer is `0`, and nothing says why. The
typo raised a `NameError`, and the bare `except:` caught it and hid it. Name
the error you expect instead, and the bug shows itself straight away:

```python
def parse_age(text):
    try:
        return int(txt)
    except ValueError:
        return 0
```

```
>>> parse_age("42")
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
  File "/workspaces/my-course/ages.py", line 3, in parse_age
    return int(txt)
               ^^^
NameError: name 'txt' is not defined. Did you mean: 'text'?
```

The rule: **catch only the errors you expect, and know what to do about.**
`int(text)` failing on `"abc"` is expected: users type things. But
`int(None)` raises a `TypeError`, and that means a **bug**: some code passed
`None` where it should have passed text. A bug should crash, loudly, so the
programmer sees it and fixes it. Catching it hides it.

To catch two kinds of error in one place, put them in brackets:
`except (FileNotFoundError, PermissionError):`. Only do it when both really are
expected.

## else and finally

A `try` can have two more blocks. You won't need them for the project, but
you'll see them in other people's code:

```python
>>> try:
...     number = int("42")
... except ValueError:
...     print("not a number")
... else:
...     print("it worked:", number)
... finally:
...     print("done")
...
it worked: 42
done
```

- `else:` runs only if the `try` block raised **no** error.
- `finally:` runs **always**: error or not, even if the error isn't caught. It's
  for tidying up, like closing something you opened.

With `int("abc")` instead, you'd see `not a number` and then `done`.

## Raising an error

When **your** function can't do its job, it should raise an error too. Write
`raise`, then an error with a message in the brackets:

```python
def parse_age(text):
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"age must be a number, got '{text}'")
```

```
>>> parse_age("42")
42
>>> parse_age("ten")
Traceback (most recent call last):
  File "/workspaces/my-course/ages.py", line 3, in parse_age
    return int(text)
           ^^^^^^^^^
ValueError: invalid literal for int() with base 10: 'ten'

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
  File "/workspaces/my-course/ages.py", line 5, in parse_age
    raise ValueError(f"age must be a number, got '{text}'")
ValueError: age must be a number, got 'ten'
```

Python shows both errors: the original one from `int()`, then yours. Read
the bottom one first: `age must be a number, got 'ten'` says what was wrong
**and** what the value was. The quotes around `'ten'` show exactly where the
text starts and ends, so stray spaces, or an empty text (`''`), are easy to
spot.

Why raise, and not print a message or return `None`?

- `print("bad age")` only shows text on the screen. The code that called your
  function never finds out, carries on with `None`, and crashes later in a
  confusing place, or worse, quietly saves the wrong thing.
- `return None` (or `return -1`, or `return "error"`) looks like any other
  value. Every caller has to remember to check for it, and someone won't.
- `raise` **stops** the function, and the caller can't miss it: either it
  catches the error on purpose, or the program stops with your clear message.

Pick the type that fits: `ValueError` for a value of the right type with the
wrong content, `TypeError` for a value of the wrong type.

You've been looking at one `raise` since your first Python module: the
starter files say `raise NotImplementedError` in every function you haven't
written yet. That error means "not written yet", and you replace it with your
code. The raises you write in this module are different: they're part of your
finished code, and they report bad input.

## Your own kind of error

You can make your own kind of error. It takes two lines:

```python
class ScoresError(Exception):
    """A problem with the high-scores file."""
```

`class` makes a new kind of thing (you'll learn much more about classes in a
later module). `(Exception)` in the brackets says "this is a kind of
`Exception`": that's what lets Python raise it and catch it. A class needs a
body, and a docstring is enough. (`pass`, which means "nothing here", works
too.) By habit, error names end in `Error`.

Raise and catch it like any other error:

```python
raise ScoresError("the scores file is empty")
```

```python
try:
    scores = load_scores(path)
except ScoresError as err:
    print("Couldn't load the scores:", err)
```

Why your own? Because code that uses your function can now catch **every**
problem with the scores file (a missing file, broken JSON, a bad value) with
one `except ScoresError:`, without also catching unrelated errors (like a bug
raising `ValueError` somewhere else).

## Keeping the original error: from err

Often your error is **caused by** another one: the scores file can't be loaded
**because** it doesn't exist. Raise yours `from` the original, and the
traceback keeps both:

```python
import json
from pathlib import Path


class ScoresError(Exception):
    """A problem with the high-scores file."""


def load_scores(path):
    try:
        text = path.read_text()
    except FileNotFoundError as err:
        raise ScoresError(f"can't find the scores file {path}") from err
    return json.loads(text)
```

```
>>> load_scores(Path("missing.json"))
Traceback (most recent call last):
  File "/workspaces/my-course/scores.py", line 11, in load_scores
    text = path.read_text()
           ^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/pathlib.py", line 1027, in read_text
    with self.open(mode='r', encoding=encoding, errors=errors) as f:
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/local/lib/python3.12/pathlib.py", line 1013, in open
    return io.open(self, mode, buffering, encoding, errors, newline)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
FileNotFoundError: [Errno 2] No such file or directory: 'missing.json'

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
  File "/workspaces/my-course/scores.py", line 13, in load_scores
    raise ScoresError(f"can't find the scores file {path}") from err
ScoresError: can't find the scores file missing.json
```

Read the bottom first: a clear `ScoresError`. Above it, "the direct cause"
links it to the `FileNotFoundError` that started it, with all its details. A
reader gets the clear message **and** the original facts. (The two `pathlib.py`
lines are Python's own file: skip them.)

Compare it with `parse_age` in *Raising an error*, which raised without `from`:
"During handling of the above exception, another exception occurred" sounds
like a second, surprise crash. `from err` says "I raised this on purpose,
because of that". Writing `from None` instead throws the original error away:
don't, in this module.

Notice the original `FileNotFoundError` isn't lost: it travels along with the
`ScoresError`, as its cause. But the error the caller gets is the
`ScoresError`, so `except FileNotFoundError:` won't catch it any more.
`load_scores` has changed it into something the caller can understand and
catch.

## Catch it or let it crash?

For every error, decide: catch it here, or let it go up to the code that
called this function? Catch it when you can do something **useful** with it:

- **Explain it better:** turn a `FileNotFoundError` into a `ScoresError` that
  says which file the program needed, and raise that.
- **Recover:** if the user typed `"abc"` as an age, ask them again.
- **Collect it:** note the problem in a list, carry on, and report every
  problem at the end.

Let it crash when you can't do anything useful with it:

- **It's a bug** (`TypeError`, `NameError`, `AttributeError`...): the fix is
  in the code, so the programmer needs to see it.
- **This function can't fix it:** `load_scores` can't make a missing file
  appear. Let the error go up to code that knows what to do: maybe the program
  starts with empty scores, maybe it asks the user for another file. That's
  the caller's choice, not `load_scores`'s.

A catch that just prints "something went wrong", or returns `None`, is the
worst of both: the error is gone, and so is everything it could have told you.

## Check first, or just try?

There are two ways to deal with a value that might be bad:

```python
def parse_age(text):          # check first
    if not text.isdigit():
        raise ValueError(f"age must be a number, got '{text}'")
    return int(text)
```

```python
def parse_age(text):          # just try
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"age must be a number, got '{text}'")
```

They look alike, but the check has to guess everything `int()` accepts, and
it guesses wrong: `" 42 "` and `"-5"` aren't all digits, but `int()` turns
them into `42` and `-5` without complaint. Files are worse: a file can exist
when you check `path.exists()` and be deleted a moment later, before you read
it. So in Python, the usual way is to **just try**, and catch the error if it
fails. People call it "easier to ask forgiveness than permission".

Check first when the check is simple, exact, and a normal case rather than a
failure. "Is this key in the dictionary?" is a good example:
`if "port" not in settings:` asks exactly the right question, and it lets you
raise your own clear message instead of a bare `KeyError: 'port'`. You'll use
both styles in the project.

## Checking a value's type: isinstance

JSON can hold text, numbers, `true`/`false`, `null` (Python's `None`), lists
and dictionaries, so a settings file can have **any** of them where you
expected a number. `isinstance(value, kind)` asks "is this value of that
type?":

```python
>>> isinstance(8080, int)
True
>>> isinstance("8080", int)      # text, even if it looks like a number
False
>>> isinstance("8080", str)
True
>>> isinstance(80.5, int)        # 80.5 is a float, not a whole number
False
>>> isinstance(None, str)
False
>>> isinstance(True, int)        # careful: Python counts True and False as whole numbers
True
```

The types you'll check: `str` (text), `int` (a whole number), `float` (a
number with a point), `bool` (`True` or `False`), `list` and `dict`. Check
the type **before** you use the value: `None < 1` crashes with a `TypeError`,
but `isinstance(None, int)` just says `False`.

Watch out for `True` and `False`. A JSON `true` becomes Python's `True`, and
`isinstance(True, int)` says `True`, because Python treats `True` as `1` and
`False` as `0`. So `isinstance(value, int)` alone lets `"port": true` through
as port 1. To accept only real whole numbers, rule out `bool` first:
`isinstance(value, bool) or not isinstance(value, int)` is `True` for
anything that isn't a proper whole number.

## Functions

Every task is a function in `work/python-errors/solution.py`, written the way
you learned in *Your first Python functions*:

- The `def` line ends with a colon `:`, and the body is indented by 4 spaces.
- `return` gives the value back to the caller. `print()` only shows it on the
  screen, and a function that reaches its end without a `return` gives back
  `None`.
- **When the function can't do its job, it raises** (see *Raising an
  error*). The checks call your functions with bad input on purpose, and
  expect the right kind of error with a clear message.
- A function can call any other function in the file. Later tasks call earlier
  ones, so you write each rule once.

## Try your function

Before you ask the course to check your work, try your function yourself. Open
the interactive prompt with your file loaded (run this from the course folder,
the same place you run `uv run course check`):

```bash
python -i work/python-errors/solution.py
```

`-i` means "run the file, then stay at the `>>>` prompt", so your functions are
ready to call:

```python
>>> parse_port("8080")
8080
>>> exit()
```

When a call **should** raise, you'll see a traceback at the prompt. That's
good: check the bottom line says what you meant it to say. The prompt keeps
going after a traceback, so you can try the next call straight away.

Your `work/python-errors/` folder has some settings files to try your functions
on. `HERE`, at the top of `solution.py`, is the folder `solution.py` is in, so
`HERE / "settings.json"` is the path to one of them:

- `settings.json`: good settings.
- `broken.json`: the comma at the end of line 2 is missing, so line 3 isn't valid JSON.
- `bad_port.json`: valid JSON, but the port is `70000`.
- `short.json`: only a name, no port.

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()` and run the same `python -i` command again to try
the new version. (Press the Up arrow key to bring back the last command.)

Don't leave test calls like `print(parse_port("80"))` at the bottom of
`solution.py`. The checks load your whole file, so a stray call to a function
you haven't finished makes **every** check fail.

## Your project

You'll build a **safe settings loader** for a small web app. Each task adds to
the same file, `work/python-errors/solution.py`, and later functions use the
earlier ones. When you're done, good settings load, and every kind of bad
settings gets a clear `SettingsError`:

```
>>> load_with_defaults(HERE / "short.json", {"port": 8000, "debug": False})
{'port': 8000, 'debug': False, 'name': 'Pet shop'}
>>> load_settings(HERE / "broken.json")
Traceback (most recent call last):
  ...
SettingsError: /workspaces/my-course/work/python-errors/broken.json is not valid JSON (line 3)
>>> validate({"name": "Pet shop", "port": "abc"})
Traceback (most recent call last):
  ...
SettingsError: port must be a number, got 'abc'
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-errors` now.)

**First, the quiz.** Answer the questions in `work/python-errors/quiz.yaml`,
then check it:

```bash
uv run course check python-errors
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Open `work/python-errors/solution.py`. Each function
contains `raise NotImplementedError` ("not written yet"): replace that line
with your code, indented by 4 spaces. The docstring under each `def` says what
the function must do. After each task, **save** the file (Ctrl+S, or Cmd+S on a
Mac), **try** your function (see *Try your function*), then **check**:

```bash
uv run course check python-errors
```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Turn text into a port number

A web app listens on a **port**, a whole number from 1 to 65535, such as
`8080`. Settings often arrive as text, so `parse_port(text)` turns text into
the number, and raises a clear `ValueError` when it can't:

```
>>> parse_port("8080")
8080
>>> parse_port(" 443 ")
443
>>> parse_port("abc")
Traceback (most recent call last):
  ...
ValueError: port must be a number, got 'abc'
```

1. Find `def parse_port(text):` and replace `raise NotImplementedError`.
2. It's `parse_age` from *Raising an error*, with a different message: in a
   `try` block, `return int(text)`. Then `except ValueError:` and, inside it,
   `raise ValueError(f"port must be a number, got '{text}'")`.
3. Catch **only** `ValueError` (see *Catch only the errors you expect*). The
   checks also call `parse_port(None)`, and that must crash with Python's own
   `TypeError`: passing `None` is a bug in the calling code.
4. Save, try the three examples above, then check. Task 1 gets its ✓.

### Task 2: Explain a missing file

`load_settings(path)` reads a JSON settings file and gives back the dictionary
in it. `path` is a `Path`. When the file doesn't exist, it raises your own
`SettingsError`, **from** the `FileNotFoundError`, with a message that names
the file:

```
>>> load_settings(HERE / "settings.json")
{'name': 'Pet shop', 'port': 8080, 'debug': False}
>>> load_settings(HERE / "missing.json")
Traceback (most recent call last):
  ...
SettingsError: can't find the settings file /workspaces/my-course/work/python-errors/missing.json
```

1. Write the `SettingsError` class where the comment
   `# Task 2: write the SettingsError class here` is, above `load_settings`,
   at the left edge of the line (see *Your own kind of error*):

   ```python
   class SettingsError(Exception):
       """A problem with a settings file."""
   ```

2. Find `def load_settings(path):`. Follow `load_scores` in *Keeping the
   original error: from err*: read the file in a `try` block,
   `text = path.read_text()`, then
   `except FileNotFoundError as err:` and, inside it,
   `raise SettingsError(f"can't find the settings file {path}") from err`.
3. After the `try` / `except`, `return json.loads(text)`.
4. Don't check `path.exists()` first: just try (see *Check first, or just
   try?*). The checks look for the `FileNotFoundError` attached to your error
   by `from err`.
5. Try both examples above, then check.

### Task 3: Explain broken JSON

A file that's there but isn't valid JSON is a different problem, and gets its
own message: the file's name, and the line where the JSON breaks.

```
>>> load_settings(HERE / "broken.json")
Traceback (most recent call last):
  ...
SettingsError: /workspaces/my-course/work/python-errors/broken.json is not valid JSON (line 3)
```

1. In `load_settings`, put `return json.loads(text)` inside a second `try`
   block.
2. Add `except json.JSONDecodeError as err:` and, inside it,
   `raise SettingsError(f"{path} is not valid JSON (line {err.lineno})") from err`.
   `err.lineno` is the line number (see *The error object: as err*).
3. Keep the two `try` blocks separate, each with its own `except`. Then a
   missing file and a broken file can't be mixed up.
4. Try `broken.json`, and check that `settings.json` still loads. Then check.

### Task 4: Reject bad values

Valid JSON can still hold bad settings. This task has two functions. First,
`check_port(value)` gives back a good port as a number, and raises
`SettingsError` for anything else. The port in a file may be a number
(`8080`) or text (`"8080"`):

```
>>> check_port(8080)
8080
>>> check_port("8080")
8080
>>> check_port("abc")       # SettingsError: port must be a number, got 'abc'
>>> check_port(80.5)        # SettingsError: port must be a whole number, got 80.5
>>> check_port(True)        # SettingsError: port must be a whole number, got True
>>> check_port(70000)       # SettingsError: port must be between 1 and 65535, got 70000
```

The last four each raise `SettingsError`, with the message shown in the comment.

1. Find `def check_port(value):`. If the value is text
   (`isinstance(value, str)`, see *Checking a value's type: isinstance*), turn
   it into a number with your `parse_port()` from Task 1, and store the result
   in `value`. Do it in a `try` block, and turn `parse_port`'s `ValueError`
   into a `SettingsError` with the same message:

   ```python
   except ValueError as err:
       raise SettingsError(str(err)) from err
   ```

2. Now `value` should be a whole number. If
   `isinstance(value, bool) or not isinstance(value, int)`, raise
   `SettingsError(f"port must be a whole number, got {value}")`. The `bool`
   part rejects `True` and `False`, which `isinstance(value, int)` alone lets
   through (see *Checking a value's type: isinstance*).
3. If `value < 1 or value > 65535`, raise
   `SettingsError(f"port must be between 1 and 65535, got {value}")`.
4. At the end, `return value`. Try every example above.

Then `validate(settings)` checks a whole settings dictionary. It gives back a
**copy** with the port as a number, or raises `SettingsError` for the first
problem it finds:

```
>>> validate({"name": "Pet shop", "port": "8080", "debug": True})
{'name': 'Pet shop', 'port': 8080, 'debug': True}
>>> validate({"name": "Pet shop"})        # SettingsError: missing setting: port
>>> validate({"name": 42, "port": 8080})  # SettingsError: name must be text, got 42
```

5. Find `def validate(settings):`. `REQUIRED`, at the top of the file, lists
   the settings every file must have. Loop over it, and for each `key` that's
   not in `settings`, raise `SettingsError(f"missing setting: {key}")`. That's
   checking first, on purpose (see *Check first, or just try?*).
6. Store the name, `name = settings["name"]`. If it isn't text
   (`not isinstance(name, str)`), raise
   `SettingsError(f"name must be text, got {name}")`.
7. Make a copy, `clean = dict(settings)`, set
   `clean["port"] = check_port(settings["port"])`, and `return clean`.
   Don't catch anything in `validate`: `check_port` already raises the right
   error, so let it go up to the caller.
8. Try `validate` on the examples, and on `load_settings(HERE / "bad_port.json")`.
   Check.

### Task 5: Fill in the defaults

`load_with_defaults(path, defaults)` puts it all together: it loads the
settings file, fills in any setting the file doesn't have from `defaults`, and
validates the result. Values in the file win over the defaults.

```
>>> load_with_defaults(HERE / "short.json", {"port": 8000, "debug": False})
{'port': 8000, 'debug': False, 'name': 'Pet shop'}
```

1. Find `def load_with_defaults(path, defaults):`. Start with a **copy** of the
   defaults: `settings = dict(defaults)`. (`settings = defaults` would only
   give the same dictionary a second name, and filling it in would change the
   caller's defaults.)
2. Load the file with your `load_settings(path)`, and copy each of its
   settings into `settings`: `for key in loaded:` then
   `settings[key] = loaded[key]`. They overwrite the defaults, so the file
   wins.
3. `return validate(settings)`. Validate **after** filling in the defaults: the
   file alone may be missing settings that the defaults provide.
4. Don't catch anything here. A missing or broken file still raises
   `SettingsError`: defaults can't fix a file that isn't there, so the caller
   should hear about it (see *Catch it or let it crash?*).
5. Try it on `short.json`, `bad_port.json` and `HERE / "missing.json"`. Check.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-errors: complete the safe settings loader"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

### Task 6: Report every problem at once

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

`validate` stops at the first problem. Fix it, run again, meet the next
problem, fix that... It's kinder to report them all at once.
`validate_all(settings)` does what `validate` does, but collects **every**
problem, and raises one `SettingsError` with their messages joined by `"; "`:

```
>>> validate_all({"name": 42, "port": 0})
Traceback (most recent call last):
  ...
SettingsError: name must be text, got 42; port must be between 1 and 65535, got 0
>>> validate_all({"name": "Pet shop", "port": "8080"})
{'name': 'Pet shop', 'port': 8080}
```

1. Find `def validate_all(settings):`. Start a list: `problems = []`. Check the
   same things as `validate`, in the same order, but **append** each message
   to `problems` instead of raising it.
2. Each missing setting from `REQUIRED`: `problems.append(f"missing setting: {key}")`.
3. If `"name"` is in `settings` and isn't text, append the same message as
   `validate`: `f"name must be text, got {settings['name']}"`.
4. If `"port"` is in `settings`, call `check_port(settings["port"])` in a
   `try` block, with `except SettingsError as err:` appending `str(err)`. This
   is catching to **collect** (see *Catch it or let it crash?*).
5. After all the checks, if `problems` isn't empty, raise
   `SettingsError("; ".join(problems))`. Otherwise `return validate(settings)`:
   there's nothing wrong, so `validate` gives back the clean copy.
6. Try both examples, and `validate_all({})`. Check, then commit and push:

   ```bash
   git add -A
   git commit -m "python-errors: report every settings problem at once"
   git push
   ```

## What you built

![The same workshop tower, now busy: good scrolls come out of a brass inspection machine as sealed parcels, while three problem stations, a crumpled scroll and an oversized stone among them, each send coral capsules with their original spark still glowing inside up tubes that join into one net, the way your loader turns every kind of bad settings into one SettingsError that keeps its cause.](images/what-you-built.webp)

A safe settings loader, built one function at a time. Good settings come out
as a clean dictionary, like the parcels on the cart: `load_with_defaults`
loads the file with `load_settings`, fills in the defaults and hands the
result to `validate`, which asks `check_port`, which asks `parse_port`. Every
kind of bad settings, whether a missing file, broken JSON or a port of
`70000`, stops the work and goes up as the same kind of capsule: a
`SettingsError` with a clear message, carrying the original error inside it.
So code that uses your loader needs just one `except SettingsError:` to catch
them all. And a bug like `parse_port(None)` still crashes loudly, because you
never caught what you didn't expect.

**Something to think about:** your loader raises and leaves the choice to
whoever called it. Soon your programs will call a language model over the
internet, where some failures are a busy server that would answer if you
asked again a second later, and others are a wrong key that will fail every
time. Which errors would you catch and try again, which would you let crash,
and how would your code tell them apart?
