# Testing with pytest

So far you've checked your code by trying it at the `>>>` prompt and running
`uv run course check`. The course's checks are **tests**: small programs that
call your functions and complain when the answer is wrong. In this module you
write your own, with **pytest**, the tool most Python projects use.

You'll go on a **bug hunt**. You get a small shop's price code, `shop.py`, and
you write the tests for it. The course then plants bugs in copies of `shop.py`
and runs your tests on each copy. A good test fails when the code is wrong, so
your tests have to catch every planted bug. One bug in your own `shop.py` is
real: your tests will find it, and you'll fix it.

Start the module now, so your files are ready while you read:

```bash
uv run course start python-testing
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (run `python` in
  the terminal to get it, and `exit()` to leave). The line under it is what
  Python shows back.
- Commands like `uv ...` or `python ...` with no `>>>` in front: type them in
  the **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Why test

Trying a function at the prompt works, but you have to remember to do it, and
to try every case, every time you change the code. A test does that for you:
you write the check once, and a single command reruns all of them in a second.

Tests also tell you **what the code should do**. When you come back to a
function in a month (or someone else does, or an AI assistant changes it), the
tests say which answers are right and shout when one stops being right.

![In a lantern-lit workshop an explorer watches a brass balance tip: on one pan sits a neatly wrapped parcel that looks perfect, on the other the plain weights she chose herself beforehand, and the lamp on top glows coral because the two do not match, the way a test compares what your code gives back with the answer you worked out and complains when they differ.](images/the-balance-tips.webp)

## assert

A test is built from `assert`: the word `assert` followed by something that
should be true. If it is true, nothing happens. If it is false, Python raises
an `AssertionError`:

```python
>>> assert 2 + 2 == 4
>>> assert 2 + 2 == 5
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
AssertionError
```

So a check reads like a sentence: `assert average([80, 90]) == 85` means
"the average of 80 and 90 should be 85".

## Functions

A test is an ordinary function, written the way you learned in *Your first
Python functions*:

- The `def` line ends with a colon `:`, and the body is indented by 4 spaces.
- A test function's name **starts with `test_`**: that's how pytest finds it.
  `def check_average():` is never run.
- A test normally takes no arguments (the exceptions come later, in
  *parametrize* and *Temporary files*) and returns nothing. It calls the
  function it tests and `assert`s on the answer.
- Every `assert` goes **inside** a test function. An `assert` at the left edge
  of the file isn't a test: it runs once, while pytest loads the file, and
  pytest never counts it.
- Every test needs **its own name**. If two functions share a name, Python
  keeps only the last one, so the first never runs. If pytest finds fewer tests
  than you wrote, look for two with the same name.

Your tests call the functions in another file. You don't change those
functions to test them: you import them, like you import from Python's own
modules.

## Your first test file

Your folder `work/python-testing/` has a practice file, `grades.py`, with two
functions to try things on while you read:

- `average(scores)` gives back the mean of a list of scores, rounded to 1
  decimal place. An empty list gives `0`.
- `letter_grade(score)` gives back `"A"` for 90 or more, `"B"` for 80 or more,
  `"C"` for 70 or more, and `"F"` below 70. A score below 0 or above 100
  raises `ValueError`.

Make a new file next to it, `work/python-testing/test_grades.py` (in the
Explorer, right-click the `python-testing` folder and choose **New File**),
with this in it:

```python
from grades import average, letter_grade


def test_average_of_two_scores():
    assert average([80, 90]) == 85


def test_average_of_an_empty_list():
    assert average([]) == 0


def test_letter_grade_a():
    assert letter_grade(95) == "A"
```

- The **file name** starts with `test_`, so pytest knows it holds tests.
- `from grades import average, letter_grade` loads the two functions from
  `grades.py`, the file next to it. Write the file's name without `.py`.
- Each test has a **name that says what it checks**. When one fails, the name
  is the first thing you read.

## Running your tests

Run every test in the folder with:

```bash
uv run pytest work/python-testing
```

Always name the folder. Plain `uv run pytest` runs the course's own tests
instead of yours.

```
============================= test session starts ==============================
platform linux -- Python 3.12.12, pytest-9.2.0, pluggy-1.7.0
rootdir: /workspaces/my-course
configfile: pyproject.toml
plugins: xdist-3.8.0
collected 3 items

