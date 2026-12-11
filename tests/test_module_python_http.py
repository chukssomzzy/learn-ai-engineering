"""python-http: the module's checks, driven through the CLI.

Each mistake variant keeps every other part correct (via python_http.write), so the check
for the mistaken task is the one that fails and explains itself.
"""

import ast
import re

import httpx
import pytest
from helpers import ROOT, course, load_checks, start
from solutions import python_http
from solutions.python_http import GET_MANY_TASK4, GET_WEATHER_TASK1, GET_WEATHER_TASK2, PARTS

MODULE = ROOT / "modules/python-http"
FAKE_API = MODULE / "starter/fake_api.py"

ERRORS = PARTS["errors"]
GET = PARTS["get_weather"]
MANY = GET_MANY_TASK4  # Task 4 as the lesson leaves it; Task 7 adds the logging
LOGGED_MANY = PARTS["get_many"]
CACHE = PARTS["WeatherCache"]
REPORT = PARTS["post_report"]
LOGGER = PARTS["logger"]
OPTIONAL_TASK_FILES = [
    "test_task6_remember_cities_youve_already_fetched.py",
    "test_task7_log_the_cities_that_fail.py",
]


def check(learner):
    return course(learner, "check", "python-http")


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


@pytest.fixture(scope="module")
def checks():
    """The module's _checks.py, for the fast checks that don't need the CLI."""
    return load_checks(MODULE)


def reference():
    namespace = {}
    exec(python_http.SOLUTION, namespace)  # noqa: S102 - our own reference code
    return namespace


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 7
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == OPTIONAL_TASK_FILES


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_matches_the_reference():
    starter = (MODULE / "starter/solution.py").read_text()
    tree = ast.parse(starter)
    assert [n.name for n in tree.body if isinstance(n, ast.FunctionDef)] == [
        "get_weather", "get_many", "report_client", "post_report"]
    assert [n.name for n in tree.body if isinstance(n, ast.ClassDef)] == ["Weather", "WeatherCache"]
    # The given parts are word for word the reference's.
    given = python_http.HEADER.split('"""\n', 2)[2]
    assert given in starter
    assert "def get_weather(client, city, timeout=TIMEOUT):" in starter
    assert "def get_many(base_url, cities):" in starter
    assert "# Task 2: write the WeatherError and CityNotFoundError classes here." in starter
    assert python_http.STUBS["WeatherCache"].strip() in starter
    assert python_http.STUBS["post_report"].strip() in starter
    assert "logging" not in starter  # Task 7 is the learner's to write


def test_lesson_headings_that_course_testing_links_to_exist():
    lesson = (MODULE / "lesson.md").read_text()
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", lesson, re.MULTILINE), heading


def test_lesson_project_examples_are_what_the_reference_gives(checks):
    """The outputs the lesson promises come from the reference solution, run for real."""
    g = reference()
    lesson = (MODULE / "lesson.md").read_text()
    with checks.running_api(path=FAKE_API) as server, httpx.Client(base_url=server.url) as client:
        assert repr(g["get_weather"](client, "Paris")) in lesson
        assert repr(g["get_weather"](client, "brighton & hove")) in lesson
        for city in ("Atlantis", "Glitchville"):
            with pytest.raises(g["WeatherError"]) as info:
                g["get_weather"](client, city)
            assert f"{type(info.value).__name__}: {info.value}" in lesson
        with pytest.raises(g["WeatherError"]) as info:
            g["get_weather"](client, "Slowtown", 1)
        assert f"WeatherError: {info.value}" in lesson
        found, failed = g["get_many"](server.url, ["Paris", "Atlantis", "Oslo"])
        assert repr((found, failed)) in lesson
        found, failed = g["get_many"](server.url, ["Paris", "Atlantis", "Glitchville", "Oslo"])
        assert f"\n{found!r}\n" in lesson and f"\n{failed!r}\n" in lesson
        # Task 5: the report examples
        report = {"city": "Paris", "temp_c": 19.5, "conditions": "sunny"}
        with g["report_client"](server.url, "practice-key") as keyed:
            assert repr(g["post_report"](keyed, report)) in lesson
            with pytest.raises(g["WeatherError"]) as info:
                g["post_report"](keyed, {"city": "Paris"})
            assert f"WeatherError: {info.value}" in lesson


