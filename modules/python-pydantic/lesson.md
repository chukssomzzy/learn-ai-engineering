# Type hints and Pydantic

Data from outside your program is messy. A partner shop sends you its orders
every night, and some of them look like this:

```
{"order_id": "1002", "email": "grace@example.com", "item": "Emma", "quantity": "2", "ordered_on": "2026-03-01"}
{"order_id": 1003, "email": "linus@example.com", "item": "Persuasion", "quantity": -1, "ordered_on": "2026-03-02"}
{"order_id": 1004, "email": "margaret@example.com", "item": "", "quantity": 1, "ordered_on": "03/02/2026"}
```

Numbers written as text, a quantity below zero, an empty item, a date in the
wrong shape. In this module you'll learn to **describe** what good data looks
like, with **type hints**, and let a library called **Pydantic** check every
record against that description. You'll build a checker for the partner's
export that keeps the good orders and reports every problem, with its line
number:

```
line 3: quantity: Input should be greater than 0
line 4: item: String should have at least 1 character
line 4: ordered_on: Input should be a valid date or datetime, invalid character in year
```

This matters far beyond orders. Later in the course, a language model will
send your program JSON, and it will get it wrong sometimes. You'll check its
answers with exactly the tools from this module.

Start the module now, so your files are ready while you read:

```bash
uv run course start python-pydantic
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: Python shows the `...` for you, and you press Enter on an empty `...`
  line to run the block.
- Commands like `uv ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file. In this lesson you can also type
  them straight in at the `>>>` prompt, line by line, keeping the indentation.
  Press Enter on the empty `...` line at the end to finish a class.

**Start the prompt with `uv run python`, not plain `python`.** Pydantic is
installed in the course's own environment, and `uv run` is what uses it. Plain
`python` may say `ModuleNotFoundError: No module named 'pydantic'`. Check that
it's there (your version may be newer; anything starting with 2 is right):

```bash
uv run python -c "import pydantic; print(pydantic.VERSION)"
```

```
2.14.4
```

The examples build on each other, so type them at **one** prompt, in order.
If you `exit()` by mistake, see *Lost your session? Paste this*, which comes
right after *Rules with Field*.

## Messy data from outside

In *Errors and exceptions* you checked a settings dictionary by hand: is
`port` there, is it text, is it a whole number, is it in range? Each rule was
an `if` with its own `raise`. For five fields, that's a page of code, and
every new field means more of it.

There's a better way: **describe** what good data looks like, and let a
library do the checking:

- `order_id` is a whole number.
- `email` is text.
- `quantity` is a whole number, more than 0.
- `ordered_on` is a date.
- `shipped_on` is a date, or nothing yet.

![At the open door of a lantern-lit workshop, a tall brass doorkeeper with a blue drawing of a jar clipped to its chest unwraps one of the jars just delivered on a cart and finds it whole and glowing, while inside an explorer shelves the ones it let in and outside a dark, cracked one waits to go back with a coral ribbon tied at the crack: you describe once what good data looks like, and everything that comes from outside is checked against that description at the door.](images/checked-at-the-door.webp)

Python already has a way to write "is a whole number": **type hints**. You
met them in dataclasses (`title: str`). Pydantic reads them, and checks the
data against them.

## Type hints

A **type hint** says what type a value should be. On a function, you write
one after each parameter, with a colon, and one for what it gives back, after
an arrow `->`:

```python
def double(n: int) -> int:
    return n * 2
```

Read it as "`double` takes `n`, a whole number, and gives back a whole
number". The hints are part of the `def` line; the body is the same as ever.

```python
>>> double(21)
42
```

A few more:

```python
def greet(name: str, excited: bool = False) -> str:
    if excited:
        return f"Hello, {name}!"
    return f"Hello, {name}."


def show(message: str) -> None:
    print(message)
```

- A parameter with a default has the hint first, then the default:
  `excited: bool = False`.
- `-> None` means "gives back nothing": the function prints, or changes
  something, and has no `return` value.
- The types are the ones you know: `int`, `float`, `str`, `bool`, and classes
  like `Path`, `date` or your own `Book`.

```python
>>> greet("Ada", excited=True)
'Hello, Ada!'
```

Why bother? A hint tells the **reader** what a function expects, without
reading its body. Your **editor** reads hints too: it can warn you, before
you run anything, when you pass text where a number should go. And, as you'll
see, Pydantic uses them to check data.

## Hints for lists, dictionaries and tuples

For a list, a dictionary or a tuple, say what's **in** it, in square brackets:

- `list[str]`: a list of texts, like `["to", "be"]`.
- `dict[str, int]`: a dictionary whose keys are texts and whose values are
  whole numbers, like `{"to": 2}`. Key type first, then value type.
- `tuple[int, str]`: exactly two values, a whole number then a text, like
  `(3, "Dune")`.

```python
def count_words(words: list[str]) -> dict[str, int]:
    counts = {}
    for word in words:
        counts[word] = counts.get(word, 0) + 1
    return counts
```

```python
>>> count_words(["to", "be", "or", "not", "to", "be"])
{'to': 2, 'be': 2, 'or': 1, 'not': 1}
```

In *Text processing*, `split_email` gave back two values at once, as a
**tuple**. A tuple's hint lists what's in it, in order: a function that gives
back a list of texts and a count has `-> tuple[list[str], int]`. Hints nest:
the brackets inside the brackets say what's in each part.

## Values that may be missing: None

Sometimes there's no value: a book that isn't on loan has no due date, an
order that hasn't shipped has no shipping date. You've used `None` for that.
In a hint, write `| None` after the type:

```python
def find_email(name: str, emails: dict[str, str]) -> str | None:
    return emails.get(name)
```

`str | None` reads "a str, or None". `|` is said "or". Here it says: "you get
the email, or `None` if there isn't one", so the caller knows to check.

```python
>>> emails = {"Ada": "ada@example.com"}
>>> find_email("Ada", emails)
'ada@example.com'
>>> print(find_email("Grace", emails))
None
```

(In older code you'll see `Optional[str]`, from `typing`. It means the same
as `str | None`.)

## What hints don't do

Here's the surprise: **Python doesn't check hints.** They're notes. Watch:

```python
>>> double("ab")
'abab'
```

