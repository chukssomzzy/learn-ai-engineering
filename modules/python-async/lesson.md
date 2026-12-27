# Async Python

In the last module you fetched data from web APIs with `httpx`, one request at
a time. Each request spends almost all its time **waiting**: for the server to
think, and for the answer to travel back. While it waits, your program does
nothing at all. In this module you'll learn to send many requests **at the
same time**, so the waiting overlaps. You'll build a **fast fetcher** that
gets ten items from a (fake) web API in the time it takes to get one:

```
$ python work/python-async/solution.py
{'id': 1, 'name': 'item 1'}
{'id': 2, 'name': 'item 2'}
...
{'id': 10, 'name': 'item 10'}
Fetched 10 items in 0.5 seconds
```

(Your time may be a little different.) Start the module now, so your files
are ready while you read:

```bash
uv run course start python-async
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at a Python prompt. The lines under it
  are what Python shows back. Lines starting with `...` are the rest of a
  block: Python shows the `...` for you, and you press Enter on an empty `...`
  line to run the block. In this module there are **two** prompts: the normal
  one (`python`) and the asyncio one (`python -m asyncio`). Each example says
  which, and *The asyncio prompt* explains the difference.
- Commands like `uv ...` or `python ...` with no `>>>` in front: type them in
  the **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

If your terminal says `python` isn't found, or `import httpx` says
`ModuleNotFoundError: No module named 'httpx'`, put `uv run` in front of it:
`uv run python ...` and `uv run python -m asyncio`.

## Start the fake API

To practise, you need a web API that is slow on purpose, and that sometimes
fails on purpose. Your module folder has one: `fake_api.py`. It runs a small
web server on your own machine. Nothing goes over the internet.

The server has to keep running while you work, so give it a terminal of its
own. Open a **second terminal** (in the Codespace: the **+** button at the top
right of the terminal panel). In it, from the course folder, run:

```bash
python work/python-async/fake_api.py
```

```
Fake API running at http://127.0.0.1:8765  (press Ctrl+C to stop)
Try http://127.0.0.1:8765/items/1 from Python. Each request prints a line here.
```

Leave it running, and go back to your first terminal for everything else.
`127.0.0.1` is the address every computer uses for **itself**, and `8765` is
the port the server listens on. It answers these addresses:

| Address | Answer |
|---|---|
| `/items/7` | `{"id": 7, "name": "item 7"}`, after waiting half a second |
| `/items/7?delay=2` | the same, after waiting 2 seconds |
| `/broken/7` | always fails, with status 500 |
| `/flaky/7` | fails twice with status 503, then works (`/flaky/7?fails=5` fails five times) |
| `/limited/7` | fails once with status 429 "too many requests", then works |
| anything else | status 404, "not found" |

Each request prints a line in the server's terminal, like
`GET /items/7  -> 200   (1 in flight)`. **In flight** means sent but not
answered yet: the number is how many requests were in flight when this one
arrived, itself included. Keep an eye on it: it shows you whether your
requests really overlap. To stop the server, press **Ctrl+C** in its terminal.
If you closed it, start it again the same way before you try any example.

## HTTP in one minute

A reminder of what you used last module. At the normal `python` prompt:

```python
>>> import httpx
>>> response = httpx.get("http://127.0.0.1:8765/items/7")
>>> response.status_code
200
>>> response.json()
{'id': 7, 'name': 'item 7'}
```

- `httpx.get(url)` sends a request and gives back the **response**.
- `response.status_code` is a number: 200 means OK. 400 and up means the
  request failed: 404 "not found" is your mistake, 500 and up is the
  server's problem.
- `response.json()` turns the answer's JSON text into Python data.

A failed request still gives back a response, so nothing stops your code from
carrying on with an error message as if it were data. `raise_for_status()`
raises an error when the status says the request failed (400 and up), and
does nothing when it worked:

```python
>>> broken = httpx.get("http://127.0.0.1:8765/broken/7")
>>> broken.status_code
500
>>> broken.raise_for_status()
Traceback (most recent call last):
  ...
