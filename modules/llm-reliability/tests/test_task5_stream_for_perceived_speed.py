"""Stream for perceived speed"""

from _checks import (
    DOWN, MODEL, STREAMING, TASK5, UNDO, Run, call_learner, explain_crash, get_function,
    messages_for, model, rule_text, run_with, solution, status_of,
)

from course.testing import fail


def test_streams_the_answer():
    """stream_chat() asks for a stream with usage, and reads it piece by piece"""
    s = solution()
    func = get_function(s, "stream_chat")
    pieces = []
    with model() as (llm, client):
        messages = messages_for(client, llm, UNDO)
        run = run_with(llm, "stream_chat(client, \"course-model\", messages, on_text=...)", func,
                       client, MODEL, messages, on_text=pieces.append)
    if not run.chats:
        fail("stream_chat() didn't call the model: POST /chat/completions with client.stream(...).",
             see=TASK5)
    body = run.chats[-1]["body"]
    if body.get("stream") is not True:
        fail("stream_chat() didn't ask for a stream: send \"stream\": True in the body.",
             see=STREAMING)
    if (body.get("stream_options") or {}).get("include_usage") is not True:
        fail("stream_chat() didn't ask for the usage: send "
             "\"stream_options\": {\"include_usage\": True}, so the last chunk says how many "
             "tokens the answer cost.", see=STREAMING)
    if body.get("messages") != messages or body.get("model") != MODEL:
        fail("stream_chat() should send the model and the messages it was given, unchanged.",
             see=TASK5)
    got = run.value
    want = rule_text("stream-undo")
    if not isinstance(got, dict):
        fail(f"stream_chat() gave back {str(got)[:150]!r}: give back a dictionary with \"text\", "
             "\"ttft\", \"seconds\" and \"usage\".", see=TASK5)
    for key in ("text", "ttft", "seconds", "usage"):
        if key not in got:
            fail(f"stream_chat()'s dictionary has no {key!r}: give back \"text\", \"ttft\", "
                 "\"seconds\" and \"usage\".", see=TASK5)
    if got["text"] != want:
        fail(f"stream_chat() gave back the text {str(got['text'])[:120]!r}, but the model sent "
             f"{want[:60]!r}... Join every chunk's choices[0][\"delta\"][\"content\"] (leave out "
             "deltas with no content, and stop at data: [DONE]).", see=STREAMING)
    if "".join(pieces) != want or len(pieces) < 10:
        fail(f"on_text was called {len(pieces)} time(s). Call on_text(piece) for each piece of "
             "text as it arrives, so the words appear one by one.", see=STREAMING)
    usage = got["usage"]
    if not isinstance(usage, dict) or usage.get("completion_tokens") != 62:
        fail(f"stream_chat() gave back the usage {usage!r}. With include_usage, the last chunk "
             "before [DONE] has \"choices\": [] and the \"usage\": keep it.", see=STREAMING)
    ttft, seconds = got["ttft"], got["seconds"]
    if not all(isinstance(x, (int, float)) for x in (ttft, seconds)):
        fail(f"ttft is {ttft!r} and seconds {seconds!r}: both should be numbers of seconds.",
             see=STREAMING)
    if seconds < 0.8:
        fail(f"stream_chat() says the answer took {seconds:.2f} s, but the fake took over a second "
             "to send it. Measure from before the request to after the last chunk: "
             "clock() - started.", see=STREAMING)
    if ttft > seconds - 0.3:
        fail(f"stream_chat() saw the first piece of text after {ttft:.2f} s and the end after "
             f"{seconds:.2f} s, but the fake sends the first piece after about 0.3 s and the rest "
             "over the next second. Read the stream as it comes (client.stream(...) and "
             "response.iter_lines()), and take the time when the first piece of text arrives: "
             "reading the whole response first (client.post) loses the head start.",
             see=STREAMING)
    if ttft < 0.2:
        fail(f"stream_chat() says the first piece of text came after {ttft:.2f} s, before the fake "
             "sent any. Take the time when a chunk with text arrives, not when the first chunk "
             "does (the first has only the role, and empty text).", see=STREAMING)


