"""Retry with backoff"""

from _checks import TASK2, FakeRand, RecordingSleep, direct, solution

from course.testing import call, expect, fail, get_function


def _parts():
    s = solution("retry.py")
    return (get_function(s, "is_retryable"), get_function(s, "backoff_delay"),
            get_function(s, "retry"), getattr(s, "HTTPError"))


def test_is_retryable_rules():
    """is_retryable() retries a timeout, a 429 and any 5xx, never a 4xx"""
    is_retryable, *_ = _parts()
    cases = {None: True, 429: True, 500: True, 502: True, 503: True, 599: True,
             400: False, 401: False, 404: False, 422: False, 600: False, 299: False}
    for status, want in cases.items():
        got = call(is_retryable, status)
        expect(bool(got) == want, f"is_retryable({status!r}) gave {got!r}, but it should be "
               f"{want}.", see=TASK2)


def test_backoff_delay_is_full_jitter():
    """backoff_delay() calls rand.uniform(0, the capped exponential ceiling)"""
    _, backoff_delay, _, _ = _parts()
    rand = FakeRand()  # .uniform(low, high) always returns high
    for attempt, base, cap in [(0, 1.0, 8.0), (1, 1.0, 8.0), (2, 1.0, 8.0), (5, 1.0, 8.0)]:
        got = call(backoff_delay, attempt, base, cap, rand)
        want = min(cap, base * 2 ** attempt)
        expect(rand.calls and rand.calls[-1] == (0, want),
               f"backoff_delay({attempt}, {base}, {cap}, rand) didn't call "
               f"rand.uniform(0, {want}) (rand.uniform was called with {rand.calls!r}): full "
               f"jitter means the actual delay to sleep for is itself random, picked uniformly "
               f"between 0 and the capped exponential ceiling, not the ceiling itself.",
               see=TASK2)
        expect(got == want, f"backoff_delay({attempt}, {base}, {cap}, rand) gave {got!r}, but "
               f"with rand.uniform(low, high) always returning high, it should call "
               f"rand.uniform(0, {want}) and give back {want}.", see=TASK2)


def test_retries_until_it_works_then_stops():
    """retry() tries again on a retryable failure, and returns the eventual success"""
    _, backoff_delay, retry, HTTPError = _parts()
    rand = FakeRand()
    attempts_made = []

    def fn():
        attempts_made.append(1)
        if len(attempts_made) < 3:
            raise HTTPError(429, "slow down")
        return "the answer"

    sleep = RecordingSleep()
    got = call(retry, fn, attempts=5, base=1.0, cap=8.0, sleep=sleep, rand=rand)
    expect(got == "the answer", f"retry() gave back {got!r} instead of the eventual success.",
           see=TASK2)
    expect(len(attempts_made) == 3, f"fn() was called {len(attempts_made)} time(s), but it "
           "should be called again after each retryable failure, stopping as soon as it "
           "succeeds (3 calls here).", see=TASK2)
    want_sleeps = [backoff_delay(0, 1.0, 8.0, rand), backoff_delay(1, 1.0, 8.0, rand)]
    expect(sleep.calls == want_sleeps, f"retry() slept {sleep.calls!r}, but with two retryable "
           f"failures before the success, it should sleep exactly {want_sleeps!r} (one call "
           "between each attempt, none after the last).", see=TASK2)


def test_never_retries_a_client_error():
    """retry() re-raises a 400 immediately, with no sleep and no second try"""
    _, _, retry, HTTPError = _parts()
    calls = []

    def fn():
        calls.append(1)
        raise HTTPError(400, "bad request")

    sleep = RecordingSleep()
    try:
        direct(retry, fn, attempts=5, base=1.0, cap=8.0, sleep=sleep, rand=FakeRand(),
              expect=HTTPError, see=TASK2)
    except HTTPError as err:
        expect(err.status == 400, "retry() raised something, but not the original 400 error.",
               see=TASK2)
    else:
        fail("retry() didn't raise at all on a 400: a client error should come straight back, "
             "never retried.", see=TASK2)
    expect(len(calls) == 1, f"fn() was called {len(calls)} time(s) for a 400, but a client "
           "error should never be retried: exactly one call.", see=TASK2)
    expect(sleep.calls == [], f"retry() slept {sleep.calls!r} before giving up on a 400, but "
           "there should be no wait at all: it isn't retryable.", see=TASK2)


def test_gives_up_after_its_attempts_with_no_final_sleep():
    """retry() re-raises the last error once attempts run out, never sleeping after the last try"""
    _, _, retry, HTTPError = _parts()
    calls = []

    def fn():
        calls.append(1)
        raise HTTPError(503, "down for maintenance")

    sleep = RecordingSleep()
    try:
        direct(retry, fn, attempts=3, base=1.0, cap=8.0, sleep=sleep, rand=FakeRand(),
              expect=HTTPError, see=TASK2)
    except HTTPError as err:
        expect(err.status == 503, "retry() raised something other than the last real error.",
               see=TASK2)
    else:
        fail("retry() didn't raise after using up every attempt.", see=TASK2)
    expect(len(calls) == 3, f"fn() was called {len(calls)} time(s), but attempts=3 should mean "
           "exactly 3 tries in total.", see=TASK2)
    expect(len(sleep.calls) == 2, f"retry() slept {len(sleep.calls)} time(s) for 3 attempts, "
           "but it should sleep between tries only -- 2 times, never after the last attempt.",
           see=TASK2)


def test_honours_retry_after_over_backoff():
    """retry() waits exactly Retry-After's seconds when the server gave one, not its own backoff"""
    _, _, retry, HTTPError = _parts()
    calls = []

    def fn():
        calls.append(1)
        if len(calls) == 1:
            raise HTTPError(429, "slow down", retry_after=42)
        return "ok"

    sleep = RecordingSleep()
    call(retry, fn, attempts=3, base=1.0, cap=8.0, sleep=sleep, rand=FakeRand())
    expect(sleep.calls == [42], f"retry() slept {sleep.calls!r}, but the server's own "
           "Retry-After (42 seconds) should always win over backoff_delay().", see=TASK2)


def test_retries_a_timeout_the_same_as_a_5xx():
    """retry() treats a timeout (status None) as retryable, the same as a 5xx"""
    _, _, retry, HTTPError = _parts()
    calls = []

    def fn():
        calls.append(1)
        if len(calls) == 1:
            raise HTTPError(None, "timed out")
        return "ok"

    sleep = RecordingSleep()
    got = call(retry, fn, attempts=3, base=1.0, cap=8.0, sleep=sleep, rand=FakeRand())
    expect(got == "ok", "retry() didn't retry a timeout (status None) the way it retries a 5xx.",
           see=TASK2)
    expect(len(sleep.calls) == 1, f"retry() slept {len(sleep.calls)} time(s) for one timeout "
           "before success; it should sleep once.", see=TASK2)