httpx.HTTPStatusError: Server error '500 Internal Server Error' for url 'http://127.0.0.1:8765/broken/7'
For more information check: https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/500
```

The error is an `httpx.HTTPStatusError`, and `err.response.status_code` tells
you which status it was.

## Waiting wastes time

Fetch five items, one after the other, and time it. `time.perf_counter()`
gives the time in seconds, so the difference between two of them is how long
something took. Still at the normal `python` prompt:

```python
>>> import time
>>> def fetch_five():
...     start = time.perf_counter()
...     for n in range(1, 6):
...         httpx.get(f"http://127.0.0.1:8765/items/{n}")
...     print(f"Took {time.perf_counter() - start:.1f} seconds")
...
>>> fetch_five()
Took 2.5 seconds
```

(Your number may be a little different.) Each answer takes half a second, so
five take two and a half. Look at the server's terminal: every line says
`(1 in flight)`. Your program sent a request, sat and waited, and only then
sent the next one. The server could have worked on all five at once.

Think of making breakfast. You could put the kettle on and stand watching it
until it boils, then put the toast in and watch that, then cook the eggs.
Or you put the kettle on, put the toast in while the kettle heats, start the
eggs while both are going, and deal with each one when it's ready. It's
still **one** cook, doing one thing at a time, but no time is wasted
watching. That's **asynchronous** ("async") code: start something, and while
it waits, get on with something else.

![In the workshop's cooking corner one explorer in a green cloak cracks an egg into a pan while, behind them, a kettle heats and bread toasts by themselves, a stool in front of the kettle stands empty and a ribbon of lantern light traces the one path they walked between the three: async code starts something that takes time and, instead of watching it, gets on with the next thing, so the waiting overlaps though there is still only one cook.](images/nobody-watches-the-kettle.webp)

Async helps when your program **waits**: for the network, a database, a
file. It doesn't make Python calculate faster.

## Coroutines: async def and await

Async code is written with two new words. Type `exit()` to leave the prompt,
then start a fresh `python`:

```python
>>> import asyncio
>>> async def add(a, b):
...     await asyncio.sleep(1)
...     return a + b
...
```

- `async def` makes an **async function**. It can do something new: wait
  without blocking anything. (**Blocking** means stopping the whole program
  until something finishes.)
- `await` means "wait here for this to finish, and let other work run in the
  meantime". `asyncio.sleep(1)` waits one second. You can only use `await`
  inside an `async def`.

Calling an async function **doesn't run it**:

```python
>>> add(1, 2)
<coroutine object add at 0x104877780>
```

It gives back a **coroutine**: a job, ready to run, that hasn't started. (The
`0x...` number will be different for you.) A coroutine runs only when
something awaits it. Forget the `await`, and the job never happens. Python
warns you when the forgotten coroutine is thrown away:

```
RuntimeWarning: coroutine 'add' was never awaited
```

If you see that warning, look for a call to that function with no `await` in
front.

## Starting async code: asyncio.run

`await` only works inside an `async def`. So how does the first coroutine get
started? With `asyncio.run()`, from normal code:

```python
>>> asyncio.run(add(1, 2))
<stdin>:1: RuntimeWarning: coroutine 'add' was never awaited
RuntimeWarning: Enable tracemalloc to get the object allocation traceback
3
```

The answer is the `3`. The warning above it is about the **earlier**
`add(1, 2)`, the one you never awaited: Python threw it away just now, and
told you so. Run `asyncio.run(add(1, 2))` again and you get only the `3`.

`asyncio.run(coroutine)` starts the **event loop**, the part of Python that
runs coroutines and switches between them whenever one is waiting. It runs
your coroutine (and everything it awaits) until it's finished, gives back its
result, and stops the loop.

Two rules:

- Call `asyncio.run()` **once**, from normal code, to start the async part
  of your program. Everything inside is `async def` and `await`.
- Never call `asyncio.run()` inside async code. The loop is already running,
  and Python refuses:
  `RuntimeError: asyncio.run() cannot be called from a running event loop`.
  Inside an `async def`, use `await`.

And `await` outside an `async def` doesn't work at the normal prompt:

```python
>>> await add(1, 2)
  File "<stdin>", line 1
SyntaxError: 'await' outside function
```

## The asyncio prompt

Typing `asyncio.run(...)` around everything is tiring. Python has a second
prompt where `await` works on its own line, because an event loop is already
running in it. Type `exit()`, then start it:

```bash
python -m asyncio
```

```
asyncio REPL 3.12.12 ...
Use "await" directly instead of "asyncio.run()".
>>> import asyncio
>>> async def add(a, b):
...     await asyncio.sleep(1)
...     return a + b
...
>>> await add(1, 2)
3
```

The first line says "REPL": that's what Python calls the `>>>` prompt, where
you type a line and see the answer straight away. The rest of the lesson uses
this prompt for its examples. (Since its loop is already running,
`asyncio.run()` gives the `RuntimeError` above here: just `await`.) `exit()`
leaves it, as usual.

## Waiting without blocking: asyncio.sleep

Here's a job, `cook`, that takes some seconds to make one dish. Type it at
the asyncio prompt; the next sections use it:

```python
>>> async def cook(dish, seconds):
...     print(f"start {dish}")
...     await asyncio.sleep(seconds)
...     print(f"{dish} is ready")
...     return dish
...
```

If you leave the asyncio prompt, `cook` is gone, and the examples below
need it. Start `python -m asyncio` again and paste these lines at the `>>>`
prompt (Python runs each pasted line as if you had typed it):

```python
import asyncio
import httpx


async def cook(dish, seconds):
    print(f"start {dish}")
    await asyncio.sleep(seconds)
    print(f"{dish} is ready")
    return dish

