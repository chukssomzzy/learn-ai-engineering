"""Send a report with a key"""

import json
import logging

from _checks import (
    KEY_SAFE, POST, TASK5, attempt, error_classes, explain_crash, expect_raised, get_function,
    httpx, running_api, show_none, solution,
)

from course.testing import fail

KEY = "practice-key"  # the fake API's key
WRONG_KEY = "wrong-key-for-the-checks"
REPORT = {"city": "Paris", "temp_c": 19.5, "conditions": "sunny"}


def crash(what, error, server):
    """The learner's code crashed: say what to catch, or fall back to the general explanation."""
    if httpx is not None and isinstance(error, httpx.HTTPStatusError):
        fail(f"{what} crashed with httpx's own error: {type(error).__name__}: {error}\n"
             "The API said no, which is right. Catch it, and raise your own: "
             "except httpx.HTTPStatusError as err:, then raise WeatherError(...) from err, "
             "with the status and err.response.text in the message.", see=TASK5)
    explain_crash(what, error, server)


def make_client(module, url, key, server):
    report_client = get_function(module, "report_client")
    what = f"report_client(api, {key!r})"
    client, error, printed = attempt(what, report_client, url, key)
    if error is not None:
        crash(what, error, server)
    if client is None:
        show_none(what, printed, "an httpx.Client")
    if key in printed:
        fail(f"{what} printed the key. Never print a key: logs and screens get copied into chats "
             "and bug reports.", see=KEY_SAFE)
    if not isinstance(client, httpx.Client):
        fail(f"{what} gave back {client!r}. It should give back an httpx.Client made with the "
             "base URL and the headers: httpx.Client(base_url=base_url, headers={...}).", see=TASK5)
    return client


def send(module, server, client, report):
    """post_report(client, report), judged only on not crashing. Returns what, value, error."""
    post_report = get_function(module, "post_report")
    what = f"post_report(client, {report!r})"
    value, error, printed = attempt(what, post_report, client, report)
    if KEY in printed or WRONG_KEY in printed:
        fail(f"{what} printed the key. Never print a key.", see=KEY_SAFE)
    return what, value, error, printed


def not_logged(caplog, what, *keys):
    """None of the learner's own log lines may hold a key."""
    for record in caplog.records:
        if record.name.startswith(("httpx", "httpcore")):
            continue
        line = record.getMessage()
        if any(key in line for key in keys):
            fail(f"{what} logged the key: {line!r}. Never log a key, or an Authorization header: "
                 "logs are kept for a long time, and many people can read them.", see=KEY_SAFE)


def test_the_key_and_the_report_arrive(caplog):
    """a report is sent as JSON, with the key in the Authorization header on every request"""
    module = solution()
    error_classes(module)
    caplog.set_level(logging.DEBUG)
    with running_api() as server:
        client = make_client(module, server.url, KEY, server)
        with client:
            for report in (REPORT, {"city": "Oslo", "temp_c": -2.0, "conditions": "snow"}):
                before = len(server.requests)
                what, value, error, printed = send(module, server, client, report)
                sent = server.requests[before:]
                if not sent and error is not None:
                    crash(what, error, server)
                if not sent:
                    fail(f"{what} didn't send anything to the API the checks gave it. Send the "
                         "report through the client you were given: client.post(\"/reports\", "
                         "json=report).", see=POST)
                req = sent[-1]
                if req.get("method") != "POST" or req["path"] != "/reports":
                    fail(f"{what} sent {req.get('method')} {req['raw']}. A report is a POST to "
                         "\"/reports\": client.post(\"/reports\", json=report).", see=POST)
                if req["auth"] is None:
                    fail(f"{what} sent the report without the key, so the API said {req['status']}. "
                         "The key goes in a header, `Authorization: Bearer <key>`. Give it to the "
                         "client, once, in report_client: httpx.Client(base_url=base_url, "
                         "headers={\"Authorization\": f\"Bearer {key}\"}).", see=POST)
                if req["auth"] != f"Bearer {KEY}":
                    fail(f"{what} sent the header Authorization: {req['auth']!r}, but the API wants "
                         f"\"Bearer \" and then the key, with one space between: f\"Bearer {{key}}\" "
                         "(and the key you were given, as it is).", see=POST)
                if "json" not in (req["content_type"] or ""):
                    fail(f"{what} sent its data as {req['content_type']!r}, not as JSON. Pass the "
                         "report with json=report (not data=report): httpx turns it into JSON for "
                         "you.", see=POST)
                try:
                    body = json.loads(req["body"])
                except ValueError:
                    body = None
                if body != report:
                    fail(f"{what} sent the body {req['body']!r}, but it should be the report as "
                         f"JSON: {json.dumps(report)}. Use json=report.", see=POST)
                if error is not None:
                    crash(what, error, server)
                if value is None:
                    show_none(what, printed, "the JSON the API sent back: response.json()")
                if value != report:
                    fail(f"{what} gave back {value!r}. The API sends the report back, and "
                         "post_report should give back that JSON: return response.json().",
                         see=POST)
    not_logged(caplog, "post_report", KEY)


def test_refused_reports_say_why_without_the_key(caplog):
    """a refused report raises WeatherError with the status and the API's reason, never the key"""
    module = solution()
    WeatherError, _ = error_classes(module)
    caplog.set_level(logging.DEBUG)
    with running_api() as server:
        cases = [
            ("a wrong key", WRONG_KEY, REPORT, "401", "wrong API key"),
            ("a report with no temp_c", KEY, {"city": "Paris"}, "422", "missing field 'temp_c'"),
        ]
        for name, key, report, status, reason in cases:
            with make_client(module, server.url, key, server) as client:
                what, value, error, printed = send(module, server, client, report)
            what = f"{what} with {name}"
            error = expect_raised(what, value, error, printed,
                                  "raise a WeatherError that says why the API refused", TASK5, server)
            if not isinstance(error, WeatherError):
                crash(what, error, server)
            message = str(error)
            if key in message:
                fail(f"{what} raised an error that repeats the key: {message!r}. Never put a key "
                     "in a message: it ends up in logs and bug reports. Say the status and the "
                     "API's reason, nothing else.", see=KEY_SAFE)
            if status not in message:
                fail(f"{what} raised {message!r}, with no status in it. Put the status code in the "
                     f"message (the API answered {status}): err.response.status_code.", see=TASK5)
            if reason not in message:
                fail(f"{what} raised {message!r}, but not the API's reason. The reason is in the "
                     f"body of the answer ({reason!r}): put err.response.text in the message.",
                     see=POST)
            # Only a raise made inside `except ... as err:` has httpx's error to point at. A
            # status check with `if` has none, and that's fine.
            if isinstance(error.__context__, httpx.HTTPStatusError) and not isinstance(
                    error.__cause__, httpx.HTTPStatusError):
                fail(f"{what} raised a WeatherError without httpx's error as its cause. End the "
                     "raise line with `from err`.", see=TASK5)
    not_logged(caplog, "post_report", KEY, WRONG_KEY)
