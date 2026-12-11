"""Log the cities that fail"""

import logging

from _checks import (
    LOGGING, TASK7, attempt, explain_crash, get_function, running_api, solution,
)

from course.testing import fail

OPTIONAL = True

CITIES = ["Paris", "Atlantis", "Glitchville", "Oslo"]
NOT_OURS = ("httpx", "httpcore")  # the libraries log too: only the learner's own lines count


def test_failed_cities_are_logged(caplog):
    """get_many logs a warning, with the city's name, for each city that fails"""
    module = solution()
    get_many = get_function(module, "get_many")
    what = f"get_many(api, {CITIES!r})"
    caplog.set_level(logging.DEBUG)
    with running_api() as server:
        value, error, printed = attempt(what, get_many, server.url, CITIES)
    if error is not None:
        explain_crash(what, error, server)
    found, failed = value
    if [w.city for w in found] != ["Paris", "Oslo"] or sorted(failed) != ["Atlantis", "Glitchville"]:
        fail(f"{what} gave back {value!r}. Logging must not change what get_many gives back: "
             "the same list of Weather and the same dictionary of failures as in Task 4.",
             see=TASK7)

    own = [r for r in caplog.records if not r.name.startswith(NOT_OURS)]
    warnings = [r for r in own if r.levelno >= logging.WARNING]
    if not own:
        if printed:
            fail(f"{what} printed {printed!r} but wrote nothing to the log. print() isn't logging: "
                 "it has no level, and it goes to stdout. Use log.warning(...), with "
                 "log = logging.getLogger(__name__) near the top of the file.", see=LOGGING)
        fail(f"{what} didn't log anything. In the `except WeatherError as err:`, before "
             "failed[city] = str(err), add: log.warning(\"couldn't get the weather for %s: %s\", "
             "city, err). The logger comes from log = logging.getLogger(__name__), under the "
             "imports at the top of the file.", see=LOGGING)
    if not warnings:
        levels = ", ".join(sorted({r.levelname for r in own}))
        fail(f"{what} logged at level {levels}, but a city that couldn't be fetched is something "
             "that went wrong while the program carries on: that's log.warning(...).",
             see=LOGGING)
    if any(r.name == "root" for r in warnings):
        fail("A failed city was logged with logging.warning(...), which uses the root logger and "
             "doesn't say where the line came from. Make your own logger near the top of the "
             "file, log = logging.getLogger(__name__), and call log.warning(...).", see=LOGGING)
    text = [r.getMessage() for r in warnings]
    for city in ("Atlantis", "Glitchville"):
        if not any(city in line for line in text):
            fail(f"{what} didn't log {city}, a city that failed. Put the city in the message: "
                 "log.warning(\"couldn't get the weather for %s: %s\", city, err). "
                 f"What it logged: {text!r}.", see=LOGGING)
    for city in ("Paris", "Oslo"):
        if any(city in line for line in text):
            fail(f"{what} logged a warning that mentions {city}, a city that worked. Only log the "
                 "ones that failed, in the `except`.", see=LOGGING)
