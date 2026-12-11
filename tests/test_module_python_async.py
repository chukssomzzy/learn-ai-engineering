"""python-async: the module's checks, driven through the CLI.

Each mistake variant keeps every other function correct (via python_async.write), so the check
for the mistaken task is the one that fails and explains itself.
"""

import ast
import re

import pytest
from helpers import ROOT, course, load_checks, start
from solutions import python_async
from solutions.python_async import PARTS

MODULE = ROOT / "modules/python-async"

ONE = PARTS["fetch_one"]
ALL = PARTS["fetch_all"]
ITEMS = PARTS["fetch_items"]
LIMITED = PARTS["fetch_one_limited"]
LIMIT = PARTS["fetch_limited"]
SAFELY = PARTS["fetch_safely"]
RETRY = PARTS["fetch_with_retry"]


def check(learner):
    return course(learner, "check", "python-async")


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_starter_matches_the_reference():
    starter = ast.parse((MODULE / "starter/solution.py").read_text())
    functions = [n.name for n in starter.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    assert functions == [*PARTS, "main"]
    for node in starter.body:
        if isinstance(node, ast.AsyncFunctionDef):
            assert isinstance(node.body[-1], ast.Raise), node.name   # still a stub
    reference = ast.parse(python_async.SOLUTION)
    assert ast.dump(starter.body[-2]) == ast.dump(reference.body[-2])   # main() is the same


def test_lesson_headings_that_course_testing_links_to_exist():
    lesson = (MODULE / "lesson.md").read_text()
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", lesson, re.MULTILINE), heading


def test_fake_api_counts_what_the_checks_need():
    """The server the checks use: delays, failures, flaky paths and the in-flight counter."""
    import asyncio

    import httpx

    checks = load_checks(MODULE)

    async def scenario(base):
        async with httpx.AsyncClient() as client:
            responses = await asyncio.gather(*[client.get(f"{base}/items/{n}") for n in range(4)])
            flaky = [(await client.get(f"{base}/flaky/1?fails=1")).status_code for _ in range(2)]
            broken = (await client.get(f"{base}/broken/1")).status_code
            missing = (await client.get(f"{base}/nope")).status_code
            return [r.json() for r in responses], flaky, broken, missing

    with checks.fake_api(delay=0.2) as server:
        items, flaky, broken, missing = asyncio.run(asyncio.wait_for(scenario(server.url), 20))
    assert items == [{"id": n, "name": f"item {n}"} for n in range(4)]
    assert (flaky, broken, missing) == ([503, 200], 500, 404)
    assert server.max_in_flight >= 2 and server.total == 8 and server.in_flight == 0


def test_fake_api_limited_answers_429_once_with_retry_after():
    """/limited/N is the rate-limit practice: 429 with Retry-After and a JSON reason, then 200."""
    import httpx

    checks = load_checks(MODULE)
    with checks.fake_api(delay=0) as server, httpx.Client(base_url=server.url) as client:
        first = client.get("/limited/4")
        second = client.get("/limited/4")
    assert first.status_code == 429 and first.headers["retry-after"] == "1"
    assert "too many requests" in first.json()["error"]
    assert second.status_code == 200 and second.json() == {"id": 4, "name": "item 4"}


def test_lesson_project_examples_match_the_reference():
    """The project examples in the lesson are what the reference solution really gives."""
    import asyncio

    import httpx

    checks = load_checks(MODULE)
    namespace = {}
    exec(python_async.SOLUTION, namespace)  # noqa: S102 - our own reference code

    async def scenario(api):
        async with httpx.AsyncClient() as client:
            return [
                await namespace["fetch_one"](client, api + "/items/7"),
                await namespace["fetch_all"](client, [api + "/items/3", api + "/items/1"]),
                await namespace["fetch_items"](api, [3, 1, 2]),
                await namespace["fetch_safely"](client, [api + "/items/1", api + "/broken/2", api + "/items/3"], 2),
                await namespace["fetch_with_retry"](client, api + "/flaky/5", delay=0.01),
            ]

    with checks.fake_api(delay=0) as server:
        results = asyncio.run(asyncio.wait_for(scenario(server.url), 20))
    lesson = (MODULE / "lesson.md").read_text()
    for result in results:
        shown = repr(result).replace(server.url, "http://127.0.0.1:8765")
        assert f"\n{shown}\n" in lesson, shown


def test_unwritten_starter_is_explained(learner):
    start(learner, "python-async")
    r = check(learner)
    assert r.returncode == 1
    assert "fetch_one() isn't written yet. Replace the `raise NotImplementedError` line" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-async")
    python_async.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 6 (optional): Retry flaky requests" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-async")
    python_async.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "fetch_with_retry() isn't written yet" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-async")
    python_async.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "fetched the items one at a time" in r.stdout, r.stdout