```

`await asyncio.sleep(seconds)` waits **without blocking**: while this job
waits, the event loop runs any other job that's ready.

`time.sleep(seconds)`, which you may have used before, **blocks**: it stops
the whole program, event loop and all, so nothing else can run while it
waits. Inside async code, never use `time.sleep()`. The same goes for
anything else that waits without `await`, such as `httpx.get()`: in async
code, use the async version (see *An async client: httpx.AsyncClient*).

Many libraries have an async version, so look for one first. If a library
only has the normal, blocking kind, don't call it straight from async code.
Hand it to a separate worker thread instead, and await that:
`result = await asyncio.to_thread(blocking_function, argument)`. The event
loop carries on with other jobs while the thread waits.

## Many at once: asyncio.gather

`asyncio.gather()` takes several coroutines, runs them **at the same time**,
and waits until they've all finished:

```python
>>> await asyncio.gather(cook("tea", 3), cook("toast", 2), cook("eggs", 1))
start tea
start toast
start eggs
eggs is ready
toast is ready
tea is ready
['tea', 'toast', 'eggs']
```

All three started straight away, and the whole thing took 3 seconds (the
slowest dish), not 6. Each job said "start", reached its `await`, and while
it waited the loop moved on to the next. The loop is the one cook from the
breakfast; tea, toast and eggs are its three dishes.

Look at the result: `['tea', 'toast', 'eggs']`. The eggs were ready first,
but `gather` gives back the results **in the order you passed the jobs in**,
not the order they finished. So the first result always belongs to the first
job.

## The star: spreading a list into a call

Often you don't know how many jobs there will be: you build them in a loop,
into a list. But `gather()` wants each job as a separate value, not one list.
A star `*` in front of a list, inside a call's brackets, spreads it out into
separate values:

```python
>>> numbers = [1, 2, 3]
>>> print(numbers)
[1, 2, 3]
>>> print(*numbers)
1 2 3
```

`print(*numbers)` is the same as `print(1, 2, 3)`. So:

```python
>>> jobs = []
>>> for dish, seconds in [("tea", 3), ("toast", 2), ("eggs", 1)]:
...     jobs.append(cook(dish, seconds))
...
>>> await asyncio.gather(*jobs)
start tea
start toast
start eggs
eggs is ready
toast is ready
tea is ready
['tea', 'toast', 'eggs']
```

The loop only **makes** the jobs: `cook(dish, seconds)` with no `await` gives
back a coroutine that hasn't started, and `jobs.append` keeps it. Nothing runs
until `gather` gets them. A list comprehension (from the lists module) does
the same in one line:
`jobs = [cook(dish, seconds) for dish, seconds in menu]`, if
`menu = [("tea", 3), ("toast", 2), ("eggs", 1)]`.

Forget the star, `asyncio.gather(jobs)`, and you get a `TypeError` that ends
with `unhashable type: 'list'`.

## Awaiting in a loop runs one at a time

This looks like it cooks every dish, and it does, but **one dish at a time**:

```python
>>> async def one_at_a_time():
...     results = []
...     for dish, seconds in [("tea", 3), ("toast", 2), ("eggs", 1)]:
...         results.append(await cook(dish, seconds))
...     return results
...
>>> await one_at_a_time()
start tea
tea is ready
start toast
toast is ready
start eggs
eggs is ready
['tea', 'toast', 'eggs']
```

That took 6 seconds (3 + 2 + 1), where `gather` took 3. `await` means "wait
here until it's finished", so the loop doesn't make the next job until the
one before is done. Nothing overlaps. It's the most common async mistake,
because the code runs fine and gives the right answer: it's just slow.
Fetching with `client.get` in the same kind of loop would send one request,
wait for its answer, and only then send the next. To run things at the same
time, make all the jobs first, **without** `await`, then await them
**together** with `gather`.

## An async client: httpx.AsyncClient

`httpx.get()` blocks while it waits, so it can't overlap with anything. For
async code, httpx has an **async client**. You open it with `async with`,
which is like the `with open(...)` you know from the files module, for async
things: it closes the client for you when the block ends, even after an error.
At the asyncio prompt:

```python
>>> import httpx
>>> async with httpx.AsyncClient(timeout=10) as client:
...     response = await client.get("http://127.0.0.1:8765/items/7")
...
>>> response.json()
{'id': 7, 'name': 'item 7'}
```

`client.get(url)` is async, so it needs `await`, and gives back the same kind
of response as before. `response.json()` and `response.raise_for_status()`
don't wait for anything, so they're normal methods: **no** `await` in front.
(`await response.json()` crashes with a `TypeError` that says an object
`dict` "can't be used in 'await' expression". Newer versions of Python word
it `'dict' object can't be awaited`.)

Now ten at once:

