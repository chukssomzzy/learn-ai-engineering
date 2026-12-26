# Lists and loops in depth

In *Your first Python functions* you met lists: `["ada", "grace"]`, `len()`,
`.append()`, `.split()` and a `for` loop over the items. Real programs spend a
lot of their time working through lists, so this module goes deeper: picking
out one item or a piece of a list, the methods lists come with, shortcuts like
`sum()` and list comprehensions, lists inside lists, and the one list surprise
that catches everybody (a function that changes a list it was given).

You'll use all of it to build **gradebook stats**: a class average, who scored
above it, the class ranked from top to bottom, and a numbered top three.

Start the module now, so your files are ready while you read:

```bash
uv run course start python-lists
```

## Reading this lesson

The code blocks work the same way as in the last module:

- Lines starting with `>>>` (or `...` for a continued line): type them at the
  Python prompt, without the `>>>` itself. Open the prompt by typing `python` in
  the terminal; leave it with `exit()`. The line under each one is what Python
  shows back.
- Commands starting with `uv`, `python` or `git`: type them in the
  **terminal**, not at the `>>>` prompt.
- Everything else: Python code for a file.

Try the examples as you read. Typing them yourself is how they stick.

## Indexing: one item at a time

![A little brass engine pulls a row of wagons through a lantern-lit workshop, each wagon carrying one item in its own place and two of them carrying the same teal crystal, while an explorer couples a new wagon onto the back: a list keeps its items in order, lets them repeat, and grows at the end.](images/a-train-of-wagons.webp)

Every item in a list has a position, called its **index**. Counting starts at
0, so the first item is at index 0:

```python
>>> temps = [18, 23, 21, 15, 25]
>>> temps[0]          # the first item
18
>>> temps[2]          # the third item
21
```

A **negative** index counts from the end: `-1` is the last item, `-2` the one
before it.

```python
>>> temps[-1]
25
>>> temps[-2]
15
```

The last index is always one less than the length: `temps` has 5 items, so
its last index is 4. Asking for a position that doesn't exist is an error:

```python
>>> temps[5]
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
IndexError: list index out of range
```

## Slicing: a piece of a list

`list[start:stop]` gives you a **new list** with the items from position
`start` up to, **but not including**, position `stop`:

```python
>>> temps = [18, 23, 21, 15, 25]
>>> temps[1:3]        # positions 1 and 2, not 3
[23, 21]
```

Leave out `start` to begin at the front, or leave out `stop` to go to the end:

```python
>>> temps[:3]         # the first 3 items
[18, 23, 21]
>>> temps[3:]         # everything from position 3 on
[15, 25]
>>> temps[-2:]        # the last 2 items
[15, 25]
```

The one to remember: **`[:n]` gives the first `n` items**. Not `[:n-1]` (one
too few) and not `[1:n]` (that skips the first item, which is at position 0).

A slice never crashes for going too far. It just stops at the end of the list:

```python
>>> temps[:10]
[18, 23, 21, 15, 25]
>>> temps[:0]
[]
```

`temps[:]`, with no start and no stop, is a copy of the whole list. You'll see
why a copy is useful in *Changing a list changes it everywhere*.

Slicing works on strings too: `"Lovelace"[:4]` is `'Love'`.

## Counting with range

`range()` produces a run of whole numbers, which is handy in loops. Wrap it in
`list()` to see the numbers:

```python
>>> list(range(4))        # 4 numbers, starting at 0
[0, 1, 2, 3]
>>> list(range(1, 4))     # from 1, up to but not including 4
[1, 2, 3]
```

It follows the same rule as slicing: the stop number is never included.

`range(len(...))` gives every index of a list, so you can loop over the
positions instead of the items:

```python
>>> days = ["Mon", "Tue", "Wed"]
>>> for i in range(len(days)):
...     print(i, days[i])
...
0 Mon
1 Tue
2 Wed
```

