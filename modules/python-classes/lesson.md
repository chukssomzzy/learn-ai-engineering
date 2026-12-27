# Classes and dataclasses

So far you've kept data in dictionaries and lists, and written functions that
work on them. That goes a long way, but as a program grows, the data and the
functions that belong to it drift apart. In this module you'll learn to keep
them together, in **classes**. You'll build a small **library system**, with
books, members who borrow them, due dates and fines for late books:

```
>>> library.lend("Dune", "Ada", date(2024, 3, 1))
Loan(title='Dune', due=datetime.date(2024, 3, 15))
>>> library.fines(date(2024, 3, 20))
{'Ada': 125}
```

Start the module now, so your files are ready while you read:

```bash
uv run course start python-classes
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (run `python` in
  the terminal to get it, and `exit()` to leave). The lines under it are what
  Python shows back. Lines starting with `...` are the rest of a block: Python
  shows the `...` for you, and you press Enter on an empty `...` line to run
  the block.
- Commands like `uv ...` or `python ...` with no `>>>` in front: type them in
  the **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Why classes

Here's a film, the way you'd have stored it so far, and a function for it:

```python
film = {"title": "Alien", "director": "Ridley Scott", "year": 1979}


def label(film):
    return f"{film['title']} by {film['director']} ({film['year']})"
```

It works, but nothing ties the two together. A dictionary with a typo in it,
`{"titel": "Alien"}`, is still a dictionary, and you only find out when
`label()` crashes with a `KeyError`. And when there are ten functions for
films, they're scattered around the file.

A **class** describes a kind of thing: what data each one holds, and what it
can do. Each thing made from the class is an **object** (also called an
**instance** of the class). You've been using objects all along:

- `"hello"` is an object of the class `str`, and `.upper()` is something it
  can do: `"hello".upper()`.
- `[3, 1, 2]` is a `list` object, and `.append()` and `.sort()` change it.
- `Path("notes.txt")` is a `Path` object, with `.read_text()` and `.exists()`.
- In the errors module you wrote `class SettingsError(Exception):`, your
  first class.

![In a lantern-lit workshop, one blue plan pinned to the wall shows the outline of a clockwork songbird with an empty window in its chest; on the bench below sit brass birds built from it, all the same shape with the same wind-up key, each with its own colour of gem glowing inside, while an explorer sets a gem into a new one and another bird sings in its own colour: a class is the one plan, and each object made from it holds its own values and can do the same things.](images/one-plan-many-birds.webp)

Now you'll write your own classes, with their own data and their own methods.

## Your first class

```python
class Film:
    def __init__(self, title, director, year):
        self.title = title
        self.director = director
        self.year = year
```

- `class Film:` starts the class. Class names use CapitalisedWords: `Film`,
  `Library`, `SettingsError`. Everything in the class is indented under it.
- `__init__` (two underscores on each side) is a special function that runs
  every time you make a new film. Its job is to fill the new object in.

Make an object by **calling the class**, like a function:

```python
>>> film = Film("Alien", "Ridley Scott", 1979)
>>> film.title
'Alien'
>>> film.year
1979
>>> film.year = 1980        # attributes can be changed
>>> film.year
1980
```

`film.title` is an **attribute**: a value stored on the object, reached with a
dot. Each object has its own attributes: `Film("Heat", "Michael Mann", 1995)`
is a second, separate film with its own `title`.

## self

When you write `Film("Alien", "Ridley Scott", 1979)`, Python:

1. makes a new, empty `Film` object,
2. calls `__init__` with that object first, then your values:
   `self` is the new film, `title` is `"Alien"`, and so on,
3. gives you back the filled-in object.

So `self` means "the object this is about". `self.title = title` stores the
value **on the object**, where it stays. Without `self.`, it's just a variable
inside `__init__`, thrown away when `__init__` ends:

```python
class Film:
    def __init__(self, title, director, year):
        title = title               # does nothing useful: no self.
