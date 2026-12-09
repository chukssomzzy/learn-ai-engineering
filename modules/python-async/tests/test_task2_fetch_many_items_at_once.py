"""Fetch many items at once"""

from _checks import (
    GATHER, LOOP, TASK1, TASK2, async_function, earlier_task_works, fake_api, item,
    no_blocking_calls, run, solution, used_given_client,
)

from course.testing import expect, fail

# The first item is the slowest, so the answers arrive in a different order from the urls.
DELAYS = {1: 0.4, 2: 0.1, 3: 0.3, 4: 0.2}


def fetch_all():
    module = solution()
    func = async_function(module, "fetch_all")
    no_blocking_calls(module, "fetch_all")
    earlier_task_works(module, "fetch_one", 1, TASK1)
    return func


def as_list(what, got):
    if isinstance(got, tuple):
        got = list(got)
    expect(got is not None,
           f"{what} gave back None. It needs a `return` line: "
           "`return await asyncio.gather(*jobs)`.", see=TASK2)
    expect(isinstance(got, list),
           f"{what} should give back a list of the items' data, but gave back {got!r}.", see=GATHER)
    return got


def test_fetch_all_gives_back_every_item_in_order():
    """fetch_all gives back every item's data, in the same order as the urls"""
    func = fetch_all()
    with fake_api() as server:
        urls = [f"{server.url}/items/{n}?delay={d}" for n, d in DELAYS.items()]
        what = "fetch_all(client, urls) for items 1, 2, 3, 4"
        got = as_list(what, run(what, lambda client: func(client, urls), "fetch_all"))
        used_given_client(server, "fetch_all")
    want = [item(n) for n in DELAYS]
    finish_order = [item(n) for n in sorted(DELAYS, key=DELAYS.get)]
    if got == finish_order:
        fail(f"{what} gave back the items in the order their answers ARRIVED (2, 4, 3, 1), not the "
             "order of urls (1, 2, 3, 4). Give back exactly what asyncio.gather gives you: it keeps "
             "the results in the order you passed the jobs in.", see=GATHER)
    if sorted(map(repr, got)) == sorted(map(repr, want)) and got != want:
        fail(f"{what} gave back the right items in the wrong order: {got!r}. Give back exactly "
             "what asyncio.gather gives you: it keeps the order of the jobs.", see=GATHER)
    expect(got == want, f"{what} should give back {want!r} but gave back {got!r}.", see=TASK2)


def test_fetch_all_sends_the_requests_at_the_same_time():
    """fetch_all sends all the requests at once, not one after another"""
    func = fetch_all()
    with fake_api(delay=0.3) as server:
        urls = [f"{server.url}/items/{n}" for n in range(1, 6)]
        what = "fetch_all(client, urls) for items 1 to 5"
        run(what, lambda client: func(client, urls), "fetch_all")
    expect(server.total == 5,
           f"{what} sent {server.total} requests to the fake API: it should send exactly one per "
           "url, 5.", see=TASK2)
    expect(server.max_in_flight > 1,
           f"{what} fetched the items one at a time: the fake API never had more than 1 request "
           "in flight. An `await` inside the for loop waits for each answer before sending the "
           "next request. Make the jobs in the loop WITHOUT await (jobs.append(fetch_one(client, "
           "url))), then run them all together: `return await asyncio.gather(*jobs)`.", see=LOOP)


def test_fetch_all_with_no_urls():
    """fetch_all(client, []) gives back an empty list"""
    func = fetch_all()
    with fake_api():
        what = "fetch_all(client, [])"
        got = as_list(what, run(what, lambda client: func(client, []), "fetch_all"))
    expect(got == [], f"{what} should give back [] but gave back {got!r}.", see=TASK2)