`double` says it takes an `int`, you gave it text, and Python ran it anyway:
`"ab" * 2` is `"abab"`. No error. Python keeps the hints, though, where
programs can read them:

```python
>>> double.__annotations__
{'n': <class 'int'>, 'return': <class 'int'>}
```

That's the trick Pydantic uses. You write a class with type hints, Pydantic
reads them, and checks every value against them when an object is made. Hints
alone change nothing when the program runs; Pydantic turns them into checks.

![The same workshop door with no doorkeeper: the blue drawing of a jar is only pinned to the doorpost, a visitor walks in right by it carrying a dark, cracked jar, and another dark one already sits among the glowing jars inside while the explorer works with their back turned, the way a type hint says what a value should be while Python runs the code anyway, until something like the doorkeeper reads the hint and checks by it.](images/a-note-by-the-door.webp)

## Your first model

A Pydantic **model** is a class that checks its data. It looks almost like a
dataclass:

```python
from datetime import date

from pydantic import BaseModel


class Ticket(BaseModel):
    film: str
    seats: int
    day: date
```

- `from pydantic import BaseModel` brings in Pydantic's base class.
- `class Ticket(BaseModel):` says "a `Ticket` is a kind of `BaseModel`" (the
  same idea as `class SettingsError(Exception):`). That's what gives `Ticket`
  its checking. There's no `@dataclass` line.
- Each line like `film: str` is a **field**: a name and its type hint, just
  as in a dataclass. Every field needs a hint.

Make a ticket by naming each value:

```python
>>> ticket = Ticket(film="Alien", seats=2, day=date(2026, 3, 1))
>>> ticket
Ticket(film='Alien', seats=2, day=datetime.date(2026, 3, 1))
>>> ticket.seats
2
>>> print(ticket)
film='Alien' seats=2 day=datetime.date(2026, 3, 1)
```

The fields are attributes, like in any object: `ticket.film`, `ticket.day`.

**Name every value.** A dataclass let you give the values in order; a model
doesn't:

```python
>>> Ticket("Alien", 2, date(2026, 3, 1))
Traceback (most recent call last):
  ...
TypeError: BaseModel.__init__() takes 1 positional argument but 4 were given
```

## Pydantic converts what it safely can

Here's where a model earns its keep. Give it text that clearly means a number
or a date, and it **converts** it:

```python
>>> Ticket(film="Alien", seats="2", day="2026-03-01")
Ticket(film='Alien', seats=2, day=datetime.date(2026, 3, 1))
```

`"2"` became the number `2`, and `"2026-03-01"` became a real `date`. A whole
number written with a point, like `2.0`, becomes `2` too. That's exactly what
you need for data from files and the web, where numbers often arrive as text.

But Pydantic only converts when **nothing could be lost or misread**. It
refuses:

| Field | Value | Why it's refused |
|---|---|---|
| `seats: int` | `"two"` | text that isn't a number |
| `seats: int` | `2.5` | a whole number can't keep the `.5` |
| `film: str` | `12` | a number isn't turned into text |
| `day: date` | `"01/03/2026"` | is that 1 March or 3 January? Dates must be `YYYY-MM-DD` |

Each refusal is an error, a `ValidationError`. Here's one:

```python
>>> Ticket(film="Alien", seats="two", day="2026-03-01")
Traceback (most recent call last):
  ...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Ticket
seats
  Input should be a valid integer, unable to parse string as an integer [type=int_parsing, input_value='two', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/int_parsing
```

You'll learn to read it in *ValidationError*. First, more ways to describe a
field.

## Defaults and optional fields

A field can have a default, used when the value is missing. A ticket may come
with a note, but most don't:

```python
class Ticket(BaseModel):
    film: str
    seats: int
    day: date
    note: str | None = None
```

```python
>>> Ticket(film="Alien", seats=2, day="2026-03-01")
Ticket(film='Alien', seats=2, day=datetime.date(2026, 3, 1), note=None)
>>> Ticket(film="Alien", seats=2, day="2026-03-01", note="aisle seat")
Ticket(film='Alien', seats=2, day=datetime.date(2026, 3, 1), note='aisle seat')
```

**`| None` is not the same as optional.** `note: str | None` only says None
is *allowed*. Without `= None`, the field is still **required**:

```python
class Draft(BaseModel):
    note: str | None
```

```python
>>> Draft(note=None)
Draft(note=None)
>>> Draft()
Traceback (most recent call last):
  ...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Draft
note
  Field required [type=missing, input_value={}, input_type=dict]
    For further information visit https://errors.pydantic.dev/2.14/v/missing
```

So for "may be missing", write both: `note: str | None = None`.

**A list default is safe here.** In a dataclass, `items: list = []` was
refused, because every object would share one list. Pydantic makes a fresh
copy of the default for each object, so you can write it directly:

```python
class Basket(BaseModel):
    items: list[str] = []
```

```python
>>> first = Basket()
>>> second = Basket()
>>> first.items.append("Dune")
>>> second.items
[]
```

(*Nested models, lists and fixed choices* shows `Field(default_factory=list)`,
another way to write the same thing.)

## Rules with Field

A type says what **kind** of value a field holds. Often you need more: seats
must be more than 0, a film title can't be empty. Say so with `Field`:

```python
from pydantic import Field


class Ticket(BaseModel):
    film: str = Field(min_length=1)
    seats: int = Field(gt=0)
    day: date
    note: str | None = None
```

`seats: int = Field(gt=0)` reads "seats is a whole number, greater than 0".
The rules you'll use most:

| Rule | Means | Example |
|---|---|---|
| `gt=0` | **g**reater **t**han 0 | 1 is fine, 0 isn't |
| `ge=0` | **g**reater than or **e**qual to 0 | 0 is fine, -1 isn't |
| `lt=10`, `le=10` | less than, less than or equal to | |
| `min_length=1` | text (or a list) at least this long | `""` isn't fine |
| `max_length=50` | text (or a list) at most this long | |

A rule and a default go together like this: `seats: int = Field(default=1, gt=0)`.

```python
>>> Ticket(film="Alien", seats=0, day="2026-03-01")
Traceback (most recent call last):
  ...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Ticket
seats
  Input should be greater than 0 [type=greater_than, input_value=0, input_type=int]
    For further information visit https://errors.pydantic.dev/2.14/v/greater_than
```

