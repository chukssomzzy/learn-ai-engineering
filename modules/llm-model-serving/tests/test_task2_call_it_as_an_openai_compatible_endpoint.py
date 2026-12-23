"""Call it as an OpenAI-compatible endpoint"""

from _checks import (
    FAKE_MODEL, GGUF, MODEL, PREFILL, SLOTS, TASK2, Run, call_learner, close, closed_root,
    explain_crash, get_function, model, number, other_program, run_local, run_with, solution,
)

from course.testing import fail

QUESTION = "What is a Git branch?"


def test_server_root():
    """server_root() takes the /v1 (and any trailing /) off a base URL"""
    s = solution()
    server_root = get_function(s, "server_root")
    for given, want in (("http://127.0.0.1:8100/v1", "http://127.0.0.1:8100"),
                        ("http://localhost:8081/v1/", "http://localhost:8081"),
                        ("http://127.0.0.1:52011/v1", "http://127.0.0.1:52011")):
        got = run_local(f"server_root({given!r})", server_root, given).value
        if got != want:
            hint = (" .strip(\"/v1\") takes off any of the characters /, v and 1 from both ends, "
                    "port numbers included: use .rstrip(\"/\"), then .removesuffix(\"/v1\")."
                    if isinstance(got, str) and want.startswith(got) else "")
            fail(f"server_root({given!r}) gave back {got!r}, but it should be {want!r}: take any "
                 f"trailing / off first, then a trailing /v1.{hint}", see=TASK2)


def test_waits_while_the_model_loads():
    """wait_until_ready() asks /health again while it says 503 (loading), until it says ok"""
    s = solution()
    wait = get_function(s, "wait_until_ready")
    with model() as (llm, client, _):
        run = run_with(llm, "wait_until_ready(root, timeout=30, interval=0.05)", wait, llm.url,
                       timeout=30, interval=0.05, explain=False)
        health = [r for r in run.requests if r["path"].rstrip("/").endswith("health")]
        if not health:
            if run.error is not None:
                explain_crash(run)
            fail("wait_until_ready() never asked the server's /health. Send GET to root + "
                 "\"/health\" (root is the server's root, with no /v1).", see=TASK2)
        if run.error is not None:
            if "503" in str(run.error):
                fail(f"wait_until_ready() gave up when /health answered 503: {run.error}. A 503 "
                     "means the server is still loading the model: wait `interval` seconds and "
                     "ask again, until it answers 200.", see=TASK2)
            explain_crash(run)
        if len(health) < 3:
            fail(f"wait_until_ready() asked /health {len(health)} time(s) and stopped, but this "
                 "server said 503 (\"Loading model\") the first two times. Keep asking until it "
                 "answers 200 with {\"status\": \"ok\"}: the status code alone tells you.",
                 see=TASK2)
        if not number(run.value) or run.value < 0:
            fail(f"wait_until_ready() gave back {run.value!r}, but it should give back the seconds "
                 "it waited, a number: round(time.perf_counter() - started, 1).", see=TASK2)
        if run.value > run.seconds + 0.5:
            fail(f"wait_until_ready() says it waited {run.value} seconds, but it returned after "
                 f"{run.seconds:.1f}. Give back time.perf_counter() - started, with started taken "
                 "when it began.", see=TASK2)


def test_gives_up_kindly():
    """wait_until_ready() waits for a server that isn't up yet, and gives up after timeout"""
    s = solution()
    wait = get_function(s, "wait_until_ready")
    run = call_learner(Run(what="wait_until_ready(root, timeout=1, interval=0.1), with nothing "
                       "listening at root"), wait, closed_root(), timeout=1, interval=0.1,
                       limit=30)
    error = run.error
    if error is None:
        fail(f"wait_until_ready() gave back {run.value!r} when nothing was listening. After "
             "`timeout` seconds with no answer, raise ServeError(...) saying the server wasn't "
             "ready.", see=TASK2)
    if type(error).__name__ == "ConnectError":
        fail("wait_until_ready() crashed with ConnectError at once, but while the container "
             "starts nothing listens on the port yet. Catch httpx.TransportError around the "
             "request, wait `interval` seconds and ask again, until `timeout`.", see=TASK2)
    if type(error).__name__ != "ServeError":
        explain_crash(run)
    if run.seconds < 0.9:
        fail(f"wait_until_ready() raised ServeError after {run.seconds:.1f} seconds, but it "
             "should keep asking until `timeout` (1 second here) has passed: a server that's "
             "starting answers nothing for a while.", see=TASK2)


