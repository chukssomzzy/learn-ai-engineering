# Dictionaries and sets

A list finds things by **position**: `words[0]`, `words[1]`. A dictionary finds
them by **name**: the phone number for "Ada", the count for the word "the". In
this module you'll build a **word-frequency counter**: give it some text, and it
tells you which words appear and how often. Counting words is also where
language models start: before a model can learn from text, the text is split
into pieces and those pieces are counted.

Start the module now, so your files are ready while you read:

```bash
uv run course start python-dicts
```

As before, a line starting with `>>>` is what you type at the Python prompt,
`bash` blocks go in the terminal, and other blocks are code for a file.

## Dictionaries

A **dictionary** (type `dict`) stores **key-value pairs**: each **key** leads to
one **value**, the way a word in a paper dictionary leads to its meaning.

![In a lantern-lit workshop, a wall of brass drawers each wears a different symbol; an explorer holds up a tag with a teal leaf, and only the one drawer with the matching leaf slides open, glowing, with its pebbles inside: a dictionary uses the key to go straight to its value, without searching the rest.](images/a-key-opens-its-drawer.webp)

Write one with curly braces, a colon between each key and its value, and commas
between the pairs:

```python
>>> ages = {"ada": 36, "grace": 85}
>>> ages["ada"]           # look a value up by its key, in square brackets
36
>>> len(ages)             # how many pairs
2
>>> empty = {}            # an empty dictionary
```

Keys are usually strings. Values can be anything: numbers, strings, even lists.

**Adding and changing** both use `=`:

```python
>>> ages["linus"] = 21    # a new key: adds a pair
>>> ages["ada"] = 37      # a key that's already there: replaces its value
>>> ages
{'ada': 37, 'grace': 85, 'linus': 21}
```

A key appears **at most once**. Storing a value under a key that's already
there replaces the old value. It never adds a second `"ada"`.

**`in` checks the keys**, never the values:

```python
>>> "ada" in ages
True
>>> 37 in ages            # 37 is a value, not a key
False
```

**`del` removes a pair:**

```python
>>> del ages["linus"]
>>> ages
{'ada': 37, 'grace': 85}
```

Two dictionaries are equal (`==`) when they hold the same pairs, in any order:
`{"a": 1, "b": 2} == {"b": 2, "a": 1}` is `True`.

## KeyError and get

Asking for a key that isn't there is an error:

```python
>>> ages["bob"]
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
KeyError: 'bob'
```

`KeyError: 'bob'` means "this dictionary has no key `'bob'`". There are two
ways to avoid it.

**1. Check first with `in`:**

```python
if "bob" in ages:
    print(ages["bob"])
```

**2. Use `.get(key, default)`.** It gives the key's value if the key is there,
and the default if it isn't. It never crashes, and it never adds the key:

```python
>>> ages.get("ada", 0)
37
>>> ages.get("bob", 0)    # no "bob": you get the default instead
0
>>> "bob" in ages         # .get() only reads, it didn't add "bob"
False
>>> ages.get("bob")       # no default given: you get None
```

Use `[]` when the key **must** be there (a missing key is a bug you want to hear
about). Use `.get()` when a missing key is normal, like a word you haven't
counted yet.

## Looping over a dictionary

A `for` loop over a dictionary gives you its **keys**:

```python
>>> for name in ages:
...     print(name)
...
ada
grace
```

Three methods choose what you loop over:

- `ages.keys()`: the keys (the same as looping over `ages` itself)
- `ages.values()`: the values
- `ages.items()`: the **pairs**, each key together with its value

```python
>>> sum(ages.values())
122
>>> list(ages.items())
[('ada', 37), ('grace', 85)]
```

Each pair is a **tuple**: values in round brackets, like a small list you can't
change. `('ada', 37)` is one tuple. You read it like a list: if
`pair = ('ada', 37)`, then `pair[0]` is the key `'ada'` and `pair[1]` is the
value `37`.

