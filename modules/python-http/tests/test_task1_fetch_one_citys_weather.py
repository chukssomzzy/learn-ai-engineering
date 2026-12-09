"""Fetch one city's weather"""

from _checks import (
    EXPECTED, check_request, client_for, expect_weather, explain_crash, fetch, get_ok, running_api,
    solution,
)


def test_paris():
    """get_weather(client, "Paris") gives back Paris's Weather"""
    module = solution()
    with running_api() as server, client_for(server.url) as client:
        get_ok(module, server, client, "Paris")


def test_other_cities():
    """each city gets its own weather, from the API"""
    module = solution()
    with running_api() as server, client_for(server.url) as client:
        for city in ("Oslo", "Lagos"):
            get_ok(module, server, client, city)


def test_name_comes_from_the_api():
    """the city's name in the Weather is the one the API sends back"""
    module = solution()
    with running_api() as server, client_for(server.url) as client:
        what, value, error, printed, before = fetch(module, server, "paris", client)
        check_request(server, what, "paris", before)
        if error is not None:
            explain_crash(what, error, server)
        expect_weather(module, what, value, printed, "Paris")


def test_city_with_an_ampersand():
    """a city with & in its name reaches the API whole"""
    module = solution()
    assert "Brighton & Hove" in EXPECTED
    with running_api() as server, client_for(server.url) as client:
        get_ok(module, server, client, "Brighton & Hove")
