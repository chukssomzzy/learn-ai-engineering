"""Shared helpers for this module's task checks (not a test file itself).

Every check runs the course's own copy of the fake weather API (modules/python-http/starter/
fake_api.py, never the learner's copy in work/) on a free port of 127.0.0.1, in a thread, and
calls the learner's functions with a client or base URL that points at it. Nothing goes on
the internet. The server notes every request and every connection it gets, so the checks
judge what was actually SENT, not how long anything took.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import json
import re
import socket
import threading
from pathlib import Path

from course.testing import FriendlyFailure, fail, load_solution, module_dir, slug

try:
    import httpx
except ImportError:  # explained by solution(), so every check says the same useful thing
    httpx = None

# Lesson anchors
API_INTRO = "lesson.md#what-an-api-is"
START_API = "lesson.md#start-the-fake-weather-api"
REQUESTS = "lesson.md#requests-and-responses"
URLS = "lesson.md#urls-and-query-parameters"
HTTPX = "lesson.md#making-requests-from-python-httpx"
JSON_BODIES = "lesson.md#json-bodies"
PARAMS = "lesson.md#sending-query-parameters-with-params"
POST = "lesson.md#sending-data-and-credentials-post-json-and-headers"
KEY_SAFE = "lesson.md#keeping-a-key-safe"
STATUS = "lesson.md#status-codes"
OWN_ERRORS = "lesson.md#turning-http-errors-into-your-own-errors"
TIMEOUTS = "lesson.md#timeouts"
NOT_RUNNING = "lesson.md#when-the-api-isnt-running"
CATCH_ONLY = "lesson.md#catch-only-httpxs-errors"
CLIENT = "lesson.md#one-client-for-many-requests"
CACHE = "lesson.md#remembering-answers-a-cache"
LOGGING = "lesson.md#log-dont-print"
FUNCTIONS = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-fetch-one-citys-weather"
TASK2 = "lesson.md#task-2-handle-unknown-cities-and-server-errors"
TASK3 = "lesson.md#task-3-give-up-when-the-api-is-slow-or-down"
TASK4 = "lesson.md#task-4-fetch-many-cities-with-one-client"
TASK5 = "lesson.md#task-5-send-a-report-with-a-key"
TASK6 = "lesson.md#task-6-remember-cities-youve-already-fetched"
TASK7 = "lesson.md#task-7-log-the-cities-that-fail"

SLOW_SECONDS = 3  # how long Slowtown takes in the checks: longer than any timeout they pass
SHORT_TIMEOUT = 0.5  # the timeout the checks pass for Slowtown
CLIENT_TIMEOUT = 10  # the checks' own client waits this long, so a forgotten timeout shows

CLASSES = {"WeatherError": ("Task 2", TASK2), "CityNotFoundError": ("Task 2", TASK2),
           "WeatherCache": ("Task 6", TASK6)}

EXPECTED = {
    "Paris": ("Paris", 18.5, "cloudy"),
    "Oslo": ("Oslo", -3.5, "snow"),
    "Lagos": ("Lagos", 31.0, "sunny"),
    "Tokyo": ("Tokyo", 22.0, "rain"),
    "Brighton & Hove": ("Brighton & Hove", 14.0, "drizzle"),
}


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load solution.py fresh, explaining a missing httpx (or a missing import) clearly."""
    if httpx is None:
        fail("httpx isn't installed in the course's environment. In the terminal, in the course "
             "folder, run `uv sync`, then check again.", see=HTTPX)
    try:
        return load_solution("solution.py")
    except FriendlyFailure as failure:
        if "No module named 'httpx'" in failure.friendly:
            fail("Your file crashed while loading: No module named 'httpx'. httpx isn't installed "
                 "in the Python you're using. In the course folder run `uv sync`, and run your "
                 "code with `uv run python ...` if plain `python` still can't find it.", see=HTTPX)
        raise


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    return Path(path).read_text() if path else ""