A `for` loop can **unpack** each pair into two names at once:

```python
for name, age in ages.items():
    print(f"{name} is {age}")      # ada is 37, then grace is 85
```

Dictionaries remember the order their keys were added in, and loops go in that
order.

## Counting with a dictionary

This is the dictionary pattern you'll use most. To count votes:

```python
def count_votes(votes):
    counts = {}                                  # 1. start with an empty dict
    for vote in votes:                           # 2. look at each item
        counts[vote] = counts.get(vote, 0) + 1   # 3. add one to its count
    return counts                                # 4. return it AFTER the loop
```

```python
>>> count_votes(["tea", "coffee", "tea"])
{'tea': 2, 'coffee': 1}
```

Read line 3 as: "this vote's count so far (or 0 if it hasn't been seen yet),
plus one, stored back under the vote". The first time `"tea"` comes along,
`counts.get("tea", 0)` is `0`, so `counts["tea"]` becomes `1`. The second time
it's `1`, so it becomes `2`.

Why not `counts[vote] = counts[vote] + 1`, or the short form
`counts[vote] += 1`? Both **read** `counts[vote]` first, and the first time a
vote appears there's nothing to read:

```python
>>> counts = {}
>>> counts["tea"] += 1
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
KeyError: 'tea'
```

It's the same shape as the counting loop from the last module: `counts = {}`
goes **before** the loop (inside it, the dictionary is emptied on every pass, so
only the last item is counted), and `return counts` goes **after** it.

## Reading an error

Read an error from the **bottom** up. The last line says what went wrong; the
lines above it say where:

```
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
  File "work/python-dicts/solution.py", line 15, in count_words
    counts[word] += 1
KeyError: 'the'
```

Bottom line: there's no key `'the'` in the dictionary. Above it: the problem is
on line 15 of `solution.py`, inside `count_words`, on the line
`counts[word] += 1`. So the very first word crashed it, because it wasn't in
`counts` yet. That's the job of `.get(word, 0)`.

## Functions

Everything in this module's project goes inside functions, like last time. A
quick reminder:

- The body is indented 4 spaces under the `def` line.
- `return` gives a value back. `print()` only shows it on the screen. The checks
  can only see what you **return**, and a function that finishes without
  reaching a `return` gives back `None`.
- A function can call any other function in the same file. It doesn't matter
  which one comes first in the file: Python looks the other function up when
  the call runs.

```python
def shout(text):
    return text.upper() + "!"

def greet_loudly(name):
    return shout(f"hello, {name}")      # reuses shout() instead of repeating it
```

```python
>>> greet_loudly("ada")
'HELLO, ADA!'
```

## Cleaning text before counting

To Python, `"The"` and `"the"` are different strings, and so are `"cat"` and
`"cat."`. A counter would count them separately:

```python
>>> "The cat saw the cat.".split()
['The', 'cat', 'saw', 'the', 'cat.']
```

Two string methods fix this:

- `.lower()` gives the string in small letters.
- `.strip(chars)` removes any of the characters in `chars` from the **start and
  end** of a string. It never touches the middle.

```python
>>> "The".lower()
'the'
>>> "cat.".strip(".,!?")
'cat'
>>> "!!wow?!".strip(".,!?")
'wow'
>>> "don't".strip(".,!?")      # the apostrophe is in the middle: it stays
"don't"
>>> "cat.".strip()             # with nothing in the brackets, only spaces go
'cat.'
>>> "...".strip(".,!?")        # only punctuation: nothing is left
''
```

`''` is the **empty string**, a string with no characters in it. It isn't a
word, so skip it rather than keep it: `if word != "":` is true only when
something is left. An empty string also has no first letter: `""[0]` stops
with `IndexError: string index out of range`.

A string method gives back a **new** string. It never changes the original, so
a line that just says `word.lower()` on its own does nothing useful. Store the
result, or use it straight away:

