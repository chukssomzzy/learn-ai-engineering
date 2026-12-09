"""Keep going when some fail"""

from _checks import (
    FAILURES, SEMAPHORE, TASK1, TASK4, TASK5, async_function, earlier_task_works, fake_api, item,
    no_blocking_calls, run_catching, solution,
)

from course.testing import expect, fail


def load():
    module = solution()
    func = async_function(module, "fetch_safely")
    no_blocking_calls(module, "fetch_safely")
    earlier_task_works(module, "fetch_one", 1, TASK1)
    return func


def fetch_safely(func, paths, limit, delay=0.1):
    """Run fetch_safely on the fake API; gives back (what, items, failed, server, urls)."""
    with fake_api(delay=delay) as server:
        urls = [server.url + p for p in paths]
        what = f"fetch_safely(client, urls, {limit}) for {', '.join(paths)}"
        got, error = run_catching(what, lambda client: func(client, urls, limit), "fetch_safely")
    if error is not None:
        fail(f"{what} crashed: the request for {error.request.url.path} failed with status "
             f"{error.response.status_code}, and that one failure stopped everything. "
             "asyncio.gather raises the first error it meets. Ask it to give the errors back "
             "with the results instead: `await asyncio.gather(*jobs, return_exceptions=True)`.",
             see=FAILURES)
    expect(isinstance(got, (tuple, list)) and len(got) == 2,
           f"{what} should give back two lists, `return items, failed`, but gave back {got!r}.",
           see=TASK5)
    items, failed = (list(x) if isinstance(x, (list, tuple)) else x for x in got)
    expect(isinstance(items, list) and isinstance(failed, list),
           f"{what} should give back two lists, `return items, failed`, but gave back {got!r}.",
           see=TASK5)
    came_back = len(items) + len(failed)
    if 0 < came_back < len(urls):
        fail(f"{what} came back with only {came_back} result{'' if came_back == 1 else 's'}, but there "
             f"are {len(urls)} urls. Is a `return` indented inside the `for` loop? It ends the "
             "function on the first pass. Put `return items, failed` after the loop, lined up with "
             "`for`.", see=TASK5)
    return what, items, failed, server, urls


def test_fetch_safely_collects_the_failures():
    """fetch_safely gives back the items that worked and the urls that failed, without crashing"""
    func = load()
    paths = ["/items/1", "/broken/2", "/items/3", "/nothing-here/4", "/items/5"]
    what, items, failed, server, urls = fetch_safely(func, paths, 2)
    errors = [x for x in items if isinstance(x, BaseException)]
    expect(not errors,
           f"{what} put error objects in the items list: {errors!r}. Check each result: "
           "`if isinstance(result, Exception):` it goes in failed, otherwise in items.", see=FAILURES)
    expect(all(isinstance(x, str) for x in failed),
           f"{what} gave back {failed!r} as the failed list. It should hold the urls that failed. "
           "Loop over the urls and the results together, `for url, result in zip(urls, results):`, "
           "and append the url.", see=FAILURES)
    want_items = [item(1), item(3), item(5)]
    want_failed = [urls[1], urls[3]]
    if not items and len(failed) == len(urls):
        fail(f"{what} counted every url as failed, though only 2 of the 5 failed. Did you put "
             "try/except around the whole asyncio.gather? Then one failure throws away every result. "
             "Use `return_exceptions=True` instead, and check each result.", see=FAILURES)
    expect(items == want_items,
           f"{what} should give back the items {want_items!r} but gave back {items!r}.", see=TASK5)
    expect(failed == want_failed,
           f"{what} should give back the failed urls [urls[1], urls[3]] (the /broken/2 and "
           f"/nothing-here/4 ones, in that order) but gave back {failed!r}.", see=TASK5)


def test_fetch_safely_still_limits():
    """fetch_safely still never has more than `limit` requests in flight"""
    func = load()
    paths = [f"/items/{n}" for n in range(1, 6)] + ["/broken/6"]
    what, items, failed, server, urls = fetch_safely(func, paths, 2, delay=0.2)
    expect(server.max_in_flight <= 2,
           f"{what} had {server.max_in_flight} requests in flight at once, but the limit is 2. "
           "Run each url through fetch_one_limited, with ONE semaphore made from the limit, as in "
           "Task 4.", see=TASK4 if server.max_in_flight > 2 else SEMAPHORE)
    expect(server.max_in_flight == 2,
           f"{what} sent the requests one at a time, though 2 may run at once. Make the semaphore "
           "with asyncio.Semaphore(limit) and gather every job together.", see=SEMAPHORE)
    expect(len(items) == 5 and failed == [urls[5]],
           f"{what} should give back 5 items and [urls[5]] as failed, but gave back {items!r} and "
           f"{failed!r}.", see=TASK5)


def test_fetch_safely_when_everything_works():
    """when every request works, the failed list is empty"""
    func = load()
    what, items, failed, server, urls = fetch_safely(func, ["/items/1", "/items/2"], 3)
    expect(items == [item(1), item(2)] and failed == [],
           f"{what} should give back ([{item(1)!r}, {item(2)!r}], []) but gave back "
           f"({items!r}, {failed!r}).", see=TASK5)