def test_lesson_post_examples_are_what_the_fake_api_answers(checks):
    """The prompt and program examples in 'Sending data and credentials' are word for word true."""
    lesson = (MODULE / "lesson.md").read_text()
    report = {"city": "Paris", "temp_c": 19.5, "conditions": "sunny"}
    with checks.running_api(path=FAKE_API) as server:
        url = f"{server.url}/reports"
        response = httpx.post(url, json=report)
        assert repr(response) == "<Response [401 Unauthorized]>"
        assert f"<Response [401 Unauthorized]>\n>>> response.json()\n{response.json()!r}\n" in lesson
        headers = {"Authorization": "Bearer practice-key"}
        response = httpx.post(url, json=report, headers=headers)
        assert f"{repr(response)}\n>>> response.json()\n{response.json()!r}\n" in lesson
        response = httpx.post(url, json={"city": "Paris"}, headers=headers)
        assert f"{repr(response)}\n>>> response.text\n{response.text!r}\n" in lesson
        with pytest.raises(httpx.HTTPStatusError) as info:
            response.raise_for_status()
        shown = f"{info.value.response.status_code} {info.value.response.text}"
        assert f"...     print(err.response.status_code, err.response.text)\n...\n{shown}\n" in lesson
        # the program in the lesson: a client with the key in its default headers
        with httpx.Client(base_url=server.url, headers=headers) as client:
            response = client.post("/reports", json={"city": "Oslo", "temp_c": -2.0, "conditions": "snow"})
        assert f"\n{response.json()}\n" in lesson
    requests = server.requests
    assert [r["status"] for r in requests] == [401, 200, 422, 200]
    assert requests[1]["auth"] == "Bearer practice-key" and "json" in requests[1]["content_type"]
    # the log line promised in Task 7
    reference_logs = []
    import logging

    class Catch(logging.Handler):
        def emit(self, record):
            reference_logs.append(record.getMessage())

    handler, logger = Catch(), logging.getLogger("solution")
    namespace = {"__name__": "solution"}
    exec(python_http.SOLUTION, namespace)  # noqa: S102 - our own reference code
    logger.addHandler(handler)
    try:
        with checks.running_api(path=FAKE_API) as server:
            namespace["get_many"](server.url, ["Paris", "Atlantis"])
    finally:
        logger.removeHandler(handler)
    assert f"WARNING:__main__:{reference_logs[0]}\n" in lesson


def test_fake_api_post_reports(checks):
    """POST /reports: JSON 401 without the key, 401 with a wrong one, 422 for a bad report."""
    good = {"Authorization": "Bearer practice-key"}
    full = {"city": "Paris", "temp_c": 19.5, "conditions": "sunny"}
    with checks.running_api(path=FAKE_API) as server, httpx.Client(base_url=server.url) as client:
        no_key = client.post("/reports", json=full)
        wrong = client.post("/reports", json=full, headers={"Authorization": "Bearer nope"})
        not_object = client.post("/reports", json=["Paris"], headers=good)
        not_json = client.post("/reports", content=b"hello", headers=good)
        missing = client.post("/reports", json={"city": "Paris", "conditions": "sunny"}, headers=good)
        fine = client.post("/reports", json=full, headers=good)
        elsewhere = client.post("/weather", json=full, headers=good)
        after = client.get("/weather", params={"city": "Oslo"})  # same connection, still in step
    assert (no_key.status_code, wrong.status_code) == (401, 401)
    assert no_key.headers["content-type"] == "application/json" and "key" in no_key.json()["error"]
    assert wrong.json() == {"error": "wrong API key"}
    assert [r.status_code for r in (not_object, not_json, missing)] == [422, 422, 422]
    assert missing.json() == {"error": "missing field 'temp_c'"}
    assert fine.status_code == 200 and fine.json() == full
    assert elsewhere.status_code == 404 and after.status_code == 200
    assert server.connections == 1
    assert [r["method"] for r in server.requests] == ["POST"] * 7 + ["GET"]


def test_fake_api_keeps_connections_open_and_counts_them(checks):
    """Connection reuse is graded by counting connections: errors must not close them."""
    with checks.running_api(path=FAKE_API) as server, httpx.Client(base_url=server.url) as client:
        statuses = [client.get("/weather", params={"city": c}).status_code
                    for c in ["Paris", "Atlantis", "Glitchville", "brighton & hove"]]
        statuses.append(client.get("/weather").status_code)
        statuses.append(client.get("/nope").status_code)
        cities = client.get("/cities").json()
    assert statuses == [200, 404, 500, 200, 400, 404]
    assert server.connections == 1 and len(server.requests) == 7
    assert "Brighton & Hove" in cities and "Glitchville" not in cities
    assert server.requests[0]["status"] == 200 and server.requests[2]["status"] == 500