```python
>>> async with httpx.AsyncClient(timeout=10) as client:
...     jobs = []
...     for n in range(1, 11):
...         jobs.append(client.get(f"http://127.0.0.1:8765/items/{n}"))
...     responses = await asyncio.gather(*jobs)
...
>>> len(responses)
10
>>> responses[0].json()
{'id': 1, 'name': 'item 1'}
```

That took about half a second. Look at the server's terminal: the requests
arrived with up to `(10 in flight)`.

Make **one** client and share it between all your requests. Opening a
connection to a server takes time. With a real server, a client keeps its
connections open and reuses them, which saves that time on every request.
(The fake API closes each connection after it answers, so you won't see the
saving here.) Making a new client for each request throws that away, and
with thousands of requests it can run out of connections. The usual shape is:
open one client at the top of the async part of your program, and pass it to
every function that sends requests.

Even one client has a limit: by default it keeps at most 100 connections open
at once. If you start more than 100 requests together, the extra ones wait
for a free connection. The next section shows how to cap how many run at
once, which keeps you under that limit.

## Not too many at once: asyncio.Semaphore

Sending ten requests at once is fine. Sending ten thousand at once can
overload the server (or get you blocked by it, since real APIs limit how many
requests you may send). You want "as many at once as possible, but never more
than three".

A semaphore limits how many requests are **in flight** at the same moment. It
does not limit how **fast** you send them: if each answer takes a tenth of a
second, three places still let you send about thirty requests a second. An API
that says "at most 10 requests per second" is a rate limit, which needs a
different tool (and a later lesson).

A **semaphore** is a counter of free places. Picture a small café with two
tables and a queue at the door: a guest takes a free table, or waits in the
queue until someone leaves. `asyncio.Semaphore(2)` has two places:

```python
>>> async def cook_limited(dish, seconds, semaphore):
...     async with semaphore:
...         return await cook(dish, seconds)
...
>>> semaphore = asyncio.Semaphore(2)
>>> await asyncio.gather(cook_limited("tea", 3, semaphore), cook_limited("toast", 1, semaphore), cook_limited("eggs", 1, semaphore))
start tea
start toast
toast is ready
start eggs
eggs is ready
tea is ready
['tea', 'toast', 'eggs']
```

`async with semaphore:` waits for a free place, keeps it while the code
inside runs, and gives it back when the block ends (even after an error). With
two places, tea and toast started; eggs waited until toast was done.

The jobs only wait for each other if they share **the same** semaphore. Make
it **once**, before you make the jobs, and pass that one semaphore to every
job. Make it inside the async function that gets the limit, not at the top of
the file, and give it that limit: `asyncio.Semaphore(limit)`, not a fixed
number such as `Semaphore(3)`. A new semaphore for each job (or inside the
function that uses it) gives every job a café of its own, and nothing is
limited.

## When some of them fail

What if one job raises an error?

```python
>>> async def burn(dish):
...     await asyncio.sleep(1)
...     raise ValueError(f"{dish} is burnt")
...
>>> await asyncio.gather(cook("tea", 3), burn("toast"))
start tea
Traceback (most recent call last):
  ...
ValueError: toast is burnt
```

By default, as soon as one job raises, `gather` raises that same error. You
get no results at all, not even the tea's. (The tea keeps cooking in the
background: a moment later, `tea is ready` appears at the prompt.) When you
fetch a hundred pages, one broken page shouldn't throw away the other
ninety-nine.

With `return_exceptions=True`, `gather` doesn't raise. It waits for every job,
and puts each error **in the results list**, in that job's place:

```python
>>> results = await asyncio.gather(cook("tea", 3), burn("toast"), return_exceptions=True)
start tea
tea is ready
>>> results
['tea', ValueError('toast is burnt')]
```

Then check each result with `isinstance` (from the errors module). Every
error class, `ValueError`, `httpx.HTTPStatusError` and the rest, is a kind
of `Exception`:

```python
>>> for result in results:
...     if isinstance(result, Exception):
...         print("failed:", result)
...     else:
...         print("worked:", result)
...
worked: tea
failed: toast is burnt
```

To know **which** job failed, loop over the jobs' names and the results side
by side with `zip` (from the lists module): the results are in the same order
as the jobs, so they line up. `for dish, result in zip(dishes, results):`.

## Timeouts

A server that never answers would make your program wait forever. Always set
a time limit. The client takes one: `httpx.AsyncClient(timeout=10)` lets
each step of a request wait at most 10 seconds. The steps are: connecting,
sending, waiting for the answer, and waiting for a free connection (see the
limit of 100 above). A request with many steps can take longer than 10
seconds in all, but no single step can. When a step runs out of time, `httpx`
raises a timeout error. Waiting too long for a free connection gives
`httpx.PoolTimeout`; waiting too long for the answer gives
`httpx.ReadTimeout`:

```python
>>> async with httpx.AsyncClient(timeout=1) as client:
...     response = await client.get("http://127.0.0.1:8765/items/1?delay=3")
...
Traceback (most recent call last):
  ...
httpx.ReadTimeout
```

For any other coroutine, `asyncio.wait_for(coroutine, timeout=seconds)` runs
it, and stops it with a `TimeoutError` if it takes longer:

```python
>>> await asyncio.wait_for(cook("soup", 5), timeout=2)
start soup
Traceback (most recent call last):
  ...
TimeoutError
```

(The traceback may appear before or after `start soup`.)

## Trying again: retries and backoff

Some failures go away on their own: the server was busy for a moment (status
503), or crashed and restarted (500 and up). For those, it's worth **trying
again** a few times. Status 429 "too many requests" is another one: you
asked too fast, so wait and ask again. Others won't change however often you
ask: 404 "not found" means the address is wrong. In Task 6 you'll retry a 429
and any status of 500 or more, and nothing else.

Don't retry straight away: a busy server needs a moment. Wait a little, and
wait **twice as long** after each failure (half a second, then 1, then 2...).
That's called **backoff**, and it gives the server room to recover. Wait with
`await asyncio.sleep(delay)`, so other requests carry on meanwhile.

Real code goes a little further, and you'll add it later in the course. A
429 answer often has a `Retry-After` header that says how many seconds to
wait (the fake API's `/limited/7` sends `Retry-After: 1`). Network errors
such as `httpx.ConnectError` and `httpx.ReadTimeout` are worth retrying too.
And adding a small random extra wait to each delay, called **jitter**, stops
many clients from all retrying at the same moment.

Here's the idea with the fake API's flaky address, which fails twice before
it works:

```python
>>> async with httpx.AsyncClient(timeout=10) as client:
...     delay = 0.5
...     for attempt in range(1, 4):
...         response = await client.get("http://127.0.0.1:8765/flaky/1")
...         print(attempt, response.status_code)
...         if response.status_code != 429 and response.status_code < 500:
...             break
...         await asyncio.sleep(delay)
...         delay = delay * 2
...
1 503
2 503
3 200
```

The server remembers each address: run it again and `/flaky/1` works first
time. Use a new number, `/flaky/2`, to see it fail again.

In Task 6 you'll write the same idea with errors instead of status checks.
One thing from the errors module helps: `except httpx.HTTPStatusError as err:`
catches the error and names it `err`, so you can read
`err.response.status_code`. One thing is new here: `raise` on its own, inside
an `except`, raises the error you just caught again, unchanged. (In the errors
module you wrote `raise` with an error after it, to make a new one.)

## Classic mistakes

| Mistake | What you see | Fix |
|---|---|---|
| Forgot `await` in front of an async call | `'coroutine' object has no attribute 'json'`, a `<coroutine object ...>` where you expected data, or `RuntimeWarning: coroutine '...' was never awaited` | `response = await client.get(url)` |
| `await` in a `for` loop | Works, but slowly: the server shows `(1 in flight)` every time | Make the jobs without `await`, then `await asyncio.gather(*jobs)` |
| `time.sleep()` or `httpx.get()` in async code | Everything stops while it waits: no overlap | `await asyncio.sleep(...)`, `await client.get(...)` |
| A new `AsyncClient` for each request | Slow, and with many requests, errors | One client, opened once with `async with`, passed around |
| A semaphore made in the wrong place, or not used | More requests in flight than the limit | Make it once, before the jobs; `async with semaphore:` around each request |
| No `return_exceptions=True` | One failure crashes the whole `gather` | `await asyncio.gather(*jobs, return_exceptions=True)`, then check each result |
| `asyncio.run()` inside async code | `RuntimeError: asyncio.run() cannot be called from a running event loop` | Only in normal code, once. Inside `async def`, use `await` |
| `await` outside `async def` | `SyntaxError: 'await' outside async function` (in a plain `def`) | Put it inside an `async def`, or use the asyncio prompt |

## Functions

Everything from *Your first Python functions* still holds: the `def` line
ends with a colon, the body is indented, `return` gives the value back (a
function that reaches its end without one gives back `None`). For async
functions:

- Write `async def name(...):`. Its body can use `await`.
- Calling it gives back a coroutine. Inside other async code, get its result
  with `await name(...)`, or hand the coroutine to `asyncio.gather`. From
  normal code, use `asyncio.run(name(...))`.
- An async function can call normal functions as usual, without `await`.
- When it can't do its job, it **raises**, like any function.

## Try your function

Try your code yourself before you ask the course to check it. Make sure the
fake API is running in your second terminal. Then, in your first terminal,
from the course folder:

```bash
(cd work/python-async && python -m asyncio)
```

That opens the asyncio prompt **inside** your module folder, so Python can
find your `solution.py`. (The brackets make the `cd` apply to this one command
only: when you `exit()`, you're back in the course folder, ready for
`uv run course check`.) At the prompt, load your functions and make a client:

```python
>>> from solution import *
>>> client = httpx.AsyncClient(timeout=10)
>>> await fetch_one(client, API + "/items/7")
{'id': 7, 'name': 'item 7'}
>>> exit()
```

`from solution import *` brings in everything your file defines, and what it
imports: your functions, `API` (the fake API's address), `httpx` and
`asyncio`. Here the client is made without `async with`, so it stays open
for the next lines: fine at the prompt, but in your file always use
`async with`.

The prompt loads your file **once**. After you edit and save `solution.py`,
type `exit()` and run the same command again (the Up arrow key brings it
back), then paste the lines to set up again. The ones you need are in
*Task 1*.

Don't use `python -i work/python-async/solution.py` for this module: `await`
doesn't work at that prompt, and it would run the file's `main()`, which
needs Task 3.

Don't leave test lines like `asyncio.run(fetch_one(...))` at the bottom of
`solution.py`. The checks load your whole file, so a stray line that crashes
makes **every** check fail.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong.
In async code, the lines above it are often deep inside `asyncio` or `httpx`;
look for the `File` lines that name `solution.py` to find **where** in your
code. Python's exact words change a little from one version to the next, so
look for the key part, not every word. The left column below is the last
line of the error; the fix is in the right column. These are the ones you'll
meet:

| Last line | What it usually means |
|---|---|
| `AttributeError: 'coroutine' object has no attribute 'json'` | `await` is missing in front of `client.get(url)`. |
| `TypeError: ... can't be used in 'await' expression` (newer Python: `TypeError: 'dict' object can't be awaited`) | `await` in front of something that isn't async, like `response.json()`. |
| `TypeError: ... unhashable type: 'list'` | `asyncio.gather(jobs)`: put a star in front, `gather(*jobs)`. |
| `TypeError: ... unhashable type: 'dict'` | `gather` got results instead of jobs: there's an `await` in the loop that makes the jobs. Append `fetch_one(client, url)`, without `await`. |
| `TypeError: An asyncio.Future, a coroutine or an awaitable is required` | `gather` got something that isn't a coroutine, like `fetch_one` without its brackets. |
| `TypeError: ... object does not support the context manager protocol` | `with semaphore:` should be `async with semaphore:`. The same for `AsyncClient`. |
| `RuntimeError: asyncio.run() cannot be called from a running event loop` | `asyncio.run()` inside async code. Use `await`. |
| `SyntaxError: 'await' outside async function` (or `'await' outside function`) | `await` in a normal `def` (or at the normal prompt): write `async def`. The course check says it in plain words: "`await` can only be used inside an `async def` function". |
| `httpx.HTTPStatusError: Client error '404 Not Found' ...` | The address is wrong. Print it and check it. |
| `RuntimeError: Cannot send a request, as the client has been closed.` | You used the client after its `async with` block ended. Indent that line under the `async with httpx.AsyncClient(...) as client:` line. |
| `httpx.ConnectError: All connection attempts failed` | Nothing is answering at that address. Is the fake API running in your second terminal? |
| `RuntimeWarning: coroutine 'fetch_one' was never awaited` | You called `fetch_one(...)` and neither awaited it nor gave it to `gather`. |

## Your project

You'll build a **fast fetcher** in `work/python-async/solution.py`. Each task
adds a function to the same file: first fetching one item, then many at
once, then sharing one client, then a limit on how many run at once, then
carrying on when some fail. When you're done, at the asyncio prompt:

```python
>>> await fetch_one(client, API + "/items/7")
{'id': 7, 'name': 'item 7'}
>>> await fetch_safely(client, [API + "/items/1", API + "/broken/2", API + "/items/3"], 2)
([{'id': 1, 'name': 'item 1'}, {'id': 3, 'name': 'item 3'}], ['http://127.0.0.1:8765/broken/2'])
```

You started the module at the top of this lesson. (If not, run
`uv run course start python-async` now.)

**First, the quiz.** Answer the questions in `work/python-async/quiz.yaml`,
then check it:

```bash
uv run course check python-async
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/python-async/solution.py`. Each function
is already there, with `raise NotImplementedError` ("not written yet")
inside: replace that line with your code, indented by 4 spaces. The docstring
under each `async def` says what the function must do. After each task,
**save** the file (Ctrl+S, or Cmd+S on a Mac), **try** your code (see *Try
your function*), then **check**:

```bash
uv run course check python-async
```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong. The checks start their own copy of
the fake API, so they work whether yours is running or not. They count how
many requests were in flight at once, so they can tell whether your requests
really overlap.

### Task 1: Fetch one item

`fetch_one(client, url)` sends one request with the client it's given and
gives back the data. A failed request raises an error:

```python
>>> await fetch_one(client, API + "/items/7")
{'id': 7, 'name': 'item 7'}
>>> await fetch_one(client, API + "/broken/7")
Traceback (most recent call last):
  ...
httpx.HTTPStatusError: Server error '500 Internal Server Error' for url 'http://127.0.0.1:8765/broken/7'
For more information check: https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/500
```

1. In `fetch_one`, send the request with the client you were given, and wait
   for the answer: `response = await client.get(url)` (see *An async client:
   httpx.AsyncClient*). Use `client`: don't make a new one here.
2. `response.raise_for_status()`, so a failed request raises an error (see
   *HTTP in one minute*).
3. `return response.json()`. No `await` in front of `raise_for_status` or
   `json`: they don't wait for anything.
4. **Set-up lines for the rest of the project.** Every time you restart the
   asyncio prompt (see *Try your function*), your client and lists are gone.
   Copy these lines and paste them at the `>>>` prompt after each restart:

   ```python
   from solution import *
   client = httpx.AsyncClient(timeout=10)
   urls = [API + f"/items/{n}" for n in range(1, 11)]
   ```

   Then try the two examples above, and check.

### Task 2: Fetch many items at once

`fetch_all(client, urls)` fetches every url **at the same time**, and gives
back their data in the same order as `urls`:

```python
>>> await fetch_all(client, [API + "/items/3", API + "/items/1"])
[{'id': 3, 'name': 'item 3'}, {'id': 1, 'name': 'item 1'}]
>>> len(await fetch_all(client, urls))
10
```

1. Make the jobs first, without running them: `jobs = []`, then
   `for url in urls:` and `jobs.append(fetch_one(client, url))`. No `await`
   here (see *Awaiting in a loop runs one at a time*).
2. After the loop, run them all together and give back what you get:
   `return await asyncio.gather(*jobs)`. Don't forget the star (see *The
   star: spreading a list into a call*). `gather` already keeps the results
   in the order of the jobs, so there's nothing to sort.
3. Try `await fetch_all(client, urls)`, and watch the fake API's terminal:
   you should see up to `(10 in flight)`. With no urls at all, it gives back
   an empty list, `[]`: `await fetch_all(client, [])`. Check.

### Task 3: Share one client

So far the client came from outside. `fetch_items(base_url, ids)` is the
start of the job: it builds the addresses, opens **one** client, and fetches
everything with `fetch_all`:

```python
>>> await fetch_items(API, [3, 1, 2])
[{'id': 3, 'name': 'item 3'}, {'id': 1, 'name': 'item 1'}, {'id': 2, 'name': 'item 2'}]
```

1. Build the list of addresses: `urls = []`, then `for item_id in ids:` and
   `urls.append(f"{base_url}/items/{item_id}")`. Use the `base_url` you were
   given, not `API`. `ids` can be any list or a `range`, such as
   `range(1, 11)`, so loop over it with `for`.
2. Open one client, `async with httpx.AsyncClient(timeout=10) as client:`,
   and inside that block, indented under it:
   `return await fetch_all(client, urls)`. The `async with` closes the client
   when the block ends (see *An async client: httpx.AsyncClient*), so the
   `return` line must be inside the block. If it lines up with `async with`
   instead, you get `Cannot send a request, as the client has been closed`.
3. Try the example above. Then type `exit()` and run your whole file, which
   runs its `main()`:

   ```bash
   python work/python-async/solution.py
   ```

   (If it says `No module named 'httpx'`, run
   `uv run python work/python-async/solution.py` instead.)

   It prints ten items and `Fetched 10 items in 0.5 seconds` (or close).
   Read `main()` at the bottom of your file: it's normal code, so it starts
   the async part with `asyncio.run(fetch_items(...))`, once (see *Starting
   async code: asyncio.run*). Check.

### Task 4: Limit how many run at once

Now never more than `limit` requests at once. Two functions:
`fetch_one_limited(client, url, semaphore)` is `fetch_one`, but only while
holding a place in the semaphore, and `fetch_limited(client, urls, limit)` is
`fetch_all` with a semaphore of `limit` places:

```python
>>> len(await fetch_limited(client, urls, 3))
10
```

The fake API's terminal never shows more than `(3 in flight)`, and it takes
about 2 seconds: four rounds of half a second.

1. `fetch_one_limited`: like `cook_limited` in *Not too many at once:
   asyncio.Semaphore*. Inside `async with semaphore:`, indented under it:
   `return await fetch_one(client, url)`.
2. `fetch_limited`: first make **one** semaphore,
   `semaphore = asyncio.Semaphore(limit)`, before the loop.
3. Then as in `fetch_all`, but each job is
   `fetch_one_limited(client, url, semaphore)`, all with that same semaphore.
   `return await asyncio.gather(*jobs)`: after the loop, lined up with `for`.
   (A `return` indented inside the loop would end the function after the
   first url.)
4. Try it with limits of 3 and 1, watching the fake API's terminal. Check.

### Task 5: Keep going when some fail

`fetch_safely(client, urls, limit)` is `fetch_limited`, but a failed request
doesn't stop the others. It gives back **two** lists: the data from every
request that worked, and the urls that failed, each in the order of `urls`:

```python
>>> await fetch_safely(client, [API + "/items/1", API + "/broken/2", API + "/items/3"], 2)
([{'id': 1, 'name': 'item 1'}, {'id': 3, 'name': 'item 3'}], ['http://127.0.0.1:8765/broken/2'])
>>> items, failed = await fetch_safely(client, urls, 3)
>>> len(items), failed
(10, [])
```

1. Make the semaphore and the jobs exactly as in `fetch_limited`.
2. `results = await asyncio.gather(*jobs, return_exceptions=True)`: each
   failed job's error goes in the list instead of being raised (see *When
   some of them fail*).
