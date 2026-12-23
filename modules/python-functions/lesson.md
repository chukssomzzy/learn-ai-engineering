# Your first Python functions

Python is the language you'll use for the rest of this course, all the way to
building AI applications. In this module you'll build a small report-card
toolkit, one function at a time, and learn to try each function yourself, the
way programmers do every day.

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

This lesson has three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (without the `>>>`
  itself). The line under each is what Python shows back. Type `exit()` to
  leave the prompt.
- Blocks marked `bash` (commands like `cd`, `python`, `uv`, `git`): type them in
  the **terminal**, not at the Python prompt. If you see `>>>`, type `exit()`
  first to get back to the terminal.
- Other code blocks: Python code for a file.

You can type file code at the prompt too. After a line ending in `:`, the
prompt changes to `...`. Type the 4 spaces of indentation yourself, and press
Enter on an empty line to finish:

```python
>>> def add(a, b):
...     return a + b
...
>>> add(2, 3)
5
```

A function only exists after its `def` has been typed (or loaded from a file).
Calling `add(2, 3)` on a fresh prompt gives `NameError: name 'add' is not defined`.

**2. Running a file.** For anything longer, write the code in a `.py` file and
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

An f-string is a string with an `f` right before the opening quote. Each `{...}`
inside it is replaced by its value. You can use as many as you like, and
numbers work too:

```python
>>> year = 1815
>>> f"{name} was born in {year}."
'ada lovelace was born in 1815.'
```

Without the `f`, the braces stay as plain text: `"Hi, {name}!"` is just
`'Hi, {name}!'`.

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
(*parameters*) and it gives back an output (its *return value*). Think of it as
a little machine: things go in, it does its work, and one finished thing comes
back out.

![A tiny explorer in a coral cloak drops an amber pebble and a teal pebble into the hopper of a glowing brass machine, and one wrapped parcel slides out of its chute: a function takes its inputs in and gives one finished value back.](images/a-function-call.webp)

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

The values `2` and `3` go into the function as its parameters `a` and `b`, the
body runs, and `return a + b` gives `5` back to the line that called it. The
names `a` and `b` only exist inside the function, while it runs.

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