def test_fake_api_slow_city_stops_waiting_at_shutdown(checks):
    """A Slowtown answer that's still waiting must not hold the checks up."""
    import time
    with checks.running_api(slow_seconds=30, path=FAKE_API) as server:
        with httpx.Client(base_url=server.url) as client, pytest.raises(httpx.ReadTimeout):
            client.get("/weather", params={"city": "Slowtown"}, timeout=0.3)
        started = time.monotonic()
    assert time.monotonic() - started < 5


def test_unwritten_starter_is_explained(learner):
    start(learner, "python-http")
    r = check(learner)
    assert r.returncode == 1
    assert "get_weather() isn't written yet. Replace its `raise NotImplementedError` line" in r.stdout
    assert "Task 1: Fetch one city's weather" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-http")
    python_http.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 5: Send a report with a key" in r.stdout
    assert "Task 6 (optional): Remember cities you've already fetched" in r.stdout
    assert "Task 7 (optional): Log the cities that fail" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-http")
    python_http.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout and "✓ Task 5: Send a report with a key" in r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "WeatherCache.__init__() isn't written yet" in r.stdout
    assert "· Task 7 (optional)" in r.stdout  # not reached yet
    # With Task 6 done, the next optional task is the one that's explained.
    python_http.write(learner, get_many=GET_MANY_TASK4)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✓ Task 6 (optional)" in r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and "didn't log anything" in r.stdout