MISTAKES = {
    # Task 1
    # `def` where `async def` was meant, with an `await` inside: Python can't read the whole file.
    "one_def_with_await": (dict(fetch_one=ONE.replace("async def fetch_one", "def fetch_one")),
                           "solution.py: on line 12, `await` can only be used inside an `async def` function. "
                           "Did you write `def` instead of `async def`?",
                           "missing colon", "outside async function"),
    "one_plain_def": (dict(fetch_one='''

def fetch_one(client, url):
    response = client.get(url)
    return response
'''), "fetch_one is written with plain `def`"),
    "one_no_await": (dict(fetch_one=ONE.replace("await client.get", "client.get")),
                     "An `await` is missing", "never awaited"),
    "one_await_json": (dict(fetch_one=ONE.replace("return response.json()", "return await response.json()")),
                       "isn't async (a dict)"),
    "one_no_raise_for_status": (dict(fetch_one=ONE.replace("    response.raise_for_status()\n", "")),
                                "Call `response.raise_for_status()`"),
    "one_returns_response": (dict(fetch_one=ONE.replace("return response.json()", "return response")),
                             "gave back the response itself"),
    "one_returns_text": (dict(fetch_one=ONE.replace("return response.json()", "return response.text")),
                         "Turn it into Python data with response.json()"),
    "one_no_return": (dict(fetch_one=ONE.replace("return response.json()", "response.json()")),
                      "It needs a `return` line"),
    "one_returns_coroutine": (dict(fetch_one='''

async def fetch_one(client, url):
    return client.get(url)
'''), "gave back a coroutine object (from AsyncClient.get)"),
    "one_own_client": (dict(fetch_one='''

async def fetch_one(client, url):
    async with httpx.AsyncClient() as own:
        response = await own.get(url)
    response.raise_for_status()
    return response.json()
'''), "fetch_one didn't use the client it was given"),
    "one_sync_get": (dict(fetch_one=ONE.replace("await client.get(url)", "httpx.get(url)")),
                     "calls httpx.get(), which isn't async"),
    "one_blocks_forever": (dict(fetch_one=ONE.replace("    response = await", "    while True:\n        pass\n    response = await")),
                           "the time limit couldn't stop it", "took longer than"),
    "one_time_sleep": (dict(fetch_one=ONE.replace("    response = await", "    time.sleep(0.1)\n    response = await")),
                       "calls time.sleep()"),
    # Task 2
    "all_await_in_loop": (dict(fetch_all='''

async def fetch_all(client, urls):
    results = []
    for url in urls:
        results.append(await fetch_one(client, url))
    return results
'''), "fetched the items one at a time"),
    "all_no_gather": (dict(fetch_all=ALL.replace("return await asyncio.gather(*jobs)", "return jobs")),
                      "gave back a list of coroutine objects"),
    "all_gather_not_awaited": (dict(fetch_all=ALL.replace("return await asyncio.gather", "return asyncio.gather")),
                               "Put `await` in front of asyncio.gather"),
    # Leftover never-awaited coroutines from one check must not be blamed on the next one.
    "all_no_star": (dict(fetch_all=ALL.replace("gather(*jobs)", "gather(jobs)")), "put a star in front of the list",
                    "which isn't working yet"),
    "all_gather_functions": (dict(fetch_all=ALL.replace("jobs.append(fetch_one(client, url))", "jobs.append(fetch_one)")),
                             "asyncio.gather() needs coroutines"),
    "all_awaited_jobs": (dict(fetch_all=ALL.replace("jobs.append(fetch_one(client, url))",
                                                    "jobs.append(await fetch_one(client, url))")),
                         "asyncio.gather() needs coroutines"),
    "all_asyncio_run": (dict(fetch_all=ALL.replace("return await asyncio.gather(*jobs)",
                                                   "return asyncio.run(asyncio.gather(*jobs))")),
                        "You called asyncio.run() inside async code"),
    "all_finish_order": (dict(fetch_all='''

async def fetch_all(client, urls):
    results = []

    async def one(url):
        results.append(await fetch_one(client, url))

    await asyncio.gather(*[one(url) for url in urls])
    return results
'''), "Give back exactly what asyncio.gather gives you"),
    # Task 3
    "items_never_closed": (dict(fetch_items=ITEMS.replace(
        "    async with httpx.AsyncClient(timeout=10) as client:\n        return await fetch_all(client, urls)",
        "    client = httpx.AsyncClient(timeout=10)\n    return await fetch_all(client, urls)")),
        "never closed its client"),
    # The return dedented out of the async with block: the client is closed by then.
    "items_return_after_block": (dict(fetch_items=ITEMS.replace(
        "        return await fetch_all(client, urls)",
        "        pass\n    return await fetch_all(client, urls)")),
        "after the `async with httpx.AsyncClient(...) as client:` block ended",
        "Try the same call yourself"),
    "items_plain_with": (dict(fetch_items=ITEMS.replace("async with httpx", "with httpx")),
                         "AsyncClient is used with `async with`"),
    "items_client_per_item": (dict(fetch_items='''

async def fetch_items(base_url, ids):
    results = []
    for item_id in ids:
        async with httpx.AsyncClient() as client:
            results.append(await fetch_one(client, f"{base_url}/items/{item_id}"))
    return results
'''), "made 4 httpx.AsyncClients for 4 items"),
    "items_wrong_address": (dict(fetch_items=ITEMS.replace("/items/{item_id}", "/item/{item_id}")),
                            "That address doesn't exist on the fake API"),
    "items_plain_def_with_run": (dict(fetch_items='''

def fetch_items(base_url, ids):
    urls = [f"{base_url}/items/{item_id}" for item_id in ids]

    async def go():
        async with httpx.AsyncClient() as client:
            return await fetch_all(client, urls)

    return asyncio.run(go())
'''), "fetch_items is written with plain `def`"),
    "items_no_return": (dict(fetch_items=ITEMS.replace("return await fetch_all", "await fetch_all")),
                        "fetch_items(base_url, [3, 1, 2]) gave back None"),
    # Task 4
    "limited_ignores_semaphore": (dict(fetch_one_limited='''

async def fetch_one_limited(client, url, semaphore):
    return await fetch_one(client, url)
'''), "sent its request while the semaphore was taken"),
    "limited_plain_with": (dict(fetch_one_limited=LIMITED.replace("async with semaphore", "with semaphore")),
                           "Semaphore is used with `async with`"),
    "limit_semaphore_per_url": (dict(fetch_limited=LIMIT.replace(
        "    semaphore = asyncio.Semaphore(limit)\n", "").replace(
        "fetch_one_limited(client, url, semaphore)", "fetch_one_limited(client, url, asyncio.Semaphore(limit))")),
        "makes a new Semaphore for each url"),
    "limited_own_semaphore": (dict(fetch_one_limited=LIMITED.replace("async with semaphore:", "async with asyncio.Semaphore(1):")),
                              "sent its request while the semaphore was taken"),
    "limit_fixed_number": (dict(fetch_limited=LIMIT.replace("Semaphore(limit)", "Semaphore(3)")),
                           "Use the `limit` you were given: `asyncio.Semaphore(limit)`, not a fixed number",
                           "Make ONE semaphore with asyncio.Semaphore(limit)"),
    # A `return` indented into the for loop ends the function after the first url.
    "limit_return_in_loop": (dict(fetch_limited='''

async def fetch_limited(client, urls, limit):
    semaphore = asyncio.Semaphore(limit)
    jobs = []
    for url in urls:
        jobs.append(fetch_one_limited(client, url, semaphore))
        return await asyncio.gather(*jobs)
'''), "came back with only 1 result, but there are 8 urls"),
    "limit_skips_semaphore": (dict(fetch_limited=LIMIT.replace("fetch_one_limited(client, url, semaphore)", "fetch_one(client, url)")),
                              "Calling fetch_one directly skips the semaphore"),
    "limit_semaphore_at_top": (dict(fetch_limited='''

SEMAPHORE = asyncio.Semaphore(3)


async def fetch_limited(client, urls, limit):
    jobs = []
    for url in urls:
        jobs.append(fetch_one_limited(client, url, SEMAPHORE))
    return await asyncio.gather(*jobs)
'''), "`semaphore = asyncio.Semaphore(limit)`"),
    "limit_await_in_loop": (dict(fetch_limited='''

async def fetch_limited(client, urls, limit):
    semaphore = asyncio.Semaphore(limit)
    results = []
    for url in urls:
        results.append(await fetch_one_limited(client, url, semaphore))
    return results
'''), "sent the requests one at a time, though 3 may run at once"),
    "limited_never_releases": (dict(fetch_one_limited='''

async def fetch_one_limited(client, url, semaphore):
    await semaphore.acquire()
    return await fetch_one(client, url)
'''), "never gave its place in the semaphore back", "took longer than"),
    # Task 5
    "safely_no_return_exceptions": (dict(fetch_safely=SAFELY.replace(", return_exceptions=True", "")),
                                    "return_exceptions=True"),
    "safely_try_around_gather": (dict(fetch_safely='''

async def fetch_safely(client, urls, limit):
    semaphore = asyncio.Semaphore(limit)
    jobs = []
    for url in urls:
        jobs.append(fetch_one_limited(client, url, semaphore))
    try:
        return await asyncio.gather(*jobs), []
    except httpx.HTTPError:
        return [], list(urls)
'''), "counted every url as failed"),
    "safely_errors_in_failed": (dict(fetch_safely=SAFELY.replace("failed.append(url)", "failed.append(result)")),
                                "It should hold the urls that failed"),
    "safely_no_split": (dict(fetch_safely=SAFELY.replace("    return items, failed", "    return results, []")),
                        "put error objects in the items list"),
    "safely_no_limit": (dict(fetch_safely=SAFELY.replace("fetch_one_limited(client, url, semaphore)", "fetch_one(client, url)")),
                        "requests in flight at once, but the limit is 2"),
    "safely_return_in_loop": (dict(fetch_safely=SAFELY.replace(
        "            items.append(result)\n    return items, failed",
        "            items.append(result)\n        return items, failed")),
        "came back with only 1 result, but there are 5 urls"),
    "safely_one_list": (dict(fetch_safely=SAFELY.replace("return items, failed", "return items")),
                        "should give back two lists"),
    # Task 6 (optional: the module still passes, so only the message is checked)
    "retry_time_sleep": (dict(fetch_with_retry=RETRY.replace("await asyncio.sleep(delay)", "time.sleep(delay)")),
                         "fetch_with_retry calls time.sleep()"),
    "retry_no_wait": (dict(fetch_with_retry=RETRY.replace("        await asyncio.sleep(delay)\n", "")),
                      "tried again straight away"),
    "retry_no_doubling": (dict(fetch_with_retry=RETRY.replace("        delay = delay * 2\n", "")),
                          "The wait should double each time"),
    "retry_one_too_many": (dict(fetch_with_retry=RETRY.replace("range(1, attempts + 1)", "range(attempts + 1)")),
                           "attempts=3 means 3 tries in total"),
    "retry_swallows_last_error": (dict(fetch_with_retry=RETRY.replace(" or attempt == attempts", "")),
                                  "after its last try failed"),
    "retry_sleep_not_awaited": (dict(fetch_with_retry=RETRY.replace("await asyncio.sleep(delay)", "asyncio.sleep(delay)")),
                                "Python warned: coroutine 'sleep' was never awaited"),
    # Waiting far too long is as wrong as not waiting: the schedule is delay, then twice delay.
    "retry_waits_too_long": (dict(fetch_with_retry=RETRY.replace("await asyncio.sleep(delay)", "await asyncio.sleep(delay * 4)")),
                             "The first wait should be `delay` (0.2 seconds)"),
    # Wrong schedules that the first, looser check let through: all are still "backing off".
    "retry_doubles_before_sleeping": (dict(fetch_with_retry=swap(
        RETRY, "        await asyncio.sleep(delay)\n        delay = delay * 2\n",
        "        delay = delay * 2\n        await asyncio.sleep(delay)\n")),
                                      "The first wait should be `delay` (0.2 seconds)"),
    "retry_sleeps_before_the_first_request": (dict(fetch_with_retry=swap(
        swap(RETRY, "        await asyncio.sleep(delay)\n        delay = delay * 2\n", ""),
        "        try:\n", "        await asyncio.sleep(delay)\n        delay = delay * 2\n        try:\n")),
                                              "before its first request"),
    "retry_linear_waits": (dict(fetch_with_retry=swap(
        RETRY, "        await asyncio.sleep(delay)\n        delay = delay * 2\n",
        "        await asyncio.sleep(delay * attempt)\n")),
                           "The wait should double each time"),
    "retry_triples_the_wait": (dict(fetch_with_retry=swap(RETRY, "delay = delay * 2", "delay = delay * 3")),
                               "Each wait should be twice the one before"),
    "retry_aliased_sleep": (dict(fetch_with_retry=RETRY.replace("await asyncio.sleep(delay)", "pause(delay)"),
                                 extra="\n\nfrom time import sleep as pause\n"),
                            "fetch_with_retry calls time.sleep()"),
    "retry_module_alias_sleep": (dict(fetch_with_retry=RETRY.replace("await asyncio.sleep(delay)", "t.sleep(delay)"),
                                      extra="\n\nimport time as t\n"),
                                 "fetch_with_retry calls time.sleep()"),
    "retry_retries_404": (dict(fetch_with_retry=swap(RETRY, "(status != 429 and status < 500) or ", "")),
                          "for a page that doesn't exist"),
    # The old rule, "raise for anything under 500", gives up on a 429 that would work next time.
    "retry_gives_up_on_429": (dict(fetch_with_retry=swap(RETRY, "(status != 429 and status < 500)",
                                                         "status < 500")),
                              "raised straight away when the server answered 429"),
    # Retrying every 4xx is the opposite mistake: a 404 is asked for three times.
    "retry_retries_every_4xx": (dict(fetch_with_retry=swap(RETRY, "(status != 429 and status < 500) or ",
                                                           "status < 400 or ")),
                                "for a page that doesn't exist"),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message, *wrong = MISTAKES[name]
    start(learner, "python-async")
    python_async.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1 or name.startswith("retry_"), r.stdout
    assert message in r.stdout, r.stdout
    for w in wrong:
        assert w not in r.stdout, r.stdout


def test_task3_addresses_not_built_from_base_url_are_explained(learner):
    """An address that goes elsewhere (like API, while the learner's own fake API runs) is named."""
    checks = load_checks(MODULE)
    start(learner, "python-async")
    with checks.fake_api(delay=0) as elsewhere:   # stands in for the fake API the learner started
        python_async.write(learner, fetch_items=ITEMS.replace(
            'f"{base_url}/items/{item_id}"', f'"{elsewhere.url}/items/" + str(item_id)'))
        r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "sent no requests to the fake API this check started" in r.stdout, r.stdout
    assert "one at a time" not in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the parts must pass too.
    dict(fetch_all='''

async def fetch_all(client, urls):
    return await asyncio.gather(*[fetch_one(client, url) for url in urls])
'''),
    dict(fetch_all='''

async def fetch_all(client, urls):
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(fetch_one(client, url)) for url in urls]
    return [task.result() for task in tasks]
'''),
    dict(fetch_items='''
from httpx import AsyncClient


async def fetch_items(base_url, ids):
    async with AsyncClient() as client:
        return await fetch_all(client, [f"{base_url}/items/{n}" for n in ids])
'''),
    dict(fetch_one_limited='''

async def fetch_one_limited(client, url, semaphore):
    await semaphore.acquire()
    try:
        return await fetch_one(client, url)
    finally:
        semaphore.release()
'''),
    dict(fetch_limited='''

async def fetch_limited(client, urls, limit):
    results = []
    for start in range(0, len(urls), limit):
        batch = urls[start:start + limit]
        results += await asyncio.gather(*[fetch_one(client, url) for url in batch])
    return results
'''),
    dict(fetch_limited='''

async def fetch_limited(client, urls, limit):
    results = [None] * len(urls)
    queue = asyncio.Queue()
    for pair in enumerate(urls):
        queue.put_nowait(pair)

    async def worker():
        while not queue.empty():
            i, url = queue.get_nowait()
            results[i] = await fetch_one(client, url)

    await asyncio.gather(*[worker() for _ in range(limit)])
    return results
'''),
    dict(fetch_safely='''

async def fetch_safely(client, urls, limit):
    semaphore = asyncio.Semaphore(limit)

    async def attempt(url):
        try:
            return await fetch_one_limited(client, url, semaphore), None
        except httpx.HTTPError:
            return None, url

    pairs = await asyncio.gather(*(attempt(url) for url in urls))
    return [data for data, bad in pairs if bad is None], [bad for data, bad in pairs if bad]
'''),
    dict(fetch_with_retry='''

async def fetch_with_retry(client, url, attempts=3, delay=0.1):
    tries = 0
    while True:
        tries += 1
        try:
            return await fetch_one(client, url)
        except httpx.HTTPStatusError as err:
            if err.response.status_code not in (429, 500, 502, 503, 504) or tries >= attempts:
                raise
        await asyncio.sleep(delay * 2 ** (tries - 1))
'''),
])
def test_other_correct_solutions_pass(learner, code):
    start(learner, "python-async")
    python_async.write(learner, **code)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