```python
word = word.lower()
word = word.strip(".,!?")
```

Clean each **word**, not the whole text: `"Hi, you.".strip(".,!?")` is
`'Hi, you'`. Only the end of the whole text was stripped, so the comma stays.

The same goes for a list. Changing the loop variable doesn't change the list it
came from:

```python
words = ["Ada", "Grace"]
for word in words:
    word = word.lower()     # changes the name `word`, not the list
# words is still ["Ada", "Grace"]
```

To get a list of changed words, build a **new** list:

```python
def shout_all(words):
    result = []
    for word in words:
        result.append(word.upper())
    return result
```

(A list comprehension, `[word.upper() for word in words]`, does the same in one
line.)

## Sorting by value

`sorted()` gives back a new, sorted list. Give it `counts.items()` and it sorts
the pairs. Pairs are compared by their first item, so this sorts by **word**:

```python
>>> counts = {"tea": 2, "coffee": 1, "milk": 2}
>>> sorted(counts.items())
[('coffee', 1), ('milk', 2), ('tea', 2)]
```

To sort by **count**, tell `sorted()` what to compare with `key=`. `key=` takes
a **function**: `sorted()` calls it on each item and sorts by whatever it
returns. Here's a function that picks the count out of a pair:

```python
def get_count(pair):
    return pair[1]           # ('tea', 2) -> 2
```

```python
>>> sorted(counts.items(), key=get_count)
[('coffee', 1), ('tea', 2), ('milk', 2)]
>>> sorted(counts.items(), key=get_count, reverse=True)
[('tea', 2), ('milk', 2), ('coffee', 1)]
```

- Write the function's name **without brackets**: `key=get_count`, not
  `key=get_count()`. You're handing `sorted()` the function itself, and it calls
  it once for every item.
- `reverse=True` puts the biggest first.

**Ties.** `tea` and `milk` both have 2. When two items compare the same,
`sorted()` keeps them in the order they were already in (`tea` was added
first). So to put ties in alphabetical order, **sort twice**: first by word,
then by count. The second sort decides the final order, and ties keep the
alphabetical order from the first:

```python
>>> by_word = sorted(counts.items())
>>> sorted(by_word, key=get_count, reverse=True)
[('milk', 2), ('tea', 2), ('coffee', 1)]
```

Only the count sort gets `reverse=True`. On the word sort it would flip the
alphabet too, and ties would come out Z to A.

To keep only the first few, slice: `pairs[:2]` is the first two. Slicing past
the end is fine: `pairs[:10]` on a 3-item list gives all 3.

Two traps from the last module apply here:

- `my_list.sort()` sorts a list in place and gives back `None`, so
  `return my_list.sort()` returns `None`. `sorted(...)` gives back the new list.
- `counts.items()` isn't a list, so it has no `.sort()` at all. Use
  `sorted(counts.items(), ...)`.

> **Aside:** in other people's code you'll often see
> `key=lambda pair: pair[1]`. A **lambda** is a tiny function written right
> where it's needed, without `def`. It does exactly what `get_count` does. A
> named function is just as good, and easier to read.

## Grouping into lists

A dictionary's values can be lists. This groups words by their length:

```python
def group_by_length(words):
    groups = {}
    for word in words:
        size = len(word)
        if size not in groups:      # first word of this length?
            groups[size] = []       #   then start an empty list for it
        groups[size].append(word)   # add the word to its length's list
    return groups
```

```python
>>> group_by_length(["hi", "cat", "yo", "dog"])
{2: ['hi', 'yo'], 3: ['cat', 'dog']}
```

(The keys here are numbers. Keys can be any text or number.)

`groups[size].append(word)` changes the list that's stored **inside** the
dictionary. Two ways to get this wrong:

- `groups[size] = [word]` stores a **new** one-word list every time, replacing
  the old one, so only the last word of each length is kept.