def get_class(module, name):
    """The learner's class called `name`, with a clear message if it's missing."""
    cls = getattr(module, name, None)
    task, see = CLASSES[name]
    if cls is None:
        if re.search(rf"^[ \t]+class {name}\b", source_of(module), re.MULTILINE):
            fail(f"Your file has `class {name}` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `class {name}` to the very left edge of the line.",
                 see=see)
        fail(f"I can't find a class called {name} in your file. {task} asks you to write it. If you "
             f"have, check the spelling (capital letters included) of the `class {name}` line.",
             see=see)
    if not isinstance(cls, type):
        fail(f"{name} should be a class, but in your file it's {cls!r}. Write it with "
             f"`class {name}`.", see=see)
    return cls


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        if re.search(rf"^[ \t]+def {name}\(", source_of(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS)
        if name in ("report_client", "post_report"):
            fail(f"I can't find a function called {name} in your file. Task 5 (send a report with "
                 "a key) is a new, required task: the module used to have it as an optional task, "
                 "so a file made before that has no such function. Task 5 shows the two `def` "
                 "lines to add at the bottom, at the left edge.", see=TASK5)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` line "
             "from the starter file, spelled exactly like that.", see=FUNCTIONS)
    return func


def error_classes(module):
    """WeatherError and CityNotFoundError, checked: Task 2 and every task after it need them."""
    weather_error = get_class(module, "WeatherError")
    not_found = get_class(module, "CityNotFoundError")
    if not issubclass(weather_error, Exception):
        fail("WeatherError must be an error class, or Python can't raise it. Put Exception in the "
             "brackets: class WeatherError(Exception):", see=OWN_ERRORS)
    if weather_error.__name__ != "WeatherError":
        fail(f"WeatherError is just another name for {weather_error.__name__}. Write your own "
             "class: class WeatherError(Exception):", see=OWN_ERRORS)
    if not issubclass(not_found, weather_error):
        fail("CityNotFoundError must be a kind of WeatherError, so that `except WeatherError:` "
             "catches it too. Put WeatherError in its brackets: "
             "class CityNotFoundError(WeatherError):", see=OWN_ERRORS)
    if not_found is weather_error or not_found.__name__ != "CityNotFoundError":
        fail("CityNotFoundError must be its own class: class CityNotFoundError(WeatherError):",
             see=OWN_ERRORS)
    return weather_error, not_found


# ---------------------------------------------------------------------------------------------
# The fake API


_FAKE_API = {}


def load_fake_api(path: Path | None = None):
    """The course's fake_api.py, imported once per path."""
    path = Path(path or module_dir() / "starter" / "fake_api.py")
    if path not in _FAKE_API:
        spec = importlib.util.spec_from_file_location(f"_fake_weather_api_{len(_FAKE_API)}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _FAKE_API[path] = mod
    return _FAKE_API[path]


@contextlib.contextmanager
def running_api(slow_seconds=SLOW_SECONDS, path: Path | None = None):
    """Run the fake API on a free port in a thread; always shut it down afterwards."""
    api = load_fake_api(path)
    server = api.FakeWeatherAPI(port=0, slow_seconds=slow_seconds, quiet=True)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                              daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.stop.set()  # wakes up a Slowtown answer that's still waiting
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@contextlib.contextmanager
def client_for(url, timeout=CLIENT_TIMEOUT):
    with httpx.Client(base_url=url, timeout=timeout) as client:
        yield client


def closed_port_url():
    """A URL where nothing is listening, so connecting fails straight away."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def last_request(server):
    return server.requests[-1] if server.requests else None


def check_request(server, what, city, before=0):
    """The learner's code sent one sensible GET /weather?city=<city> to this server."""
    sent = server.requests[before:]
    if not sent:
        fail(f"{what} didn't send anything to the API the checks gave it. Send the request "
             "through the client you were given: client.get(\"/weather\", ...). (httpx.get(...) "
             "or a full URL with API in it goes to your own fake API on port 8000, not to the "
             "checks' one.)", see=PROJECT)
    req = sent[-1]
    if req["path"] != "/weather":
        fail(f"{what} asked the API for {req['path']!r}, but the weather is at \"/weather\". "
             f"(The full request was GET {req['raw']}.) Write client.get(\"/weather\", "
             "params={\"city\": city}).", see=TASK1)
    params = req["params"]
    if "city" not in params:
        others = ", ".join(repr(k) for k in params) or "none"
        fail(f"{what} sent no city to the API: the request was GET {req['raw']} (query parameters: "
             f"{others}). The API wants a query parameter called city: "
             "params={\"city\": city}.", see=PARAMS)
    got = params["city"][0]
    if got != city or len(params) > 1:
        fail(f"{what} sent GET {req['raw']}, so the API received city={got!r} instead of "
             f"{city!r}" + (f", plus {len(params) - 1} stray parameter(s)" if len(params) > 1 else "")
             + ". That happens when the URL is built by hand, like f\"/weather?city={city}\": "
             "characters such as & split the city's name into pieces. Pass the city with "
             "params={\"city\": city} and httpx encodes it for you.", see=PARAMS)


# ---------------------------------------------------------------------------------------------
# Calling the learner's code


def raised_in(exc):
    """The qualified name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_qualname
        tb = tb.tb_next
    return name


def not_written(what, exc):
    where = raised_in(exc) or ""
    task = {"get_weather": "Task 1", "get_many": "Task 4", "WeatherCache.__init__": "Task 6",
            "WeatherCache.get": "Task 6", "report_client": "Task 5",
            "post_report": "Task 5"}.get(where, "")
    short = where.split(".")[-1] if "." in where else where
    if where and f"{short}(" not in what and not what.startswith(where.split(".")[0]):
        fail(f"{what} uses {where}(), which isn't written yet. Write {where}() first ({task}): "
             "replace its `raise NotImplementedError` line with your code.", see=PROJECT)
    note = ""
    if where in ("report_client", "post_report"):
        note = (" (If you finished this module before, note that this task was optional then. "
                "Task 5 is required now, and your file may still call it \"Task 6 (optional)\".)")
    fail(f"{where or what}() isn't written yet. Replace its `raise NotImplementedError` line with "
         f"your code{' (' + task + ')' if task else ''}.{note}", see=PROJECT)


def attempt(what, func, *args):
    """Call func(*args). Returns (value, error, printed): exactly one of value/error is set."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            value = func(*args)
    except NotImplementedError as exc:
        not_written(what, exc)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, judged by the caller
        return None, exc, out.getvalue().strip()
    return value, None, out.getvalue().strip()


def status_note(server):
    """What the API last answered, as the learner would see it: 404 {"error": ...}."""
    req = last_request(server) if server is not None else None
    if not req or req["status"] in (None, 200):
        return None
    return req["status"]


def explain_crash(what, exc, server=None):
    """Fail with the best explanation of an error the learner's code raised by accident."""
    message = str(exc)
    head = f"{what} crashed with {type(exc).__name__}: {message}\n"
    status = status_note(server)

    if httpx is not None and isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code == 404:
            fail(head + "raise_for_status() raised httpx's own error for the 404. Catch it and raise "
                 "yours instead: except httpx.HTTPStatusError as err:, then, when "
                 "err.response.status_code == 404, raise CityNotFoundError(...) from err.",
                 see=OWN_ERRORS)
        fail(head + f"raise_for_status() raised httpx's own error for the {code}. Catch it and raise "
             "yours instead: except httpx.HTTPStatusError as err:, and for any status other than "
             f"404, raise WeatherError(...) with the status code in the message.", see=OWN_ERRORS)
    if httpx is not None and isinstance(exc, httpx.TimeoutException):
        fail(head + "The API took longer than the timeout, so httpx gave up, which is right. Now "
             "turn httpx's error into yours: except httpx.TimeoutException as err: "
             "raise WeatherError(...) from err.", see=TIMEOUTS)
    if httpx is not None and isinstance(exc, httpx.UnsupportedProtocol):
        fail(head + "The client doesn't know which server to talk to, so \"/weather\" isn't a full "
             "URL. Make the client with the base URL: httpx.Client(base_url=base_url).",
             see=CLIENT)
    if httpx is not None and isinstance(exc, httpx.ConnectError):
        if server is not None and not server.requests:
            fail(head + "Your code tried to reach a server that isn't the one the checks gave it. "
                 "Send every request through the client you were given (client.get(...)), and in "
                 "get_many, make the client with httpx.Client(base_url=base_url).", see=CLIENT)
        fail(head + "Nothing answered at that address. Catch it: except httpx.ConnectError as err: "
             "raise WeatherError(...) from err.", see=NOT_RUNNING)

    if isinstance(exc, json.JSONDecodeError) or (
            isinstance(exc, ValueError) and "Expecting value" in message):
        if status:
            fail(head + f"The API answered {status} with an error page that isn't JSON, and your "
                 "code tried to read it as JSON anyway. Check the status BEFORE you read the body: "
                 "call response.raise_for_status() and turn its error into a WeatherError "
                 f"that says the status ({status}).", see=STATUS)
        fail(head + "The body wasn't JSON. Read it with response.json() straight after the "
             "request.", see=JSON_BODIES)

    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else ""
        if status:
            fail(head + f"The API answered {status}, not 200: its body is an error, like "
                 "{\"error\": \"unknown city 'Atlantis'\"}, with no weather in it. Check the status "
                 "BEFORE you read the body: response.raise_for_status(), and turn its error into "
                 "yours (see Task 2).", see=STATUS)
        if key in ("temp_c", "conditions", "humidity"):
            fail(head + f"{key!r} isn't at the top of the JSON: it's inside \"current\". Reach it in "
                 f"two steps: data[\"current\"][{key!r}].", see=JSON_BODIES)
        fail(head + "Look at the JSON the API sends (curl \"http://127.0.0.1:8000/weather?city=Paris\")"
             " and check the key's spelling and where it is.", see=JSON_BODIES)

    if isinstance(exc, TypeError):
        if "'Response' object is not subscriptable" in message:
            fail(head + "response is the whole response, not its data. Turn the JSON body into a "
                 "dictionary first: data = response.json(), then data[\"city\"].", see=JSON_BODIES)
        if "'method' object is not subscriptable" in message:
            fail(head + "json is a method: call it, with brackets. data = response.json(), then "
                 "data[\"city\"].", see=JSON_BODIES)
        if "string indices must be integers" in message:
            fail(head + "That's text, not a dictionary: response.text is the body as one long "
                 "string. Use data = response.json(), which turns the JSON into a dictionary.",
                 see=JSON_BODIES)
        if "the JSON object must be str, bytes or bytearray, not Response" in message:
            fail(head + "json.loads() wants text, and that's the whole response. The response can "
                 "read its own JSON: data = response.json().", see=JSON_BODIES)
        if "unexpected keyword argument" in message:
            fail(head + "Check the spelling of the name before the =. A request takes "
                 "params={...} and timeout=..., both lower case, params with an s.", see=PARAMS)
        m = re.search(r"get_weather\(\) takes (\d+) positional arguments? but (\d+) were given",
                      message)
        if m:
            fail(head + "Keep get_weather's def line as the starter has it: "
                 "def get_weather(client, city, timeout=TIMEOUT):", see=TASK3)
        if message.startswith("Weather.__init__()"):
            fail(head + "Weather takes exactly three values, in this order: the city's name, the "
                 "temperature and the conditions. Weather(data[\"city\"], current[\"temp_c\"], "
                 "current[\"conditions\"]).", see=TASK1)

    if isinstance(exc, AttributeError):
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", message)
        owner, attr = (m.group(1), m.group(2)) if m else ("", "")
        if owner == "dict":
            fail(head + f"data is a dictionary, so reach its values with square brackets: "
                 f"data[\"{attr}\"] (and the weather is inside data[\"current\"]).", see=JSON_BODIES)
        if owner == "Response" and attr in ("status", "code", "status_codes"):
            fail(head + "The status is response.status_code.", see=STATUS)
        if owner == "Response":
            fail(head + "Check the spelling: the methods you need are response.json() and "
                 "response.raise_for_status(), and the status is response.status_code.",
                 see=STATUS)
        if "module 'httpx' has no attribute" in message:
            fail(head + "Check the spelling and capitals: httpx.HTTPStatusError, "
                 "httpx.TimeoutException, httpx.ConnectError, httpx.Client.", see=CATCH_ONLY)

    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        if name in CLASSES:
            task, see = CLASSES[name]
            fail(head + f"There's no {name} in your file yet: {task} asks you to write it.",
                 see=see)
        if name == "log":
            fail(head + "There's no logger called log yet. Under the imports at the top of the "
                 "file (not inside a function), add: import logging, and then "
                 "log = logging.getLogger(__name__).", see=LOGGING)
        if name == "httpx":
            fail(head + "Keep `import httpx` at the top of the file, as the starter has it.",
                 see=HTTPX)
        if name == "response":
            fail(head + "response only exists once client.get(...) has run. Is it inside the try, "
                 "with the line that reads it after the try, at the same indent as try?",
                 see=OWN_ERRORS)

    fail(head + f"Try the same call yourself: start the fake API, then run `python -i "
         f"work/{slug()}/solution.py` and make the same call. Read the error from the bottom up.",
         see=READING)