3. `items = []` and `failed = []`. Then loop over the urls and the results
   together: `for url, result in zip(urls, results):`. If
   `isinstance(result, Exception)`, append the **url** to `failed`;
   otherwise append the result to `items`.
4. `return items, failed`, after the loop, lined up with `for`. (Two values
   with a comma between them, as in the text module's *Giving back two
   values*.) Try it, check, and commit and push your work:

```bash
git add -A
git commit -m "python-async: complete the fast fetcher"
git push
```

That's every required task. For this module the checks read your saved
files, so you can check before committing. Your work only counts on GitHub
once it's pushed.

### Task 6: Retry flaky requests

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

`fetch_with_retry(client, url, attempts=3, delay=0.1)` is `fetch_one` that
tries again when the server answers 429 "too many requests", or 500 or more.
It tries at most `attempts` times, waits `delay` seconds before the 2nd try,
twice that before the 3rd, and so on. If the last try fails too, it raises
that error. Any other error status, like a 404, raises straight away:

```python
>>> await fetch_with_retry(client, API + "/flaky/5")
{'id': 5, 'name': 'item 5'}
```

The fake API's terminal shows `503`, `503`, then `200` for `/flaky/5`.

1. Loop over the tries: `for attempt in range(1, attempts + 1):`.
2. Inside, `try:` `return await fetch_one(client, url)`. If it works, the
   `return` ends the function, and the loop with it.