```

```
>>> Film("Alien", "Ridley Scott", 1979).title
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
AttributeError: 'Film' object has no attribute 'title'
```

`self` isn't a special word: it's just the name everyone gives the first
parameter. Always call it `self`.

## Methods

A **method** is a function written inside a class. Its first parameter is
`self`, and through `self` it can use the object's attributes:

```python
class Film:
    def __init__(self, title, director, year):
        self.title = title
        self.director = director
        self.year = year

    def label(self):
        return f"{self.title} by {self.director} ({self.year})"
```

```python
>>> film = Film("Alien", "Ridley Scott", 1979)
>>> film.label()
'Alien by Ridley Scott (1979)'
```

You call it with **empty** brackets, but the `def` has `self`. That's because
`film.label()` means "call `label` with `film` as `self`": Python fills `self`
in for you, from what's before the dot. Two mistakes come from this:

- **Forgetting `self` in the `def`.** With `def label():`, Python still passes
  the film, and there's nowhere to put it:

  ```
  TypeError: Film.label() takes 0 positional arguments but 1 was given
  ```

- **Calling the method on the class instead of on an object.** `Film.label()`
  doesn't say which film, so there's nothing for `self`:

  ```
  TypeError: Film.label() missing 1 required positional argument: 'self'
  ```

  Make an object first and call the method on it: `film.label()`.

Inside a method, reach the object's attributes **and** its other methods
through `self`: `self.title`, `self.label()`. A bare `title` or `label()` is
looked for as a normal variable or function, and isn't found
(`NameError: name 'title' is not defined`).

## Printing an object: repr and str

Look at a `Film` at the prompt, and you get something unhelpful:

```python
>>> film
<__main__.Film object at 0x10189eea0>
```

That's the class name and where the object lives in memory. A class can
choose how its objects look by defining two more special methods:
`__repr__`, for programmers (what the prompt shows, and what you see inside a
list), and `__str__`, for people (what `print()` shows). If there's no
`__str__`, `print()` uses `__repr__`. You'll rarely need to write them
yourself, because a dataclass writes a good `__repr__` for you.

## Dataclasses

Most classes start the same way: an `__init__` that stores each value with
`self.x = x`. A **dataclass** writes that for you:

```python
from dataclasses import dataclass


@dataclass
class Film:
    title: str
    director: str
    year: int

    def label(self):
        return f"{self.title} by {self.director} ({self.year})"
```

- `@dataclass`, on the line right above `class`, is a **decorator**: it takes
  the class and adds things to it.
- Each line like `title: str` is a **field**: a name, a colon, and the type of
  value it holds. The type is a note for the reader (Python doesn't check it).
- From the fields, `@dataclass` writes `__init__` (taking the values in the
  order you listed the fields), `__repr__`, and `==` (see *Comparing objects*).
- Methods work exactly as before, under the fields.

```python
>>> film = Film("Alien", "Ridley Scott", 1979)
>>> film
Film(title='Alien', director='Ridley Scott', year=1979)
>>> film.label()
'Alien by Ridley Scott (1979)'
```

Forget the `@dataclass` line, and the field lines are just notes: there's no
`__init__` that takes values.

```
>>> Film("Alien", "Ridley Scott", 1979)
Traceback (most recent call last):
  File "<stdin>", line 1, in <module>
TypeError: Film() takes no arguments
```

## Default values

A field can have a default, used when you don't pass a value:

```python
@dataclass
class Film:
    title: str
    director: str
    year: int
    watched: bool = False
```

```python
>>> Film("Alien", "Ridley Scott", 1979)
Film(title='Alien', director='Ridley Scott', year=1979, watched=False)
>>> Film("Alien", "Ridley Scott", 1979, True)
Film(title='Alien', director='Ridley Scott', year=1979, watched=True)
```

Fields with a default must come **after** the fields without one. Put
`watched: bool = False` first, and Python stops as soon as it reads the class,
with `TypeError: non-default argument 'title' follows default argument`.

## Lists as defaults

A viewer has a name and a list of films they've watched. A new viewer has
watched nothing, so the list should start empty. This looks right, but
Python refuses it:

```python
@dataclass
class Viewer:
    name: str
    films: list = []
```

```
ValueError: mutable default <class 'list'> for field films is not allowed: use default_factory
```

Python is protecting you. A default value is made **once**, when Python reads
the class, and then every object would get that **same** list. Here's the
trap in a plain class, where Python doesn't stop you:

```python
class Viewer:
    def __init__(self, name, films=[]):
        self.name = name
        self.films = films