(`print` with several values, separated by commas, shows them with a space
between.)

## Building a list in a loop

Last module you built up a count and a string in a loop. A list works the same
way: start with an empty list `[]` **before** the loop, `.append()` to it
**inside** the loop, and return it **after** the loop.

```python
def warm(temps):
    result = []                  # 1. start: before the loop, so it runs once
    for t in temps:
        if t >= 20:
            result.append(t)     # 2. add to it: inside the loop
    return result                # 3. return: after the loop, lined up with for
```

```python
>>> warm([18, 23, 21, 15, 25])
[23, 21, 25]
```

When this pattern goes wrong, what comes back tells you which line is out of
place:

- **Only the first item (or nothing at all)?** `return result` is indented
  inside the loop. `return` stops the function straight away, so the loop never
  gets past its first round.
- **Only the last item?** `result = []` is indented inside the loop, so the
  list is emptied at the start of every round and only what the last round
  added survives.

Both lines belong outside the loop, lined up with `for`: the start before it,
the `return` after it.

`.append()` changes the list itself, so write it on a line of its own:
`result.append(t)`. Writing `result = result.append(t)` throws your list away
(see *Changing a list changes it everywhere*).

## List methods

Lists come with methods that change the list in place:

```python
>>> queue = ["Ada", "Bo"]
>>> queue.append("Cy")       # add to the end
>>> queue
['Ada', 'Bo', 'Cy']
>>> queue.insert(0, "Di")    # add at a position (0 is the front)
>>> queue
['Di', 'Ada', 'Bo', 'Cy']
>>> queue.remove("Bo")       # remove the first item equal to "Bo"
>>> queue
['Di', 'Ada', 'Cy']
>>> queue.pop()              # remove the last item, and give it back
'Cy'
>>> queue.pop(0)             # remove the item at position 0, and give it back
'Di'
>>> queue
['Ada']
>>> queue.reverse()          # flip the order (with one item, nothing to see)
```

Two methods answer questions without changing anything:

```python
>>> marks = [70, 85, 70, 90]
>>> marks.index(85)          # the position of the first 85
1
>>> marks.count(70)          # how many 70s there are
2
```

`.remove()` and `.index()` need the item to be in the list. Ask for one that
isn't, and Python stops with a `ValueError`:

```python
>>> names = ["Ada", "Bo"]
>>> names.remove("Zed")
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
ValueError: list.remove(x): x not in list
>>> names.index("Zed")
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
ValueError: 'Zed' is not in list
```

To ask first, use `in` (or `not in`), which works on lists just as it does on
strings. It gives back `True` or `False` and changes nothing:

```python
>>> queue = ["Ada", "Bo"]
>>> "Bo" in queue
True
>>> "Zed" not in queue
True
>>> if "Zed" in queue:
...     queue.remove("Zed")      # only runs when "Zed" is there
...
```

`.index()` finds the **first** match only. In `[70, 85, 70, 90]`,
`marks.index(70)` is always `0`, even when you mean the second 70.

### sort() vs sorted()

There are two ways to sort, and the difference matters:

- `marks.sort()` sorts **the list itself**, and gives back `None`.
- `sorted(marks)` leaves `marks` alone, and gives back a **new**, sorted list.

```python
>>> marks = [70, 85, 60]
>>> sorted(marks)
[60, 70, 85]
>>> marks                    # unchanged
[70, 85, 60]
>>> marks.sort()             # shows nothing: it gives back None
>>> marks                    # changed
[60, 70, 85]
```

Both sort smallest first. Add `reverse=True` for biggest first:

```python
>>> sorted([70, 85, 60], reverse=True)
[85, 70, 60]
```

Text sorts alphabetically: `sorted(["Bo", "Ada"])` is `['Ada', 'Bo']`.

Because `.sort()` gives back `None`, **never store or return its result**:

```python
>>> result = marks.sort()
>>> print(result)
None
```

