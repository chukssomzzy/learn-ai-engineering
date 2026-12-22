"""Stream answers"""

from _checks import (
    ASYNC_GEN,
    DISCONNECT,
    ERRORS,
    FAILS,
    LLM_KEY,
    NO_ANSWER,
    OFF_TOPIC,
    PROVIDER_MESSAGE,
    SSE,
    SYNC,
    TASK3,
    UNDO,
    UNDO_ANSWER,
    UNDO_CITATIONS,
    UNDO_TOKENS,
    drive,
    health_time_during,
    instrument,
    need_route,
    need_state,
    script,
    server,
    stream,
    tokens_text,
)

from course.testing import fail


def ready(s):
    need_route(s.loaded, "/ask/stream", "POST", "ask_stream", "Task 3", TASK3)
    need_state(s, "stream_client", task="Task 3", see=TASK3)


def names(events):
    return [name for name, _ in events]


def explain(events, error, what):
    if error is not None:
        fail(f"{what}: stream_answer() crashed with {type(error).__name__}: {str(error)[:300]}, "
             f"after the events {names(events)[:8]}. Compare it with the lesson's, line by line.",
             see=TASK3)


def test_stream_sends_tokens_then_done():
    """POST /ask/stream sends the answer as token events, then a done event"""
    with server() as s:
        ready(s)
        recorder = instrument(s)
        response, events = stream(s, UNDO)
    kind = response.headers.get("content-type", "")
    if response.status_code != 200 or not kind.startswith("text/event-stream"):
        fail(f"POST /ask/stream answered {response.status_code} with the content type {kind!r}: "
             f"{response.text[:200]!r}. It should answer 200 with text/event-stream: "
             "`@app.post(\"/ask/stream\", response_class=EventSourceResponse)` on an endpoint "
             "that yields events.", see=SSE)
    if not recorder.requests:
        fail("POST /ask/stream never called the model through app.state.stream_client. Send the "
             "request with `async with state.stream_client.stream(\"POST\", \"/chat/completions\", "
             "json=body) as response:`.", see=ASYNC_GEN)
    body = recorder.requests[-1] or {}
    if body.get("stream") is not True:
        fail(f"POST /ask/stream asked the model without \"stream\": True in the body ({sorted(body)}),"
             " so the whole answer came back at once.", see=ASYNC_GEN)
    if not names(events) or set(names(events)) - {"token", "done"}:
        fail(f"POST /ask/stream sent the events {names(events)[:8]}, but it should send \"token\" "
             "events, then one \"done\": ServerSentEvent(event=\"token\", data={\"text\": piece}).",
             see=SSE)
    if names(events)[-1] != "done" or names(events).count("done") != 1:
        fail(f"POST /ask/stream sent the events {names(events)}, but it should end with exactly "
             "one \"done\" event, after the last token.", see=SSE)
    if names(events).count("token") < 2:
        fail("POST /ask/stream sent the whole answer in one token event. Send one for each piece "
             "of text the model streams, as it comes, so the client can show it straight away.",
             see=ASYNC_GEN)
    tokens = [data for name, data in events if name == "token"]
    if not all(isinstance(t, dict) and set(t) == {"text"} for t in tokens):
        fail(f"A token event's data should be {{\"text\": \"...\"}}, but one is {tokens[0]!r}.",
             see=SSE)
    if tokens_text(events) != UNDO_ANSWER:
        fail(f"The token events together say {tokens_text(events)[:120]!r}, but they should say "
             f"the model's answer, {UNDO_ANSWER[:60]!r}... Send each delta's \"content\", whole.",
             see=ASYNC_GEN)
    done = events[-1][1]
    if not isinstance(done, dict) or set(done) != {"citations", "usage"}:
        fail(f"The done event's data should be {{\"citations\": [...], \"usage\": {{...}}}}, but "
             f"it's {done!r}.", see=SSE)
    if done["citations"] != UNDO_CITATIONS:
        fail(f"The done event's citations are {done['citations']!r}, but they should be "
             f"{UNDO_CITATIONS}: assistant.cite(text, chunks), with the whole text.", see=TASK3)
    usage = done["usage"]
    if not isinstance(usage, dict) or usage.get("total_tokens") != UNDO_TOKENS:
        fail(f"The done event's usage is {usage!r}, but it should be the usage from the model's "
             "last chunk. A stream only sends usage when the body asks: add \"stream_options\": "
             "{\"include_usage\": True}, and keep the last usage you see.", see=ASYNC_GEN)


