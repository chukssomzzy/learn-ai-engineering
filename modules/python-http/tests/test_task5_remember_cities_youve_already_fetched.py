"""Remember cities you've already fetched"""

from _checks import (
    CACHE, TASK5, attempt, client_for, error_classes, explain_crash, expect_raised,
    expect_weather, get_class, running_api, solution,
)

from course.testing import fail

OPTIONAL = True


def new_cache(module, client):
    WeatherCache = get_class(module, "WeatherCache")
    value, error, printed = attempt("WeatherCache(client)", WeatherCache, client)
    if error is not None:
        explain_crash("WeatherCache(client)", error)
    get = getattr(value, "get", None)
    if get is None:
        fail("A WeatherCache has no get() method. Is `def get(self, city):` indented by 4 spaces, "
             "inside class WeatherCache:?", see=TASK5)
    return value


def cached_get(module, server, cache, city, name="cache"):
    """cache.get(city) must give back city's Weather. Returns how many requests it sent."""
    what = f"{name}.get({city!r})"
    before = len(server.requests)
    value, error, printed = attempt(what, cache.get, city)
    if error is not None:
        explain_crash(what, error, server)
    expect_weather(module, what, value, printed, city)
    return what, len(server.requests) - before


def test_second_time_from_memory():
    """asking for the same city twice fetches it once"""
    module = solution()
    with running_api() as server, client_for(server.url) as client:
        cache = new_cache(module, client)
        what, sent = cached_get(module, server, cache, "Paris")
        if sent != 1:
            fail(f"{what}, the first time, sent {sent} requests to the API. It should fetch the "
                 "city once, with get_weather(self.client, city).", see=TASK5)
        what, sent = cached_get(module, server, cache, "Paris")
        if sent:
            fail(f"{what}, a second time, asked the API again. Remember each Weather in a "
                 "dictionary, self.saved[city] = ..., and give back the saved one when the city "
                 "is already in it.", see=CACHE)


def test_each_city_once_and_caches_apart():
    """each city is fetched once, and two caches don't share what they remember"""
    module = solution()
    with running_api() as server, client_for(server.url) as client:
        cache = new_cache(module, client)
        for city in ("Paris", "Oslo", "Paris", "Oslo"):
            cached_get(module, server, cache, city)
        if len(server.requests) != 2:
            fail(f"For Paris, Oslo, Paris, Oslo, the cache sent {len(server.requests)} requests. "
                 "It should send 2: one per city.", see=CACHE)
        other = new_cache(module, client)
        what, sent = cached_get(module, server, other, "Paris", name="other_cache")
        if not sent:
            fail("A brand-new cache, other_cache, already knew Paris without asking the API: two "
                 "caches share ONE dictionary. Make the dictionary inside __init__, "
                 "self.saved = {}, not straight under the class line.", see=CACHE)


def test_failures_are_not_remembered():
    """a city that failed is asked for again next time"""
    module = solution()
    WeatherError, CityNotFoundError = error_classes(module)
    with running_api() as server, client_for(server.url) as client:
        cache = new_cache(module, client)
        for attempt_number in (1, 2):
            what = f"cache.get('Glitchville'), time {attempt_number},"
            before = len(server.requests)
            value, error, printed = attempt(what, cache.get, "Glitchville")
            if len(server.requests) == before:
                fail(f"{what} didn't ask the API again. Don't remember failures: the API may work "
                     "next time. Only save a Weather once get_weather has given one back.",
                     see=CACHE)
            error = expect_raised(what, value, error, printed,
                                  "raise the WeatherError that get_weather raised", CACHE, server)
            if not isinstance(error, WeatherError):
                explain_crash(what, error, server)
        what = "cache.get('Atlantis')"
        value, error, printed = attempt(what, cache.get, "Atlantis")
        error = expect_raised(what, value, error, printed,
                              "raise the CityNotFoundError that get_weather raised", CACHE, server)
        if not isinstance(error, CityNotFoundError):
            explain_crash(what, error, server)