work/python-testing/test_grades.py ...                                   [100%]

============================== 3 passed in 0.03s ===============================
```

- The first lines describe your setup. They differ from computer to computer.
- `collected 3 items`: pytest found 3 tests.
- Each **dot** after the file name is a test that **passed**. A failed test is
  an **`F`**, and an error while loading the file is an **`E`**.
- The last line adds them up: `3 passed`. Green is good. Red means a test
  failed: scroll up to read which one.

To run a single file, name it: `uv run pytest work/python-testing/test_grades.py`.
Add `-v` ("verbose") to see each test's name with `PASSED` or `FAILED`.

## Reading an error

Change the first test to expect the wrong answer, `== 58`, save, and run the
tests again:

```
work/python-testing/test_grades.py F..                                   [100%]

=================================== FAILURES ===================================
__________________________ test_average_of_two_scores __________________________

    def test_average_of_two_scores():
>       assert average([80, 90]) == 58
E       assert 85.0 == 58
E        +  where 85.0 = average([80, 90])

work/python-testing/test_grades.py:5: AssertionError
=========================== short test summary info ============================
FAILED work/python-testing/test_grades.py::test_average_of_two_scores - asser...
========================= 1 failed, 2 passed in 0.14s ==========================
```

- `F..`: the first test failed, the other two passed.
- Under `FAILURES`, each failed test gets a block headed by its name.
- The `>` line is the line that failed.
- The `E` lines are the important ones. `assert 85.0 == 58` shows **both
  sides**: the function gave back `85.0`, and the test expected `58`. The
  `where` line says where the `85.0` came from.
- The last line says which file and line: `test_grades.py:5`.

Now decide **which side is wrong**. Here the test is wrong (the average of 80
and 90 really is 85), so fix the test. When the function is wrong, fix the
function. The spec, what the code is *meant* to do, settles it.

Put the `85` back. Other errors you're likely to meet in this module:

- `NameError: name 'pytest' is not defined`: you used `pytest.raises` or
  `pytest.mark` without `import pytest` at the top of the file.
- `NameError: name 'shipping' is not defined`: you used a function you didn't
  import. Add it to the `from shop import ...` line.
- `ImportError: cannot import name 'price_with_taxes' from 'shop'`: the
  import line names a function that doesn't exist. Check the spelling.
- `Failed: DID NOT RAISE ValueError`: a `pytest.raises` test, where the code
  didn't raise (see *Testing that an error is raised*).
- `SyntaxError` with an `E` at the start of the line: Python couldn't read the
  test file at all, so no test ran. Look at the line it names, and the one just
  before it, for a missing colon after `def`, or a missing bracket or quote.

Errors are normal. Every programmer sees dozens a day.

## Try your function

Before you write a test, try the function at the prompt to see how it's called
(run this from the course folder):

```bash
python -i work/python-testing/grades.py
```

```python
>>> average([70, 75, 90])
78.3
>>> letter_grade(85)
'B'
>>> exit()
```

But **work out the expected answer yourself**, from the spec, before you look
at what the function gives back. If you copy whatever the function says into
your test, the test agrees with the code even when the code is wrong, and it
will never catch that bug. The test's job is to say what *should* happen.

## One behaviour per test

Each test checks **one behaviour**: one thing the code should do. Compare:

```python
def test_grades():
    assert letter_grade(95) == "A"
    assert letter_grade(85) == "B"
    assert average([]) == 0
```

```python
def test_95_is_an_a():
    assert letter_grade(95) == "A"


def test_85_is_a_b():
    assert letter_grade(85) == "B"


def test_average_of_an_empty_list():
    assert average([]) == 0
```

When the first `assert` in `test_grades` fails, the test stops there: you
don't learn whether the other two are fine. And `FAILED test_grades` doesn't
say what broke. The three small tests each report on their own, and their
names say exactly which behaviour broke.

## Choosing good test values

A test only catches a bug if a wrong function gives a **different answer**
from a right one. Say a function should double a number:

```python
def double(x):
    return x + 2      # wrong: should be x * 2