3. `except httpx.HTTPStatusError as err:`. Inside it, first
   `status = err.response.status_code`. Then, if
   `(status != 429 and status < 500) or attempt == attempts:`, `raise` (on its
   own: it raises the same error again). A 429 or a 500 and up may work next
   time. Other 4xx statuses, like 404, won't change however often you ask.
   And after the last try there's nothing left to do.
4. After the `try`/`except`, still inside the loop, lined up with `try`:
   `await asyncio.sleep(delay)`, then `delay = delay * 2` (see *Trying again:
   retries and backoff*). Never `time.sleep()`: it would stop every other
   request too.
5. Try it on a new flaky number each time (`/flaky/6`, `/flaky/7`...), on
   `/limited/9`, which answers 429 once and then works, and on
   `/flaky/8?fails=5`, which fails five times: it should raise after 3
   tries. If `/limited/9` answers 404, your copy of the fake API is older
   than this step: stop it with Ctrl+C, run
   `cp modules/python-async/starter/fake_api.py work/python-async/fake_api.py`,
   and start it again. Check, then commit and push:

   ```bash
   git add -A
   git commit -m "python-async: retry flaky requests"
   git push
   ```

## What you built

![The same range, now busy: every one of its burners holds a steaming kettle while more kettles wait in a queue for one to come free, a long rack of cups fills up with each cup in its own place, a coral tag marks the one that failed while the rest carry on, and a ribbon of lantern light shows a single explorer in a green cloak weaving between them all, the way your fast fetcher sends many requests at once through one client, never more than the limit at a time, and keeps going when some fail.](images/what-you-built.webp)

A fast fetcher, built one function at a time. Each kettle is one request: the
fire does the heating, the way the server does the answering, and you are the
one explorer. `fetch_one` sends a request and brings back its item, like one
cup poured. `fetch_all` puts every kettle on before any has boiled, and each
cup goes in its own place in the row, in the order of `urls`. `fetch_items`
opens the one client they all share. `fetch_one_limited` and `fetch_limited`
gave the range its burners: a kettle waits in the queue until one comes free.
And `fetch_safely` keeps the rest going when one fails: you get the full cups
in one list, and the addresses that got a tag in another. If you did Task 6,
a kettle that failed goes back on for another try, after a wait that doubles
each time.

**Something to think about:** `limit` was handed to you. For a real API,
nobody hands it over: too low and you're back to waiting, too high and the
server slows down for everyone, or starts refusing you. How would you find a
good number for a server you don't own? And when a thousand people run a
fetcher like yours at the same moment, whose job is it to keep the server
standing: theirs, or the server's?