![Two brass machines stand side by side: the left one hands a glowing parcel into an explorer's arms, while the right one blows the same parcel into the air as a fading picture of light, leaving its explorer empty-handed, the way return gives a value back and print only shows it.](images/return-vs-print.webp)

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

Watch out: without the `else`, `describe(0)` would reach the end of the function
without a `return`, and give back `None`.

Comparisons give a `bool`: `==` (equal; note *two* `=`), `!=` (not equal), `<`,
`>`, `<=`, `>=`.

To combine conditions, use `and` (both must be `True`), `or` (at least one must
be `True`) and `not` (flips `True` and `False`):

```python
def is_teen(age):
    return age >= 13 and age <= 19

def needs_help(name, score):
    if name == "" or score < 0:
        return "check this entry"
    return "ok"
```

For example, `not (score >= 70)` is `True` for a fail. Watch out: each side
of `or` must be a whole comparison. `score == 80 or 90` does **not**
mean "80 or 90": the `90` on its own always counts as `True`, so the
condition is met for every score. Write `score == 80 or score == 90`.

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

`elif` is what makes Python stop. Separate `if` lines are each checked, one
after another, so if they store a value instead of returning it, a later one
overwrites an earlier one:

```python
def size_wrong(n):
    label = "none"
    if n >= 100:
        label = "huge"
    if n >= 10:          # ✗ also True for 500, so "huge" is replaced
        label = "big"
    return label
```

`size_wrong(500)` gives `"big"`. Use `if` for the first condition and `elif`
for every one after it.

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

Step 1 goes **before** the loop, lined up with `for`, so it runs once. If
`count = 0` were indented inside the loop, the count would go back to `0` for
every number, and only the last number could ever be counted.

The same pattern can **remember the best item so far**. Start with the first
item, and whenever you see a better one, store it instead:

```python
def lowest(numbers):
    smallest = numbers[0]      # 1. start with the first item
    for n in numbers:          # 2. look at each item
        if n < smallest:       # 3. smaller than the smallest so far?
            smallest = n       #    then remember it instead
    return smallest            # 4. return it AFTER the loop
```

```python
>>> lowest([7, 3, 9])
3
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
your `return` is. (If it only seems to handle the **last** one, the start
value, like `count = 0`, is probably inside the loop instead: see *Repeating:
for loops*.)

## Functions that use other functions

Once a function exists, any other function in the same file can call it, just
like you call `len()` or `print()`. A call can even go inside the `{}` of an
f-string:

```python
def double(n):
    return n * 2

def double_message(n):
    return f"{n} doubled is {double(n)}"
```

```python
>>> double_message(4)
'4 doubled is 8'
```

`double_message` doesn't repeat the `n * 2` work: it asks `double` for the
answer. Reusing a function like this means you write each idea once, and if you
fix a bug in `double`, `double_message` gets the fix for free.

## Try your function

Before you ask the course to check your work, try your function yourself.
From the course folder (the same place you run `uv run course check`), open
the interactive prompt with your file loaded:

```bash
python -i work/python-functions/solution.py
```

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

You'll build a small **report-card toolkit**: functions a teacher could use to
write report cards. Each task adds one function to the same file,
`work/python-functions/solution.py`, and later functions use the earlier ones.
When you're done:

```python
>>> report_line("Ada Lovelace", 95)
'A.L. scored 95: A'
>>> count_passes([95, 40, 72])
2
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-functions` now.)

**First, the quiz.** Answer the questions in `work/python-functions/quiz.yaml`,
then check it:

```bash
uv run course check python-functions
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Open `work/python-functions/solution.py`. Most
functions are already started for you and contain `raise NotImplementedError`,
Python's way of saying "not written yet". Replace that line with your code,
indented by 4 spaces. The text in triple quotes under each `def` (a
*docstring*) says what the function must do. After each task, **save** the file
(Ctrl+S, or Cmd+S on a Mac; a dot on the file's tab means it isn't saved yet),
**try** your function (see *Try your function*), then **check**:

```bash
uv run course check python-functions
```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Greet a student

The report card opens by greeting the student. `greet("Ada")` must return
`"Hello, Ada!"`.

1. In `solution.py`, find `def greet(name):`.
2. Replace `raise NotImplementedError` with one line: `return` followed by an
   f-string. It's almost the `f"Hi, {name}!"` example in *Strings*, with
   `Hello` instead of `Hi`.
3. Save the file, then try it:

   ```bash
   python -i work/python-functions/solution.py
   ```

   ```python
   >>> greet("Ada")
   'Hello, Ada!'
   >>> exit()
   ```

4. Run `uv run course check python-functions`. Task 1 gets its ✓.

### Task 2: Turn a score into a grade

`grade(score)` turns a test score into a letter: **90 or more is `"A"`, 80 or
more is `"B"`, 70 or more is `"C"`, and anything lower is `"F"`.**

1. Find `def grade(score):` and replace `raise NotImplementedError`.
2. Use `if` / `elif` / `else`, like `size()` in *Making decisions: if*. Start
   with the highest grade (`if score >= 90:`), then the next one down, and end
   with `else:` returning `"F"`.
3. Try it (restart `python -i` so it loads your new code): `grade(95)` should
   give `'A'`, `grade(80)` should give `'B'`, `grade(42)` should give `'F'`.
4. Check.

### Task 3: Build a student's initials

`initials(full_name)` gives a name's initials, in capitals, each followed by a
dot: `initials("Ada Lovelace")` is `"A.L."`, and
`initials("grace brewster hopper")` is `"G.B.H."`. It must work for any number
of words.

1. Find `def initials(full_name):` and replace `raise NotImplementedError`.
2. Split the name into a list of words with `full_name.split()`.
3. Start with an empty result, `result = ""`.
4. Loop over the words. For each word, add its first letter in capitals
   (`word[0].upper()`) and a dot to `result`.
5. After the loop (not inside it), return `result`.
6. Try `initials("Ada Lovelace")` and `initials("martin luther king jr")`, then
   check.

### Task 4: Write a report line

Now put your functions together. `report_line(full_name, score)` returns one
line of the report card:

```python
>>> report_line("Ada Lovelace", 95)
'A.L. scored 95: A'
>>> report_line("grace brewster hopper", 72)
'G.B.H. scored 72: C'
```

1. Find `def report_line(full_name, score):` and replace
   `raise NotImplementedError`.
2. Return an f-string with three `{}`: `initials(full_name)`, then `score`,
   then `grade(score)`. Call your functions from Tasks 2 and 3, like
   `double_message` calls `double` in *Functions that use other functions*.
   Don't copy their code in here.
3. Match the format exactly: the initials, a space, `scored`, a space, the
   score, a colon, a space, the grade.
4. Try it, then check.

### Task 5: Count the passes

`count_passes(scores)` takes a list of scores and returns how many are
**passes**. A pass is a score of **70 or more** (any score `grade()` doesn't
turn into an `"F"`).

```python
>>> count_passes([95, 40, 72])
2
>>> count_passes([])
0
```

This one has no `def` line yet: you write the whole function yourself.

1. In `solution.py`, find the comment block that starts with
   `# Task 5: count_passes(scores)`.
2. On a new line right after its last line (`#   count_passes([]) -> 0`), at
   the very left edge (not indented), write `def count_passes(scores):`.
3. Indented by 4 spaces under it, follow the counting pattern from `count_big`
   in *Repeating: for loops*: start a count at `0`, loop over the scores, add 1
   for each score that is 70 or more, and return the count **after** the loop.
4. Try `count_passes([95, 40, 72])` and `count_passes([])`, then check.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-functions: complete the project"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

### Task 6: Find the best score

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

`best_score(scores)` returns the highest score in a list, **without** using
Python's built-in `max()` (writing the loop yourself is the practice). The list
always has at least one score.

```python
>>> best_score([70, 95, 80])
95
```

1. Find `def best_score(scores):` and replace `raise NotImplementedError`.
2. Follow `lowest()` in *Repeating: for loops*, but keep the **biggest** score
   so far instead of the smallest. Start with the first score, `scores[0]`.
3. Try it, check, then commit and push again.

## What you built

![A busy lantern-lit workshop of brass machines joined by copper pipes, where a teal machine and an amber machine each send a parcel into a larger machine that hands one finished parcel to an explorer, the way report_line asks initials and grade for their answers.](images/what-you-built.webp)

A report-card toolkit, built one function at a time. Like the machines on the
bench, each of your functions does one job: `greet`, `grade`, `initials`,
`count_passes` and, if you did it, `best_score`. `report_line` is like the big
one in the middle: `report_line("Ada Lovelace", 95)` asks `initials` for
`'A.L.'` and `grade` for `'A'`, and hands back `'A.L. scored 95: A'`. Because
it asks instead of copying their code, if you ever fix a bug in `grade`, every
report line gets the fix too.

**Something to think about:** `grade(105)` gives `"A"`, and `grade(-3)` gives
`"F"`. Neither is a real score, just a typo on its way to a report card.
Should `grade` refuse them, or should whoever calls it make sure they never
happen? And if `grade` refuses, how should it tell the caller?