The rule lives **in the model**, so every ticket ever made is checked, by any
code, anywhere. That's the point: you write a rule once.

## Lost your session? Paste this

You now have the `Ticket` that most later examples use. If you ever `exit()`
by mistake, you don't have to type everything again. Make a file called
`practice.py` in the course folder (in your editor: new file, paste, save).
Think of it as a bookmark: it holds the code from the lesson so far, not the
explaining.

```python
# practice.py: the lesson's examples, ready to use
from datetime import date

from pydantic import BaseModel, Field, ValidationError


class Ticket(BaseModel):
    film: str = Field(min_length=1)
    seats: int = Field(gt=0)
    day: date
    note: str | None = None


ticket = Ticket(film="Alien", seats=2, day=date(2026, 3, 1))
export = '{"film": "Alien", "seats": 2, "day": "2026-03-01"}\n\n{"film": "Up", "seats": 0, "day": "2026-03-02"}\n'
lines = export.splitlines()
```

Then run `uv run python -i practice.py`. You get a `>>>` prompt with `Ticket`,
a `ticket`, and the `lines` from *JSON Lines*, ready for any section from
*ValidationError* onwards. (Sections before this one build `Ticket` up a
field at a time, so type those again from the top.)

## ValidationError

When anything is wrong, Pydantic raises **one** `ValidationError` that lists
**every** problem it found. It doesn't stop at the first one:

```python
>>> Ticket(film="", seats="lots", day="soon")
Traceback (most recent call last):
  ...
pydantic_core._pydantic_core.ValidationError: 3 validation errors for Ticket
film
  String should have at least 1 character [type=string_too_short, input_value='', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/string_too_short
seats
  Input should be a valid integer, unable to parse string as an integer [type=int_parsing, input_value='lots', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/int_parsing
day
  Input should be a valid date or datetime, input is too short [type=date_from_datetime_parsing, input_value='soon', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/date_from_datetime_parsing
```

It's long, but it has a pattern. Read it top down:

- `3 validation errors for Ticket`: how many problems, and in which model.
- Then three lines for each problem:
  1. The **field**: `film`.
  2. **What's wrong**, in a sentence: `String should have at least 1 character`.
     In square brackets: the kind of problem (`type=string_too_short`), and the
     value that was refused (`input_value=''`).
  3. A web page that explains this kind of problem. (The `2.14` in it is the
     Pydantic version.)
- The first line, `pydantic_core._pydantic_core.ValidationError`, is the
  error's full name. In your code it's just `ValidationError`.

To handle it, catch it like any error. Import it from `pydantic`:

```python
>>> from pydantic import ValidationError
>>> try:
...     Ticket(film="Alien", seats=0, day="2026-03-01")
... except ValidationError as err:
...     print("refused:", err.error_count(), "problem")
...
refused: 1 problem
```

A `ValidationError` is a kind of `ValueError`, so `except ValueError:` would
catch it too. Don't: it would also catch every *other* `ValueError`,
including ones that are bugs in your own code. Catch exactly
`ValidationError` (see *Catch only the errors you expect* in *Errors and
exceptions*).

## Reading a ValidationError

The printed text is for a person at a terminal. For your program, the error
has the same problems as data: `err.errors()` gives a list with one dictionary
per problem.

```python
>>> try:
...     Ticket(film="", seats=0, day="2026-03-01")
... except ValidationError as caught:
...     err = caught
...
>>> err.error_count()
2
>>> err.errors(include_url=False)
[{'type': 'string_too_short', 'loc': ('film',), 'msg': 'String should have at least 1 character', 'input': '', 'ctx': {'min_length': 1}}, {'type': 'greater_than', 'loc': ('seats',), 'msg': 'Input should be greater than 0', 'input': 0, 'ctx': {'gt': 0}}]
```

(`err = caught` keeps the error after the `except` block ends, so you can look
at it. `include_url=False` leaves out the web link, to keep this short.)

Each problem has these keys:

| Key | What it is | Example |
|---|---|---|
| `"loc"` | **where**: which field. A tuple. | `('seats',)` |
| `"msg"` | **what's wrong**, as a sentence for people | `'Input should be greater than 0'` |
| `"type"` | the kind of problem, as a short code for programs | `'greater_than'` |
| `"input"` | the value that was refused | `0` |
| `"ctx"` | extra details, only for some problems | `{'gt': 0}` |

Why is `loc` a tuple, `('seats',)`, and not just `'seats'`? A model can hold
another model (an order with an address in it), and then the place of a
problem is a path: `('address', 'city')`. You'll build one in *Nested models,
lists and fixed choices*. To turn any `loc` into one text, join its parts
with dots. The square brackets are a list comprehension (from *Lists and
loops in depth*) that turns each part into text first, because a part can be
a number (the position in a list):

```python
>>> for problem in err.errors():
...     where = ".".join([str(part) for part in problem["loc"]])
...     print(f"{where}: {problem['msg']}")
...
film: String should have at least 1 character
seats: Input should be greater than 0
```

Short, readable, one line per problem: that's what you'll want in a report.

Two more ways to get at the same problems. `str(err)` is the long text Python
prints, as you've seen. `err.json()` is the list from `err.errors()` written
as JSON text, with each `loc` as a list: use it when you must send the
problems to another program. Later in the course, you'll send them back to a
language model, so it can fix its answer.

## From dictionaries and JSON text

So far you've made tickets by naming the values. Data from outside arrives in
one piece instead: a **dictionary** (for example from `json.loads`), or
**JSON text** (a line from a file, the body of a web reply). A model has a
method for each:

- `Ticket.model_validate(data)` checks a dictionary and gives back a `Ticket`.
- `Ticket.model_validate_json(text)` reads JSON text **and** checks it, in one
  step.

```python
>>> data = {"film": "Alien", "seats": "2", "day": "2026-03-01"}
>>> Ticket.model_validate(data)
Ticket(film='Alien', seats=2, day=datetime.date(2026, 3, 1), note=None)
>>> Ticket.model_validate_json('{"film": "Alien", "seats": 2, "day": "2026-03-01"}')
Ticket(film='Alien', seats=2, day=datetime.date(2026, 3, 1), note=None)
```

Both are called on the **class**, `Ticket.`, because there's no ticket yet:
they're what makes one. Both raise `ValidationError` for bad data. And
`model_validate_json` raises it for text that isn't JSON at all, so one
`except ValidationError` covers everything that can be wrong with a line:

```python
>>> try:
...     Ticket.model_validate_json("not json")
... except ValidationError as caught:
...     err = caught
...
>>> err.errors(include_url=False)
[{'type': 'json_invalid', 'loc': (), 'msg': 'Invalid JSON: expected ident at line 1 column 2', 'input': 'not json', 'ctx': {'error': 'expected ident at line 1 column 2'}}]
```

Look at `loc`: it's `()`, an **empty** tuple. The problem isn't in one field;
it's the whole record. JSON that's fine but isn't an object, like `[1, 2]`,
also has an empty `loc`, with the message `'Input should be an object'`. When
you build `"field: why"` texts, a problem with an empty `loc` has no field to
name: just use its message.

Any keys the model doesn't have are left out quietly:
`Ticket.model_validate({"film": "Alien", "seats": 2, "day": "2026-03-01", "price": 9})`
gives a ticket with no `price`. You only get the fields you described. So a
model with **no fields at all** accepts any dictionary and quietly gives back
an empty model, like `Order()`. That looks like success, but nothing was checked.

## Back to plain data: model_dump

The other way round, a model turns back into plain data:

```python
>>> ticket = Ticket(film="Alien", seats=2, day=date(2026, 3, 1))
>>> ticket.model_dump()
{'film': 'Alien', 'seats': 2, 'day': datetime.date(2026, 3, 1), 'note': None}
>>> ticket.model_dump(mode="json")
{'film': 'Alien', 'seats': 2, 'day': '2026-03-01', 'note': None}
>>> ticket.model_dump_json()
'{"film":"Alien","seats":2,"day":"2026-03-01","note":null}'
```

- `model_dump()` gives a dictionary. The date is still a `date` object.
- `model_dump(mode="json")` gives a dictionary ready for JSON: the date is
  text.
- `model_dump_json()` gives JSON text, all on one line, with no spaces.

`json.dumps(ticket.model_dump())` crashes, because `json` doesn't know what a
date is:

```python
>>> import json
>>> json.dumps(ticket.model_dump())
Traceback (most recent call last):
  ...
TypeError: Object of type date is not JSON serializable
```

Let Pydantic write the JSON with `model_dump_json()`. And what it writes, it
can read back:

```python
>>> Ticket.model_validate_json(ticket.model_dump_json()) == ticket
True
```

## Nested models, lists and fixed choices

Real data has shape: an order has an address and a list of items, and a status
that can only be one of a few words. Three more tools describe that. Your
project's `Order` is flat, so you won't need them there. But the answers a
language model sends later have exactly this shape.

**A model can be the type of a field.** A customer has an address, and the
address has rules of its own:

```python
class Address(BaseModel):
    street: str
    city: str = Field(min_length=1)


class Customer(BaseModel):
    name: str
    address: Address
```

`address: Address` is a type hint like any other, and `Address` is a model.
Write the address as a dictionary inside the dictionary, and Pydantic checks
it against `Address`:

```python
>>> Customer.model_validate({"name": "Ada", "address": {"street": "1 High St", "city": "Leeds"}})
Customer(name='Ada', address=Address(street='1 High St', city='Leeds'))
```

When the inner part is wrong, the `loc` is a path: the outer field, then the
inner one:

```python
>>> try:
...     Customer.model_validate({"name": "Ada", "address": {"street": "1 High St", "city": ""}})
... except ValidationError as caught:
...     err = caught
...
>>> err.errors(include_url=False)[0]["loc"]
('address', 'city')
>>> for problem in err.errors():
...     where = ".".join([str(part) for part in problem["loc"]])
...     print(f"{where}: {problem['msg']}")
...
address.city: String should have at least 1 character
```

That's the join from *Reading a ValidationError*: it already gives
`address.city`.

**A list of models.** Write the model inside `list[...]`, as you would
`list[str]`. Each item is checked:

```python
class Line(BaseModel):
    title: str
    price: float = Field(gt=0)


class Parcel(BaseModel):
    items: list[Line]
```

```python
>>> try:
...     Parcel.model_validate({"items": [{"title": "Dune", "price": 0}, {"title": "Emma", "price": 5}]})
... except ValidationError as caught:
...     err = caught
...
>>> err.errors(include_url=False)[0]["loc"]
('items', 0, 'price')
```

Now the path has three parts: the field `items`, the **position** in the list
(`0` is the first item), and the field `price`. Joined with dots, it's
`items.0.price`: the price of the first item. That's why the join turns each
part into text first.

**A fixed set of choices.** `Literal` lists the only values a field may have.
Import it from `typing`:

```python
from typing import Literal


class Parcel(BaseModel):
    items: list[Line]
    status: Literal["new", "shipped"] = "new"
```

```python
>>> Parcel(items=[], status="shipped").status
'shipped'
>>> try:
...     Parcel(items=[], status="lost")
... except ValidationError as caught:
...     print(caught.errors(include_url=False)[0]["msg"])
...
Input should be 'new' or 'shipped'
```

The value must match exactly: `"Shipped"` with a capital is refused too.
`Literal` is how you say "one of these words" so that a typo can't get in.

**A list that starts empty.** Give a parcel `tags`, which most parcels don't
have. You met `= []` in *Defaults and optional fields*. The other way is
`Field(default_factory=...)`, which takes a **function**, without brackets.
Pydantic calls it to make a fresh default for each parcel. It's the same idea
as `field(default_factory=list)` in *Lists as defaults*, in *Classes and
dataclasses*.

```python
class Parcel(BaseModel):
    items: list[Line]
    status: Literal["new", "shipped"] = "new"
    tags: list[str] = Field(default_factory=list)
```

```python
>>> parcel = Parcel.model_validate({"items": [{"title": "Dune", "price": "9.5"}]})
>>> parcel
Parcel(items=[Line(title='Dune', price=9.5)], status='new', tags=[])
>>> parcel.model_dump_json()
'{"items":[{"title":"Dune","price":9.5}],"status":"new","tags":[]}'
```

The text `"9.5"` became the number `9.5`, inside the list, inside the model.
The same tools work on every level, and the model turns back into JSON the
way it came in.

## Validate at the boundary

The **boundary** of your program is where data comes in from outside: a file
someone sent you, a web reply, a form, and later in the course, an answer from
a language model. You don't control that data, so you can't trust it.