When in doubt, use `sorted()`: it can't damage the list you started from.

## Looping with positions: enumerate

`enumerate()` gives you each item **and** its position, so you don't have to
keep a counter yourself:

```python
>>> for i, day in enumerate(["Mon", "Tue", "Wed"]):
...     print(i, day)
...
0 Mon
1 Tue
2 Wed
```

`for i, day in ...` takes two values each round: the position goes in `i` and
the item goes in `day`. Positions start at 0. For a numbered list that people
read, start counting at 1 instead, with `start=1`:

```python
>>> for place, name in enumerate(["Ada", "Bo"], start=1):
...     print(f"{place}. {name}")
...
1. Ada
2. Bo
```

## Two lists side by side: zip

Sometimes two lists belong together item by item: position 0 of one goes with
position 0 of the other. These are called **parallel lists**:

```python
days = ["Mon", "Tue", "Wed"]
temps = [18, 23, 21]        # Monday was 18, Tuesday 23, Wednesday 21
```

`zip()` walks along both lists at once, giving you one item from each per
round:

```python
>>> days = ["Mon", "Tue", "Wed"]
>>> temps = [18, 23, 21]
>>> for day, temp in zip(days, temps):
...     print(day, temp)
...
Mon 18
Tue 23
Wed 21
```

`range(len(...))` does the same job with positions: `for i in range(len(days)):`,
then use `days[i]` and `temps[i]`. Use whichever reads better to you.

Here's a function that uses parallel lists. Look at what it collects: it
**checks** the temperature, but **keeps** the day:

```python
def hot_days(days, temps, limit):
    result = []
    for day, temp in zip(days, temps):
        if temp > limit:
            result.append(day)
    return result
```

```python
>>> hot_days(["Mon", "Tue", "Wed"], [18, 23, 21], 20)
['Tue', 'Wed']
```

## Adding up: sum, min and max

You already know how to add up a list with a loop:

```python
def total(numbers):
    result = 0
    for n in numbers:
        result = result + n
    return result
```

That's so common that Python has it built in. `sum()` adds up a list, and
`min()` and `max()` find its smallest and largest item:

```python
>>> temps = [18, 23, 21]
>>> sum(temps)
62
>>> min(temps)
18
>>> max(temps)
23
```

An average (a *mean*) is the total divided by how many items there are:

```python
>>> sum(temps) / len(temps)
20.666666666666668
```

Use `/` here, not `//`. `/` gives the exact answer, and `//` rounds down to a
whole number (`62 // 3` is `20`), which is wrong for an average. Don't round
the answer either: give back exactly what `/` gives.

An empty list needs care: `len([])` is 0, and dividing by 0 is an error
(`ZeroDivisionError: division by zero`). So check for an empty list first:

```python
def mean(numbers):
    if len(numbers) == 0:      # nothing to average
        return 0
    return sum(numbers) / len(numbers)
```

```python
>>> mean([18, 23, 21])
20.666666666666668
>>> mean([])
0
```

## List comprehensions

A **list comprehension** builds a new list from another one, in a single line.
These two do the same thing:

```python
doubled = []
for n in [1, 2, 3]:
    doubled.append(n * 2)
```

```python
doubled = [n * 2 for n in [1, 2, 3]]     # [2, 4, 6]
```

Read it as "`n * 2`, for each `n` in the list". Add an `if` at the end to keep
only some of the items:

```python
>>> temps = [18, 23, 21, 15, 25]
>>> [t for t in temps if t >= 20]
[23, 21, 25]
>>> [t - 10 for t in temps if t >= 20]
[13, 11, 15]
```

The first one does the whole job of `warm()` from *Building a list in a loop*.
A comprehension is a shortcut for the start, append, return pattern. When one
gets hard to read, a normal loop is just as good.

## Lists inside lists

A list can hold other lists. A common use is **pairs**, which keep two values
together:

```python
>>> readings = [["Mon", 18], ["Tue", 23], ["Wed", 21]]
>>> readings[1]              # the second pair
['Tue', 23]
>>> readings[1][0]           # item 0 of the second pair
'Tue'
>>> for pair in readings:
...     print(pair[0], "was", pair[1])
...
Mon was 18
Tue was 23
Wed was 21
```

You can build pairs from parallel lists:

```python
>>> pairs = []
>>> for day, temp in zip(["Mon", "Tue", "Wed"], [18, 23, 21]):
...     pairs.append([temp, day])
...
>>> pairs
[[18, 'Mon'], [23, 'Tue'], [21, 'Wed']]
```

**Sorting pairs.** Python compares two lists item by item: the first items
first, and only if those are equal, the second items. So a list of pairs sorts
by the **first** item of each pair. That's why the pairs above are
`[temp, day]`, with the value to sort by first:

```python
>>> sorted(pairs, reverse=True)       # hottest first
[[23, 'Tue'], [21, 'Wed'], [18, 'Mon']]
```

To get just the days back out, take item 1 of each pair, with a loop or a
comprehension:

```python
>>> [pair[1] for pair in sorted(pairs, reverse=True)]
['Tue', 'Wed', 'Mon']
```

Pairs written the other way round, `[day, temp]`, would sort by the day's name
instead.

## Changing a list changes it everywhere

When you pass a list to a function, the function gets **the same list**, not a
copy. So when the function changes it, the caller's list changes too:

```python
def drop_lowest(numbers):
    numbers.sort()        # ✗ sorts the caller's list
    numbers.pop(0)        # ✗ and removes an item from it
    return numbers
```

```python
>>> marks = [70, 50, 90]
>>> drop_lowest(marks)
[70, 90]
>>> marks                 # the caller's list has lost its 50!
[70, 90]
```

![A tiny explorer holds a ribbon tied to her little train while a brass machine's arm reaches out and lifts one of its wagons away; there is only one train, so her train loses the wagon too, the way a function that changes a list it was given changes the caller's list.](images/the-same-list.webp)

Whoever called `drop_lowest` just lost a mark from their own list. The methods
that change a list in place, `.sort()`, `.reverse()`, `.append()`,
`.insert()`, `.remove()` and `.pop()`, all do this when you use them on a list
your function was given. Work on a **new** list instead: `sorted()`, slicing
and comprehensions all make new lists, and `numbers[:]` makes a copy you can
change freely.

```python
def drop_lowest(numbers):
    in_order = sorted(numbers)    # a new list: numbers is untouched
    return in_order[1:]
```

```python
>>> marks = [70, 50, 90]
>>> drop_lowest(marks)
[70, 90]
>>> marks
[70, 50, 90]
```

(`.append()` on a list your function made itself, like `result = []`, is fine:
that list is yours.)

The methods that change a list in place give back `None` (all except `.pop()`,
which gives back the item it removed). So storing their result throws your
list away:

```python
>>> result = []
>>> result = result.append("Ada")     # ✗ append gives back None
>>> print(result)
None
>>> result.append("Bo")
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
AttributeError: 'NoneType' object has no attribute 'append'
```

Call these methods on a line of their own, `result.append("Ada")`, and keep
using the list.

Strings are different: a string method always gives back a new string (like
`.upper()` last module) and never changes the original.

## While loops

A `for` loop runs once per item. A `while` loop runs **as long as a condition
is True**, which is useful when you don't know in advance how many rounds you
need:

```python
>>> marks = [40, 30, 50, 20]
>>> total = 0
>>> i = 0
>>> while total < 100:
...     total = total + marks[i]
...     i = i + 1
...
>>> i                     # it took 3 marks to reach 100
3
```

`break` stops a loop straight away, `for` or `while`:

```python
>>> for name in ["Ada", "Bo", "Cy"]:
...     if name == "Bo":
...         print("found Bo")
...         break
...
found Bo
```