def test_an_error_status_is_raised():
    """stream_chat() raises AssistantError when the model answers with an error"""
    s = solution()
    func = get_function(s, "stream_chat")
    with model() as (llm, client):
        run = run_with(llm, f"stream_chat(client, \"{DOWN}\", ...)", func, client, DOWN,
                       [{"role": "user", "content": "Hi"}], explain=False)
    if run.error is None:
        fail(f"stream_chat() gave back {str(run.value)[:120]!r} when the model answered 503. An "
             "error is never streamed: check response.is_error first, call response.read(), and "
             "raise AssistantError(response.status_code, ...).", see=TASK5)
    if type(run.error).__name__ != "AssistantError" or status_of(run.error) != 503:
        if "ResponseNotRead" in type(run.error).__name__:
            fail("stream_chat() read the error's text before reading the response. In a stream, "
                 "call response.read() first, then the error message is there.", see=TASK5)
        fail(f"stream_chat() raised {type(run.error).__name__}: {str(run.error)[:150]} for a 503. "
             "Raise AssistantError(response.status_code, message).", see=TASK5)


def _transport(lines):
    import httpx

    def handler(request):
        return httpx.Response(200, headers={"content-type": "text/event-stream"},
                              content="".join(lines).encode())
    return httpx.Client(base_url="http://model.test/v1", transport=httpx.MockTransport(handler))


CHUNK = ('data: {"choices": [{"index": 0, "delta": {"content": "%s"}, "finish_reason": null}]}'
         "\n\n")


def _dropped(halfway):
    """A client whose connection drops: before any answer, or after the first piece of text."""
    import httpx

    def pieces():
        yield (CHUNK % "Run git ").encode()
        raise httpx.ReadError("connection reset by peer")

    def handler(request):
        if not halfway:
            raise httpx.ConnectError("connection refused", request=request)
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=pieces())
    return httpx.Client(base_url="http://model.test/v1", transport=httpx.MockTransport(handler))


def test_a_dropped_connection_is_an_error():
    """stream_chat() raises AssistantError(None, ...) when the connection drops"""
    s = solution()
    func = get_function(s, "stream_chat")
    for when, halfway, raised in (("before any answer", False, "httpx.ConnectError"),
                                  ("halfway through the answer", True, "httpx.ReadError")):
        with _dropped(halfway) as client:
            run = call_learner(Run(what=f"stream_chat() when the connection dropped {when}"), func,
                               client, MODEL, [{"role": "user", "content": "Hi"}])
        if run.error is None:
            fail(f"stream_chat() gave back {str(run.value)[:120]!r} when the connection dropped "
                 f"{when}. That's no answer, or half of one: raise AssistantError(None, ...).",
                 see=STREAMING)
        if type(run.error).__name__ != "AssistantError" or status_of(run.error) is not None:
            fail(f"stream_chat() raised {type(run.error).__name__}: {str(run.error)[:120]} when the "
                 f"connection dropped {when}. httpx raises a TransportError (here {raised}) from "
                 "client.stream(...) or from response.iter_lines(). Put the whole `with "
                 "client.stream(...)` block in a `try:`, and turn `except httpx.TransportError` "
                 "into AssistantError(None, ...), as chat_with_retries() does.", see=STREAMING)


def test_a_cut_off_stream_is_an_error():
    """stream_chat() raises AssistantError when the stream stops before [DONE]"""
    s = solution()
    func = get_function(s, "stream_chat")
    with _transport([CHUNK % "Run git ", CHUNK % "reset"]) as client:
        run = call_learner(Run(what="stream_chat() of a stream that stops before [DONE]"), func,
                           client, MODEL, [{"role": "user", "content": "Hi"}])
    if run.error is None:
        fail(f"stream_chat() gave back {str(run.value)[:120]!r} for a stream that stopped before "
             "data: [DONE]. Without [DONE], the answer may be cut off: raise "
             "AssistantError(None, \"...\") rather than give back half an answer.", see=STREAMING)
    if type(run.error).__name__ != "AssistantError":
        explain_crash(run)
    with _transport(["data:" + (CHUNK % "Hello")[5:].lstrip(), ": a comment\n\n",
                     "data: [DONE]\n\n"]) as client:
        run = call_learner(Run(what="stream_chat() of a stream with no space after data:"), func,
                           client, MODEL, [{"role": "user", "content": "Hi"}])
    if run.error is not None:
        explain_crash(run)
    if not isinstance(run.value, dict) or run.value.get("text") != "Hello":
        fail("stream_chat() should read `data:{...}` with no space after the colon too, and pass over "
             "lines that don't start with data: (a comment starts with a colon): "
             "line[len(\"data:\"):].strip().", see=STREAMING)