The habit: **check it once, at the boundary, by turning it into a model.**

- Raw data comes in: dictionaries, JSON text.
- Straight away, `Order.model_validate_json(line)`. Good data becomes an
  `Order`; bad data becomes a `ValidationError` with its reasons.
- From then on, the rest of your program only ever sees `Order` objects, and
  can trust them: `order.quantity` **is** a whole number above 0, always. No
  more `isinstance` checks scattered around.

Two things follow:

- **Put the rules in the model**, not in `if` statements next to the code
  that reads the file. A rule in the model is checked everywhere an `Order` is
  made. An `if` somewhere else is skipped by the next piece of code that makes
  one.
- **Keep the reasons.** Whoever sent the bad data needs to know what to fix.
  "line 4: quantity: Input should be greater than 0" is useful. "bad record"
  isn't.

One warning: Pydantic checks when an object is **made**. Changing a field
later isn't checked:

```python
>>> ticket.seats = "lots"
>>> ticket.seats
'lots'
```

So treat a model as finished once it's made. If a value must change, make a
new object through the model, and it's checked again.

## JSON Lines

The partner's export is a **JSON Lines** file, ending in `.jsonl`: one JSON
object per line. It's a common way to send many records, because one broken
line doesn't spoil the others, and a program can read it a line at a time.

Here's a small one, as a string, to practise on:

```python
>>> export = '{"film": "Alien", "seats": 2, "day": "2026-03-01"}\n\n{"film": "Up", "seats": 0, "day": "2026-03-02"}\n'
>>> lines = export.splitlines()
>>> lines
['{"film": "Alien", "seats": 2, "day": "2026-03-01"}', '', '{"film": "Up", "seats": 0, "day": "2026-03-02"}']
```

`splitlines()` (from *Files and paths*) gives one string per line, without
the `\n`. For a file, `path.read_text(encoding="utf-8").splitlines()` gives
the same. Line 2 is **blank**: exports often have one, at least at the end.

To say where a problem is, you need each line's **number**. People and
editors count lines from 1, so start `enumerate` at 1. And skip a blank line
with `continue`, but let `enumerate` still count it, so the numbers after it
stay right:

```python
>>> for number, line in enumerate(lines, start=1):
...     if line.strip() == "":
...         continue
...     print(number, line)
...
1 {"film": "Alien", "seats": 2, "day": "2026-03-01"}
3 {"film": "Up", "seats": 0, "day": "2026-03-02"}
```

The second ticket is on line 3 of the file, so it's reported as line 3, even
though it's the second ticket. `line.strip() == ""` is true for an empty line
and for a line of only spaces.

## One bad line shouldn't stop the rest

Line 3's ticket has 0 seats. Validate each line in the loop, and that line
stops everything:

```python
>>> for number, line in enumerate(lines, start=1):
...     if line.strip() == "":
...         continue
...     print(number, Ticket.model_validate_json(line).film)
...
1 Alien
Traceback (most recent call last):
  ...
pydantic_core._pydantic_core.ValidationError: 1 validation error for Ticket
seats
  Input should be greater than 0 [type=greater_than, input_value=0, input_type=int]
    For further information visit https://errors.pydantic.dev/2.14/v/greater_than
```

In a real export with a thousand lines, the first bad one would stop the
other 999. Put the `try` **inside** the loop, around the one line that
validates. Then a bad line is caught, noted, and the loop carries on to the
next line:

```python
>>> for number, line in enumerate(lines, start=1):
...     if line.strip() == "":
...         continue
...     try:
...         ticket = Ticket.model_validate_json(line)
...     except ValidationError as caught:
...         print(number, "refused:", caught.error_count(), "problem")
...         continue
...     print(number, ticket.film)
...
1 Alien
3 refused: 1 problem
```

A `try` **around** the whole loop would catch the error too, but by then the
loop is over: the lines after the bad one are never read.

Catch only `ValidationError`. `except Exception:` would "work", and also turn
every bug in your own code (a typo in a variable name, say) into a "bad
line", hiding it from you.

## Rules of your own: validators

Some rules aren't about one value's type or size. "An email has exactly one
@" or "the children on a booking can't outnumber the seats" need code. You
write that code in a **validator**: a method in the model that Pydantic calls
while it checks.

**A field validator checks one field.**

```python
from pydantic import field_validator


class Ticket(BaseModel):
    film: str = Field(min_length=1)
    seats: int = Field(gt=0)
    day: date
    note: str | None = None
    @field_validator("film")
    @classmethod
    def tidy_film(cls, value: str) -> str:
        value = value.strip()
        if value == "":
            raise ValueError("film can't be only spaces")
        return value
```

- `@field_validator("film")` says which field this method checks.
- `@classmethod`, on the next line, is part of the recipe. It makes the method
  belong to the **class**, `Ticket`, not to one ticket, like
  `Ticket.model_validate`: Pydantic calls it while a ticket is still being
  made. The first parameter, `cls`, is that class (the way `self` is one
  ticket). You won't use `cls`, but the method needs it there.
- `value` is the field's value **after** its type and rules were checked, so
  here it's already a `str` of at least 1 character.
- To refuse it, **raise `ValueError`** with a message. Pydantic turns it into
  a `ValidationError`, like any other problem. Raise `ValueError`, not
  `TypeError` or an error class of your own: those aren't turned into a
  `ValidationError`, and crash your program instead.
- To accept it, **return the value to keep**. You can tidy it first, as here,
  where the spaces are stripped off. Forget the `return`, and the field
  becomes `None`.

(There's usually a blank line between a model's fields and its methods. Here
there isn't, so you can type the class straight in at the prompt, where a
blank line ends it.)

```python
>>> Ticket(film="  Alien ", seats=2, day="2026-03-01").film
'Alien'
>>> try:
...     Ticket(film="   ", seats=2, day="2026-03-01")
... except ValidationError as caught:
...     print(caught.errors()[0]["loc"], caught.errors()[0]["msg"])
...
('film',) Value error, film can't be only spaces
```

Pydantic puts `Value error, ` in front of your message, so you can tell it
came from a validator.

**A model validator checks several fields together.**

```python
from pydantic import model_validator


class Booking(BaseModel):
    seats: int
    children: int = 0
    @model_validator(mode="after")
    def check_children(self):
        if self.children > self.seats:
            raise ValueError("children can't be more than seats")
        return self
```