def test_sending_a_report_is_required(learner):
    """Task 5 used to be optional: without it the module isn't complete."""
    start(learner, "python-http")
    python_http.write(learner, post_report=python_http.STUBS["post_report"], get_many=GET_MANY_TASK4)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "4/5 tasks done" in r.stdout
    assert "✗ Task 5: Send a report with a key" in r.stdout and "report_client() isn't written yet" in r.stdout
    # A returning learner is told the task is new, and required now.
    assert "this task was optional then. Task 5 is required now" in r.stdout, r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-http")
    python_http.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "Brighton" in r.stdout and "params={\"city\": city}" in r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds get_weather up task by task: each version passes the tasks so far."""
    start(learner, "python-http")
    python_http.write(learner, errors="", get_weather=GET_WEATHER_TASK1)
    r = check(learner)
    assert "✓ Task 1: Fetch one city's weather" in r.stdout, r.stdout
    python_http.write(learner, get_weather=GET_WEATHER_TASK2)
    r = check(learner)
    assert "✓ Task 2: Handle unknown cities and server errors" in r.stdout, r.stdout


# Each entry: (parts to replace, message(s) that must be shown[, message(s) that must not]).
MISTAKES = {
    # Task 1
    "no_json": (dict(get_weather=swap(GET, "data = response.json()", "data = response")),
                ("Turn the JSON body into a dictionary first: data = response.json()",)),
    "json_no_brackets": (dict(get_weather=swap(GET, "response.json()", "response.json")),
                         ("json is a method: call it, with brackets",)),
    "text_not_json": (dict(get_weather=swap(GET, "response.json()", "response.text")),
                      ("response.text is the body as one long string",)),
    "json_loads_response": (dict(get_weather=swap(GET, "data = response.json()",
                                                  "import json\n    data = json.loads(response)")),
                            ("json.loads() wants text",)),
    "not_nested": (dict(get_weather=swap(GET, 'current = data["current"]', "current = data")),
                   ("'temp_c' isn't at the top of the JSON: it's inside \"current\"",)),
    "returns_dict": (dict(get_weather=swap(GET, 'return Weather(data["city"], current["temp_c"], '
                                                'current["conditions"])', "return data")),
                     ("gave back the dictionary",)),
    "returns_response": (dict(get_weather=swap(GET, 'return Weather(data["city"], current["temp_c"], '
                                                    'current["conditions"])', "return response")),
                         ("gave back the response itself",)),
    "prints": (dict(get_weather=swap(GET, 'return Weather(data["city"], current["temp_c"], '
                                          'current["conditions"])',
                                     'print(Weather(data["city"], current["temp_c"], current["conditions"]))')),
               ("printed \"Weather(city='Paris'", "and gave back None")),
    "fstring_url": (dict(get_weather=swap(GET, 'client.get("/weather", params={"city": city}, timeout=timeout)',
                                          'client.get(f"/weather?city={city}", timeout=timeout)')),
                    ("so the API received city='Brighton '", "characters such as & split")),
    "wrong_path": (dict(get_weather=swap(GET, '"/weather"', '"/wether"')),
                   ("asked the API for '/wether', but the weather is at \"/weather\"",)),
    "wrong_param_name": (dict(get_weather=swap(GET, 'params={"city": city}', 'params={"name": city}')),
                         ("sent no city to the API", "query parameters: 'name'")),
    "input_city": (dict(get_weather=swap(GET, 'Weather(data["city"]', "Weather(city")),
                   ("gave back city='paris'. Use the name the API sends back",)),
    "swapped": (dict(get_weather=swap(GET, 'current["temp_c"], current["conditions"]',
                                      'current["conditions"], current["temp_c"]')),
                ("the temperature and the conditions are swapped",)),
    "ignores_client": (dict(get_weather=swap(GET, 'client.get("/weather"', 'httpx.get(API + "/weather"')),
                       ("didn't send anything to the API the checks gave it",)),
    "weather_three_values": (dict(get_weather=swap(GET, 'Weather(data["city"], current["temp_c"], '
                                                        'current["conditions"])',
                                                   'Weather(data["city"], current["temp_c"])')),
                             ("Weather takes exactly three values",)),
    # Task 2
    "no_raise_for_status": (dict(get_weather=swap(GET, "        response.raise_for_status()\n", "")),
                            ("The API answered 404, not 200", "Check the status BEFORE you read the body")),
    "only_404_checked": (dict(get_weather='''

def get_weather(client, city, timeout=TIMEOUT):
    response = client.get("/weather", params={"city": city}, timeout=timeout)
    if response.status_code == 404:
        raise CityNotFoundError(f"unknown city '{city}'")
    data = response.json()
    return Weather(data["city"], data["current"]["temp_c"], data["current"]["conditions"])
'''), ("The API answered 500 with an error page that isn't JSON",)),
    "uncaught_status_error": (dict(get_weather=swap(GET, "except httpx.HTTPStatusError as err:",
                                                    "except httpx.ProtocolError as err:")),
                              ("raise_for_status() raised httpx's own error for the 404",)),
    "404_as_weather_error": (dict(get_weather=swap(GET, "raise CityNotFoundError(", "raise WeatherError(")),
                             ("raise the more exact CityNotFoundError",)),
    "500_as_not_found": (dict(get_weather=swap(GET, 'raise WeatherError(f"the weather API failed',
                                               'raise CityNotFoundError(f"the weather API failed')),
                         ("which isn't the same as not knowing the city",)),
    "no_status_in_message": (dict(get_weather=swap(GET, "failed with status {status} for",
                                                   "failed for")),
                             ("Put the status code in the message",)),
    "not_found_not_a_weather_error": (dict(errors=swap(ERRORS, "class CityNotFoundError(WeatherError):",
                                                       "class CityNotFoundError(Exception):")),
                                      ("CityNotFoundError must be a kind of WeatherError",)),
    "weather_error_not_an_error": (dict(errors=swap(ERRORS, "class WeatherError(Exception):",
                                                    "class WeatherError:")),
                                   ("WeatherError must be an error class",)),
    "no_error_classes": (dict(errors=""), ("I can't find a class called WeatherError in your file. Task 2",)),
    "returns_the_error": (dict(get_weather=swap(GET, "raise CityNotFoundError(f\"unknown city '{city}'\") from err",
                                                "return CityNotFoundError(f\"unknown city '{city}'\")")),
                          ("gave back the error CityNotFoundError",)),
    "no_city_in_message": (dict(get_weather=swap(GET, "f\"unknown city '{city}'\"", '"unknown city"')),
                           ("Say which city in the message",)),
    "catches_everything": (dict(get_weather=swap(GET, "    data = response.json()",
                                                 "    except Exception as err:\n"
                                                 "        raise WeatherError(f\"something went wrong for '{city}'\") from err\n"
                                                 "    data = response.json()")),
                           ("hid a bug", "Your get_weather catches everything on line")),
    "catches_everything_silently": (dict(get_weather=swap(GET, "    data = response.json()",
                                                          "    except:\n        return None\n"
                                                          "    data = response.json()")),
                                    ("hid a bug", "caught it and carried on")),
    # Task 3
    "no_timeout": (dict(get_weather=swap(GET, ", timeout=timeout)", ")")),
                   ("waited the full 3 seconds for the slow API", "client.get(..., timeout=timeout)")),
    "uncaught_timeout": (dict(get_weather=swap(GET, "except httpx.TimeoutException as err:",
                                               "except httpx.PoolTimeout as err:")),
                         ("except httpx.TimeoutException as err:",)),
    "timeout_without_from": (dict(get_weather=swap(GET, "to answer for '{city}'\") from err",
                                                   "to answer for '{city}'\")")),
                             ("without httpx's timeout error as its cause",)),
    "timeout_as_not_found": (dict(get_weather=swap(GET, 'raise WeatherError(f"the weather API took',
                                                   'raise CityNotFoundError(f"the weather API took')),
                             ("the API knows Slowtown: it's just slow",)),
    "uncaught_connect_error": (dict(get_weather=swap(GET, "except httpx.ConnectError as err:",
                                                     "except httpx.ReadError as err:")),
                               ("Turn it into your error too: except httpx.ConnectError",)),
    "connect_without_from": (dict(get_weather=swap(GET, "at {client.base_url}\") from err",
                                                   "at {client.base_url}\")")),
                             ("without httpx's ConnectError as its cause",)),
    "hard_coded_timeout": (dict(get_weather=swap(GET, ", timeout=timeout)", ", timeout=TIMEOUT)")),
                           ("gave up on Slowtown, but it was told to wait 5 seconds",
                            "client.get(..., timeout=timeout)")),
    "hard_coded_short_timeout": (dict(get_weather=swap(GET, ", timeout=timeout)", ", timeout=1)")),
                                 ("it uses a timeout of its own",)),
    "connect_catch_all_uses_client": (dict(get_weather=swap(
        GET, "except httpx.ConnectError as err:", "except Exception as err:")),
        ("Your get_weather catches everything on line", "It didn't hide a bug in this check")),
    "def_line_changed": (dict(get_weather=swap(GET, "def get_weather(client, city, timeout=TIMEOUT):",
                                               "def get_weather(client, city):").replace(
                                                   "timeout=timeout", "timeout=TIMEOUT")),
                         ("Keep get_weather's def line as the starter has it",)),
    # Task 4
    "many_no_try": (dict(get_many=swap(MANY, '''            try:
                found.append(get_weather(client, city))
            except WeatherError as err:
                failed[city] = str(err)''', "            found.append(get_weather(client, city))")),
                    ("stopped at the first city that failed",)),
    "many_try_outside_loop": (dict(get_many='''

def get_many(base_url, cities):
    found = []
    failed = {}
    with httpx.Client(base_url=base_url) as client:
        try:
            for city in cities:
                found.append(get_weather(client, city))
        except WeatherError as err:
            failed[city] = str(err)
    return found, failed
'''), ("it stopped at Atlantis", "Put the try INSIDE the loop")),
    "many_client_per_city": (dict(get_many=swap(MANY, "get_weather(client, city)",
                                                "get_weather(httpx.Client(base_url=base_url), city)")),
                             ("opened 4 connections to the API, one for every city",)),
    "many_httpx_get": (dict(get_many='''

def get_many(base_url, cities):
    found = []
    failed = {}
    for city in cities:
        with httpx.Client(base_url=base_url) as client:
            try:
                found.append(get_weather(client, city))
            except WeatherError as err:
                failed[city] = str(err)
    return found, failed
'''), ("Make ONE client before the loop",)),
    "many_no_base_url": (dict(get_many=swap(MANY, "httpx.Client(base_url=base_url)", "httpx.Client()")),
                         ("Make the client with the base URL: httpx.Client(base_url=base_url)",)),
    "many_catches_everything": (dict(get_many=swap(MANY, "except WeatherError as err:", "except Exception as err:")),
                                ("hid a bug", "Your get_many catches everything on line")),
    "many_does_not_reuse_get_weather": (dict(get_many='''

def get_many(base_url, cities):
    found = []
    failed = {}
    with httpx.Client(base_url=base_url) as client:
        for city in cities:
            try:
                response = client.get("/weather", params={"city": city})
                response.raise_for_status()
            except httpx.HTTPStatusError as err:
                failed[city] = f"the weather API failed with status {err.response.status_code} for '{city}'"
                continue
            except httpx.TimeoutException:
                failed[city] = f"the weather API took too long to answer for '{city}'"
                continue
            data = response.json()
            found.append(Weather(data["city"], data["current"]["temp_c"], data["current"]["conditions"]))
    return found, failed
'''), ("get_many doesn't call get_weather", "Reuse get_weather", "found.append(get_weather(client, city))"),
                                         "hid a bug"),
    "many_catch_all_that_reraises": (dict(get_many=swap(MANY, "                failed[city] = str(err)",
                                                        "                failed[city] = str(err)\n"
                                                        "            except Exception:\n"
                                                        "                raise")),
                                     ("Your get_many catches everything on line",)),
    "many_stores_error": (dict(get_many=swap(MANY, "failed[city] = str(err)", "failed[city] = err")),
                          ("Store the error's message, as text: failed[city] = str(err)",)),
    "many_returns_found_only": (dict(get_many=swap(MANY, "return found, failed", "return found")),
                                ("It should give back two things",)),
    "many_not_returned": (dict(get_many=swap(MANY, "    return found, failed\n", "")),
                          ("no `return` line ran",)),
    # Task 5
    "report_no_key": (dict(post_report=swap(REPORT, 'headers={"Authorization": f"Bearer {key}"}', "")),
                      ("sent the report without the key",)),
    "report_key_format": (dict(post_report=swap(REPORT, 'f"Bearer {key}"', "key")),
                          ("but the API wants \"Bearer \" and then the key",)),
    "report_data_not_json": (dict(post_report=swap(REPORT, "json=report", "data=report")),
                             ("not as JSON",)),
    "report_no_status_check": (dict(post_report=swap(REPORT, "        response.raise_for_status()\n", "")),
                               ("but it should raise a WeatherError that says why the API refused",
                                "gave back {'error': 'wrong API key'}")),
    "report_http_error_escapes": (dict(post_report=swap(REPORT, "except httpx.HTTPStatusError as err:",
                                                        "except httpx.ProtocolError as err:")),
                                  ("crashed with httpx's own error",)),
    "report_no_reason": (dict(post_report=swap(REPORT, ": {err.response.text}", "")),
                         ("but not the API's reason", "put err.response.text in the message")),
    "report_no_status": (dict(post_report=swap(REPORT, "with status {status}: ", "")),
                         ("with no status in it",)),
    "report_without_from": (dict(post_report=swap(REPORT, "{err.response.text}\") from err",
                                                  "{err.response.text}\")")),
                            ("without httpx's error as its cause",)),
    "report_leaks_the_key": (dict(post_report=swap(REPORT, "{err.response.text}\")",
                                                   "{err.response.text} ({client.headers['Authorization']})\")")),
                             ("repeats the key",)),
    "report_logs_the_key": (dict(post_report=swap(REPORT, '        response = client.post("/reports", json=report)',
                                                  '        log.info("sending with %s", client.headers["Authorization"])\n'
                                                  '        response = client.post("/reports", json=report)')),
                            ("logged the key",)),
    "report_returns_response": (dict(post_report=swap(REPORT, "return response.json()", "return response")),
                                ("post_report should give back that JSON",)),
    "report_client_wrong_url": (dict(post_report=swap(REPORT, '"/reports"', '"/report"')),
                                ("sent POST /report",)),
    # Task 7 half done: the log line is in, the logger isn't. get_many crashes, and Task 4 says why.
    "many_log_without_a_logger": (dict(get_many=LOGGED_MANY, logger=""),
                                  ("There's no logger called log yet", "log = logging.getLogger(__name__)")),
}

# Optional Tasks 6 and 7: explained, but the module still passes.
OPTIONAL_MISTAKES = {  # name: (parts to replace, messages), plus the task number if it isn't 6
    "cache_never_remembers": (dict(WeatherCache=swap(CACHE, '''        if city not in self.saved:
            self.saved[city] = get_weather(self.client, city)
        return self.saved[city]''', "        return get_weather(self.client, city)")),
                              ("a second time, asked the API again",)),
    "cache_shared": (dict(WeatherCache=swap(swap(CACHE, "        self.saved = {}\n", ""),
                                            '"""Fetches each city\'s weather once, then remembers it."""\n',
                                            '"""Fetches each city\'s weather once, then remembers it."""\n'
                                            "    saved = {}\n")),
                     ("two caches share ONE dictionary",)),
    "cache_remembers_failures": (dict(WeatherCache=swap(CACHE, '''            self.saved[city] = get_weather(self.client, city)''',
                                                        '''            try:
                self.saved[city] = get_weather(self.client, city)
            except WeatherError:
                self.saved[city] = None
                raise''')),
                                 ("didn't ask the API again. Don't remember failures",)),
    "cache_get_outside_class": (dict(WeatherCache=swap(CACHE, "    def get(self, city):\n        if",
                                                       "def get(self, city):\n        if")),
                                ("A WeatherCache has no get() method",)),
    # Task 7
    "log_print_instead": (dict(get_many=swap(LOGGED_MANY, '                log.warning("couldn\'t get the weather for %s: %s", city, err)',
                                             '                print("couldn\'t get the weather for", city, err)')),
                          ("print() isn't logging",), 7),
    "log_root_logger": (dict(get_many=swap(LOGGED_MANY, "log.warning(", "logging.warning(")),
                        ("uses the root logger",), 7),
    "log_info_level": (dict(get_many=swap(LOGGED_MANY, "log.warning(", "log.info(")),
                       ("logged at level INFO",), 7),
    "log_without_the_city": (dict(get_many=swap(LOGGED_MANY, '"couldn\'t get the weather for %s: %s", city, err',
                                                '"a city failed"')),
                             ("didn't log Atlantis",), 7),
    "log_every_city": (dict(get_many=swap(LOGGED_MANY, "            try:\n",
                                          '            log.warning("looking at %s", city)\n            try:\n')),
                       ("mentions Paris",), 7),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, messages, *wrong = MISTAKES[name]
    start(learner, "python-http")
    python_http.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout
    for w in wrong:
        assert w not in r.stdout, r.stdout