```

`assert double(2) == 4` **passes**, because 2 + 2 and 2 × 2 are both 4. The test
runs, it's green, and it proves nothing. `assert double(5) == 10` catches the
bug: `5 + 2` is 7.

So pick values where wrong code would give a different answer. Avoid special
numbers like 0, 1 and 2 for normal cases (they're good for edge cases, below),
and use more than one item in a list, with different values, so you'd notice
an item being skipped or counted twice.

## Edge cases

Bugs hide at the **edges**: the smallest, emptiest and boundary inputs, where a
loop runs zero times or a `>` should have been `>=`. For each function, test:

- **Empty input**: `average([])`. An empty list is the classic crash.
- **Zero**: a score of 0, a quantity of 0, a 0% change.
- **Boundaries**: the exact values where the answer changes. `letter_grade`
  changes at 90, so test **90 itself** (an `"A"`) and 89 (a `"B"`), not just 95.
  A function written with `score > 90` instead of `score >= 90` gives `"B"` for
  90, and only a test at exactly 90 notices.
- **Ties**: when values are equal, like two students with the same score in a
  sorted list. Does the order still come out the way the spec says?

![An explorer kneels on a broad wooden staircase and sets a pebble exactly on the front edge of one step, where her lantern finds a small coral beetle hiding in a crack, while the pebbles left in the middle of every step found nothing: bugs hide at the edges, the exact values where the answer changes, so that is where a test has to look.](images/bugs-hide-at-the-edges.webp)

The spec tells you what *should* happen at the edges. If it doesn't say, that's
a question to ask before you write the code.

## Testing that an error is raised

Sometimes the right behaviour **is** an error. `letter_grade(101)` should raise
`ValueError`, because 101 isn't a valid score. Check that with
`pytest.raises`. Add `import pytest` as the first line of `test_grades.py`,
and add the new test below your other tests:

```python
import pytest

from grades import average, letter_grade

# ... your other tests ...


def test_score_over_100_is_refused():
    with pytest.raises(ValueError):
        letter_grade(101)
```

- `import pytest` goes at the top of the file.
- `with pytest.raises(ValueError):` ends with a colon, and the call that
  should fail is **indented** under it.
- The test passes if that call raises `ValueError`. If it doesn't, the test
  fails with `Failed: DID NOT RAISE ValueError`. Try it: change `101` to
  `100` (a valid score), run, and read the failure. Then put `101` back.

Don't write `assert letter_grade(101) == ValueError`: the call raises before
the comparison happens, so the test crashes instead of checking anything.

## Many cases at once: parametrize

Testing a boundary needs several cases, and five near-identical tests are a lot
of typing. `@pytest.mark.parametrize` runs **one test with many inputs**. Add
this to `test_grades.py` too, below your other tests (it uses the
`import pytest` at the top of the file):

```python
@pytest.mark.parametrize("score, expected", [
    (95, "A"),
    (90, "A"),
    (89, "B"),
    (70, "C"),
    (69, "F"),
])
def test_letter_grade(score, expected):
    assert letter_grade(score) == expected
```

- The line starting with `@` goes **directly above** the `def`. (It's called a
  decorator: it changes how pytest runs the function under it.)
- `"score, expected"` names the test function's arguments, in a string.
- The list has one pair per case. pytest runs the test once for each pair, with
  `score` and `expected` set to that pair's values.

With `-v` you see each case as its own test, so a failure names the case. Your
other tests are listed above these lines, so your percentages may differ:

```
work/python-testing/test_grades.py::test_letter_grade[95-A] PASSED       [ 55%]
work/python-testing/test_grades.py::test_letter_grade[90-A] PASSED       [ 66%]
work/python-testing/test_grades.py::test_letter_grade[89-B] PASSED       [ 77%]
work/python-testing/test_grades.py::test_letter_grade[70-C] PASSED       [ 88%]
work/python-testing/test_grades.py::test_letter_grade[69-F] PASSED       [100%]
```

## Temporary files: the tmp_path fixture

Code that reads or writes files needs a file to test with, and a test mustn't
touch your real files. pytest has ready-made helpers called **fixtures**. Name
one as an argument of your test, and pytest passes it in for you.

`tmp_path` is a fresh, empty folder (a `Path`, as in the files module), made
just for that test:

```python
def test_reading_scores(tmp_path):
    path = tmp_path / "scores.txt"
    path.write_text("80\n90\n")
    assert path.read_text().splitlines() == ["80", "90"]