def test_stream_says_it_doesnt_know():
    """a question the lessons don't answer streams "I don't know", with no model call"""
    with server() as s:
        ready(s)
        recorder = instrument(s)
        _, events = stream(s, OFF_TOPIC)
    if recorder.requests:
        fail(f"For {OFF_TOPIC!r}, whose best chunk scores under min_score, POST /ask/stream still "
             "asked the model. Check chunks[0][\"score\"] first, and send NO_ANSWER without a "
             "model call, as assistant.answer() does.", see=TASK3)
    if tokens_text(events) != NO_ANSWER or names(events)[-1:] != ["done"]:
        fail(f"For {OFF_TOPIC!r}, POST /ask/stream sent {events[:4]}, but it should send one "
             f"token event with {NO_ANSWER!r}, then done with no citations.", see=TASK3)


def test_stream_errors_are_safe():
    """when the model fails, the stream sends an error event without the provider's message"""
    with server() as s:
        ready(s)
        instrument(s)
        response, events = stream(s, FAILS)
    if response.status_code != 200 or not events:
        fail(f"When the model API failed, POST /ask/stream answered {response.status_code} "
             f"{response.text[:200]!r}. A stream has already started (200) when the model fails, "
             "so it should send an \"error\" event: ServerSentEvent(event=\"error\", "
             "data={\"detail\": SAFE_ERROR}).", see=ERRORS)
    if names(events) != ["error"]:
        fail(f"When the model API answered 503, POST /ask/stream sent the events {names(events)}, "
             "but it should send one \"error\" event. Check `response.is_error` before reading "
             "the lines.", see=ERRORS)
    text = str(events)
    if PROVIDER_MESSAGE in text or "overloaded" in text or LLM_KEY in text:
        fail(f"The error event holds the model API's own message: {text[:200]}. Send "
             "{\"detail\": SAFE_ERROR}, and print the real error on the server.", see=ERRORS)


def test_a_broken_stream_ends_with_an_error_event():
    """when the model's stream breaks halfway, the stream ends with an error event"""
    with server() as s:
        ready(s)
        instrument(s, fail_after=4)
        events, _, error = drive(s, UNDO)
    if error is not None:
        fail(f"When the model's stream broke halfway (httpx.ReadError), stream_answer() crashed "
             f"with {type(error).__name__}: {str(error)[:200]}, after {len(events)} event(s). "
             "Catch httpx.HTTPError too, and yield an \"error\" event: the client is still "
             "waiting for the end of the stream.", see=ERRORS)
    if names(events) == ["error"]:
        fail("When the model's stream broke halfway, stream_answer() sent only an \"error\" "
             "event: none of the tokens that had already arrived. Was the whole reply read before "
             "the first token went out? Read it with `async with state.stream_client.stream("
             "\"POST\", \"/chat/completions\", json=body) as response:`, and yield each piece "
             "inside `async for line in response.aiter_lines():`, as it arrives.", see=ASYNC_GEN)
    if not events or events[-1][0] != "error" or "token" not in names(events):
        fail(f"When the model's stream broke halfway, stream_answer() sent {names(events)}, but it "
             "should send the tokens it had, then an \"error\" event.", see=ERRORS)


