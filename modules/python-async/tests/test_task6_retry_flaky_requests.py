"""Retry flaky requests"""

OPTIONAL = True

import time  # noqa: E402

from _checks import (  # noqa: E402 - OPTIONAL goes first, like every task file
    RETRIES, SLEEP, TASK1, TASK6, async_function, earlier_task_works, fake_api, item,
    no_blocking_calls, run_catching, solution, used_given_client,
)

from course.testing import expect, fail  # noqa: E402


def load():
    module = solution()
    func = async_function(module, "fetch_with_retry")
    no_blocking_calls(module, "fetch_with_retry")
    earlier_task_works(module, "fetch_one", 1, TASK1)
    return func


def retry_timed(func, path, attempts, delay):
    """Call fetch_with_retry against a fresh fake API; also say how long the 1st request took to arrive."""
    started = []
    with fake_api(delay=0) as server:
        what = f"fetch_with_retry(client, API + {path!r}, attempts={attempts}, delay={delay})"

        def make(client):
            started.append(time.monotonic())   # just before the learner's code starts
            return func(client, server.url + path, attempts, delay)

        got, error = run_catching(what, make, "fetch_with_retry")
        used_given_client(server, "fetch_with_retry")
    tries = server.hits.get(path.split("?")[0], 0)
    starts = [e["started"] for e in server.log]
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    lead = starts[0] - started[0] if starts and started else 0.0
    return what, got, error, tries, gaps, lead


def retry(func, path, attempts, delay):
    what, got, error, tries, gaps, lead = retry_timed(func, path, attempts, delay)
    return what, got, error, tries, gaps


def check_waits(what, tries, gaps, attempts, delay):
    """The waits between tries must be delay, 2 * delay, 4 * delay...: not shorter, not much longer.

    A sleep never ends early, and the wait before the next try is only ever made longer by a busy
    computer. So the floor is tight and the ceiling is generous (1.75 times the right wait), yet
    still under the 2 times that doubling too early, or tripling, gives.
    """
    expect(len(gaps) == attempts - 1, f"{what} sent {tries} requests: it should send {attempts}.",
           see=RETRIES)
    wants = [delay * 2 ** i for i in range(attempts - 1)]
    shown = ", ".join(f"{w:g}" for w in wants)
    seen = " then ".join(f"{g:.2f}" for g in gaps)
    for i, (gap, want) in enumerate(zip(gaps, wants)):
        if gap < 0.9 * want:
            if i == 0:
                fail(f"{what} tried again straight away, after only {gap:.2f} seconds. Wait before each new "
                     f"try: `await asyncio.sleep(delay)` ({want:g} seconds the first time).",
                     see=SLEEP)
            fail(f"{what} waited {seen} seconds between its tries. The wait should double each "
                 f"time ({shown}): after the sleep, `delay = delay * 2`. Adding to the delay, "
                 "or leaving it alone, doesn't double it.", see=RETRIES)
        if gap >= 1.75 * want:
            if i == 0:
                fail(f"{what} waited {gap:.2f} seconds before the 2nd try. The first wait should "
                     f"be `delay` ({want:g} seconds): `await asyncio.sleep(delay)`, and only then "
                     "double it, `delay = delay * 2`. Doubling first makes the first wait too "
                     "long.", see=RETRIES)
            fail(f"{what} waited {seen} seconds between its tries. Each wait should be twice the "
                 f"one before ({shown}): after the sleep, `delay = delay * 2`. A bigger number, "
                 "or doubling before the sleep, makes the waits too long.", see=RETRIES)


def test_retry_gets_through_a_flaky_endpoint():
    """fetch_with_retry tries again until a flaky request works"""
    func = load()
    what, got, error, tries, gaps = retry(func, "/flaky/1?fails=2", 3, 0.01)
    if error is not None:
        fail(f"{what} raised an error after {tries} tries. /flaky/1?fails=2 fails twice, then "
             "works, so 3 tries are enough. Catch httpx.HTTPStatusError around "
             "`return await fetch_one(client, url)`, inside a `for attempt in range(1, attempts + 1):` "
             "loop, and only raise again on the last try.", see=RETRIES)
    expect(got == item(1),
           f"{what} should give back {item(1)!r} but gave back {got!r}.", see=TASK6)
    expect(tries == 3, f"{what} sent {tries} requests: the 3rd one works, so it should send 3.",
           see=RETRIES)


