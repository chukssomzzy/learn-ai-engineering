"""Fetch many cities with one client"""

from _checks import (
    CLIENT, FUNCTIONS, TASK4, EXPECTED, attempt, catch_all_not_allowed,
    error_classes, everything_caught, explain_crash, get_function, running_api, show_none,
    solution,
)

from course.testing import fail


def many(module, server, cities):
    """Call get_many(server.url, cities) and check it gives back (a list, a dictionary)."""
    get_many = get_function(module, "get_many")
    what = f"get_many(api, {cities!r})"
    value, error, printed = attempt(what, get_many, server.url, cities)
    if error is not None:
        _, CityNotFoundError = error_classes(module)
        if isinstance(error, CityNotFoundError) or type(error).__name__ == "WeatherError":
            fail(f"{what} stopped at the first city that failed, with "
                 f"{type(error).__name__}: {error}\nThe other cities should still be fetched. "
                 "Inside the loop, around the get_weather call: try: ... except WeatherError as "
                 "err: failed[city] = str(err)", see=TASK4)
        explain_crash(what, error, server)
    if value is None:
        show_none(what, printed, "two things: found, failed")
    if not isinstance(value, tuple) or len(value) != 2:
        fail(f"{what} gave back {value!r}. It should give back two things, the list of Weather "
             "and the dictionary of failures: return found, failed", see=FUNCTIONS)
    found, failed = value
    if not isinstance(found, list) or not isinstance(failed, dict):
        fail(f"{what} gave back {value!r}. The first thing should be a list of Weather (found = []), "
             "and the second a dictionary of {city: message} (failed = {}): return found, failed",
             see=TASK4)
    return what, found, failed


def weathers(module, cities):
    return [module.Weather(*EXPECTED[c]) for c in cities]


def test_all_cities():
    """get_many(api, ["Paris", "Oslo", "Lagos"]) gives back every city's Weather, in order"""
    module = solution()
    with running_api() as server:
        what, found, failed = many(module, server, ["Paris", "Oslo", "Lagos"])
    want = weathers(module, ["Paris", "Oslo", "Lagos"])
    if failed:
        fail(f"{what} said these failed: {failed!r}. Every one of those cities is known to the "
             "API. Try get_weather on one of them yourself.", see=TASK4)
    if found != want:
        fail(f"{what} gave back {found!r} as the list, but it should be {want!r}: one Weather per "
             "city, in the order of the cities. Append each Weather to found.", see=TASK4)


def test_failures_are_collected():
    """cities that fail are collected with their messages, and the rest are still fetched"""
    module = solution()
    cities = ["Paris", "Atlantis", "Glitchville", "Oslo"]
    with running_api() as server:
        what, found, failed = many(module, server, cities)
    want = weathers(module, ["Paris", "Oslo"])
    if found == want[:1]:
        fail(f"{what} gave back only {found!r}: it stopped at Atlantis, the first city that "
             "failed. Put the try INSIDE the loop, around the get_weather call, so a failed city "
             "is noted and the loop carries on.", see=TASK4)
    if found != want:
        fail(f"{what} gave back {found!r} as the list, but it should be {want!r}: the cities that "
             "worked, in order.", see=TASK4)
    if sorted(failed) != ["Atlantis", "Glitchville"]:
        fail(f"{what} gave back {failed!r} as the failures. It should have one entry for each "
             "city that failed, Atlantis and Glitchville, keyed by the city: failed[city] = ...",
             see=TASK4)
    for city, message in failed.items():
        if not isinstance(message, str):
            fail(f"{what} stored {message!r} for {city}. Store the error's message, as text: "
                 "failed[city] = str(err)", see=TASK4)
    if "Atlantis" not in failed["Atlantis"] or "500" not in failed["Glitchville"]:
        fail(f"{what} gave back the failures {failed!r}. Each message should be the one "
             "get_weather raised: failed[city] = str(err)", see=TASK4)


def test_one_connection():
    """every city goes through one client, on one connection"""
    module = solution()
    with running_api() as server:
        what, found, failed = many(module, server, ["Paris", "Oslo", "Lagos", "Atlantis"])
        requests, connections = len(server.requests), server.connections
    if requests != 4:
        fail(f"{what} sent {requests} requests for 4 cities. It should ask once for each city.",
             see=TASK4)
    if connections != 1:
        fail(f"{what} opened {connections} connections to the API, one for every city. Make ONE "
             "client before the loop, with httpx.Client(base_url=base_url) as client:, and pass "
             "it to get_weather(client, city) for every city, so they share its connection.",
             see=CLIENT)


def test_no_cities():
    """get_many(api, []) gives back an empty list and an empty dictionary"""
    module = solution()
    with running_api() as server:
        what, found, failed = many(module, server, [])
    if (found, failed) != ([], {}):
        fail(f"{what} gave back {(found, failed)!r}. With no cities, it should give back "
             "([], {}).", see=TASK4)


def test_bugs_are_not_hidden():
    """a bug in get_weather still crashes get_many: only WeatherError is collected"""
    module = solution()
    error_classes(module)
    real = get_function(module, "get_weather")
    calls = []

    def buggy(client, city, *args, **kwargs):
        calls.append(city)
        if city == "Oslo":
            raise TypeError("a bug in get_weather")
        return real(client, city, *args, **kwargs)

    module.get_weather = buggy
    with running_api() as server:
        what = "get_many(api, ['Paris', 'Oslo']), with a bug planted in get_weather for Oslo,"
        value, error, printed = attempt(what, module.get_many, server.url, ["Paris", "Oslo"])
    if error is not None and not (calls and isinstance(error, TypeError)):
        explain_crash(what, error, server)
    if not calls:
        fail("get_many doesn't call get_weather, so this check couldn't test it. Reuse "
             "get_weather instead of writing the request again: inside the loop, "
             "found.append(get_weather(client, city)). It already checks the status and raises "
             "your errors, so get_many only collects them (Task 4 step 3).", see=TASK4)
    if error is None:
        everything_caught(module, "get_many", what,
                          "the TypeError a bug raised for Oslo was filed as a failed city, as if "
                          "the API had refused it. Catch only WeatherError: "
                          "except WeatherError as err:")
    catch_all_not_allowed(module, "get_many", "WeatherError (except WeatherError as err:)")