def test_older_work_file_without_task_5_functions_is_explained(learner):
    """A learner who started before Task 5 existed has no report_client: say what to add."""
    start(learner, "python-http")
    python_http.write(learner, post_report="")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "Task 5 (send a report with a key) is a new, required task" in r.stdout, r.stdout


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    replace, messages, *task = OPTIONAL_MISTAKES[name]
    start(learner, "python-http")
    python_http.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert f"✗ Task {task[0] if task else 6} (optional)" in r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the parts must pass too.
    dict(get_weather='''

def get_weather(client, city, timeout=TIMEOUT):
    try:
        response = client.get("/weather", params={"city": city}, timeout=timeout)
    except httpx.RequestError as err:
        raise WeatherError(f"couldn't get the weather for {city}: {err}") from err
    if response.status_code == 404:
        raise CityNotFoundError(f"{city} isn't a city the API knows")
    if response.status_code != 200:
        raise WeatherError(f"{city}: the API answered {response.status_code}")
    data = response.json()
    return Weather(city=data["city"], temp_c=data["current"]["temp_c"],
                   conditions=data["current"]["conditions"])
'''),
    dict(get_many='''

def get_many(base_url, cities):
    found, failed = [], {}
    client = httpx.Client(base_url=base_url, timeout=TIMEOUT)
    for city in cities:
        try:
            weather = get_weather(client, city)
        except WeatherError as err:
            log.warning("no weather for %s: %s", city, err)
            failed[city] = f"{err}"
        else:
            found.append(weather)
    client.close()
    return (found, failed)
'''),
    dict(post_report='''

def report_client(base_url, key):
    client = httpx.Client(base_url=base_url)
    client.headers["Authorization"] = "Bearer " + key
    return client


def post_report(client, report):
    # The lesson says comparing the status with `if` is as good as raise_for_status().
    response = client.post("/reports", json=report)
    if response.status_code != 200:
        raise WeatherError(f"report refused, status {response.status_code}: {response.text}")
    return response.json()
'''),
    dict(WeatherCache='''

@dataclass
class WeatherCache:
    client: httpx.Client
    saved: dict = None

    def get(self, city):
        if self.saved is None:
            self.saved = {}
        if city in self.saved:
            return self.saved[city]
        weather = get_weather(self.client, city)
        self.saved[city] = weather
        return weather
'''),
])
def test_other_correct_solutions_pass(learner, code):
    start(learner, "python-http")
    python_http.write(learner, **code)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


def test_crash_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name