If a `while` condition never becomes False, the loop runs forever: press
Ctrl+C to stop it. You won't need `while` in this project. Most list work reads
better as a `for` loop.

## Functions

A quick recap, because every task in the project is a function:

- The `def` line starts at the very left edge; every line of the body is
  indented 4 spaces.
- `return` gives the answer back to the caller; `print` only shows it on the
  screen. A function that ends without a `return` gives back `None`.
- A function can call any other function in the same file. Later tasks call
  earlier ones, so each idea is written once:

```python
def week_report(days, temps):
    return f"Mean {mean(temps)}, hot days: {hot_days(days, temps, 20)}"
```

```python
>>> week_report(["Mon", "Tue", "Wed"], [18, 23, 22])
"Mean 21.0, hot days: ['Tue', 'Wed']"
```

When a value is needed inside a loop but doesn't change from round to round,
like an average, work it out **once**, before the loop, and store it in a
variable.

## Try your function

Try each function yourself before you ask the course to check it. From the
course folder (where you run `uv run course check`), open the Python prompt
with your file loaded:

```bash
python -i work/python-lists/solution.py
```

The top of `solution.py` has a sample class, `NAMES` and `SCORES`, ready for
you to try your functions on:

```python
>>> NAMES
['Linus', 'Ada', 'Grace', 'Cy', 'Bo']
>>> average(SCORES)
81.2
```

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()` and run the same `python -i` command again (the
Up arrow key brings it back).

Don't leave test calls like `print(average(SCORES))` at the bottom of
`solution.py`. The checks load your whole file, so a stray call to a function
you haven't finished makes **every** check fail.

## Reading an error

Read an error from the **bottom** up: the last line says what went wrong, and
the `File ... line ...` lines above it say where. These are the list errors
you're most likely to meet:

| Last line of the error | What it usually means |
|---|---|
| `IndexError: list index out of range` | You asked for a position the list doesn't have, like `names[5]` in a list of 5 (the last one is `names[4]`). |
| `ZeroDivisionError: division by zero` | You divided by `len()` of an empty list. Check for an empty list first. |
| `AttributeError: 'NoneType' object has no attribute 'append'` | The variable holds `None`, not a list. Look for `x = x.append(...)` or `x = x.sort()` earlier on. |
| `ValueError: list.remove(x): x not in list` (or `... is not in list`) | You called `.remove()` or `.index()` with an item the list doesn't have. Check with `if item in names:` first. |
| `TypeError: 'NoneType' object is not iterable` | You looped over `None`, often the result of `.sort()`. Use `sorted()`, which gives back a list. |

## Your project

You'll build **gradebook stats**: functions a teacher can run over a class's
results. The teacher keeps two parallel lists, `names` and `scores`: position
0 of `scores` is the score of the student at position 0 of `names`, and so on.
Each task adds one function to `work/python-lists/solution.py`, and later
functions use earlier ones. When you're done:

```python
>>> names = ["Linus", "Ada", "Grace", "Cy", "Bo"]
>>> scores = [72, 91, 98, 60, 85]
>>> average(scores)
81.2
>>> above_average(names, scores)
['Ada', 'Grace', 'Bo']
>>> ranked(names, scores)
['Grace', 'Ada', 'Bo', 'Linus', 'Cy']
>>> top_n(names, scores, 3)
['1. Grace', '2. Ada', '3. Bo']
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-lists` now.)

**First, the quiz.** Answer the questions in `work/python-lists/quiz.yaml`,
then check it:

```bash
uv run course check python-lists
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Open `work/python-lists/solution.py`. Each function
is already started for you and contains `raise NotImplementedError`, Python's
way of saying "not written yet". Replace that line with your code, indented by
4 spaces. The docstring under each `def` says what the function must do. After
each task:

1. **Save** the file (Ctrl+S, or Cmd+S on a Mac; a dot on the file's tab means
   it isn't saved yet).
2. **Try** your function (see *Try your function*).
3. **Check** it:

   ```bash
   uv run course check python-lists
   ```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Find the class average

`average(scores)` returns the mean of a list of scores. An empty class (an
empty list) has an average of `0`.

```python
>>> average([90, 85])
87.5
>>> average([])
0
```

1. In `solution.py`, find `def average(scores):` and replace
   `raise NotImplementedError`.
2. It's the `mean()` function from *Adding up: sum, min and max*: return `0`
   for an empty list, otherwise `sum(scores) / len(scores)`. Use `/`, not `//`.
3. Save, then try it: `average([90, 85])` should give `87.5`, `average(SCORES)`
   should give `81.2` and `average([])` should give `0`.
4. Check. Task 1 gets its ✓.

### Task 2: List the students above average

`above_average(names, scores)` returns the **names** of the students who
scored **more than** the class average, in the same order as the class list. A
student who scored exactly the average is not above it.

```python
>>> above_average(["Linus", "Ada", "Grace", "Cy", "Bo"], [72, 91, 98, 60, 85])
['Ada', 'Grace', 'Bo']
```

1. Find `def above_average(names, scores):` and replace
   `raise NotImplementedError`.
2. First, call your `average()` from Task 1 **once**, before any loop, and
   store the answer in a variable. Don't work the average out again here.
3. Then follow `hot_days()` in *Two lists side by side: zip*: start with an
   empty list, loop over `zip(names, scores)`, and append the **name** when the
   score is more than (`>`) the average. Return the list after the loop.
4. Save, try `above_average(NAMES, SCORES)`, then check.

### Task 3: Rank the class

`ranked(names, scores)` returns the names in order of score, **highest
first**. Every student appears **exactly once**, even when two of them have
the same score (or the same name). It must **not change** the lists it was
given: the teacher still needs them in class order afterwards. (Two students
with the same score can come out in either order for now. Task 5 deals with
ties.)

```python
>>> ranked(["Linus", "Ada", "Grace", "Cy", "Bo"], [72, 91, 98, 60, 85])
['Grace', 'Ada', 'Bo', 'Linus', 'Cy']
```

1. Find `def ranked(names, scores):` and replace `raise NotImplementedError`.
2. Build a list of `[score, name]` pairs, score first, as in *Lists inside
   lists*.
3. Sort the pairs, highest first, with `sorted(pairs, reverse=True)`. Don't
   sort `scores` or `names` themselves: they belong to the caller (see
   *Changing a list changes it everywhere*). And remember `.sort()` gives back
   `None`.
4. Return just the names: item 1 of each pair, with a loop or a comprehension.
   Take each name from its own pair. Looking it up with
   `names[scores.index(score)]` goes wrong when two scores tie: `.index()`
   always finds the **first** match, so one tied student comes back twice and
   the other not at all.
5. Save, then try it. Afterwards, type `NAMES` and `SCORES` to make sure they're
   still in class order:

   ```python
   >>> ranked(NAMES, SCORES)
   ['Grace', 'Ada', 'Bo', 'Linus', 'Cy']
   >>> SCORES
   [72, 91, 98, 60, 85]
   ```

   Try a tie too: `ranked(["Ada", "Bo", "Cy"], [80, 90, 80])` should give
   Bo first, then Ada and Cy in either order, each of them once.

6. Check.

### Task 4: Number the top students

`top_n(names, scores, n)` returns the top `n` students, best first, as
numbered lines starting from 1. If `n` is bigger than the class, it returns
everybody.

```python
>>> top_n(["Linus", "Ada", "Grace", "Cy", "Bo"], [72, 91, 98, 60, 85], 3)
['1. Grace', '2. Ada', '3. Bo']
```

1. Find `def top_n(names, scores, n):` and replace `raise NotImplementedError`.
2. Call your `ranked()` from Task 3, and slice the first `n` names off its
   answer with `[:n]` (see *Slicing: a piece of a list*). A slice stops at the
   end of the list by itself, so a big `n` needs no extra code.
3. Loop over those names with `enumerate(..., start=1)` (see *Looping with
   positions: enumerate*), and append `f"{place}. {name}"` to a list for each
   one. Return the list after the loop.
4. Save, try `top_n(NAMES, SCORES, 3)` and `top_n(NAMES, SCORES, 10)`, then
   check.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-lists: complete the project"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

### Task 5: Share places when scores tie

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

`top_n()` numbers students 1, 2, 3 even when two of them have the same score.
`standings(names, scores)` does it properly. It returns a line for every
student, highest first, with their score in brackets. Students with the same
score **share a place**, and the place after them is skipped, as in a race:
when two students share 2nd, the next one is 4th (1, 2, 2, 4), not 3rd.

```python
>>> standings(["Ada", "Bo", "Cy", "Di"], [91, 98, 91, 70])
['1. Bo (98)', '2. Cy (91)', '2. Ada (91)', '4. Di (70)']
```

Students who share a place can be in either order (`'2. Ada (91)'` before
`'2. Cy (91)'` is fine too).

1. Find `def standings(names, scores):` and replace
   `raise NotImplementedError`.
2. Build the `[score, name]` pairs as in Task 3, then sort them, highest
   first, and keep the sorted pairs (this time you need the scores too):
   `sorted_pairs = sorted(pairs, reverse=True)`.
3. Before the loop, make three variables, lined up with the `for` to come:
   `result = []` (the lines you'll give back), `place = 0` and
   `previous = None` (the score of the student before; nobody yet).
4. Loop with `for position, pair in enumerate(sorted_pairs, start=1):`. The
   first lines inside the loop take the two values out of this round's pair:
   `score = pair[0]` and `name = pair[1]`. Don't skip them: if you built the
   pairs with `for name, score in zip(...)`, `name` and `score` still hold the
   **last** student from that loop, and every line would show that student.
5. Still inside the loop: if `score` is different from `previous`, this
   student gets a new place: `place = position`. If it's the same, they keep
   the place of the student before them, so leave `place` alone.
6. Then `result.append(f"{place}. {name} ({score})")`, and as the last line
   inside the loop, store this student's score for the next round:
   `previous = score`.
7. After the loop, lined up with `for`: `return result`.
8. Try `standings(["Ada", "Bo", "Cy", "Di"], [91, 98, 91, 70])`, check, then
   commit and push again:

   ```bash
   git add -A
   git commit -m "python-lists: share places when scores tie"
   git push
   ```

## What you built

![Two little trains stand side by side in the workshop: the back one parked with its stacks of glowing pebbles in their old jumbled order, and in front a new train whose stacks go from tallest right behind the engine to shortest at the back, the tallest under an arch of lanterns, the way your ranking builds a new sorted list of score-and-name pairs and picks out the top students while the class lists stay untouched.](images/what-you-built.webp)

Gradebook stats, built one function at a time. Like the parked train, the
teacher's `names` and `scores` stay exactly as they were given, in class order:
none of your functions sorts them or pops anything off them. `average` and
`above_average` only read along them. `ranked` builds a new train of
`[score, name]` pairs, so each name rides with its own score, and sorts that,
highest first. `top_n` takes the front `n` wagons with `[:n]` and numbers them
from 1, and `standings`, if you did it, lets tied students share a place.

**Something to think about:** when two students tie, `sorted()` compares the
next item in each pair, the name, so `ranked(["Ada", "Bo", "Cy"], [91, 98, 91])`
always puts Cy above Ada, only because of the alphabet. Is that a fair way to
break a tie in a class ranking? What would you use instead, and what changes
when the same kind of ranking decides a hiring shortlist or the order of search
results?