```

```python
>>> ada = Viewer("Ada")
>>> grace = Viewer("Grace")
>>> ada.films.append("Alien")
>>> grace.films
['Alien']
```

Grace "watched" Alien because Ada did: `films=[]` made one list, when Python
read the `def`, and both viewers got it. The same happens with a list written
straight under the class line (`films = []` with no `self.`): that list belongs
to the class itself, shared by every object.

![Two brass songbirds built from the same plan perch on the rim of the one nest that hangs from the plan itself; one explorer's bird drops a glowing pebble in, and the other explorer stares to find it in her bird's nest too, because there is only one nest: a default list is made once, with the class, and every object made from it shares that same list.](images/one-nest-for-every-bird.webp)

Every object needs **its own** new list. In a plain class, make it inside
`__init__`: `self.films = []`. In a dataclass, ask for a fresh one for each
object with `field(default_factory=list)`:

```python
from dataclasses import dataclass, field


@dataclass
class Viewer:
    name: str
    films: list = field(default_factory=list)
```

```python
>>> ada = Viewer("Ada")
>>> grace = Viewer("Grace")
>>> ada.films.append("Alien")
>>> grace.films
[]
```

`default_factory=list` means "call `list()` to make the default", and it's
called again for every new viewer. The same goes for dictionaries:
`field(default_factory=dict)`.

## Comparing objects

What does `==` do with two objects?

```python
>>> Film("Alien", "Ridley Scott", 1979) == Film("Alien", "Ridley Scott", 1979)
True
```

For a **dataclass**, `==` compares the fields, one by one: same values, equal
objects. For a **plain** class, written with your own `__init__`, `==` only
asks "is this the very same object?", so two separate films with the same
title are **not** equal: the same check gives `False`. That's another reason
to use a dataclass for objects that are mostly data.

`is` always asks "the very same object?", for any value. Two texts can be
equal without being the same object:

```python
>>> title = "".join(["Du", "ne"])
>>> title == "Dune"
True
>>> title is "Dune"
False
```

(Python even warns you about that last line: `SyntaxWarning: "is" with 'str'
literal. Did you mean "=="?`.) So compare values with `==`. Use `is` only for
`None`: `if result is None:`.

## Methods that change the object

There are two kinds of method, and it helps to know which you're writing:

- Methods that **change** the object, like `list.append()`. They don't give
  anything back (so they give back `None`).
- Methods that **give back** something new, like `str.upper()`. They leave the
  object as it was.

Here's `Viewer` again, with two methods. (The films are the `Film` dataclass
from *Dataclasses*, without `watched`.)

```python
@dataclass
class Viewer:
    name: str
    films: list = field(default_factory=list)

    def watch(self, film):
        """Change the viewer: add a film."""
        self.films.append(film)

    def films_by(self, director):
        """Give back a NEW list of the films by director. Changes nothing."""
        found = []
        for film in self.films:
            if film.director == director:
                found.append(film)
        return found
```

```python
>>> ada = Viewer("Ada")
>>> ada.watch(Film("Alien", "Ridley Scott", 1979))
>>> ada.watch(Film("Heat", "Michael Mann", 1995))
>>> ada.films_by("Michael Mann")
[Film(title='Heat', director='Michael Mann', year=1995)]
>>> print(ada.watch(Film("Up", "Pete Docter", 2009)))
None
```

`watch` changed Ada and gave back `None`, like `append`. `films_by` gave back
a list and changed nothing. A method that should give something back needs a
`return`: with `print()` instead, the value only appears on the screen, and
the code that called it gets `None`.

## Changing a list while looping over it

Never add to or remove from a list while a `for` loop is going over that same
list. Here's why:

```python
>>> films = ["Alien", "Heat", "Up"]
>>> for film in films:
...     films.remove(film)
...
>>> films
['Heat']
```

The loop goes by position. It removes `"Alien"` (position 0), and everything
shifts left: `"Heat"` is now at position 0. The loop moves on to position 1,
which is now `"Up"`, so `"Heat"` is never looked at. It's easy to do by
accident with objects: a loop over `viewer.films` that calls a method that
removes from `viewer.films`.

Loop over a **copy** instead: `list(films)` makes a new list with the same
items, and the loop goes over that while you change the original:

```python
>>> films = ["Alien", "Heat", "Up"]
>>> for film in list(films):
...     films.remove(film)
...
>>> films
[]
```

Removing one item and then stopping straight away, with `return` or `break`,
is fine: the loop doesn't carry on over the changed list.

## Raising errors from methods

A method that can't do its job raises an error, like a function. Your own
error class makes the problems easy to catch together:

```python
class WatchlistError(Exception):
    """Something the watchlist can't do."""