```

You won't need `tmp_path` in this module's project, but remember it for any
function that works with files.

## Your own fixtures

`tmp_path` is a fixture somebody else wrote. You can write your own: a
function that sets something up, so each test that needs it doesn't repeat the
setup. Add this to `test_grades.py`, below your other tests:

```python
@pytest.fixture
def scores():
    return [95, 90, 89, 70, 69]


def test_average_of_the_scores(scores):
    assert average(scores) == 82.6


def test_a_test_may_change_its_scores(scores):
    scores.append(0)
    assert len(scores) == 6


def test_each_test_gets_a_fresh_list(scores):
    assert len(scores) == 5
```

- **`@pytest.fixture`** goes directly above a `def`, like `parametrize`. It
  marks the function as a fixture, not a test.
- **A test asks for it by name**, in its brackets, as with `tmp_path`. pytest
  calls the fixture and hands the test whatever it **returns**.
- **Every test gets a fresh value.** pytest calls `scores()` again for each
  test that asks for it. The second test adds a `0` to its list, and the
  third test still sees five scores. A change in one test can't leak into
  another.

Run them (`-v` shows each test):

```bash
uv run pytest work/python-testing/test_grades.py -v
```

**conftest.py.** What if tests in **two files** need `scores`? Put the fixture
in a file called `conftest.py`, in the same folder as the tests. pytest reads
that file by itself: there is nothing to import, and every test file next to
it can use what's in it. Make `work/python-testing/conftest.py` with just this:

```python
import pytest


@pytest.fixture
def scores():
    return [95, 90, 89, 70, 69]
```

Then **delete** the `scores` fixture from `test_grades.py`, and run the tests
again. They pass: the three tests now find `scores` in `conftest.py`. (Keep
`import pytest` in `test_grades.py`: other tests there still use it.)

**Clean up with `yield`.** Some setups need tidying afterwards, like closing a
file. Write `yield` instead of `return`. The code **before** `yield` is the
setup, the value after it goes to the test, and the code **after** `yield` runs
when the test is over, even if the test failed. A fixture may ask for other
fixtures too, the same way a test does. Add this to `test_grades.py`:

```python
@pytest.fixture
def scores_file(tmp_path):
    path = tmp_path / "scores.txt"
    path.write_text("80\n90\n")
    f = path.open()
    yield f
    f.close()


def test_reading_the_scores_file(scores_file):
    assert scores_file.read().splitlines() == ["80", "90"]
```

Here `scores_file` asks for `tmp_path`, writes a file, opens it, and hands the
open file to the test. When the test ends, `f.close()` runs.

Use a fixture when two or more tests start with the same setup lines. Don't
use one for a single value used once: write it in the test, where you can see
it.

## Red, green, refactor

When you find a bug, don't fix it straight away. Write a test first:

1. **Red**: write a test that shows the bug. Run it, and **watch it fail**.
   A failing test proves it can catch the bug. A test you've never seen fail
   might not test anything at all.
2. **Green**: fix the code, with the smallest change that works. Run the tests
   again: the new test passes, and so do all the old ones.
3. **Refactor**: now tidy the code if it needs it (clearer names, less
   repetition). The tests tell you straight away if tidying broke something.

The test stays in the file afterwards, so that bug can never come back
unnoticed. Many programmers write the test first for new code too, not just for
bugs: it makes you decide what the code should do before you write it.

## Working with AI coding assistants

AI coding assistants write code fast, and it nearly always **looks** right:
good names, tidy layout, sensible comments. But they predict likely-looking
code; they don't check it. Ask for "the average of a list of scores" and you
may well get:

```python
def average(scores):
    return sum(scores) / len(scores)