- `mode="after"` means it runs **after** every field has been checked, so
  `self` is a finished `Booking` and `self.seats` is a whole number.
- It only takes `self`, so its `def` line needs no type hints here.
- Raise `ValueError` to refuse, as before.
- To accept, **`return self`**. Forget it, and `model_validate` gives back
  `None` instead of a booking.
- It only runs if every field was fine. With a bad field, you get that
  field's problem, not this one.

```python
>>> try:
...     Booking(seats=2, children=3)
... except ValidationError as caught:
...     err = caught
...
>>> err.errors(include_url=False)[0]["loc"]
()
>>> err.errors(include_url=False)[0]["msg"]
"Value error, children can't be more than seats"
```

The problem is about the booking as a whole, not one field, so its `loc` is
empty, like broken JSON.

## Old Pydantic code

Pydantic 2 renamed many things, and the old Pydantic 1 names are everywhere:
in old tutorials, in old answers online, in code that AI assistants suggest.
Most still work for now, with a warning, but they'll be removed. Write the
new names:

| Old (Pydantic 1) | New (Pydantic 2) |
|---|---|
| `order.dict()` | `order.model_dump()` |
| `order.json()` | `order.model_dump_json()` |
| `Order.parse_obj(data)` | `Order.model_validate(data)` |
| `Order.parse_raw(text)` | `Order.model_validate_json(text)` |
| `@validator("email")` | `@field_validator("email")` |
| `@root_validator` | `@model_validator(mode="after")` |
| `class Config:` inside the model | `model_config = ConfigDict(...)` |

If you see a name on the left, it's old code.

## Functions

Every task is in `work/python-pydantic/solution.py`: a model and some
functions, written the way you learned in *Your first Python functions*:

- The `def` line ends with a colon `:`, and the body is indented by 4 spaces.
- `return` gives the value back to the caller. `print()` only shows it on the
  screen, and a function that reaches its end without a `return` gives back
  `None`.
- **New in this module: type hints on the `def` line of each function you
  write** (Tasks 2 to 4). The starter's functions have none yet; each task
  asks you to add them. (The model validator in Task 5 only takes `self`,
  and needs none.)
- Later functions call earlier ones, so you write each piece once.

## Try your function

Before you ask the course to check your work, try your code yourself. Open
the prompt with your file loaded (run this from the course folder, the same
place you run `uv run course check`):

```bash
uv run python -i work/python-pydantic/solution.py
```

`-i` means "run the file, then stay at the `>>>` prompt", so `Order` and your
functions are ready. `HERE`, at the top of the file, is the folder
`solution.py` is in, so `HERE / "orders.jsonl"` is the partner's export.
Read, don't type yet: you'll run this in Task 3.

```
>>> orders, report = load_orders(HERE / "orders.jsonl")
>>> exit()
```