- `groups.get(size, []).append(word)` looks tidy but loses words: when the key
  is missing, `.get()` gives back a brand-new empty list that is **not** stored
  in `groups`. The word goes into that list, and the list is thrown away.
  `groups` stays `{}`.

To sort every list once the grouping is done, loop over the keys and sort each
list in place:

```python
for size in groups:
    groups[size].sort()
```

## Changing a dictionary you were given

Like lists, dictionaries are changed **in place**. A function that's given a
dictionary gets the very same dictionary, not a copy. If the function changes
it, the caller's dictionary changes too:

```python
>>> def add_bonus(scores):
...     scores["bonus"] = 10
...     return scores
...
>>> mine = {"ada": 5}
>>> add_bonus(mine)
{'ada': 5, 'bonus': 10}
>>> mine                          # changed too!
{'ada': 5, 'bonus': 10}
```

`new = scores` doesn't make a copy either: it's a second name for the same
dictionary. When a function should give back a changed version, build a **new**
dictionary and return it:

```python
def only_passes(scores):
    result = {}                           # a brand-new dict
    for name, score in scores.items():
        if score >= 70:
            result[name] = score          # copy over the pairs you want
    return result
```

`scores` is left exactly as it was.

Also: never add or `del` keys in a dictionary while a loop is going over that
same dictionary. Python stops with
`RuntimeError: dictionary changed size during iteration`.

## Sets

A **set** holds **unique** items, with no order and no duplicates:

```python
>>> colours = {"red", "blue", "red"}
>>> colours                       # the second "red" is gone
{'blue', 'red'}
>>> set(["a", "b", "a"])          # set() turns a list into a set
{'a', 'b'}
>>> len(set(["a", "b", "a"]))     # how many DIFFERENT items
2
>>> colours.add("green")          # add one item
>>> "red" in colours
True
```

- A set has no order, so Python may show its items in a different order
  from the one here. That's fine.
- `{}` is an empty **dictionary**. An empty set is written `set()`.
- A set has no positions, so `colours[0]` is an error. To get the items as a
  list in a fixed order, use `sorted(colours)`: it gives back a sorted **list**.

Sets can be combined:

```python
>>> a = {"cat", "dog", "fish"}
>>> b = {"dog", "fish", "bird"}
>>> a & b            # in both
{'dog', 'fish'}
>>> a | b            # in either (or both)
{'bird', 'cat', 'dog', 'fish'}
>>> a - b            # in a, but not in b
{'cat'}
```

`in` is very fast on a set, even a huge one: Python jumps straight to the item
instead of checking every item one by one, as it must for a list. The same goes
for the keys of a dictionary.

## List, dictionary or set?

| You need | Use | For example |
|---|---|---|
| items in order, duplicates allowed | list | the words of a sentence, in order |
| to look a value up by a key | dictionary | word → count, name → phone number |
| unique items, or a fast "is it in there?" | set | words already seen, words to ignore |

## Try your function

Try your functions yourself before you check. From the course folder (where you
run `uv run course check`), open the interactive prompt with your file loaded:

```bash
python -i work/python-dicts/solution.py
```

```python
>>> count_words("the cat and the hat")
{'the': 2, 'cat': 1, 'and': 1, 'hat': 1}
>>> exit()
```

The prompt loads your file once, when it starts. After you edit and save
`solution.py`, type `exit()` and run the `python -i` command again (the Up
arrow brings it back).

Don't leave test calls like `print(count_words("hi"))` at the bottom of
`solution.py`. The checks load your whole file, so a stray call to a function
you haven't finished makes **every** check fail.

## Your project

You'll build a **word-frequency counter** in `work/python-dicts/solution.py`.
Each task adds one function, and later ones use the earlier ones. When you're
done:

```python
>>> top_words("The cat sat. The cat ran! A dog sat.", 2)
[('cat', 2), ('sat', 2)]
>>> words_by_first_letter("The cat saw the cow")
{'t': ['the'], 'c': ['cat', 'cow'], 's': ['saw']}
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-dicts` now.)