def show_none(what, printed, should):
    if printed:
        fail(f"{what} printed {printed!r} and gave back None. It should RETURN {should}: print() "
             "only shows text on the screen, and the code that called it gets nothing.",
             see=FUNCTIONS)
    fail(f"{what} gave back None, which means no `return` line ran. It should return {should}.",
         see=FUNCTIONS)


def expect_weather(module, what, got, printed, city):
    """got must be the right Weather for city (one of EXPECTED)."""
    Weather = module.Weather
    want = Weather(*EXPECTED[city])
    if got is None:
        show_none(what, printed, f"a Weather, like {want!r}")
    if httpx is not None and isinstance(got, httpx.Response):
        fail(f"{what} gave back the response itself, {got!r}. Read its JSON body, "
             "data = response.json(), and make a Weather from it.", see=JSON_BODIES)
    if isinstance(got, dict):
        fail(f"{what} gave back the dictionary {got!r}. Make a Weather from it and return that: "
             "Weather(data[\"city\"], current[\"temp_c\"], current[\"conditions\"]).", see=TASK1)
    if isinstance(got, str):
        fail(f"{what} gave back the text {got[:80]!r}. Read the body with response.json() (not "
             "response.text) and return a Weather.", see=JSON_BODIES)
    if not isinstance(got, Weather):
        fail(f"{what} gave back {got!r}. It should give back a Weather, like {want!r}.", see=TASK1)
    if got == want:
        return
    if (got.temp_c, got.conditions) == (want.conditions, want.temp_c):
        fail(f"{what} gave back {got!r}: the temperature and the conditions are swapped. Weather's "
             "fields are city, temp_c, conditions, in that order.", see=TASK1)
    if got.city != want.city and got.city.lower() == want.city.lower():
        fail(f"{what} gave back city={got.city!r}. Use the name the API sends back, "
             f"data[\"city\"], which is spelled properly: {want.city!r}.", see=TASK1)
    fail(f"{what} gave back {got!r}, but the API says {want!r}. Take each value from the JSON: "
         "data[\"city\"], and data[\"current\"][\"temp_c\"] and data[\"current\"][\"conditions\"].",
         see=TASK1)