```

It works on every example you try at the prompt, and crashes with
`ZeroDivisionError` on an empty list. Plausible is not the same as correct, and
the bugs are exactly the edge cases from this lesson.

So use them the way you'd use a quick helper whose work you check:

- **Describe the behaviour, not just the task.** Say what should happen for
  normal input and at the edges: "an empty list gives 0", "90 or more is an A,
  so 90 itself is an A", "a percent above 100 raises ValueError".
- **Check the result with tests you understand.** Write them yourself, from the
  spec, or read every line of tests the assistant writes. An assistant's tests
  often copy what its code does, bugs included, so they pass without proving
  anything.
- **When a test fails, decide from the spec which side is wrong.** Don't let
  the assistant "fix" a failing test by changing the expected value to match
  the code.
- **Save your work before the assistant edits.** Commit it, or make a branch
  for the experiment (`git switch -c try-assistant`). If the assistant changes
  more than you asked, you can go back to the commit or drop the branch.
- **Read `git diff` before you stage.** An assistant may touch files you
  never mentioned, or "tidy" code that was fine. `git diff` shows every line
  it changed. Stage only what you've read and understood.
- **Never accept code you can't explain.** If you can't say what each line
  does and why it's right, you can't tell when it's wrong. Ask the assistant to
  explain it, look it up, or write it in a simpler way you do understand.

The project below is the same job: someone else wrote `shop.py`, and your tests
decide whether to trust it.

## Your project

You'll write the tests for a small shop's price rules, in
`work/python-testing/test_shop.py`. The code they test is in
`work/python-testing/shop.py`. **Don't change `shop.py`** until Task 5 asks
you to.

**Money is in whole pence.** `1250` means 12.50. Shops count money this way so
decimals can't cause rounding surprises, and it means every expected value in
your tests is a whole number.

**The spec.** This is what `shop.py` is meant to do. Work out every expected
value in your tests from these rules, by hand:

- `price_with_tax(price)` adds 20% tax, rounded to the nearest penny.
  `price_with_tax(1000)` is `1200`.
- `apply_discount(price, percent)` takes `percent` per cent off the price,
  rounded down to a whole penny. `apply_discount(2000, 25)` is `1500`. The
  percent can be anything from 0 to 100, **both included**. Any other percent
  raises `ValueError`.
- `cart_total(items)` gives what a cart costs. `items` is a list of
  `(price, quantity)` pairs: `[(250, 4), (1000, 1)]` is 4 items at 250 and 1
  item at 1000, so the total is `2000`. An empty cart costs `0`.
- `shipping(total)` gives the shipping cost of an order worth `total`: orders
  of 5000 (50.00) **or more** ship free (`0`), smaller orders pay `499`.

You started the module at the top of this lesson. (If not, run
`uv run course start python-testing` now.)

**First, the quiz.** Answer the questions in `work/python-testing/quiz.yaml`,
then check it:

```bash
uv run course check python-testing
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Open `work/python-testing/test_shop.py`. It already
imports `pytest` and the four shop functions. Add your tests below the
`# Task 1` line, one behaviour per test. After each task, **save** the file,
**run** your tests, then **check**:

```bash
uv run pytest work/python-testing
uv run course check python-testing
```

The check runs your `test_shop.py` against a correct `shop.py`, where every
test must pass, and against copies of `shop.py` with planted bugs, where your
tests must fail. When a bug slips through, the check tells you which behaviour
your tests missed.

### Task 1: Test the price with tax

1. Below the `# Task 1` line, write a test called
   `test_price_with_tax_adds_20_percent` that asserts
   `price_with_tax(1000) == 1200`. It's the `test_average_of_two_scores`
   example from *Your first test file*, with the shop's function.
2. Save, then run your tests: `uv run pytest work/python-testing`. The line
   for `test_shop.py` shows one dot.
3. Run `uv run course check python-testing`. Task 1 gets its ✓.

### Task 2: Test the discount and the cart

Write **three** tests, one for each behaviour:

1. `apply_discount` takes the percent off the price. Choose a price and a
   percent, and work out the answer by hand. Read *Choosing good test values*
   first: some percents can't tell a right answer from a wrong one.
