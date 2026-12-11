"""Shared helpers for this module's task checks (not a test file itself).

Every check starts its own copy of the fake API (the course's modules/python-async/starter/fake_api.py,
never the learner's copy) on a free port, runs the learner's coroutine against it in a fresh event
loop with a time limit, and reads the server's counters: how many requests were in flight at once,
how many arrived, which client sent them. Concurrency is graded with those counters, not with clocks.
"""

import ast
import asyncio
import gc
import importlib.util
import inspect
import os
import re
import sys
import textwrap
import threading
import warnings
from contextlib import contextmanager
from pathlib import Path

import httpx

from course.testing import FriendlyFailure, expect, fail, load_solution

# Requests to the fake API must never go through a proxy.
for _name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(_name, None)
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "127.0.0.1,localhost"

START_API = "lesson.md#start-the-fake-api"
HTTP = "lesson.md#http-in-one-minute"
WAITING = "lesson.md#waiting-wastes-time"
COROUTINES = "lesson.md#coroutines-async-def-and-await"
RUN = "lesson.md#starting-async-code-asynciorun"
SLEEP = "lesson.md#waiting-without-blocking-asynciosleep"
GATHER = "lesson.md#many-at-once-asynciogather"
STAR = "lesson.md#the-star-spreading-a-list-into-a-call"
LOOP = "lesson.md#awaiting-in-a-loop-runs-one-at-a-time"
CLIENT = "lesson.md#an-async-client-httpxasyncclient"
SEMAPHORE = "lesson.md#not-too-many-at-once-asynciosemaphore"
FAILURES = "lesson.md#when-some-of-them-fail"
TIMEOUTS = "lesson.md#timeouts"
RETRIES = "lesson.md#trying-again-retries-and-backoff"
MISTAKES = "lesson.md#classic-mistakes"
FUNCTIONS = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"

TASK1 = "lesson.md#task-1-fetch-one-item"
TASK2 = "lesson.md#task-2-fetch-many-items-at-once"
TASK3 = "lesson.md#task-3-share-one-client"
TASK4 = "lesson.md#task-4-limit-how-many-run-at-once"
TASK5 = "lesson.md#task-5-keep-going-when-some-fail"
TASK6 = "lesson.md#task-6-retry-flaky-requests"

TASK_OF = {"fetch_one": (1, TASK1), "fetch_all": (2, TASK2), "fetch_items": (3, TASK3),
           "fetch_one_limited": (4, TASK4), "fetch_limited": (4, TASK4),
           "fetch_safely": (5, TASK5), "fetch_with_retry": (6, TASK6)}

TIME_LIMIT = 8           # seconds one learner call may take (the checks need well under 1)
_STUCK = []              # set once a call blocked the whole program: later checks fail fast
TAG = "x-course-check"   # a header only the checks' own client sends
ORIGINAL_CLIENT = httpx.AsyncClient


# --- the fake API -------------------------------------------------------------------------------

def _fake_api_module():
    """The course's own fake_api.py, loaded by path under a name no other module uses."""
    name = "_python_async_fake_api"
    if name not in sys.modules:
        path = Path(__file__).resolve().parents[1] / "starter" / "fake_api.py"
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


@contextmanager
def fake_api(delay=0.2):
    """A fresh fake API on a free port, shut down afterwards whatever happens."""
    server = _fake_api_module().FakeAPI(port=0, delay=delay)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def path_of(url):
    return "/" + url.split("//", 1)[-1].split("/", 1)[-1]


# --- loading the learner's file -----------------------------------------------------------------

def solution():
    return load_solution("solution.py")


def source_of(func):
    try:
        return textwrap.dedent(inspect.getsource(func))
    except (OSError, TypeError):
        return ""


