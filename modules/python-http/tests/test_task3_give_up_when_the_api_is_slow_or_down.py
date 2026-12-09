"""Give up when the API is slow or down"""

import httpx
from _checks import (
    NOT_RUNNING, SHORT_TIMEOUT, SLOW_SECONDS, TIMEOUTS, client_for, closed_port_url, error_classes,
    explain_crash, expect_raised, fetch, get_ok, no_hidden_bug, running_api, solution,
)

from course.testing import fail

FROM_ERR = ("Keep httpx's error as the cause: raise WeatherError(...) from err, inside "
            "`except ... as err:`. Then the traceback shows what really happened underneath.")


def test_slow_api():
    """a slow API raises WeatherError after `timeout` seconds"""
    module = solution()
    WeatherError, CityNotFoundError = error_classes(module)
    with running_api() as server, client_for(server.url) as client:
        what, value, error, printed, _ = fetch(module, server, "Slowtown", client, SHORT_TIMEOUT)
        if error is None and type(value).__name__ == "Weather":
            fail(f"{what} waited the full {SLOW_SECONDS} seconds for the slow API and gave back "
                 f"{value!r}. It should give up after {SHORT_TIMEOUT} seconds, the timeout it was "
                 "given: pass it on with client.get(..., timeout=timeout).", see=TIMEOUTS)
        should = "raise WeatherError(f\"the weather API took too long to answer for '{city}'\")"
        error = expect_raised(what, value, error, printed, should, TIMEOUTS, server)
        if isinstance(error, CityNotFoundError):
            fail(f"{what} raised CityNotFoundError({str(error)!r}), but the API knows Slowtown: it's "
                 "just slow. Raise WeatherError for a timeout.", see=TIMEOUTS)
        if not isinstance(error, WeatherError):
            explain_crash(what, error, server)
        if "Slowtown" not in str(error):
            fail(f"{what} raised WeatherError({str(error)!r}). Say which city in the message: "
                 "f\"the weather API took too long to answer for '{city}'\".", see=TIMEOUTS)
        if not isinstance(error.__cause__, httpx.TimeoutException):
            fail(f"{what} raised WeatherError({str(error)!r}), but without httpx's timeout error "
                 "as its cause. " + FROM_ERR, see=TIMEOUTS)


def test_timeout_is_the_one_given():
    """the timeout it's given is the one it uses, not a number of its own"""
    module = solution()
    WeatherError, _ = error_classes(module)
    long_timeout = SLOW_SECONDS + 2
    with running_api() as server, client_for(server.url) as client:
        what, value, error, printed, _ = fetch(module, server, "Slowtown", client, long_timeout)
        if error is not None and not isinstance(error, WeatherError):
            explain_crash(what, error, server)
        if error is not None:
            fail(f"{what} gave up on Slowtown, but it was told to wait {long_timeout} seconds and "
                 f"Slowtown answers after {SLOW_SECONDS}. Your code gave up sooner, so it uses a "
                 "timeout of its own. Pass on the one it's given: "
                 "client.get(..., timeout=timeout), not a number and not TIMEOUT.", see=TIMEOUTS)


def test_api_not_running():
    """an API that isn't running raises WeatherError"""
    module = solution()
    WeatherError, _ = error_classes(module)
    with client_for(closed_port_url()) as client:
        what, value, error, printed, _ = fetch(module, None, "Paris", client)
    what = f"{what}, with no API running"
    should = "raise WeatherError(f\"couldn't connect to the weather API at {client.base_url}\")"
    error = expect_raised(what, value, error, printed, should, NOT_RUNNING)
    if isinstance(error, httpx.ConnectError):
        fail(f"{what} crashed with httpx.ConnectError: {error}\nNothing answered at that address. "
             "Turn it into your error too: except httpx.ConnectError as err: "
             "raise WeatherError(...) from err.", see=NOT_RUNNING)
    if not isinstance(error, WeatherError):
        explain_crash(what, error)
    if not isinstance(error.__cause__, httpx.ConnectError):
        fail(f"{what} raised WeatherError({str(error)!r}), but without httpx's ConnectError as its "
             "cause. " + FROM_ERR, see=NOT_RUNNING)


def test_normal_requests_still_work():
    """a city that answers in time still gives back its Weather"""
    module = solution()
    with running_api() as server, client_for(server.url) as client:
        get_ok(module, server, client, "Paris")


def test_bugs_are_still_not_hidden():
    """a bug in the code still crashes: catch only httpx's errors"""
    no_hidden_bug(solution())