def fetch(module, server, city, client=None, timeout=None):
    """Call get_weather on the checks' server. Returns (what, value, error, printed, before)."""
    get_weather = get_function(module, "get_weather")
    args = [client, city] + ([timeout] if timeout is not None else [])
    what = f"get_weather(client, {city!r}" + (f", {timeout}" if timeout is not None else "") + ")"
    before = len(server.requests) if server is not None else 0
    value, error, printed = attempt(what, get_weather, *args)
    return what, value, error, printed, before


def get_ok(module, server, client, city):
    """get_weather(client, city) must work and send a sensible request. Returns the Weather."""
    what, value, error, printed, before = fetch(module, server, city, client)
    check_request(server, what, city, before)
    if error is not None:
        explain_crash(what, error, server)
    expect_weather(module, what, value, printed, city)
    return value


# ---------------------------------------------------------------------------------------------
# Errors the learner raises on purpose


def catch_all_handlers(module, function):
    """Lines in `function` that catch everything: bare except:, except Exception/BaseException."""
    try:
        tree = ast.parse(source_of(module))
    except SyntaxError:
        return []
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == function:
            for handler in ast.walk(node):
                if not isinstance(handler, ast.ExceptHandler):
                    continue
                types = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
                if any(t is None or (isinstance(t, ast.Name) and t.id in ("Exception", "BaseException"))
                       for t in types):
                    lines.append(handler.lineno)
    return lines