def async_function(module, name):
    """The learner's function called `name`, which must be written with `async def`."""
    func = getattr(module, name, None)
    task, see = TASK_OF[name]
    if func is None:
        source = Path(module.__file__).read_text()
        if f"def {name}(" in source:
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the function above it. Move `async def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS)
        fail(f"I can't find a function called {name} in your file. Keep the `async def {name}(...)` "
             f"line from the starter, and write Task {task} under it.", see=see)
    if not inspect.iscoroutinefunction(func):
        fail(f"{name} is written with plain `def`. Write it with `async def {name}(...)`: only an "
             "async function can use await, and the checks (and asyncio.gather) need it to give "
             "back a coroutine.", see=COROUTINES)
    return func


def calls_in(func):
    """Every call inside func's source, as text: 'time.sleep', 'httpx.get', 'asyncio.Semaphore'..."""
    try:
        tree = ast.parse(source_of(func))
    except SyntaxError:
        return []
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            found.append(ast.unparse(node.func))
    return found


def names_in_scope(module, func):
    """The names a call in `func` can use: the module's own, plus any `import` inside func itself."""
    import time

    names = dict(vars(module))
    try:
        tree = ast.parse(source_of(func))
    except SyntaxError:
        return names
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "time":
                    names[alias.asname or "time"] = time
        elif isinstance(node, ast.ImportFrom) and node.module == "time":
            for alias in node.names:
                if alias.name == "sleep":
                    names[alias.asname or "sleep"] = time.sleep
    return names


def runs_time_sleep(call, names):
    """True if a call such as 'time.sleep', 'sleep', 'pause' or 't.sleep' is time.sleep under any name."""
    import time

    first, *rest = call.split(".")
    value = names.get(first)
    for part in rest:
        value = getattr(value, part, None)
    return value is time.sleep


def no_blocking_calls(module, name):
    """Code that stops the whole event loop, found in the source of one learner function."""
    func = getattr(module, name)
    calls = calls_in(func)
    names = names_in_scope(module, func)
    if any(runs_time_sleep(call, names) for call in calls):
        fail(f"{name} calls time.sleep(). time.sleep stops the WHOLE program, so every other "
             "request waits too. In async code, wait with `await asyncio.sleep(seconds)`.", see=SLEEP)
    for blocking in ("httpx.get", "httpx.post", "httpx.request", "httpx.Client", "requests.get"):
        if blocking in calls:
            fail(f"{name} calls {blocking}(), which isn't async: while it waits for the answer, "
                 "nothing else can run. Use the async client: `await client.get(url)`.", see=CLIENT)


# --- running the learner's coroutines -----------------------------------------------------------

def where_raised(exc):
    """The learner's function the error came from (the innermost frame in solution.py)."""
    name = None
    tb = exc.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code.co_filename.endswith("solution.py"):
            name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def explain(what, exc, calling):
    """Fail with the best explanation of an error the learner's code raised."""
    text = str(exc)
    inner = where_raised(exc)
    if isinstance(exc, NotImplementedError):
        if inner and inner != calling and inner in TASK_OF:
            task, see = TASK_OF[inner]
            fail(f"{calling}() uses {inner}(), which isn't written yet. Finish Task {task} first.", see=see)
        task, see = TASK_OF.get(calling, (None, None))
        fail(f"{calling}() isn't written yet. Replace the `raise NotImplementedError` line with your "
             "code.", see=see)
    if isinstance(exc, RuntimeError) and "cannot be called from a running event loop" in text:
        fail(f"{what} crashed: RuntimeError: {text}.\nYou called asyncio.run() inside async code "
             f"(in {inner or calling}). asyncio.run() is only for starting the async world from normal "
             "code, once, like main() does. Inside an async def, use await instead: "
             "`await asyncio.gather(*jobs)`, `await fetch_all(client, urls)`.", see=RUN)
    if isinstance(exc, RuntimeError) and "different event loop" in text:
        fail(f"{what} crashed: RuntimeError: {text}.\nThe Semaphore was made outside the function "
             "(at the top of the file?), so it belongs to another event loop. Make it inside "
             "fetch_limited: `semaphore = asyncio.Semaphore(limit)`.", see=SEMAPHORE)
    if isinstance(exc, RuntimeError) and "client has been closed" in text:
        fail(f"{what} crashed: RuntimeError: {text}\nYou used the client after the "
             "`async with httpx.AsyncClient(...) as client:` block ended, and the block closes the "
             "client when it ends. Indent `return await fetch_all(client, urls)` one step more, so "
             "it sits under the `async with` line.", see=TASK3)
    if isinstance(exc, AttributeError) and "'coroutine' object has no attribute" in text:
        attribute = text.rsplit("'", 2)[-2]
        fail(f"{what} crashed: AttributeError: {text}.\nAn `await` is missing. Without it, "
             f"`client.get(url)` gives back a coroutine (a job not done yet), not the response, so "
             f"it has no .{attribute}. Write `response = await client.get(url)`.", see=COROUTINES)
    if isinstance(exc, AttributeError) and "'_GatheringFuture' object" in text:
        fail(f"{what} crashed: AttributeError: {text}.\nPut `await` in front of asyncio.gather(...): "
             "without it you get the unfinished job, not the list of results.", see=GATHER)
    # Python 3.12 says "object dict can't be used in 'await' expression"; newer versions
    # say "'dict' object can't be awaited". Both mean the same.
    if isinstance(exc, TypeError) and ("can't be used in 'await' expression" in text
                                       or "can't be awaited" in text):
        found = re.search(r"object (\w+) can't be used|'(\w+)' object can't be awaited", text)
        thing = (found.group(1) or found.group(2)) if found else "value"
        fail(f"{what} crashed: TypeError: {text}.\nThere's an `await` in front of something that "
             f"isn't async (a {thing}). Only await async things, such as client.get(url) and your "
             "own async functions. response.json() and response.raise_for_status() are normal "
             "methods: no await in front of them.", see=CLIENT)
    if isinstance(exc, TypeError) and "unhashable type: 'list'" in text:
        fail(f"{what} crashed: TypeError: {text}.\nasyncio.gather() was given a list. It wants the "
             "jobs as separate values: put a star in front of the list, "
             "`await asyncio.gather(*jobs)`.", see=STAR)
    if isinstance(exc, TypeError) and ("coroutine or an awaitable is required" in text
                                       or "unhashable type" in text):
        fail(f"{what} crashed: TypeError: {text}.\nasyncio.gather() needs coroutines: call the "
             "function, with its brackets, and don't await it first. `fetch_one(client, url)` is a "
             "coroutine; `fetch_one` on its own, or the result of `await fetch_one(...)`, isn't.",
             see=GATHER)
    if isinstance(exc, TypeError) and "does not support the context manager protocol" in text:
        thing = text.split("'")[1].rsplit(".", 1)[-1]   # newer Pythons say asyncio.locks.Semaphore
        fail(f"{what} crashed: TypeError: {text}.\n{thing} is used with `async with`, not "
             f"plain `with`: `async with ...:`.", see=SEMAPHORE if thing == "Semaphore" else CLIENT)
    if isinstance(exc, TypeError) and "missing" in text and "required positional argument" in text:
        fail(f"{what} crashed: TypeError: {text}.\nA function was called with too few values. "
             "Check the call matches its def line: fetch_one(client, url), "
             "fetch_one_limited(client, url, semaphore).", see=FUNCTIONS)
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        url = str(exc.request.url)
        hint = ("That address doesn't exist on the fake API: check how you built it. Item "
                "addresses look like f\"{base_url}/items/{item_id}\"." if status == 404 else
                "The fake API answered with an error on purpose.")
        fail(f"{what} crashed: the request for {path_of(url)} failed with status {status}. {hint}",
             see=HTTP)
    if isinstance(exc, httpx.UnsupportedProtocol):
        fail(f"{what} crashed: {text}\nEach address must start with http://. Build it from the "
             "base_url you were given: f\"{base_url}/items/{item_id}\".", see=TASK3)
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        fail(f"{what} crashed: {type(exc).__name__}: couldn't connect. Use the address you were "
             "given (url, or base_url), not one you typed in yourself such as API.", see=TASK3)
    if isinstance(exc, httpx.TimeoutException):
        fail(f"{what} crashed: {type(exc).__name__}: the fake API took too long to answer.",
             see=TIMEOUTS)
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError)):
        fail(f"{what} was still running after {TIME_LIMIT} seconds, when it should take well under "
             "one. Is something waiting forever: a semaphore that's never given back, a "
             "`while` loop that never ends?", see=MISTAKES)
    fail(f"{what} crashed with {type(exc).__name__}: {text}\n"
         "Try the same call yourself (see Try your function) to see the full error, and read it "
         "from the bottom up.", see=READING)


def run(what, make, calling, client=True):
    """Run the learner's coroutine in a fresh event loop, in a thread, with a time limit.

    `make(client)` (or `make()` with client=False) calls the learner's function and gives back its
    coroutine. The checks' own client sends a header only it sends, so the server can tell whether
    a request came through it. Gives back the result, after checking it isn't an unfinished job.
    """
    outcome = {}

    async def main():
        if client:
            async with ORIGINAL_CLIENT(headers={TAG: "yes"}, timeout=10) as checks_client:
                return await asyncio.wait_for(make(checks_client), TIME_LIMIT)
        return await asyncio.wait_for(make(), TIME_LIMIT)

    def target():
        try:
            outcome["value"] = asyncio.run(main())
        except BaseException as exc:  # noqa: BLE001 - explained below, in the checks' thread
            outcome["error"] = exc

    if _STUCK:
        fail(_STUCK[0], see=SLEEP)
    gc.collect()  # leftovers from an earlier run must not be blamed on this one
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        thread.join(TIME_LIMIT + 10)
        if thread.is_alive():
            _STUCK.append(
                f"{what} was still running after {TIME_LIMIT} seconds, and the time limit couldn't "
                "stop it. Something is blocking the whole program: time.sleep(), httpx.get() (not "
                "async), or a loop that never ends. In async code, wait with await.")
            fail(_STUCK[0], see=SLEEP)
        if "error" in outcome:
            explain(what, outcome["error"], calling)
        got = outcome.get("value")
        check_not_unfinished(what, got)
        gc.collect()
    never = sorted({name for name in (str(w.message).split("'")[1] for w in caught
                    if "was never awaited" in str(w.message) and "'" in str(w.message))
                    if not name.startswith(LIBRARY_COROUTINES)})
    if never:
        call = "asyncio.sleep" if never[0] == "sleep" else never[0]
        fail(f"{what} ran, but Python warned: coroutine '{never[0]}' was never awaited. Somewhere "
             f"you called {call}(...) without `await` (or without giving it to "
             "asyncio.gather), so that job never ran.", see=COROUTINES)
    return got


# Coroutines inside httpx's network library. When a learner's gather is cancelled part-way,
# one of these can be dropped un-awaited by the library itself: not the learner's mistake.
LIBRARY_COROUTINES = ("connect_tcp.",)


def check_not_unfinished(what, got):
    """A coroutine or future given back means an `await` is missing."""
    if inspect.iscoroutine(got):
        name = got.__qualname__
        got.close()
        fail(f"{what} gave back a coroutine object (from {name}), not the data. A coroutine is a "
             f"job that hasn't run yet: put `await` in front of the call to {name}(...).",
             see=COROUTINES)
    if isinstance(got, asyncio.Future):
        fail(f"{what} gave back an unfinished asyncio job, not the results. Put `await` in front of "
             "asyncio.gather(...): `return await asyncio.gather(*jobs)`.", see=GATHER)
    if isinstance(got, (list, tuple)) and any(inspect.iscoroutine(x) for x in got):
        for x in got:
            if inspect.iscoroutine(x):
                x.close()
        fail(f"{what} gave back a list of coroutine objects: jobs that never ran. Give the list to "
             "asyncio.gather and await it: `return await asyncio.gather(*jobs)`.", see=GATHER)


def run_catching(what, make, calling):
    """Like run(), but hand back an httpx.HTTPStatusError instead of explaining it."""
    errors = {}

    async def wrapped(client):
        try:
            return await make(client)
        except httpx.HTTPStatusError as exc:
            errors["error"] = exc
            return None

    got = run(what, wrapped, calling)
    return got, errors.get("error")


# --- checking what reached the server ----------------------------------------------------------

def used_given_client(server, name):
    """Every request must have come through the client the checks passed in."""
    expect(server.total > 0,
           f"{name} didn't send any request to the fake API. Send it with the client you were "
           "given: `response = await client.get(url)`.", see=TASK1)
    strangers = [e for e in server.log if TAG not in {k.lower() for k in e["headers"]}]
    expect(not strangers,
           f"{name} didn't use the client it was given: the request for {strangers[0]['path'] if strangers else ''} "
           "came from another client. Don't make a new httpx.AsyncClient (or use httpx.get) "
           "inside it: use the `client` parameter, `await client.get(url)`. One client, shared by "
           "every request, reuses its connections.", see=CLIENT)


def item(n):
    return {"id": n, "name": f"item {n}"}


@contextmanager
def counting_clients(module):
    """Count the httpx.AsyncClients the learner's code makes (and whether they get closed)."""
    made = []

    class CountingClient(ORIGINAL_CLIENT):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            made.append(self)

    CountingClient.__name__ = CountingClient.__qualname__ = "AsyncClient"  # as the learner knows it

    old_module_attr = module.__dict__.get("AsyncClient")
    httpx.AsyncClient = CountingClient
    if old_module_attr is ORIGINAL_CLIENT:
        module.AsyncClient = CountingClient
    try:
        yield made
    finally:
        httpx.AsyncClient = ORIGINAL_CLIENT
        if old_module_attr is ORIGINAL_CLIENT:
            module.AsyncClient = ORIGINAL_CLIENT


def earlier_task_works(module, name, task, see):
    """Later tasks build on fetch_one (Task 1): make sure it works first, with a short message."""
    func = getattr(module, name, None)
    if func is None or not inspect.iscoroutinefunction(func):
        fail(f"This task uses {name}() from Task {task}, which isn't working yet. Get Task {task} "
             "passing first.", see=see)
    with fake_api(delay=0) as server:
        try:
            got = run(f"{name}(client, API + '/items/1')", lambda c: func(c, server.url + "/items/1"), name)
        except FriendlyFailure:
            if _STUCK:
                raise
            got = None
    if got != item(1):
        fail(f"This task uses {name}() from Task {task}, which isn't working yet. Get Task {task} "
             "passing first.", see=see)


def semaphore_hints(module):
    """Why a semaphore didn't limit anything, read from the learner's source."""
    limited = getattr(module, "fetch_one_limited", None)
    whole = getattr(module, "fetch_limited", None)
    inner_calls = calls_in(limited) if limited else []
    outer_src = source_of(whole) if whole else ""
    if any(c.endswith("Semaphore") for c in inner_calls):
        return ("fetch_one_limited makes its own new Semaphore each time it's called, so every "
                "request has a semaphore to itself and none of them ever waits. Make ONE semaphore "
                "in fetch_limited and pass that same one to every fetch_one_limited call.")
    if "async with semaphore" not in source_of(limited) and "acquire" not in source_of(limited):
        return ("fetch_one_limited doesn't use its semaphore. Put the request inside "
                "`async with semaphore:`, so it waits for a free place first.")
    if "Semaphore(" not in outer_src:
        return ("fetch_limited should make the semaphore, ONE for all the urls: "
                "`semaphore = asyncio.Semaphore(limit)`, then pass it to every fetch_one_limited call.")
    if "fetch_one_limited(" not in outer_src:
        return ("fetch_limited should gather fetch_one_limited(client, url, semaphore) for each "
                "url. Calling fetch_one directly skips the semaphore.")
    tree = ast.parse(outer_src)
    for node in ast.walk(tree):
        if isinstance(node, (ast.For, ast.ListComp, ast.GeneratorExp)):
            if "Semaphore(" in ast.unparse(node):
                return ("fetch_limited makes a new Semaphore for each url (inside the loop), so "
                        "each request has its own. Make it once, before the loop.")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and ast.unparse(node.func).endswith("Semaphore") and node.args:
            if not any(isinstance(n, ast.Name) and n.id == "limit" for n in ast.walk(node.args[0])):
                return (f"fetch_limited makes its Semaphore with a fixed number, "
                        f"{ast.unparse(node)}. Use the `limit` you were given: `asyncio.Semaphore(limit)`, "
                        "not a fixed number, so the limit can change from call to call.")
    return ("Make ONE semaphore with asyncio.Semaphore(limit), pass that same semaphore to every "
            "fetch_one_limited call, and inside fetch_one_limited put the request under "
            "`async with semaphore:`.")