**First, the quiz.** Answer the questions in `work/python-dicts/quiz.yaml`,
then check it:

```bash
uv run course check python-dicts
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/python-dicts/solution.py`. Each function
contains `raise NotImplementedError` ("not written yet"): replace that line with
your code, indented by 4 spaces. The docstring under each `def` says what the
function must do. After each task, **save** the file, **try** your function
(see *Try your function*), then **check**:

```bash
uv run course check python-dicts
```

### Task 1: Count the words

`count_words(text)` returns a dictionary of how many times each word appears:

```python
>>> count_words("the cat and the hat")
{'the': 2, 'cat': 1, 'and': 1, 'hat': 1}
>>> count_words("")
{}
```

1. Find `def count_words(text):` and replace `raise NotImplementedError`.
2. Follow `count_votes()` in *Counting with a dictionary*, looping over
   `text.split()` instead of a list of votes. Use
   `counts[word] = counts.get(word, 0) + 1`.
3. Save, then try it:

   ```bash
   python -i work/python-dicts/solution.py
   ```

   ```python
   >>> count_words("the cat and the hat")
   {'the': 2, 'cat': 1, 'and': 1, 'hat': 1}
   >>> exit()
   ```

4. Check. Task 1 gets its ✓.

### Task 2: Ignore case and punctuation

Right now `count_words("The cat saw the cat.")` counts `"The"` and `"the"`
separately, and `"cat."` separately from `"cat"`. Fix that in two steps.

**First,** write `clean_words(text)`. It returns the words of the text in small
letters, with `.`, `,`, `!` and `?` stripped from the start and end of each
word:

```python
>>> clean_words("Hello, hello world!")
['hello', 'hello', 'world']
```

1. Find `def clean_words(text):` and replace `raise NotImplementedError`.
2. Start a new list, `result = []`. Loop over `text.split()`. For each word,
   make it lower case and strip `".,!?"` from it (see *Cleaning text before
   counting*), and store the result: `word = word.lower().strip(".,!?")`.
3. If the cleaned word is empty (it was only punctuation, like `...`), skip it:
   only append it to `result` when `word != ""`. Return `result` after the
   loop.
4. Try `clean_words("Hello, hello world!")`, `clean_words("Wow!! Really?")` and
   `clean_words("Wait ... what?")`:

   ```python
   >>> clean_words("Wait ... what?")
   ['wait', 'what']
   ```

**Then,** make `count_words()` use it: in `count_words`, change `text.split()`
to `clean_words(text)`. That's the only change. Now:

```python
>>> count_words("The cat saw the cat.")
{'the': 2, 'cat': 2, 'saw': 1}
```

Try it, then check.

### Task 3: Find the top words

`top_words(text, n)` returns the `n` most common words as `(word, count)`
pairs, most common first. Words with the same count go in alphabetical order:

```python
>>> top_words("b a c b c b", 2)
[('b', 3), ('c', 2)]
>>> top_words("pear apple fig apple pear fig kiwi", 3)
[('apple', 2), ('fig', 2), ('pear', 2)]
```

1. Above `def top_words`, at the left edge, write the `get_count(pair)`
   function from *Sorting by value*.
2. In `top_words`, get the counts with `count_words(text)`. Don't repeat its
   code: call it.
3. Sort its `.items()` by word first, then sort that by count with
   `key=get_count, reverse=True`, exactly as in *Sorting by value*.
4. Return the first `n` pairs with a slice.
5. Try both examples above, and `top_words("hi hi yo", 5)` (only 2 different
   words, so you get 2 pairs back). Then check.

### Task 4: Group words by first letter

`words_by_first_letter(text)` groups the text's words by their first letter.
Each word appears **once**, cleaned like in Task 2, and each list is in
alphabetical order:

```python
>>> words_by_first_letter("dog cat dig cow Cat!")
{'d': ['dig', 'dog'], 'c': ['cat', 'cow']}
```