@pytest.mark.parametrize("text, thing", [
    ("object dict can't be used in 'await' expression", "a dict"),   # Python 3.12
    ("'dict' object can't be awaited", "a dict"),                     # newer Pythons
])
def test_error_messages_are_explained_whatever_the_python_version(text, thing):
    """The checks match on key phrases, so a newer Python's wording gets the same help."""
    from course.testing import FriendlyFailure

    checks = load_checks(MODULE)
    with pytest.raises(FriendlyFailure) as caught:
        checks.explain("fetch_one(client, url)", TypeError(text), "fetch_one")
    assert f"isn't async ({thing})" in caught.value.friendly
    assert caught.value.see == checks.CLIENT   # the section that says "no await in front of json()"


def test_semaphore_used_with_plain_with_is_explained_on_newer_pythons():
    from course.testing import FriendlyFailure

    checks = load_checks(MODULE)
    text = ("'asyncio.locks.Semaphore' object does not support the context manager protocol "
            "(missed __exit__ method) but it supports the asynchronous context manager protocol. "
            "Did you mean to use 'async with'?")
    with pytest.raises(FriendlyFailure) as caught:
        checks.explain("fetch_limited(client, urls, 3)", TypeError(text), "fetch_limited")
    assert "Semaphore is used with `async with`" in caught.value.friendly
    assert caught.value.see == checks.SEMAPHORE