def everything_caught(module, function, what, bug):
    """`what` turned a bug into a WeatherError or a failure: explain catching only httpx's errors."""
    lines = catch_all_handlers(module, function)
    where = (f" Your {function} catches everything on line {', '.join(map(str, lines))} "
             "(a bare except: or except Exception:).") if lines else ""
    fail(f"{what} hid a bug: {bug}{where} A bug isn't the API's fault, and hiding it makes it much "
         "harder to find. Catch only the errors you expect from the API: httpx.HTTPStatusError, "
         "httpx.TimeoutException and httpx.ConnectError.", see=CATCH_ONLY)


def catch_all_not_allowed(module, function, expected):
    """Fail if `function` has a catch-all handler, even when nothing went wrong this time."""
    lines = catch_all_handlers(module, function)
    if lines:
        fail(f"Your {function} catches everything on line {', '.join(map(str, lines))} (a bare "
             "except: or except Exception:). It didn't hide a bug in this check, but it can: a "
             "typo or a None in your code would be filed as the API's fault, which makes the bug "
             f"much harder to find. Catch only the errors you expect: {expected}.", see=CATCH_ONLY)


def expect_raised(what, value, error, printed, should, see, server=None):
    """The call should have raised: explain a value, a print or a returned error instead."""
    if error is not None:
        return error
    if isinstance(value, BaseException):
        fail(f"{what} gave back the error {type(value).__name__}({str(value)!r}) instead of "
             f"raising it. Write raise, not return: {should}.", see=see)
    if printed:
        fail(f"{what} printed {printed!r} and carried on. It should {should}. print() only shows "
             "text: the code that called get_weather never finds out something went wrong.",
             see=see)
    if value is None:
        fail(f"{what} gave back None instead of raising an error. It should {should}.", see=see)
    fail(f"{what} gave back {value!r}, but it should {should}.", see=see)


def no_hidden_bug(module):
    """get_weather(None, 'Paris') is a bug in the caller: it must crash, not become a WeatherError."""
    WeatherError, _ = error_classes(module)
    what = "get_weather(None, 'Paris')"
    value, error, printed = attempt(what, get_function(module, "get_weather"), None, "Paris")
    if error is None or isinstance(error, WeatherError):
        everything_caught(module, "get_weather", what,
                          "there's no client (None), so None.get(...) raised an AttributeError, "
                          "and your code turned it into a WeatherError, or caught it and carried "
                          "on.")
    catch_all_not_allowed(module, "get_weather",
                          "httpx.HTTPStatusError, httpx.TimeoutException and httpx.ConnectError")
