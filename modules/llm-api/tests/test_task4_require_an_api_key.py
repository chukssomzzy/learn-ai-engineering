"""Require an API key"""

import re

from _checks import (
    API_KEY,
    KEYS,
    LLM_KEY,
    LOGGING,
    OTHER_KEY,
    TASK4,
    UNDO,
    ask,
    json_of,
    need_route,
    send,
    server,
    source,
    stream,
)

from course.testing import fail

DETAIL = "Missing or invalid API key."


def ready(s):
    need_route(s.loaded, "/ask", "POST", "ask", "Task 2", TASK4)
    need_route(s.loaded, "/ask/stream", "POST", "ask_stream", "Task 3", TASK4)
    if not hasattr(s.app.state, "api_keys"):
        fail("After your lifespan ran, app.state has no api_keys. Task 4 adds a line to the "
             "lifespan that reads ASSISTANT_API_KEYS into app.state.api_keys, before the `yield`.",
             see=TASK4)


def expect_401(response, what):
    if response.status_code == 200:
        fail(f"{what} answered 200: your API answered without a valid key. Add "
             "`key: Annotated[str, Depends(require_key)]` to the endpoint's parameters.", see=KEYS)
    if response.status_code == 403:
        fail(f"{what} answered 403, but it should answer 401. 401 means \"who are you?\" (no key, "
             "or a wrong one); 403 means \"I know who you are, and you may not\".", see=KEYS)
    if response.status_code != 401:
        fail(f"{what} answered {response.status_code} {response.text[:200]}, but it should answer "
             "401.", see=KEYS)
    if response.headers.get("www-authenticate", "").lower() != "bearer":
        fail(f"{what} answered 401, but without the header WWW-Authenticate: Bearer, which tells "
             "the client what kind of key to send: headers={\"WWW-Authenticate\": \"Bearer\"}.",
             see=KEYS)
    data = json_of(response, what, KEYS)
    if not isinstance(data, dict) or not isinstance(data.get("detail"), str):
        fail(f"{what} answered 401 with {data!r}, but it should be {{\"detail\": \"{DETAIL}\"}}.",
             see=KEYS)


def test_ask_needs_a_valid_key():
    """POST /ask without a valid key gets 401 with WWW-Authenticate: Bearer"""
    with server() as s:
        ready(s)
        expect_401(ask(s, UNDO, key=None), "POST /ask with no Authorization header")
        expect_401(ask(s, UNDO, key="not-a-key"), "POST /ask with a wrong key")
        expect_401(ask(s, UNDO, key=API_KEY + "x"), "POST /ask with a key one letter too long")
        expect_401(send(s, "POST /ask with a Basic header", "POST", "/ask", TASK4,
                        json={"question": UNDO}, headers={"Authorization": f"Basic {API_KEY}"}),
                   "POST /ask with `Authorization: Basic ...` instead of Bearer")
        for key in (API_KEY, OTHER_KEY):
            response = ask(s, UNDO, key=key)
            if response.status_code != 200:
                fail(f"With ASSISTANT_API_KEYS=\"{API_KEY},{OTHER_KEY}\", POST /ask with the key "
                     f"{key!r} answered {response.status_code} {response.text[:200]}, but it "
                     "should answer 200: every key in the list works. Split on commas and strip "
                     "the spaces.", see=TASK4)


def test_the_stream_needs_a_key_too():
    """POST /ask/stream needs a key too; GET /health stays open"""
    with server() as s:
        ready(s)
        response, _ = stream(s, UNDO, key=None)
        expect_401(response, "POST /ask/stream with no key")
        response = send(s, "GET /health", "GET", "/health", TASK4)
    if response.status_code != 200:
        fail(f"GET /health with no key answered {response.status_code}, but it should stay open "
             "(200): a platform checks it to see your server is up, and it has no key.", see=KEYS)


def test_no_keys_means_nobody_gets_in():
    """with ASSISTANT_API_KEYS empty, every request is refused"""
    with server(ASSISTANT_API_KEYS="") as s:
        ready(s)
        expect_401(ask(s, UNDO, key="anything"), "With ASSISTANT_API_KEYS empty, POST /ask with "
                   "the key 'anything'")
        response = send(s, "POST /ask", "POST", "/ask", TASK4, json={"question": UNDO},
                        headers={"Authorization": "Bearer "})
        if response.status_code == 200:
            fail("With ASSISTANT_API_KEYS empty, POST /ask with an empty key answered 200. "
                 "\"\".split(\",\") is [\"\"], a list with one empty key in it, and an empty key "
                 "matched it. Keep only the pieces that aren't empty: "
                 "[key.strip() for key in keys.split(\",\") if key.strip()].", see=TASK4)
        expect_401(response, "With ASSISTANT_API_KEYS empty, POST /ask with an empty key")


def test_keys_are_compared_safely():
    """keys are compared with secrets.compare_digest, as bytes"""
    with server() as s:
        ready(s)
        text = source(s.loaded)
        response = send(s, "POST /ask with a key that isn't ASCII", "POST", "/ask", TASK4,
                        json={"question": UNDO}, headers={"Authorization": "Bearer clé".encode()})
    if "compare_digest" not in text:
        fail("Compare keys with secrets.compare_digest(given.encode(), key.encode()), not ==: "
             "== stops at the first letter that differs, so how long it takes tells an attacker "
             "how much of a key they got right.", see=KEYS)
    if response.status_code != 401:
        fail(f"POST /ask with the key 'clé' answered {response.status_code}, but it should answer "
             "401. compare_digest() refuses text with letters outside ASCII: compare bytes, "
             "given.encode() and key.encode().", see=KEYS)


def test_keys_never_appear_in_the_log():
    """neither your API's keys nor the model's key appear in what the server prints"""
    with server() as s:
        ready(s)
        ask(s, UNDO)
        ask(s, UNDO, key="wrong-key-123")
        stream(s, UNDO)
        printed = s.printed + s.loaded.err.getvalue()
    for key, what in ((API_KEY, "your API's key"), ("wrong-key-123", "a wrong key a client sent"),
                      (LLM_KEY, "the model API's key")):
        if re.search(re.escape(key), printed):
            fail(f"Your server printed {what}. Logs are read by many people and kept for a long "
                 "time: never print a key, or the headers that carry one.", see=LOGGING)