def test_another_program_on_the_port_is_not_ready():
    """wait_until_ready() doesn't take any 200 for llama.cpp: it wants {"status": "ok"}"""
    s = solution()
    wait = get_function(s, "wait_until_ready")
    with other_program() as root:
        run = call_learner(Run(what="wait_until_ready(root, timeout=2, interval=0.1), with a web "
                               "page answering at root"), wait, root, timeout=2, interval=0.1,
                           limit=30)
    if run.error is None:
        fail("wait_until_ready() said ready when another program answered /health with 200 and "
             "a web page. Any server answers 200; llama.cpp's says {\"status\": \"ok\"}. Read "
             "response.json() (catching ValueError, which a web page raises) and raise "
             "ServeError if it isn't that.", see=TASK2)
    if isinstance(run.error, ValueError) and type(run.error).__name__ != "ServeError":
        fail(f"wait_until_ready() crashed with {type(run.error).__name__} when another program "
             "answered /health with a web page. Catch ValueError around response.json(), and "
             "raise ServeError saying something else answers there.", see=TASK2)
    if type(run.error).__name__ != "ServeError":
        explain_crash(run)


def test_server_info():
    """server_info() reads /props: the model, its file, the slots and each slot's context"""
    s = solution()
    info = get_function(s, "server_info")
    with model() as (llm, client, _):
        run = run_with(llm, "server_info(root)", info, llm.url)
    want = {"model": FAKE_MODEL, "model_path": f"/models/{GGUF}", "slots": SLOTS,
            "context_per_slot": 2048}
    got = run.value
    if not isinstance(got, dict):
        fail(f"server_info() gave back {got!r}, but it should give back a dictionary: {want}.",
             see=TASK2)
    if "/props" not in run.paths():
        fail("server_info() didn't ask GET root + \"/props\".", see=TASK2)
    for key, value in want.items():
        if got.get(key) != value:
            hint = {"model": " (props[\"model_alias\"]: the name the server answers as)",
                    "model_path": " (props[\"model_path\"])", "slots": " (props[\"total_slots\"])",
                    "context_per_slot": " (props[\"default_generation_settings\"][\"n_ctx\"]: "
                    "the context is split across the slots, so it's 8192 / 4)"}[key]
            fail(f"server_info() gave back {key!r}: {got.get(key)!r}, but this server's is "
                 f"{value!r}{hint}.", see=TASK2)