@dataclass
class Viewer:
    name: str
    films: list = field(default_factory=list)

    def watch(self, film):
        self.films.append(film)

    def find(self, title):
        for film in self.films:
            if film.title == title:
                return film
        raise WatchlistError(f"{self.name} hasn't watched '{title}'")
```

Make Ada again, with two films:

```
>>> ada = Viewer("Ada")
>>> ada.watch(Film("Alien", "Ridley Scott", 1979))
>>> ada.watch(Film("Heat", "Michael Mann", 1995))
>>> ada.find("Heat")
Film(title='Heat', director='Michael Mann', year=1995)
>>> ada.find("Jaws")
Traceback (most recent call last):
  ...
WatchlistError: Ada hasn't watched 'Jaws'
```

Look at where the `raise` is: **after** the loop, lined up with `for`. The
loop gives back the film as soon as it finds it. Only when it has looked at
every film without finding one does it get past the loop, to the `raise`. An
`else: raise ...` inside the loop would raise as soon as the **first** film
didn't match.

When a method changes things and can also fail, **check everything first,
then change**. If you change the object and then raise halfway through, the
object is left half-changed, and the caller can't tell what happened.

## Objects that hold other objects

An object's attributes can be anything, including a list of other objects.
That's how bigger programs are built: a viewer holds films, a library holds
books and members, a member holds their loans.

```python
>>> ada.films[0]
Film(title='Alien', director='Ridley Scott', year=1979)
>>> ada.films[0].director
'Ridley Scott'
```

Keep the **objects themselves** in the list, not just their titles: then every
field is one dot away. And a method like `find` gives back the very object
from the list, not a copy, so a change made through it sticks:

```python
>>> ada.find("Alien").year = 1980
>>> ada.films[0].year
1980
```

## Dates

Python's `datetime` module has a `date` class for days of the calendar, and a
`timedelta` class for lengths of time:

```python
>>> from datetime import date, timedelta
>>> lent = date(2024, 3, 1)                 # year, month, day
>>> lent + timedelta(days=14)               # 14 days later
datetime.date(2024, 3, 15)
>>> date(2024, 3, 20) - date(2024, 3, 15)   # date minus date is a timedelta
datetime.timedelta(days=5)
>>> (date(2024, 3, 20) - date(2024, 3, 15)).days
5
>>> date(2024, 3, 20) > date(2024, 3, 15)   # later dates are bigger
True
```

`datetime.date(2024, 3, 15)` is how a date shows itself: the same as
`date(2024, 3, 15)`.

`date.today()` gives today's date. It's tempting to use it inside your code,
but then the answer changes every day, and a test that passes today fails
next week. Pass the date in as a parameter instead: `fines(today)`. The code
always gives the same answer for the same `today`, and you (and the checks)
can ask "what if it were March 20th?".

JSON has no dates, so to save one, turn it into text, and turn it back when
you load it:

```python
>>> date(2024, 3, 15).isoformat()
'2024-03-15'
>>> date.fromisoformat("2024-03-15")
datetime.date(2024, 3, 15)
```

## Class, dictionary or function?

You don't need a class for everything:

| You have | Use |
|---|---|
| a calculation: values in, an answer out | a function |
| some data you pass around, read and maybe save as JSON | a dictionary |
| data with a fixed set of fields, maybe with a few methods | a dataclass |
| data plus the rules for changing it (a library that lends books) | a class |

Start simple. If you find yourself passing the same dictionary to many
functions, or checking keys for typos, it's probably time for a class.

## A word about inheritance

`class SettingsError(Exception):` says "a `SettingsError` is a kind of
`Exception`": it **inherits** everything `Exception` can do. You can do the
same with your own classes, like `class Ebook(Book):`. It's useful, but
easy to overdo, and you won't need it in this module. Holding other objects
(as in *Objects that hold other objects*) is usually the better way to build
things up.

## Reading an error

Read a traceback from the bottom up, as always: the last line says **what**
went wrong, the `File` line above it says **where** in your file. These are
the ones you'll meet with classes:

| Last line | What it usually means |
|---|---|
| `AttributeError: 'Library' object has no attribute 'books'` | `__init__` didn't store it: write `self.books = []`, with `self.`. Or a typo in the name. |
| `AttributeError: 'Library' object has no attribute 'loans'` | `loans` belongs to a member, not to the library: `member.loans`. The same goes for `due`: it belongs to a loan, `loan.due`. |
| `TypeError: Book.label() takes 0 positional arguments but 1 was given` | The method has no `self`: `def label(self):` |
| `TypeError: Library.find_book() missing 1 required positional argument: 'title'` | Called on the class, `Library.find_book(title)`. Call it on an object: `self.find_book(title)`. |
| `NameError: name 'books' is not defined` | Inside a method, use `self.books`. |
| `TypeError: Book() takes no arguments` | The `@dataclass` line is missing. |
| `AttributeError: 'NoneType' object has no attribute 'title'` | A method gave back `None`: it's missing its `return`. |

## Functions

In this module, most of your functions are **methods**, inside a class. The
rules from *Your first Python functions* still hold: the `def` line ends with
a colon `:`, and the body is indented. Two things are new for methods:

- A method is indented 4 spaces **more**, inside its class: its `def` sits 4
  spaces in from `class`, and its body 8.
- Every method's first parameter is `self`.

And as always:

- `return` gives the value back to the caller. `print()` only shows it on the
  screen, and a method that reaches its end without a `return` gives back
  `None`. A `return` on its own, with nothing after it, stops the method
  straight away and gives back `None`.
- When a method can't do its job, it **raises** (see *Raising errors from
  methods*).

## Try your function

Before you ask the course to check your work, try your code yourself. Open
the interactive prompt with your file loaded (run this from the course folder,
the same place you run `uv run course check`):

```bash
python -i work/python-classes/solution.py
```

(If your terminal says `python` isn't found, put `uv run` in front:
`uv run python -i work/python-classes/solution.py`.)

`-i` means "run the file, then stay at the `>>>` prompt", so your classes are
ready to use. Make some objects and call their methods:

```python
>>> book = Book("Dune", "Frank Herbert", 1965)
>>> book.label()
'Dune by Frank Herbert (1965)'
>>> library = Library()
>>> library.add_book(book)
>>> library.books
[Book(title='Dune', author='Frank Herbert', year=1965, available=True)]
>>> exit()
```

When a call **should** raise, you'll see a traceback at the prompt. That's
good: check the bottom line says what you meant it to say.

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()` and run the same `python -i` command again (the
Up arrow key brings it back), and make your objects again. In the project, the
lines to paste after each restart are in *Task 2*.

