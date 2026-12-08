"""Handle unknown cities and server errors"""

from _checks import (
    OWN_ERRORS, STATUS, TASK2, client_for, error_classes, explain_crash, expect_raised, fetch,
    get_ok, no_hidden_bug, running_api, solution,
)

from course.testing import fail


def test_error_classes():
    """WeatherError is an error, and CityNotFoundError is a kind of WeatherError"""
    error_classes(solution())


def test_unknown_city():
    """an unknown city raises CityNotFoundError, naming the city"""
    module = solution()
    WeatherError, CityNotFoundError = error_classes(module)
    with running_api() as server, client_for(server.url) as client:
        what, value, error, printed, _ = fetch(module, server, "Atlantis", client)
        should = "raise CityNotFoundError(f\"unknown city '{city}'\")"
        error = expect_raised(what, value, error, printed, should, TASK2, server)
        if isinstance(error, CityNotFoundError):
            if "Atlantis" not in str(error):
                fail(f"{what} raised CityNotFoundError({str(error)!r}). Say which city in the "
                     "message: CityNotFoundError(f\"unknown city '{city}'\").", see=TASK2)
            return
        if isinstance(error, WeatherError):
            fail(f"{what} raised WeatherError({str(error)!r}). The API answered 404, \"not found\": "
                 "raise the more exact CityNotFoundError for that status, and WeatherError for the "
                 "others.", see=STATUS)
        explain_crash(what, error, server)


def test_server_error():
    """a server error (500) raises WeatherError with the status in its message"""
    module = solution()
    WeatherError, CityNotFoundError = error_classes(module)
    with running_api() as server, client_for(server.url) as client:
        what, value, error, printed, _ = fetch(module, server, "Glitchville", client)
        should = ("raise WeatherError(f\"the weather API failed with status {status} for "
                  "'{city}'\")")
        error = expect_raised(what, value, error, printed, should, TASK2, server)
        if isinstance(error, CityNotFoundError):
            fail(f"{what} raised CityNotFoundError({str(error)!r}), but the API answered 500: it "
                 "broke, which isn't the same as not knowing the city. Raise CityNotFoundError "
                 "only when the status is 404, and WeatherError for any other error status.",
                 see=STATUS)
        if isinstance(error, WeatherError):
            if "500" not in str(error):
                fail(f"{what} raised WeatherError({str(error)!r}). Put the status code in the "
                     "message, so whoever reads it knows what the API said: "
                     "f\"the weather API failed with status {status} for '{city}'\", where "
                     "status = err.response.status_code.", see=OWN_ERRORS)
            return
        explain_crash(what, error, server)


def test_known_city_still_works():
    """a city the API knows still gives back its Weather"""
    module = solution()
    with running_api() as server, client_for(server.url) as client:
        get_ok(module, server, client, "Tokyo")


def test_bugs_are_not_hidden():
    """a bug in the code still crashes: it doesn't become a WeatherError"""
    no_hidden_bug(solution())
