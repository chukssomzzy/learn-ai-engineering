"""Share one client"""

from _checks import (
    CLIENT, GATHER, TASK1, TASK3, async_function, counting_clients, earlier_task_works, fake_api,
    item, no_blocking_calls, run, solution,
)

from course.testing import expect, fail


def fetch_items():
    module = solution()
    func = async_function(module, "fetch_items")
    no_blocking_calls(module, "fetch_items")
    earlier_task_works(module, "fetch_one", 1, TASK1)
    return module, func


def sent_nothing(what, server):
    """The check's own fake API got no request at all: the addresses didn't come from base_url."""
    expect(server.total > 0,
           f"{what} sent no requests to the fake API this check started (at {server.url}). Build "
           "each address from the `base_url` you were given: f\"{base_url}/items/{item_id}\". "
           "An address typed in yourself, or built from API, goes to the fake API you started in "
           "your own terminal (or nowhere) instead.", see=TASK3)


def check_items(module, func, ids, delay=0.2):
    with fake_api(delay=delay) as server:
        what = f"fetch_items(base_url, {ids!r})"
        with counting_clients(module) as made:
            got = run(what, lambda: func(server.url, ids), "fetch_items", client=False)
    return what, got, made, server


def test_fetch_items_gives_back_the_items():
    """fetch_items(base_url, [3, 1, 2]) gives back those items, in that order"""
    module, func = fetch_items()
    what, got, made, server = check_items(module, func, [3, 1, 2])
    want = [item(3), item(1), item(2)]
    if isinstance(got, tuple):
        got = list(got)
    expect(got is not None,
           f"{what} gave back None. It needs a `return`: `return await fetch_all(client, urls)`, "
           "inside the `async with` block.", see=TASK3)
    sent_nothing(what, server)
    paths = sorted(e["path"] for e in server.log)
    expect(paths == ["/items/1", "/items/2", "/items/3"],
           f"{what} asked the fake API for {paths}, but it should ask for /items/3, /items/1 and "
           "/items/2. Build each address as f\"{base_url}/items/{item_id}\".", see=TASK3)
    expect(got == want, f"{what} should give back {want!r} but gave back {got!r}.", see=TASK3)


def test_fetch_items_opens_one_client_and_closes_it():
    """fetch_items opens ONE httpx.AsyncClient for every request, and closes it at the end"""
    module, func = fetch_items()
    what, got, made, server = check_items(module, func, [1, 2, 3, 4])
    expect(made,
           f"{what} didn't make an httpx.AsyncClient. Open one around the work: "
           "`async with httpx.AsyncClient(timeout=10) as client:`.", see=CLIENT)
    expect(len(made) == 1,
           f"{what} made {len(made)} httpx.AsyncClients for 4 items. Make ONE, in fetch_items, and "
           "pass it to fetch_all: every request then shares it, and its open connections. (Check "
           "fetch_one doesn't make its own client: it should use the `client` it's given.)",
           see=CLIENT)
    expect(made[0].is_closed,
           f"{what} never closed its client. Open it with `async with httpx.AsyncClient(timeout=10) "
           "as client:`: the `async with` closes it for you when the block ends, even after an "
           "error.", see=CLIENT)
    sent_nothing(what, server)
    expect(server.max_in_flight > 1,
           f"{what} fetched the items one at a time. Fetch them all at once with "
           "`await fetch_all(client, urls)` (Task 2).", see=GATHER)


def test_fetch_items_takes_any_ids():
    """fetch_items works with a range of ids too, like main() uses"""
    module, func = fetch_items()
    what, got, made, server = check_items(module, func, range(1, 6), delay=0.05)
    want = [item(n) for n in range(1, 6)]
    if isinstance(got, tuple):
        got = list(got)
    if got is not None:
        sent_nothing(what, server)
    if got != want:
        fail(f"fetch_items(base_url, range(1, 6)) should give back {want!r} but gave back {got!r}. "
             "Loop over ids with `for item_id in ids:`, so any list or range works.", see=TASK3)
