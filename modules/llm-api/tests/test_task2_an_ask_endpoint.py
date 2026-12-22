"""An ask endpoint"""

import inspect

from _checks import (
    ERRORS,
    FAILS,
    LIFESPAN,
    LLM_KEY,
    LOG_KEYS,
    LOGGING,
    MODELS,
    NO_ANSWER,
    OFF_TOPIC,
    PROVIDER_MESSAGE,
    SLOW,
    SYNC,
    TASK2,
    UNDO,
    UNDO_ANSWER,
    UNDO_CITATIONS,
    ask,
    health_time_during,
    json_of,
    need_route,
    need_state,
    send,
    server,
)

from course.testing import fail

ANSWER_KEYS = {"answer", "citations", "model", "usage"}


def ready(s):
    need_route(s.loaded, "/ask", "POST", "ask", "Task 2", TASK2)
    need_state(s, "settings", "client", "index")


def test_lifespan_builds_the_index_once():
    """the lifespan builds the index once, before the first request"""
    with server() as s:
        ready(s)
        chunks = s.app.state.index.get("chunks") if isinstance(s.app.state.index, dict) else None
        if not chunks or len(chunks) != 256:
            fail(f"app.state.index should be what assistant.build_index() gives back, with 256 "
                 f"chunks, but it's {str(s.app.state.index)[:120]!r}.", see=LIFESPAN)
        before = s.loaded.err.getvalue().count("Indexed 256 chunks")
        ask(s, UNDO)
        ask(s, UNDO)
        built = s.loaded.err.getvalue().count("Indexed 256 chunks") - before
    if built:
        fail(f"Two requests to /ask built the index {built} more time(s). Build it once, in the "
             "lifespan, keep it in app.state.index, and use that in the endpoint.", see=LIFESPAN)


def test_ask_answers_with_citations():
    """POST /ask answers with the answer, its citations, the model and the usage, and nothing else"""
    with server() as s:
        ready(s)
        response = ask(s, UNDO)
        data = json_of(response, "POST /ask", TASK2)
    if response.status_code != 200:
        fail(f"POST /ask with {{\"question\": {UNDO!r}}} answered {response.status_code} "
             f"{response.text[:200]}, but it should answer 200.", see=TASK2)
    if not isinstance(data, dict):
        fail(f"POST /ask gave back {str(data)[:150]}, but it should give back a JSON object.",
             see=MODELS)
    if set(data) != ANSWER_KEYS:
        extra = sorted(set(data) - ANSWER_KEYS)
        if extra:
            fail(f"POST /ask gave back the keys {sorted(data)}, but it should give back exactly "
                 f"{sorted(ANSWER_KEYS)}: {', '.join(extra)} should stay on the server (the chunks "
                 "are large). Write `-> Answer` after the def line's closing bracket, so FastAPI "
                 "sends only Answer's fields.", see=MODELS)
        fail(f"POST /ask gave back the keys {sorted(data)}, but it should give back exactly "
             f"{sorted(ANSWER_KEYS)}: the Answer model in Task 2 has all four.", see=MODELS)
    if data["answer"] != UNDO_ANSWER or data["citations"] != UNDO_CITATIONS:
        fail(f"POST /ask gave back {str(data)[:300]}, but the answer should be the fake model's, "
             f"{UNDO_ANSWER[:60]!r}..., with the citations {UNDO_CITATIONS}. Return what "
             "assistant.answer() gives back.", see=TASK2)
    if data["model"] != "course-model" or not isinstance(data["usage"], dict):
        fail(f"POST /ask gave back the model {data['model']!r} and the usage {data['usage']!r}, but "
             "they should be the reply's: \"course-model\", and a dictionary of tokens.", see=TASK2)


def test_ask_says_it_doesnt_know():
    """a question the lessons don't answer gets "I don't know", with no citations"""
    with server() as s:
        ready(s)
        response = ask(s, OFF_TOPIC)
        data = json_of(response, "POST /ask", TASK2)
    if response.status_code != 200:
        fail(f"POST /ask with {{\"question\": {OFF_TOPIC!r}}} answered {response.status_code} "
             f"{response.text[:300]}, but it should answer 200 with the assistant's \"I don't "
             "know\". Its model and usage are None (no model was asked): does Answer allow None, "
             "`model: str | None` and `usage: dict | None`?", see=MODELS)
    if not isinstance(data, dict) or data.get("answer") != NO_ANSWER or data.get("citations") != []:
        fail(f"POST /ask with {{\"question\": {OFF_TOPIC!r}}} gave back {str(data)[:200]}, but it "
             f"should give back the answer {NO_ANSWER!r} and no citations.", see=TASK2)


