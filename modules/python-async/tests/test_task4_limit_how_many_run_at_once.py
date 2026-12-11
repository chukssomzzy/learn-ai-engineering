"""Limit how many run at once"""

import asyncio

from _checks import (
    GATHER, SEMAPHORE, TASK1, TASK4, async_function, earlier_task_works, fake_api, item,
    no_blocking_calls, run, semaphore_hints, solution, used_given_client,
)

from course.testing import expect, fail


def load():
    module = solution()
    limited = async_function(module, "fetch_one_limited")
    whole = async_function(module, "fetch_limited")
    no_blocking_calls(module, "fetch_one_limited")
    no_blocking_calls(module, "fetch_limited")
    earlier_task_works(module, "fetch_one", 1, TASK1)
    return module, limited, whole


def test_fetch_one_limited_waits_for_the_semaphore():
    """fetch_one_limited waits while the semaphore is taken, and gives it back afterwards"""
    module, limited, _ = load()
    with fake_api(delay=0.05) as server:
        url = server.url + "/items/5"

        async def scenario(client):
            semaphore = asyncio.Semaphore(1)
            await semaphore.acquire()            # someone else holds the only place
            job = asyncio.ensure_future(limited(client, url, semaphore))
            await asyncio.sleep(0.3)
            sent_while_taken = server.total
            semaphore.release()
            got = await job
            return sent_while_taken, got, semaphore.locked()

        what = "fetch_one_limited(client, API + '/items/5', semaphore)"
        sent_while_taken, got, still_taken = run(what, scenario, "fetch_one_limited")
        used_given_client(server, "fetch_one_limited")
    expect(sent_while_taken == 0,
           f"{what} sent its request while the semaphore was taken by someone else. Put the request "
           "inside `async with semaphore:`, so it waits for a free place first.", see=SEMAPHORE)
    expect(got == item(5),
           f"{what} should give back {item(5)!r} (what fetch_one gives back) but gave back {got!r}. "
           "Inside the `async with semaphore:` block: `return await fetch_one(client, url)`.",
           see=TASK4)
    expect(not still_taken,
           f"{what} never gave its place in the semaphore back, so the next request would wait "
           "forever. Use `async with semaphore:`, which gives it back when the block ends.",
           see=SEMAPHORE)


def check_limit(module, whole, count, limit):
    with fake_api(delay=0.2) as server:
        urls = [f"{server.url}/items/{n}" for n in range(1, count + 1)]
        what = f"fetch_limited(client, urls, {limit}) for {count} items"
        got = run(what, lambda client: whole(client, urls, limit), "fetch_limited")
    if isinstance(got, tuple):
        got = list(got)
    want = [item(n) for n in range(1, count + 1)]
    expect(got is not None,
           f"{what} gave back None. It needs a `return`: `return await asyncio.gather(*jobs)`.",
           see=TASK4)
    if isinstance(got, list) and 0 < len(got) < count:
        fail(f"{what} came back with only {len(got)} result{'' if len(got) == 1 else 's'}, but there "
             f"are {count} urls. Is a `return` indented inside the `for` loop? It ends the function "
             "on the first pass. Put `return await asyncio.gather(*jobs)` after the loop, lined "
             "up with `for`.", see=TASK4)
    expect(got == want, f"{what} should give back {want!r} but gave back {got!r}.", see=TASK4)
    expect(server.total == count,
           f"{what} sent {server.total} requests: it should send exactly one per url, {count}.",
           see=TASK4)
    if server.max_in_flight > limit:
        fail(f"{what} had {server.max_in_flight} requests in flight at once, but the limit is "
             f"{limit}. {semaphore_hints(module)}", see=SEMAPHORE)
    if limit > 1 and server.max_in_flight < 2:
        fail(f"{what} sent the requests one at a time, though {limit} may run at once. Make the "
             "semaphore with asyncio.Semaphore(limit), not a fixed number, and run every job "
             "together with `await asyncio.gather(*jobs)`, not one by one with await in a loop.",
             see=GATHER)


def test_fetch_limited_never_runs_more_than_the_limit():
    """fetch_limited never has more than `limit` requests in flight, and gives back every item in order"""
    module, _, whole = load()
    check_limit(module, whole, 8, 3)
    check_limit(module, whole, 6, 2)


def test_fetch_limited_with_a_limit_of_one():
    """fetch_limited(client, urls, 1) fetches one at a time"""
    module, _, whole = load()
    check_limit(module, whole, 3, 1)