2. `cart_total` multiplies each price by its quantity. Use a quantity bigger
   than 1.
3. `cart_total` adds up every item in the cart. Use two or more items with
   different prices.

Give each test its own name (see *Functions*): if two tests share a name, only
the last one runs, and pytest shows one dot fewer than you expect.

Run your tests: all green. Then check. If a planted bug slips through, the
check says which behaviour your tests missed: add or change a test, and check
again.

### Task 3: Test the edge cases

Three more tests, one per edge (see *Edge cases*):

1. An empty cart costs 0.
2. A 0% discount is allowed, and changes nothing.
3. A 100% discount is allowed, and makes the item free.

Run, then check.

### Task 4: Check that bad discounts raise an error

The spec says any percent outside 0 to 100 raises `ValueError`. Write two
tests with `pytest.raises` (see *Testing that an error is raised*):

1. A discount **over** 100% raises `ValueError`.
2. A **negative** discount raises `ValueError`.

Run, then check.

### Task 5: Find and fix the real bug

The `shop.py` you were given has one real bug, in `shipping()`. Find it with a
test, then fix it: red, green (see *Red, green, refactor*).

1. **Red.** Write three tests for `shipping`, one behaviour each: an order
   under 5000, an order over 5000, and an order of **exactly** 5000 (an edge).
   Work out each expected value from the spec, not from what `shipping` gives
   back.
2. Run your tests. One fails. Read its `E` lines (see *Reading an error*):
   which side is wrong, the test or `shop.py`? Check against the spec. (If
   pytest shows fewer dots than the tests you wrote, two of them probably
   share a name.)
3. **Green.** Fix `shipping()` in `shop.py`, with the smallest change that
   makes the code follow the spec. Don't change the test to match the code.
4. Run your tests again: every one passes. Then check. Task 5 checks that your
   tests fail on the `shop.py` you were given, that your fixed `shop.py`
   follows the spec, and that your tests all pass on it.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-testing: test the shop and fix the shipping bug"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

### Task 6: Test many prices at once

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Write one parametrized test for `price_with_tax` (see *Many cases at once:
parametrize*) with **at least 3** `(price, expected)` pairs.

1. Put `@pytest.mark.parametrize("price, expected", [...])` directly above a
   `def test_...(price, expected):` that asserts
   `price_with_tax(price) == expected`.
2. Include a price whose tax **isn't a whole number of pence**, so the rounding
   matters. Try 999: 20% of 999 is 199.8. Work out what "rounded to the
   nearest penny" gives.
3. Run with `-v` to see each case, then check, commit and push:

   ```bash
   git add -A
   git commit -m "python-testing: test many prices at once"
   git push
   ```

## What you built

![A long workshop bench holds a row of small brass balances weighing different things made in the workshop, a parcel, a bottle, a coil of wire, a wooden box, every beam level and every lamp a calm teal, while an explorer sets a glass dome over one caught coral beetle and another brings the next parcel to be weighed, the way your tests each check one behaviour of the shop, caught its one real bug, and stay to check every change after it.](images/what-you-built.webp)

The tests for a small shop, one behaviour each. Every test in `test_shop.py`
is one balance on the bench: on one side what `shop.py` gives back, on the
other the answer you worked out by hand from the spec. Between them they weigh
`price_with_tax`, `apply_discount`, `cart_total` and `shipping`, at ordinary
values and at their edges, and check that a bad discount is refused. They
tipped on every copy of `shop.py` the course planted a bug in, and one of your
shipping tests tipped on the `shop.py` you were given: that was the real bug,
the beetle under the glass. You fixed the code, not the test. The balances
stay on the bench, so the next change to `shop.py`, yours, a teammate's or an
AI assistant's, gets weighed again with one command.

**Something to think about:** every expected value in your tests is one exact
number: `price_with_tax(1000)` is `1200` and nothing else, so `==` can check
it. Later in this course the code you test will be a language model, which can
answer the same question in different words each time, and several of those
answers are fine. What would you put on the other side of the `==`? And how
would you know your test still fails when the model's answer is wrong?