def test_ask_checks_the_question():
    """a missing, empty or too long question gets 422; 500 characters is fine"""
    long = UNDO + " " * (500 - len(UNDO))
    with server() as s:
        ready(s)
        results = [(what, send(s, f"POST /ask with {what}", "POST", "/ask", TASK2, json=body,
                               headers={"Authorization": "Bearer course-api-key"}).status_code)
                   for what, body in (("{}", {}), ('{"question": ""}', {"question": ""}),
                                      ("a question of 501 characters", {"question": long + "?"}),
                                      ('{"question": 42}', {"question": 42}))]
        ok = ask(s, long).status_code
    for what, status in results:
        if status != 422:
            fail(f"POST /ask with {what} answered {status}, but it should answer 422: FastAPI does "
                 "that by itself when the body doesn't fit the request model. Is the endpoint "
                 "`def ask(body: Question)`, with `question: str = Field(min_length=1, "
                 "max_length=500)` in Question?", see=MODELS)
    if ok == 422:
        fail("POST /ask with a question of exactly 500 characters answered 422, but 500 is "
             "allowed: max_length=500.", see=MODELS)


def test_model_errors_become_a_safe_502():
    """when the model API fails, POST /ask answers 502 without the provider's message"""
    with server() as s:
        ready(s)
        response = ask(s, FAILS)
    body = response.text
    if response.status_code != 502:
        fail(f"When the model API failed (it answered 503), POST /ask answered "
             f"{response.status_code} {body[:200]}, but it should answer 502 Bad Gateway: the "
             "problem is the server behind yours. Catch assistant.AssistantError and raise "
             "HTTPException(status_code=502, detail=SAFE_ERROR).", see=ERRORS)
    if PROVIDER_MESSAGE in body or "overloaded" in body or LLM_KEY in body:
        fail(f"POST /ask answered 502, but with the model API's own message: {body[:200]}. That "
             "message is about your account at the provider, and can hold ids and names your "
             "clients shouldn't see. Send detail=SAFE_ERROR, and print the real error on the "
             "server (stderr).", see=ERRORS)


def test_ask_is_def_not_async_def():
    """/ask is a plain def, so a slow model never freezes the server"""
    with server() as s:
        ready(s)
        endpoint = need_route(s.loaded, "/ask", "POST", "ask", "Task 2", TASK2)
        took = health_time_during(s, ask, s, SLOW)
    if took > 1.0:
        why = (" Your ask is an `async def`: FastAPI runs it on the event loop, the one thread that "
               "answers every request, and assistant.answer() blocks that thread while it waits "
               "for the model. Make it a plain `def`: FastAPI runs those in a pool of threads."
               if inspect.iscoroutinefunction(endpoint) else "")
        fail(f"While POST /ask waited 2 seconds for a slow model, GET /health took {took:.1f} s "
             f"to answer, when it should take a few milliseconds: your server froze.{why}",
             see=SYNC)


def test_one_json_log_line_per_request():
    """each request prints one line of JSON: method, path, status, ms and a request id"""
    with server() as s:
        ready(s)
        s.loaded.out.truncate(0)
        s.loaded.out.seek(0)
        send(s, "GET /health", "GET", "/health", TASK2)
        ask(s, UNDO)
        ask(s, "")
        lines = s.log_lines()
        printed = s.printed
    if not lines:
        shown = printed.strip()[:200]
        fail("Your app printed no line of JSON for its requests" + (f" (it printed {shown!r})"
             if shown else "") + ". The middleware in Task 2 prints one per request, with "
             "print(json.dumps({...}), flush=True).", see=LOGGING)
    if len(lines) != 3:
        fail(f"Three requests printed {len(lines)} lines of JSON: {lines[:4]}. There should be "
             "exactly one per request, printed by the middleware after call_next().", see=LOGGING)
    for line in lines:
        if set(line) != LOG_KEYS:
            fail(f"A log line has the keys {sorted(line)}, but it should have exactly "
                 f"{sorted(LOG_KEYS)}: {line}", see=LOGGING)
    got = [(line["method"], line["path"], line["status"]) for line in lines]
    want = [("GET", "/health", 200), ("POST", "/ask", 200), ("POST", "/ask", 422)]
    if got != want:
        fail(f"The log lines say {got}, but the requests were {want}. Log request.method, "
             "request.url.path and response.status_code.", see=LOGGING)
    if not all(isinstance(line["ms"], (int, float)) and line["ms"] >= 0 for line in lines):
        fail(f"\"ms\" should be a number of milliseconds, like 12.3, but the lines say "
             f"{[line['ms'] for line in lines]}.", see=LOGGING)
    ids = [line["request_id"] for line in lines]
    if not all(isinstance(i, str) and i for i in ids) or len(set(ids)) != 3:
        fail(f"Each request should get its own request id (uuid.uuid4().hex), but the lines say "
             f"{ids}.", see=LOGGING)
    if LLM_KEY in printed:
        fail("Your app printed the model API's key. Keys never go in logs: log only the five "
             "things in Task 2.", see=LOGGING)