1. Find `def words_by_first_letter(text):` and replace
   `raise NotImplementedError`.
2. To get each cleaned word exactly once, loop over `count_words(text)`:
   looping over a dictionary gives its keys, and each word is a key only once.
3. Follow `group_by_length()` in *Grouping into lists*, but group by the first
   letter, `word[0]`, instead of the length.
4. After the loop, sort each letter's list (also in *Grouping into lists*), then
   return the dictionary.
5. Try the example above, then check.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-dicts: complete the project"
git push
```

The checks read your saved files, so you can check before committing. Your
work only counts on GitHub once it's pushed.

### Task 5: Find the words two texts share

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

`shared_words(text_a, text_b)` returns a sorted list of the (cleaned) words
that appear in **both** texts:

```python
>>> shared_words("The cat sat.", "A cat? The end!")
['cat', 'the']
```

1. Find `def shared_words(text_a, text_b):` and replace
   `raise NotImplementedError`.
2. Turn each text's cleaned words into a set: `set(clean_words(text_a))`.
3. Combine the two sets with the operator that keeps items in both (see
   *Sets*), and return the result as a sorted list with `sorted(...)`.
4. Try it, check, then commit and push again.

### Task 6: Leave out stop words

Also **optional**. The most common words in English are boring ones like "the"
and "a", called **stop words**. `remove_stop_words(counts, stop_words)` takes a
dictionary of counts and a set of stop words, and returns a **new** dictionary
without them. It must not change the `counts` it was given:

```python
>>> counts = {"the": 3, "cat": 2, "a": 1}
>>> remove_stop_words(counts, {"the", "a", "an"})
{'cat': 2}
>>> counts                        # unchanged
{'the': 3, 'cat': 2, 'a': 1}
```

1. Find `def remove_stop_words(counts, stop_words):` and replace
   `raise NotImplementedError`.
2. Follow `only_passes()` in *Changing a dictionary you were given*: start a
   new dictionary, loop over `counts.items()`, and copy over each pair whose
   word is **not** in `stop_words`.
3. Try the example above, check that `counts` is unchanged afterwards, then
   check, commit and push.

### A shortcut for later: Counter

You've now built a word counter by hand, which is the best way to understand
one. Python also has one built in, `Counter`, which does the counting loop for
you:

```python
>>> from collections import Counter
>>> Counter(["tea", "coffee", "tea"])
Counter({'tea': 2, 'coffee': 1})
>>> Counter(["tea", "coffee", "tea"]).most_common(1)
[('tea', 2)]
```

A `Counter` works like a dictionary. You'll see it in real code, and now you
know exactly what it does inside.

## What you built

![Symbol tiles ride a conveyor under a brass brush that cleans them, then each drops into the one drawer with its symbol, piling into stacks of different heights while an explorer sets the three tallest on a tray, the way your counter cleans each word, counts it under its own key and lifts out the top words.](images/what-you-built.webp)

A word-frequency counter, built one function at a time. Like the tiles under
the brush, every word goes through `clean_words` first, so `"The"` and `"the"`
become one word and `"cat."` loses its full stop. Then `count_words` drops each
cleaned word into its own drawer: the word is the key, and the count is kept
inside. A word that comes round again adds to its pile; it never gets a second
drawer. `top_words` lifts out the fullest drawers, most common first, and
`words_by_first_letter` reuses the same drawers to group the words. Each time
it adds one to a count, your code goes straight to that word's drawer by its
key, instead of searching a list for it.

**Something to think about:** your counter decides what a word is: split on
spaces, make it small letters, strip `.,!?` from the ends. So `"don't"` and
`"well-known"` stay one word each, and `"Paris"` the city and `"paris"` become
the same word. A language model has to make that choice for every text it will
ever read, in every language, even ones written without spaces between words.
Where would you draw the lines, and what would each choice lose?