Don't leave test lines like `print(Book("Dune", "Frank Herbert", 1965))` at
the bottom of `solution.py`. The checks load your whole file, so a stray line
that crashes makes **every** check fail.

## Your project

You'll build a **library system** in `work/python-classes/solution.py`. Each
task adds to the same file: first the classes for books and members, then a
`Library` that finds, lends and takes back books, and then fines for late
books. When you're done:

```
>>> library.lend("Dune", "Ada", date(2024, 3, 1))
Loan(title='Dune', due=datetime.date(2024, 3, 15))
>>> library.lend("Dune", "Grace", date(2024, 3, 2))
Traceback (most recent call last):
  ...
LibraryError: 'Dune' is already on loan
>>> library.fines(date(2024, 3, 20))
{'Ada': 125}
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-classes` now.)

**First, the quiz.** Answer the questions in `work/python-classes/quiz.yaml`,
then check it:

```bash
uv run course check python-classes
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/python-classes/solution.py`. Some tasks
ask you to write a whole class, where a `# Task N: write the ...` comment is.
Others are methods of `Library`, already there with `raise NotImplementedError`
("not written yet") inside: replace that line with your code, indented to line
up with the docstring. The docstring under each `def` says what the method must
do. After each task, **save** the file (Ctrl+S, or Cmd+S on a Mac), **try**
your code (see *Try your function*), then **check**:

```bash
uv run course check python-classes
```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Describe a book

Write a `Book` dataclass. A book has a `title`, an `author`, a `year`, and
whether it's `available` (on the shelf). A new book is available. Its
`label()` method describes it:

```python
>>> book = Book("Dune", "Frank Herbert", 1965)
>>> book
Book(title='Dune', author='Frank Herbert', year=1965, available=True)
>>> book.label()
'Dune by Frank Herbert (1965)'
```

1. Find the comment `# Task 1: write the Book dataclass here.` Under it, at
   the left edge of the line, write `@dataclass` and, on the next line,
   `class Book:`. (`dataclass` and `field` are already imported at the top.)
2. Under it, indented by 4 spaces, the fields, in this order: `title: str`,
   `author: str`, `year: int`, and last, with its default,
   `available: bool = True` (see *Default values*).
3. Then the method, like `label` in *Dataclasses*: `def label(self):`,
   returning `f"{self.title} by {self.author} ({self.year})"`.
4. Save, try the examples above, then check. Task 1 gets its ✓.

### Task 2: Members and a library

A **member** has a `name` and a list of `loans` (the books they've borrowed:
you'll fill it in Task 4). The **library** holds a list of books and a list of
members.

```python
>>> library = Library()
>>> library.add_book(Book("Emma", "Jane Austen", 1815))
>>> library.add_book(Book("Dune", "Frank Herbert", 1965))
>>> library.add_book(Book("Persuasion", "Jane Austen", 1817))
>>> library.add_member(Member("Ada"))
>>> library.members
[Member(name='Ada', loans=[])]
>>> library.find_by_author("Jane Austen")
[Book(title='Emma', author='Jane Austen', year=1815, available=True), Book(title='Persuasion', author='Jane Austen', year=1817, available=True)]
```

1. Under `# Task 2: write the Member dataclass here.`, write a `Member`
   dataclass with two fields: `name: str`, and
   `loans: list = field(default_factory=list)`, so each member gets their own
   new list (see *Lists as defaults*).
2. In `class Library`, write `__init__`: replace `raise NotImplementedError`
   with `self.books = []` and `self.members = []`. Every new library gets two
   new, empty lists of its own. Keep the `self.` (see *self*).
3. `add_book(self, book)` adds the book to the library's list:
   `self.books.append(book)`. It changes the library and gives back nothing.
   `add_member(self, member)` does the same with `self.members`.
4. `find_by_author(self, author)` gives back a **new** list of the books by
   that author, like `films_by` in *Methods that change the object*: start
   with `found = []`, loop over `self.books`, append each book whose `author`
   is `== author`, and return `found` after the loop. Append the Book objects
   themselves, not their titles.
5. Try the examples. Then check that two libraries don't share their books:

   ```python
   >>> a = Library()
   >>> b = Library()
   >>> a.add_book(Book("Dune", "Frank Herbert", 1965))
   >>> b.books
   []
   ```

   `b` should have no books. Then check.
6. **Set-up lines for the rest of the project.** Every time you restart
   `python -i`, your objects are gone. Later examples need a library with books
   and members in it, so copy these lines and paste them at the `>>>` prompt
   after each restart (`date` and `json` are already imported by your file):

   ```python
   library = Library()
   library.add_book(Book("Emma", "Jane Austen", 1815))
   library.add_book(Book("Dune", "Frank Herbert", 1965))
   library.add_book(Book("Persuasion", "Jane Austen", 1817))
   library.add_member(Member("Ada"))
   library.add_member(Member("Grace"))
   ```

   They need Tasks 1 and 2 to work. Python runs each pasted line as if you had
   typed it. The examples in Tasks 3 to 6 start from this library.

### Task 3: Find a book or a member

Looking something up that isn't there is a problem the library should explain.
Write your own error class, and two methods that find things or raise it:

```
>>> library.find_book("Emma")
Book(title='Emma', author='Jane Austen', year=1815, available=True)
>>> library.find_book("Nope")
Traceback (most recent call last):
  ...
LibraryError: no book called 'Nope'
>>> library.find_member("Zed")
Traceback (most recent call last):
  ...
LibraryError: no member called 'Zed'
```

1. Under `# Task 3: write the LibraryError class here.`, at the left edge:

   ```python
   class LibraryError(Exception):
       """Something the library can't do."""
   ```

2. `find_book(self, title)`: like `find` in *Raising errors from methods*.
   Loop over `self.books` and `return book` when `book.title == title`. After
   the loop, lined up with `for`, raise
   `LibraryError(f"no book called '{title}'")`.
3. `find_member(self, name)`: the same, over `self.members`, comparing
   `member.name`, and raising `LibraryError(f"no member called '{name}'")`.
4. Compare with `==`, not `is` (see *Comparing objects*). Try both methods on a
   name that's there and one that isn't, then check.

### Task 4: Lend and return books

Now the library can lend. A **loan** records which book a member has, and the
day it's due back: `LOAN_DAYS` (14) days after the day it was lent. The day
comes in as a parameter, `today`, a date (see *Dates*). The examples start
from the set-up lines at the end of Task 2:

```python
>>> library.lend("Dune", "Ada", date(2024, 3, 1))
Loan(title='Dune', due=datetime.date(2024, 3, 15))
>>> library.find_member("Ada")
Member(name='Ada', loans=[Loan(title='Dune', due=datetime.date(2024, 3, 15))])
>>> library.find_book("Dune").available
False
>>> library.return_book("Dune")
>>> library.find_member("Ada").loans
[]
```

1. Under `# Task 4: write the Loan dataclass here.`, write a `Loan` dataclass
   with two fields: `title: str` and `due: date`.
2. `lend(self, title, member_name, today)`. First **check** everything, without
   changing anything (see *Raising errors from methods*):
   - `book = self.find_book(title)` and `member = self.find_member(member_name)`.
     They raise `LibraryError` for you if the book or member isn't there. Call
     them through `self`, on this library, not on the class `Library`.
   - If `not book.available`, raise
     `LibraryError(f"'{title}' is already on loan")`.
3. Then **change**: make the loan,
   `loan = Loan(title, today + timedelta(days=LOAN_DAYS))`, append it to
   `member.loans`, set `book.available = False`, and `return loan`. Use the
   `today` you were given, never `date.today()`.
4. `return_book(self, title)`: find the book with `self.find_book(title)`.
   Then loop over `self.members` and, inside that, over each `member.loans`.
   When `loan.title == title`, take it off with `member.loans.remove(loan)`,
   set `book.available = True`, and `return` straight away (a `return` on its
   own stops the method: see *Functions*. Removing and then stopping is safe:
   see *Changing a list while looping over it*).
5. If the loops finish without finding it, nobody has the book: after them,
   raise `LibraryError(f"'{title}' isn't on loan")`.
6. Try lending a book twice, lending to a stranger, and returning a book
   that's on the shelf: each should raise `LibraryError`. Check.

### Task 5: Charge overdue fines

A book that comes back late costs `FINE_PER_DAY` (25) cents for each day after
its due date. `fines(today)` shows who owes what, in cents, and
`settle(member_name, today)` is a member returning everything they have and
being told their fine (again from the set-up lines in Task 2):

```python
>>> library.lend("Dune", "Ada", date(2024, 3, 1))
Loan(title='Dune', due=datetime.date(2024, 3, 15))
>>> library.fines(date(2024, 3, 15))
{}
>>> library.fines(date(2024, 3, 20))
{'Ada': 125}
>>> library.settle("Ada", date(2024, 3, 20))
125
>>> library.fines(date(2024, 3, 20))
{}
```

1. `fines(self, today)`: start with `owed = {}`. Loop over `self.members`
   and, inside, over each member's `loans`.
2. For each loan, `days_late = (today - loan.due).days` (see *Dates*). Only if
   `days_late > 0` is the book late: a book due today isn't late yet.
3. A member can have more than one late book, so **add** each fine to what
   they already owe, the way you counted words:
   `owed[member.name] = owed.get(member.name, 0) + days_late * FINE_PER_DAY`.
4. Return `owed` after the loops. Members who owe nothing aren't in it.
5. `settle(self, member_name, today)`: find the member with
   `self.find_member(member_name)`. Work out their fine **first**, while the
   books are still out: `fine = self.fines(today).get(member_name, 0)`.
6. Then return each of their books with `self.return_book(loan.title)`.
   `return_book` removes the loan from `member.loans`, the list you're looping
   over, so loop over a copy: `for loan in list(member.loans):` (see
   *Changing a list while looping over it*). Last, `return fine`.
7. Try the examples, and a member with two late books. Check.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-classes: complete the library system"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed.

### Task 6: Save and load the library

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

A library that forgets everything when the program stops isn't much use.
`to_dict()` turns the whole library into plain dictionaries and lists, ready
for `json.dumps()`, and `library_from_dict(data)` builds a new `Library` from
them, exactly as it was (again from the set-up lines in Task 2):

```python
>>> library.lend("Dune", "Ada", date(2024, 3, 1))
Loan(title='Dune', due=datetime.date(2024, 3, 15))
>>> data = library.to_dict()
>>> data["members"]
[{'name': 'Ada', 'loans': [{'title': 'Dune', 'due': '2024-03-15'}]}, {'name': 'Grace', 'loans': []}]
>>> copy = library_from_dict(json.loads(json.dumps(data)))
>>> copy.find_member("Ada")
Member(name='Ada', loans=[Loan(title='Dune', due=datetime.date(2024, 3, 15))])
```

1. `to_dict(self)`: build a list with one dictionary per book,
   `{"title": book.title, "author": book.author, "year": book.year, "available": book.available}`.
2. Build a list with one dictionary per member: `{"name": member.name, "loans": loans}`,
   where `loans` is a list with one dictionary per loan:
   `{"title": loan.title, "due": loan.due.isoformat()}`. JSON has no dates, so
   the due date is saved as text (see *Dates*).
3. Return `{"books": books, "members": members}`. Check that
   `json.dumps(library.to_dict())` works.
4. `library_from_dict(data)` is a plain function, outside the class. Start
   with `library = Library()`. For each `item` in `data["books"]`, add
   `Book(item["title"], item["author"], item["year"], item["available"])`.
5. For each `item` in `data["members"]`, make `member = Member(item["name"])`,
   append a `Loan(loan["title"], date.fromisoformat(loan["due"]))` to
   `member.loans` for each saved loan, then add the member. Return `library`.
6. To save to a file, you already know how:
   `path.write_text(json.dumps(library.to_dict(), indent=2))`, and
   `library_from_dict(json.loads(path.read_text()))` to load it. Check, then
   commit and push:

   ```bash
   git add -A
   git commit -m "python-classes: save and load the library"
   git push
   ```

## What you built

![The workshop has become a lending aviary: a long perch rail of brass songbirds, each with its own gem, and at the counter a keeper takes a bird back from a visitor whose basket holds an hourglass that has run out, a few coins beside it, while a second visitor waits with her own empty basket, the way your Library holds its books and members, each member keeps their own loans, and a loan past its due date costs a fine.](images/what-you-built.webp)

A library system, built one class at a time. `Book`, `Member` and `Loan` are
your plans, and every object made from them keeps its own values: each book
its own `available`, each member their own `loans` list, like each visitor's
own basket, and each loan its own `due` date, like the hourglass. One
`Library` object holds them all, like the keeper with the perch rail, and it
keeps the rules. `lend` checks everything first and only then changes
anything: the book stops being `available`, and a new `Loan` lands in that
member's list and nobody else's. `fines` compares every loan's `due` with the
`today` you hand it, and `settle` takes a member's books back and tells them
what they owe.

**Something to think about:** your library knows a book by its title and a
member by their name, and a `Loan` remembers only the title. A real library
owns three copies of *Dune*, and has two members called Ada. Which of your
methods would go wrong first? What would you give every book and every
member so they can always be told apart, and who should hand those out?