When a call **should** raise, you'll see a traceback at the prompt. That's
good: check the bottom says what you meant it to say.

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()` and run the same command again (the Up arrow key
brings it back).

Don't leave test lines like `print(load_orders(HERE / "orders.jsonl"))` at the
bottom of `solution.py`. The checks load your whole file, so a stray line that
crashes makes **every** check fail.

## Reading an error

Read a traceback from the bottom up, as always. These are the ones you'll
meet in this module:

| Last line | What it usually means |
|---|---|
| `ValidationError: ... Field required` | A value is missing. If the field may be missing, give it a default: `= None`. Remember `X \| None` alone isn't enough. |
| `ValidationError: ... Input should be a valid string` | A `str` field was given a number. Should the field be `int`? |
| `TypeError: BaseModel.__init__() takes 1 positional argument but 2 were given` | You wrote `Order(data)`. Use `Order.model_validate(data)` for a dictionary, `Order.model_validate_json(line)` for JSON text. |
| `PydanticUserError: Field 'quantity' requires a type annotation` | A field has no type hint: write `quantity: int = Field(gt=0)`, not `quantity = Field(gt=0)`. |
| `TypeError: Object of type date is not JSON serializable` | `json.dumps` met a date. Use `model_dump_json()`. |
| `json.decoder.JSONDecodeError: ...` | `json.loads` met a broken line. Use `Order.model_validate_json(line)`: it raises `ValidationError` instead. |
| `NameError: name 'ValidationError' is not defined` | Import it: `from pydantic import ValidationError`. |
| `ImportError: email-validator is not installed` | You used `EmailStr`, which needs an extra package. Use `str` and a validator. |

## Your project

You'll build a **checker for the partner's export** in
`work/python-pydantic/solution.py`. The export is
`work/python-pydantic/orders.jsonl`: twelve lines, some good, some not.
Open it and look. Each task adds to the same file: a model for one order, then
readable reasons for a bad one, then the whole file, then a clean copy of the
good orders. When you're done (you'll run this in Task 3):

```
>>> orders, report = load_orders(HERE / "orders.jsonl")
>>> for line in report:
...     print(line)
...
line 3: quantity: Input should be greater than 0
line 4: item: String should have at least 1 character
line 4: ordered_on: Input should be a valid date or datetime, invalid character in year
line 6: email: Field required
line 8: quantity: Input should be a valid integer, unable to parse string as an integer
line 10: quantity: Input should be a valid integer, got a number with a fractional part
line 11: Invalid JSON: EOF while parsing an object at line 1 column 104
```

Line 2 isn't in the report: its numbers are written as text (`"1002"`), but
Pydantic converts them, so it's a good order.

You started the module at the top of this lesson. (If not, run
`uv run course start python-pydantic` now.)

**First, the quiz.** Answer the questions in `work/python-pydantic/quiz.yaml`,
then check it:

```bash
uv run course check python-pydantic
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/python-pydantic/solution.py`. Task 1 fills
in the `Order` class. The other tasks are functions, already there with
`raise NotImplementedError` ("not written yet") inside: replace that line with
your code, indented by 4 spaces, and add type hints to the `def` line. The
docstring under each `def` says what the function must do. After each task,
**save** the file (Ctrl+S, or Cmd+S on a Mac), **try** your code (see *Try
your function*), then **check**:

```bash
uv run course check python-pydantic
```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Describe one order

Fill in the `Order` model. An order has:

| Field | Type | Notes |
|---|---|---|
| `order_id` | `int` | |
| `email` | `str` | |
| `item` | `str` | the book's title |
| `quantity` | `int` | how many copies |
| `ordered_on` | `date` | |
| `shipped_on` | `date`, or `None` | `None` until the order ships, and often missing from the export |

```
>>> Order.model_validate({"order_id": "1002", "email": "grace@example.com", "item": "Emma", "quantity": "2", "ordered_on": "2026-03-01"})
Order(order_id=1002, email='grace@example.com', item='Emma', quantity=2, ordered_on=datetime.date(2026, 3, 1), shipped_on=None)
```

1. In `solution.py`, find `class Order(BaseModel):`. Under its docstring,
   replace the comment lines with the fields, one per line, indented by 4
   spaces, **in the order of the table**: `order_id: int`, `email: str`, and
   so on. It's `Ticket` from *Your first model*, with other fields.
2. `shipped_on` may be missing: give it both `| None` and a default, as in
   *Defaults and optional fields*: `shipped_on: date | None = None`.
3. Use the real types, not `str` for everything: with `quantity: int`,
   Pydantic turns `"2"` into `2` for you.
4. Save, restart the prompt, and try the example above, and one with
   `"shipped_on": "2026-03-02"`. Then check. Task 1 gets its ✓.

### Task 2: Reject bad orders with readable reasons

Some orders must be refused: an empty `item`, and a `quantity` of 0 or less.
And when one is refused, `reasons(error)` turns the `ValidationError` into a
list of short `"field: why"` texts:

```
>>> try:
...     Order.model_validate({"order_id": 1003, "email": "linus@example.com", "item": "", "quantity": -1, "ordered_on": "2026-03-02"})
... except ValidationError as err:
...     print(reasons(err))
...
['item: String should have at least 1 character', 'quantity: Input should be greater than 0']
```

1. Add the rules to the fields, as in *Rules with Field*:
   `item: str = Field(min_length=1)` and `quantity: int = Field(gt=0)`. The
   rules go **in the model**, not in `if` statements in your functions (see
   *Validate at the boundary*).
2. Try it. This call has no `try`, and doesn't use `reasons` yet, so you
   see the real `ValidationError`:

   ```
   >>> Order.model_validate({"order_id": 1003, "email": "linus@example.com", "item": "", "quantity": -1, "ordered_on": "2026-03-02"})
   Traceback (most recent call last):
     ...
   pydantic_core._pydantic_core.ValidationError: 2 validation errors for Order
   item
     String should have at least 1 character [type=string_too_short, input_value='', input_type=str]
       For further information visit https://errors.pydantic.dev/2.14/v/string_too_short
   quantity
     Input should be greater than 0 [type=greater_than, input_value=-1, input_type=int]
       For further information visit https://errors.pydantic.dev/2.14/v/greater_than
   ```

   The last lines say `2 validation errors for Order`, one for `item` and one
   for `quantity`. If you see that, the rules work. (Your version number in the
   link may differ.) Don't call `reasons(err)` yet: it isn't written until
   step 6, and a `NotImplementedError` just means "not written yet".
3. Find `def reasons(error):`. Add its type hints: it takes a
   `ValidationError` and gives back a list of texts,
   `def reasons(error: ValidationError) -> list[str]:`.
4. Start with `found = []`. Loop over `error.errors()`. For each problem, make
   `where` from its `loc`, as in *Reading a ValidationError*, and append
   `f"{where}: {problem['msg']}"`.
5. When `where` is empty (`loc` was `()`, like for broken JSON), there's no
   field to name: append just `problem["msg"]`.
6. After the loop, `return found`.
7. Now try `reasons`. Restart the prompt, and run the example from the top of
   this task. Then the broken JSON one:

   ```
   >>> try:
   ...     Order.model_validate_json('{"order_id": 1001, "email": "ada@example.com"')
   ... except ValidationError as err:
   ...     print(reasons(err))
   ...
   ['Invalid JSON: EOF while parsing an object at line 1 column 45']
   ```

   Then check.

### Task 3: Check the whole export

`load_orders(path)` reads the whole export. It gives back two lists: an
`Order` for each good line, and a report with one `"line N: reason"` text for
**each** problem on each bad line:

```
>>> orders, report = load_orders(HERE / "orders.jsonl")
>>> len(orders)
5
>>> report[:3]
['line 3: quantity: Input should be greater than 0', 'line 4: item: String should have at least 1 character', 'line 4: ordered_on: Input should be a valid date or datetime, invalid character in year']
```

That's 5 good orders, and the seven report lines you saw at the start of
*Your project*.

1. Add the type hints: it takes a `Path`, and gives back a tuple of a list of
   orders and a list of texts:
   `def load_orders(path: Path) -> tuple[list[Order], list[str]]:`.
2. Start two empty lists, `orders = []` and `report = []`, **inside** the
   function. Read the lines: `lines = path.read_text(encoding="utf-8").splitlines()`.
3. Loop with line numbers from 1, and skip blank lines, as in *JSON Lines*.
4. In a `try` **inside** the loop, append
   `Order.model_validate_json(line)` to `orders` (see *One bad line shouldn't
   stop the rest*).
5. `except ValidationError as err:` (only that error), then for each
   `reason` in `reasons(err)`, append `f"line {number}: {reason}"` to
   `report`. Your `reasons()` from Task 2 does the hard part.
6. After the loop, `return orders, report`.
7. Try it on `HERE / "orders.jsonl"`, and print the report a line at a time.
   Open `orders.jsonl` next to it and check each number points at the right
   line. (If you read the file another way, the column number in the
   `Invalid JSON` line may differ a little. That's fine.) Then check.

### Task 4: Save the clean orders

`clean_export(source, target)` loads the export at `source`, saves the good
orders to a new JSON Lines file at `target`, one order per line, and gives
back the report, so the partner can be told what to fix:

```
>>> report = clean_export(HERE / "orders.jsonl", HERE / "clean.jsonl")
>>> len(report)
7
```

`clean.jsonl` then holds the five good orders, tidied up: numbers are numbers,
and `shipped_on` is always there.

```
{"order_id":1001,"email":"ada@example.com","item":"Dune","quantity":1,"ordered_on":"2026-03-01","shipped_on":"2026-03-02"}
{"order_id":1002,"email":"grace@example.com","item":"Emma","quantity":2,"ordered_on":"2026-03-01","shipped_on":null}
{"order_id":1006,"email":"alan@example","item":"Dune","quantity":3,"ordered_on":"2026-03-03","shipped_on":null}
{"order_id":1008,"email":"barbara@example.com","item":"Dune","quantity":1,"ordered_on":"2026-03-05","shipped_on":"2026-03-04"}
{"order_id":1011,"email":"Hedy@Example.com","item":"Persuasion","quantity":4,"ordered_on":"2026-03-06","shipped_on":"2026-03-07"}
```

1. Add the type hints: `def clean_export(source: Path, target: Path) -> list[str]:`.
2. `orders, report = load_orders(source)`.
3. Open `target` for writing (never `source`: `"w"` empties the file it
   opens), as in *Files and paths*: `with open(target, "w", encoding="utf-8") as f:`.
   If you open `source` by mistake and `orders.jsonl` ends up empty, copy the
   original back from the course folder:
   `cp modules/python-pydantic/starter/orders.jsonl work/python-pydantic/orders.jsonl`
4. For each order, write `order.model_dump_json()` and a newline:
   `f.write(order.model_dump_json() + "\n")`. See *Back to plain data:
   model_dump*.
5. After the `with` block, `return report`.
6. Try it, then open `work/python-pydantic/clean.jsonl` and look. Check.

`clean.jsonl` is your program's output. You can run `clean_export` again at any
time to make it, so it doesn't matter that `git add -A` below adds it.

Look closely at the clean file, though. `alan@example` isn't an email, and
order 1008 shipped the day **before** it was ordered. Types and `Field` rules
can't see that. Task 5 can.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "python-pydantic: check the partner's export"
git push
```