def test_complete_sends_a_chat_and_reads_the_timings():
    """complete() sends one chat request and reads the reply, its tokens and its timings"""
    s = solution()
    complete = get_function(s, "complete")
    with model() as (llm, client, transport):
        run = run_with(llm, f"complete(client, \"{MODEL}\", \"{QUESTION}\")", complete, client,
                       MODEL, QUESTION, explain=False)
        if not run.chats:
            if run.error is not None:
                explain_crash(run)
            fail("complete() sent no request to /chat/completions. Use the client you're given: "
                 "client.post(\"/chat/completions\", json=body).", see=TASK2)
        if transport.sent == 0:
            fail("complete() didn't use the client it was given. Send the request with "
                 "client.post(\"/chat/completions\", json=body): the client knows the address, "
                 "the key and the timeout.", see=TASK2)
        if run.error is not None:
            explain_crash(run)
        body = run.chats[-1]["body"] or {}
        if body.get("model") != MODEL:
            fail(f"complete() asked for the model {body.get('model')!r}, but it should send the "
                 f"model it was given, {MODEL!r}.", see=TASK2)
        messages = body.get("messages") or []
        if [m.get("role") for m in messages] != ["user"] or messages[0].get("content") != QUESTION:
            fail("complete() should send one user message whose content is the prompt: "
                 "[{\"role\": \"user\", \"content\": prompt}].", see=TASK2)
        if body.get("max_tokens") != s.MAX_TOKENS:
            fail(f"complete() sent max_tokens {body.get('max_tokens')!r}, but it should send its "
                 f"max_tokens argument (MAX_TOKENS, {s.MAX_TOKENS}, unless it's given another).",
                 see=TASK2)
        if body.get("temperature") != 0:
            fail("complete() should send \"temperature\": 0, so the same prompt gets the same "
                 "reply and two runs compare fairly.", see=TASK2)
        extra = [k for k in s.BENCH_OPTIONS if k in body]
        if extra:
            fail(f"complete() sent {', '.join(extra)} when it wasn't given them. They're "
                 "llama.cpp's own fields, for the benchmark only: add **options to the body, "
                 "so only the requests that pass BENCH_OPTIONS send them.", see=TASK2)
        reply = transport.replies[-1]
        got = run.value
        if not isinstance(got, dict):
            fail(f"complete() gave back {str(got)[:200]!r}, but it should give back a dictionary "
                 "with \"text\", \"prompt_tokens\", \"completion_tokens\", \"seconds\", "
                 "\"prefill_per_second\" and \"decode_per_second\".", see=TASK2)
        want_text = reply["choices"][0]["message"]["content"]
        if got.get("text") != want_text:
            fail(f"complete() gave back \"text\": {str(got.get('text'))[:120]!r}, but the reply's "
                 "text is reply[\"choices\"][0][\"message\"][\"content\"].", see=TASK2)
        for key, where in (("prompt_tokens", "prompt_tokens"),
                           ("completion_tokens", "completion_tokens")):
            if got.get(key) != reply["usage"][where]:
                fail(f"complete() gave back \"{key}\": {got.get(key)!r}, but the reply's "
                     f"reply[\"usage\"][\"{where}\"] is {reply['usage'][where]}.", see=TASK2)
        seconds = got.get("seconds")
        if not number(seconds) or seconds <= 0 or seconds > run.seconds + 0.05:
            fail(f"complete() gave back \"seconds\": {seconds!r}. Time the request yourself: "
                 "started = time.perf_counter() before client.post(...), and "
                 "time.perf_counter() - started after it.", see=TASK2)

        run = run_with(llm, "complete(client, model, BENCH_PROMPT, max_tokens=7, "
                       "**BENCH_OPTIONS)", complete, client, MODEL, s.BENCH_PROMPT,
                       max_tokens=7, **s.BENCH_OPTIONS)
        body = run.chats[-1]["body"] or {}
        if body.get("max_tokens") != 7:
            fail(f"complete(..., max_tokens=7) sent max_tokens {body.get('max_tokens')!r}. Send "
                 "the max_tokens argument, not MAX_TOKENS.", see=TASK2)
        missing = [k for k, v in s.BENCH_OPTIONS.items() if body.get(k) != v]
        if missing:
            fail(f"complete(..., **BENCH_OPTIONS) didn't send {', '.join(missing)}. Add the "
                 "options to the body: {\"model\": model, ..., **options}.", see=TASK2)
        reply, got = transport.replies[-1], run.value
        timings = reply["timings"]
        for key, where in (("prefill_per_second", "prompt_per_second"),
                           ("decode_per_second", "predicted_per_second")):
            value = got.get(key)
            if not close(value, timings[where], rel=0.02, abs_=0.1):
                swapped = (close(value, timings["predicted_per_second" if key.startswith("pre")
                                                 else "prompt_per_second"], rel=0.02, abs_=0.1))
                worked_out = (number(value) and number(got.get("seconds")) and close(
                    value, got.get("completion_tokens", 0) / max(got["seconds"], 1e-9), rel=0.05))
                hint = (" You swapped the two: prefill is reading the prompt (prompt_per_second), "
                        "decode is writing the reply (predicted_per_second)." if swapped else
                        " That's the tokens over your own seconds, which include the prefill and "
                        "the trip: read llama.cpp's own number from the reply." if worked_out
                        else "")
                fail(f"complete() gave back \"{key}\": {value!r}, but the reply's "
                     f"reply[\"timings\"][\"{where}\"] is {timings[where]:.1f}.{hint}",
                     see=PREFILL)


def test_complete_explains_an_error():
    """complete() raises an error that says what the server answered, not a KeyError"""
    s = solution()
    complete = get_function(s, "complete")
    broken = {"server": "llama.cpp", "model": FAKE_MODEL, "rules": [
        {"name": "too-long", "reply": {"error": {
            "status": 400, "type": "exceed_context_size_error",
            "message": "request (2531 tokens) exceeds the available context size "
            "(2048 tokens), try increasing it"}}}]}
    with model(script_=broken) as (llm, client, _):
        run = run_with(llm, "complete(client, model, prompt) when the server answers 400",
                       complete, client, MODEL, QUESTION, explain=False)
    name = type(run.error).__name__ if run.error is not None else None
    if name is None:
        fail(f"complete() gave back {str(run.value)[:200]!r} when the server answered 400. Check "
             "response.is_error and raise ServeError(f\"the model server answered "
             "{response.status_code}: {response.text}\").", see=TASK2)
    if name not in ("ServeError", "HTTPStatusError"):
        fail(f"complete() crashed with {name} when the server answered 400, which hides what the "
             "server said. Check response.is_error first and raise ServeError(f\"the model "
             "server answered {response.status_code}: {response.text}\").", see=TASK2)
