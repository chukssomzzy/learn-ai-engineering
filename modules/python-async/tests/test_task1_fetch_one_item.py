"""Fetch one item"""

import httpx
from _checks import (
    HTTP, TASK1, async_function, fake_api, item, no_blocking_calls, run, run_catching, solution,
    used_given_client,
)

from course.testing import expect, fail


def fetch_one():
    module = solution()
    func = async_function(module, "fetch_one")
    no_blocking_calls(module, "fetch_one")
    return func


def test_fetch_one_gives_back_the_data():
    """fetch_one(client, url) gives back the item's JSON data"""
    func = fetch_one()
    with fake_api() as server:
        what = "fetch_one(client, API + '/items/7')"
        got = run(what, lambda client: func(client, server.url + "/items/7"), "fetch_one")
        used_given_client(server, "fetch_one")
    if isinstance(got, httpx.Response):
        fail(f"{what} gave back the response itself, {got!r}, not its data. Give back the data "
             "the server sent: `return response.json()`.", see=HTTP)
    if isinstance(got, str):
        fail(f"{what} gave back the text {got!r}. Turn it into Python data with response.json(), "
             "and return that.", see=HTTP)
    expect(got is not None,
           f"{what} gave back None. It needs a `return` line: `return response.json()`.", see=TASK1)
    expect(got == item(7),
           f"{what} should give back {item(7)!r} but gave back {got!r}.", see=TASK1)


def test_fetch_one_raises_when_the_request_fails():
    """fetch_one raises an error when the server answers with an error status"""
    func = fetch_one()
    for path, status in (("/broken/7", 500), ("/nothing-here/7", 404)):
        with fake_api() as server:
            what = f"fetch_one(client, API + {path!r})"
            got, error = run_catching(what, lambda client: func(client, server.url + path), "fetch_one")
        if error is None:
            fail(f"{what} gave back {got!r}, but that request failed: the server answered with "
                 f"status {status}. fetch_one should raise an error instead, so the code using it "
                 "knows. Call `response.raise_for_status()` before `return response.json()`.", see=HTTP)
        expect(error.response.status_code == status,
               f"{what} raised an error for status {error.response.status_code}, expected "
               f"{status}.", see=HTTP)