For this module the checks read your saved files, so you can check before
committing. Your work only counts on GitHub once it's pushed. The check ends
with "Commit and push to make it official" when all the required tasks pass
and something is still not committed or not pushed. Once it's all pushed, it
says "Your work is committed and pushed."

### Task 5: Rules types can't express

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Add two validators to `Order` (see *Rules of your own: validators*), under the
fields, still indented by 4 spaces. `field_validator` and `model_validator`
are already imported at the top of your file:

1. A **field validator** for `email`, `check_email`. It tidies the value with
   `value = value.strip().lower()`, then refuses it unless it has exactly one
   `@`, something before it, and a dot after it. `parts = value.split("@")`
   helps: a good email gives exactly two parts, the first isn't empty, and
   there's a `"."` in the second. Write the three bad cases as one `if`,
   joined with `or`: refuse when the number of parts is wrong, **or** the first
   part is empty, **or** there's no dot in the second part. To refuse, raise
   `ValueError("email must look like name@example.com")`. At the end,
   `return value`.
2. A **model validator**, `check_dates`, with `mode="after"`: if
   `self.shipped_on` is not `None` and is earlier than `self.ordered_on`,
   raise `ValueError("shipped_on can't be before ordered_on")`. Check for
   `None` first: `None < date(...)` crashes. Shipping on the same day is fine.
   At the end, `return self`. Like the `Booking` example, it only takes
   `self`, so its `def` line needs no type hints.
3. Restart the prompt and try:

   ```
   >>> Order.model_validate({"order_id": 1, "email": " Ada@Example.COM ", "item": "Dune", "quantity": 1, "ordered_on": "2026-03-01"}).email
   'ada@example.com'
   ```

4. You don't need to change `load_orders` or `clean_export`. The rules are in
   the model, so they're used everywhere. Restart the prompt and run
   `load_orders(HERE / "orders.jsonl")` again. The report now has two more
   lines, and there are 3 good orders:

   ```
   line 3: quantity: Input should be greater than 0
   line 4: item: String should have at least 1 character
   line 4: ordered_on: Input should be a valid date or datetime, invalid character in year
   line 6: email: Field required
   line 7: email: Value error, email must look like name@example.com
   line 8: quantity: Input should be a valid integer, unable to parse string as an integer
   line 9: Value error, shipped_on can't be before ordered_on
   line 10: quantity: Input should be a valid integer, got a number with a fractional part
   line 11: Invalid JSON: EOF while parsing an object at line 1 column 104
   ```

   Run `clean_export(HERE / "orders.jsonl", HERE / "clean.jsonl")` again too,
   and look: in `clean.jsonl`, Hedy's email is now `hedy@example.com`.

5. Check, then commit and push:

   ```bash
   git add -A
   git commit -m "python-pydantic: add email and date validators"
   git push
   ```

Pydantic has a ready-made type for emails, `EmailStr`, but it needs an extra
package that this course doesn't install. Writing the rule yourself shows how
any rule of your own works.

## What you built

![Later that night a row of glowing jars stands on the shelf inside and the explorer works by their light, back to the door, where the brass doorkeeper rests with the blue drawing on its chest; outside, the cart sets off with the dark jars that were turned away, each marked with a coral ribbon, the way your checker keeps the good orders and sends every problem back with its line and its reason.](images/what-you-built.webp)

Your checker for the partner's export. The blue drawing is your `Order`
model: you described a good order once, and Pydantic, the doorkeeper, did the
checking by it. `load_orders` brought it the lines of `orders.jsonl` one at a
time. The glowing row inside is what it let in: the lines that became real
`Order` objects, saved by `clean_export` as `clean.jsonl`. Line 2 is among
them: its numbers came written as text, like the jar wrapped in sacking in
the first picture, the same thing in different wrapping. Everything else went
back on the cart, and the ribbons are your report: `reasons` turned each
problem into one short text, and `load_orders` put the line number in front.
The picture ties one ribbon to each jar; your report does better, with two
lines for line 4, which was wrong in two places. Past the door, nobody checks
again: the rest of a program can trust every `Order` it is handed. If you did
Task 5, the drawing gained two rules of your own, and two jars that had
looked fine went back on the cart as well.

**Something to think about:** line 3 went back over one number, a quantity
of `-1`. Its email and its title were fine, and Linus still wants his copy of
*Persuasion*. What should happen to his order now: guess that `-1` meant `1`,
hold it until the partner answers, or drop it? Pydantic already made one
choice of that kind for you, without a word in the report, when it read
`"1002"` as `1002`. Where does tidying data end and guessing begin, and who
should decide?
