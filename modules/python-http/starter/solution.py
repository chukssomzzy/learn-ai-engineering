"""Weather client: ask a weather API for the weather, and cope when it can't answer.

Start the fake API in a second terminal before you try anything (see the lesson):

    python work/python-http/fake_api.py
"""

from dataclasses import dataclass

import httpx

API = "http://127.0.0.1:8000"  # where fake_api.py answers
TIMEOUT = 2  # seconds to wait for an answer before giving up (Task 3)


@dataclass
class Weather:
    """The weather in one city, right now."""
    city: str
    temp_c: float
    conditions: str


# Task 2: write the WeatherError and CityNotFoundError classes here.


def get_weather(client, city, timeout=TIMEOUT):
    """Ask the API, through client, for the weather in city. Give back a Weather.

    Task 1: fetch it.
    Task 2: raise CityNotFoundError for a city the API doesn't know, and WeatherError when
            the API fails.
    Task 3: give up after `timeout` seconds, or when the API isn't running.
    """
    raise NotImplementedError


def get_many(base_url, cities):
    """Task 4: fetch the weather for every city in cities, all through ONE client.

    Give back two things: a list of Weather for the cities that worked, in order, and a
    dictionary {city: error message} for the ones that failed.
    """
    raise NotImplementedError


class WeatherCache:
    """Task 5 (optional): fetches each city's weather once, then remembers it."""

    def __init__(self, client):
        raise NotImplementedError

    def get(self, city):
        """The Weather for city: remembered if it was fetched before, else from the API."""
        raise NotImplementedError


def report_client(base_url, key):
    """Task 6 (optional): a client for base_url that sends the key with every request.

    The key goes in the header `Authorization: Bearer <key>`, set once, on the client.
    """
    raise NotImplementedError


def post_report(client, report):
    """Task 6 (optional): send report (a dictionary) to POST /reports, through client.

    Give back the JSON the API sends back. If the API says no, raise WeatherError with the
    status and the API's reason in the message.
    """
    raise NotImplementedError
