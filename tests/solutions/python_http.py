"""Reference solution for python-http: a weather client built in 7 tasks (Tasks 1-5 required, 6-7 optional).

Written the way the lesson teaches, so tests can swap in a single mistaken part with
`write(learner, name=code)`. HEADER is what the starter already gives (imports, constants and
the Weather dataclass); PARTS are what the learner writes, in file order.
"""

from pathlib import Path

HEADER = '''"""Weather client: ask a weather API for the weather, and cope when it can't answer."""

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
'''

PARTS = {
    # Task 7 asks for these at the top of the file; here they go after the starter's part.
    "logger": '''

import logging

log = logging.getLogger(__name__)
''',
    "errors": '''

class WeatherError(Exception):
    """The weather API couldn't give us the weather."""


class CityNotFoundError(WeatherError):
    """The weather API doesn't know that city."""
''',
    "get_weather": '''

def get_weather(client, city, timeout=TIMEOUT):
    try:
        response = client.get("/weather", params={"city": city}, timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPStatusError as err:
        status = err.response.status_code
        if status == 404:
            raise CityNotFoundError(f"unknown city '{city}'") from err
        raise WeatherError(f"the weather API failed with status {status} for '{city}'") from err
    except httpx.TimeoutException as err:
        raise WeatherError(f"the weather API took too long to answer for '{city}'") from err
    except httpx.ConnectError as err:
        raise WeatherError(f"couldn't connect to the weather API at {client.base_url}") from err
    data = response.json()
    current = data["current"]
    return Weather(data["city"], current["temp_c"], current["conditions"])
''',
    "get_many": '''

def get_many(base_url, cities):
    found = []
    failed = {}
    with httpx.Client(base_url=base_url) as client:
        for city in cities:
            try:
                found.append(get_weather(client, city))
            except WeatherError as err:
                log.warning("couldn't get the weather for %s: %s", city, err)
                failed[city] = str(err)
    return found, failed
''',
    "post_report": '''

def report_client(base_url, key):
    return httpx.Client(base_url=base_url, timeout=TIMEOUT, headers={"Authorization": f"Bearer {key}"})


def post_report(client, report):
    try:
        response = client.post("/reports", json=report)
        response.raise_for_status()
    except httpx.HTTPStatusError as err:
        status = err.response.status_code
        raise WeatherError(f"the weather API refused the report with status {status}: {err.response.text}") from err
    return response.json()
''',
    "WeatherCache": '''

class WeatherCache:
    """Fetches each city's weather once, then remembers it."""

    def __init__(self, client):
        self.client = client
        self.saved = {}

    def get(self, city):
        if city not in self.saved:
            self.saved[city] = get_weather(self.client, city)
        return self.saved[city]
''',
}

# get_many as Task 4 leaves it, before Task 7 logs the failures.
GET_MANY_TASK4 = PARTS["get_many"].replace(
    '''                log.warning("couldn't get the weather for %s: %s", city, err)
''', "")

# Each task's version of get_weather, as the lesson builds it up.
GET_WEATHER_TASK1 = '''

def get_weather(client, city, timeout=TIMEOUT):
    response = client.get("/weather", params={"city": city})
    data = response.json()
    current = data["current"]
    return Weather(data["city"], current["temp_c"], current["conditions"])
'''

GET_WEATHER_TASK2 = '''

def get_weather(client, city, timeout=TIMEOUT):
    try:
        response = client.get("/weather", params={"city": city})
        response.raise_for_status()
    except httpx.HTTPStatusError as err:
        status = err.response.status_code
        if status == 404:
            raise CityNotFoundError(f"unknown city '{city}'") from err
        raise WeatherError(f"the weather API failed with status {status} for '{city}'") from err
    data = response.json()
    current = data["current"]
    return Weather(data["city"], current["temp_c"], current["conditions"])
'''

# What the optional task looks like before it's written (as in the starter).
STUBS = {
    "WeatherCache": '''

class WeatherCache:
    """Task 6 (optional): fetches each city's weather once, then remembers it."""

    def __init__(self, client):
        raise NotImplementedError

    def get(self, city):
        """The Weather for city: remembered if it was fetched before, else from the API."""
        raise NotImplementedError
''',
    "post_report": '''

def report_client(base_url, key):
    """Task 5: a client for base_url that sends the key with every request.

    The key goes in the header `Authorization: Bearer <key>`, set once, on the client.
    """
    raise NotImplementedError


def post_report(client, report):
    """Task 5: send report (a dictionary) to POST /reports, through client.

    Give back the JSON the API sends back. If the API says no, raise WeatherError with the
    status and the API's reason in the message.
    """
    raise NotImplementedError
''',
}


def build(**replace: str) -> str:
    """The reference solution as text, with some parts replaced ("" leaves a part out).

    `extra=...` adds code at the end.
    """
    unknown = set(replace) - set(PARTS) - {"extra"}
    assert not unknown, unknown
    parts = {**PARTS, **{k: v for k, v in replace.items() if k in PARTS}}
    return HEADER + "".join(parts.values()) + replace.get("extra", "")


SOLUTION = build()


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some parts replaced."""
    (learner / "work/python-http/solution.py").write_text(build(**replace))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks (1-5): the optional ones are still the starter stubs (Task 6),
    or not done yet (Task 7: get_many doesn't log)."""
    write(learner, WeatherCache=STUBS["WeatherCache"], get_many=GET_MANY_TASK4)


def break_it(learner: Path) -> None:
    """A wrong solution: get_weather builds the URL with an f-string instead of params=."""
    write(learner, get_weather=PARTS["get_weather"].replace(
        'client.get("/weather", params={"city": city}, timeout=timeout)',
        'client.get(f"/weather?city={city}", timeout=timeout)'))