def test_each_piece_goes_out_as_it_arrives():
    """each token event goes out as soon as its piece arrives, not after the whole answer"""
    with server(fake=script(**{"undo-stream": {"chunk_delay": 0.01}})) as s:
        ready(s)
        recorder = instrument(s)
        events, request, error = drive(s, UNDO, recorder=recorder)
    explain(events, error, "Streaming the answer")
    first = next((i for i, (name, _) in enumerate(events) if name == "token"), None)
    if first is not None and recorder.chunks and request.chunks_at[first] >= recorder.chunks:
        fail("stream_answer() sent its first token only after the model's whole reply had been "
             "read, so the client waits as long as without streaming. Read the reply with "
             "`async with state.stream_client.stream(\"POST\", \"/chat/completions\", json=body) "
             "as response:`, and yield each piece inside `async for line in "
             "response.aiter_lines():`, as it arrives, not after the loop.", see=ASYNC_GEN)


def test_retrieval_errors_end_with_an_error_event():
    """when the question's embedding fails, the stream sends one safe error event"""
    with server() as s:
        ready(s)
        instrument(s)
        module = s.loaded.module
        given = module.retrieve

        def broken(question):
            raise module.assistant.AssistantError(503, f"The model is overloaded. ({PROVIDER_MESSAGE})")

        module.retrieve = broken
        try:
            events, _, error = drive(s, UNDO)
        finally:
            module.retrieve = given
    if error is not None:
        fail(f"When the question's embedding failed (retrieve() raised AssistantError), "
             f"stream_answer() crashed with {type(error).__name__}: {str(error)[:200]}. Catch it "
             "too: `except (assistant.AssistantError, httpx.HTTPError) as err:`, around the whole "
             "body, and yield an \"error\" event.", see=ASYNC_GEN)
    if names(events) != ["error"] or PROVIDER_MESSAGE in str(events):
        fail(f"When the question's embedding failed, stream_answer() sent {events[:4]}, but it "
             "should send one \"error\" event, with {\"detail\": SAFE_ERROR}.", see=ERRORS)


def test_stream_stops_when_the_client_goes_away():
    """when the client disconnects, the stream stops and closes the model's stream"""
    with server(fake=script(**{"undo-stream": {"chunk_delay": 0.01}})) as s:
        ready(s)
        recorder = instrument(s)
        events, request, error = drive(s, UNDO, after=3)
    explain(events, error, "With a client that went away after 3 events")
    count = names(events).count("token")
    if request.calls == 0:
        fail("stream_answer() never asked `await request.is_disconnected()`. Ask it in the loop, "
             "for each line, and `return` when it's True: a model that writes for a client "
             "who has gone still costs you its tokens.", see=DISCONNECT)
    full = len(UNDO_ANSWER.split())
    if count >= full - 2:
        fail(f"The client went away after {request.after} calls to request.is_disconnected(), but "
             f"stream_answer() still sent {count} token events, the whole answer. When "
             "is_disconnected() is True, `return`.", see=DISCONNECT)
    if not recorder.closed:
        fail("stream_answer() stopped, but it left the model's stream open, so the model keeps "
             "writing. Read it inside `async with state.stream_client.stream(...) as response:`: "
             "leaving the block closes it.", see=DISCONNECT)


def test_stream_never_blocks_the_server():
    """the stream runs retrieve() in a thread, so slow embeddings never freeze the server"""
    slow_embeddings = {"name": "slow-embeddings", "when": {"api": "embeddings"},
                       "reply": {"delay": 1.5}}
    with server(fake=script(first=[slow_embeddings])) as s:
        ready(s)
        instrument(s)
        took = health_time_during(s, stream, s, UNDO)
    if took > 1.0:
        fail(f"While POST /ask/stream waited 1.5 seconds for the question's embedding, GET /health "
             f"took {took:.1f} s: your server froze. stream_answer() is async, so it runs on the "
             "event loop: run the blocking retrieve() in a thread, with "
             "`chunks = await asyncio.to_thread(retrieve, question)`.", see=SYNC)