def test_retry_waits_longer_each_time():
    """fetch_with_retry waits `delay` seconds before the 2nd try, twice as long before the 3rd"""
    func = load()
    what, got, error, tries, gaps = retry(func, "/flaky/2?fails=2", 3, 0.2)
    check_waits(what, tries, gaps, 3, 0.2)


def test_retry_keeps_doubling_on_later_tries():
    """fetch_with_retry keeps doubling: delay, 2 * delay, then 4 * delay before the 4th try"""
    func = load()
    what, got, error, tries, gaps = retry(func, "/flaky/6?fails=3", 4, 0.15)
    check_waits(what, tries, gaps, 4, 0.15)


def test_retry_sends_the_first_request_straight_away():
    """fetch_with_retry doesn't wait before its first try"""
    func = load()
    what, got, error, tries, gaps, lead = retry_timed(func, "/flaky/7?fails=0", 3, 0.4)
    expect(tries == 1 and error is None and got == item(7),
           f"{what} should work on the first try (this address never fails), but sent {tries} "
           f"requests and gave back {got!r}.", see=RETRIES)
    expect(lead < 0.2,
           f"{what} waited {lead:.2f} seconds before its first request. Only wait after a try "
           "has failed: put `await asyncio.sleep(delay)` after the `try`/`except`, at the end of "
           "the loop, not at the top.", see=RETRIES)


def test_retry_gives_up_after_the_last_attempt():
    """fetch_with_retry tries `attempts` times at most, then raises the last error"""
    func = load()
    what, got, error, tries, gaps = retry(func, "/flaky/3?fails=9", 3, 0.01)
    expect(tries == 3,
           f"{what} sent {tries} requests. attempts=3 means 3 tries in total, the first one "
           "included: `for attempt in range(1, attempts + 1):`.", see=RETRIES)
    expect(error is not None,
           f"{what} gave back {got!r} after its last try failed. It should raise that error, so the "
           "caller knows: in the `except`, `raise` on its own when `attempt == attempts`.",
           see=RETRIES)
    expect(error.response.status_code == 503,
           f"{what} raised an error for status {error.response.status_code}, expected the last "
           "one, 503.", see=RETRIES)


def test_retry_does_not_retry_a_missing_page():
    """fetch_with_retry raises straight away for a 404: trying again won't help"""
    func = load()
    what, got, error, tries, gaps = retry(func, "/nothing-here/4", 3, 0.01)
    expect(error is not None and error.response.status_code == 404,
           f"{what} should raise the 404 error, but gave back {got!r}.", see=RETRIES)
    expect(tries == 1,
           f"{what} sent {tries} requests for a page that doesn't exist. A 404 won't change "
           "however often you ask: raise straight away for any status under 500 that isn't 429: "
           "`if (status != 429 and status < 500) or attempt == attempts: raise`.", see=RETRIES)


def test_retry_waits_out_too_many_requests():
    """fetch_with_retry tries again after a 429 (too many requests), as for a 500"""
    func = load()
    what, got, error, tries, gaps = retry(func, "/limited/5", 3, 0.01)
    if error is not None and getattr(getattr(error, "response", None), "status_code", None) == 429:
        fail(f"{what} raised straight away when the server answered 429 \"too many requests\", "
             "on the first try. That's a fair first guess, but a 429 isn't a dead end: it "
             "means \"you asked too fast, wait a moment\", so the 2nd try will work. Only a status "
             "under 500 that isn't 429 (a 404, say) should raise straight away: "
             "`if (status != 429 and status < 500) or attempt == attempts: raise`.", see=RETRIES)
    expect(error is None,
           f"{what} raised {type(error).__name__}: {error}. /limited/5 answers 429 once, then works, "
           "so the 2nd try should succeed.", see=RETRIES)
    expect(got == item(5), f"{what} should give back {item(5)!r} but gave back {got!r}.", see=TASK6)
    expect(tries == 2,
           f"{what} sent {tries} requests: the 2nd one works, so it should send 2.", see=RETRIES)
