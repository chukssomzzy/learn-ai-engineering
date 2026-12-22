"""Shared helpers for this module's task checks (not a test file itself).

The learner writes app.py, a FastAPI app around the given course assistant (assistant.py). The
checks load it and send it requests with FastAPI's TestClient, which calls the app directly, with
no port and no uvicorn. `with TestClient(app)` runs the app's lifespan, so the index is built the
way a server builds it, from the learner's own assistant.py. Every model call goes to the
course's fake model (src/course/fake_llm.py, with this module's fake_llm.json) on a free port: it
records every request, so the checks judge what the app SENT, and its embeddings are real.

The checks set every setting themselves (the fake's URL and key, the API keys, the limits), so
the learner's .env files never change a result. What the app prints (its request log) is
captured while it loads and runs.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import io
import json
import os
import re
import sys
import threading
import time
from dataclasses import dataclass, field

from course.testing import FriendlyFailure, fail, fake_llm, load_solution, module_dir, work_dir, work_root

try:
    import httpx
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
except ImportError:  # explained by server(), so every check says the same useful thing
    httpx = None

FILE = "app.py"
LLM_KEY = "course-test-key"  # the fake model's key: the app sends it, and must never show it
API_KEY = "course-api-key"  # a key the app accepts from its own clients (Task 4)
OTHER_KEY = "second-key"
MODEL = "course-model"

# Lesson anchors
HTTP = "lesson.md#http-again"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
FASTAPI = "lesson.md#fastapi-in-one-file"
UVICORN = "lesson.md#running-it-with-uvicorn"
MODELS = "lesson.md#request-and-response-models"
LIFESPAN = "lesson.md#doing-slow-work-once-lifespan"
SYNC = "lesson.md#def-or-async-def"
ERRORS = "lesson.md#status-codes-for-errors"
LOGGING = "lesson.md#logging-to-stdout"
CONFIG = "lesson.md#configuration-from-the-environment"
SSE = "lesson.md#streaming-with-server-sent-events"
ASYNC_GEN = "lesson.md#async-generators"
DISCONNECT = "lesson.md#when-the-client-goes-away"
KEYS = "lesson.md#api-keys"
LIMITS = "lesson.md#rate-limits-and-quotas"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-a-health-endpoint"
TASK2 = "lesson.md#task-2-an-ask-endpoint"
TASK3 = "lesson.md#task-3-stream-answers"
TASK4 = "lesson.md#task-4-require-an-api-key"
TASK5 = "lesson.md#task-5-run-it-on-a-real-model"
TASK6 = "lesson.md#task-6-a-per-key-rate-limit-and-token-quota"

# The questions, and what the fake model answers (modules/llm-api/fake_llm.json).
UNDO = "How do I undo my last commit?"
UNDO_ANSWER = ("Run `git reset --soft HEAD~1`: it undoes your last commit and keeps its changes "
               "staged [git-undo#8]. If you've already pushed it, use `git revert <hash>` instead, "
               "which adds a new commit that reverses it [git-undo#8, git-undo#9].")
UNDO_CITATIONS = ["git-undo#8", "git-undo#9"]
UNDO_TOKENS = 1242  # 1180 prompt + 62 completion, in the fake's usage
KEYERROR = "What does a KeyError mean?"
SLOW = "How do I resolve a merge conflict?"  # 2 seconds before the whole answer comes
FAILS = "How do I catch an exception?"  # the fake always answers it with a 503
PROVIDER_MESSAGE = "req_7f3a9c"  # in that 503's message: a client must never see it
OFF_TOPIC = "What's a good recipe for pasta?"  # scores under 0.70: no model call
NO_ANSWER = "I don't know: nothing in the lessons matches that question."

LOG_KEYS = {"method", "path", "status", "ms", "request_id"}

# Which task each part of app.py belongs to, for "not written yet" messages.
OWNER = {"health": ("Task 1", TASK1), "ask": ("Task 2", TASK2), "Question": ("Task 2", TASK2),
         "Answer": ("Task 2", TASK2), "log_requests": ("Task 2", TASK2),
         "stream_answer": ("Task 3", TASK3), "ask_stream": ("Task 3", TASK3),
         "require_key": ("Task 4", TASK4), "limit": ("Task 6", TASK6), "spend": ("Task 6", TASK6)}
GIVEN = ("assistant", "retrieve", "lifespan", "SAFE_ERROR")


# ---------------------------------------------------------------------------------------------
# Loading app.py


def script(**changes):
    """This module's fake_llm.json as a dict, with some rules' replies changed, or rules added
    first ("first": [rules])."""
    data = json.loads((module_dir() / "fake_llm.json").read_text())
    for rule in data["rules"]:
        if rule["name"] in changes:
            rule["reply"] = {**rule["reply"], **changes[rule["name"]]}
    data["rules"] = list(changes.get("first", [])) + data["rules"]
    return data


@contextlib.contextmanager
def settings(**values):
    """The environment for one check: every setting the app reads, then put back as it was
    (load_dotenv() in the app adds settings of its own, from the learner's .env files)."""
    saved = dict(os.environ)
    defaults = {"LLM_API_KEY": LLM_KEY, "LLM_MODEL": MODEL, "LLM_EMBED_MODEL": "course-embed",
                "LLM_EMBED_DIMENSIONS": "", "ASSISTANT_MIN_SCORE": "0.70",
                "ASSISTANT_CORPUS": str(work_root() / "data" / "course-lessons.jsonl"),
                "ASSISTANT_API_KEYS": f"{API_KEY}, {OTHER_KEY}",
                "ASSISTANT_RATE_PER_MINUTE": "1000", "ASSISTANT_DAILY_TOKENS": "100000000"}
    try:
        os.environ.pop("APP_VERSION", None)
        for name, value in {**defaults, **values}.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        yield
    finally:
        os.environ.clear()
        os.environ.update(saved)


@dataclass
class Loaded:
    module: object
    app: object
    out: io.StringIO = field(default_factory=io.StringIO)
    err: io.StringIO = field(default_factory=io.StringIO)


def load(out=None, err=None) -> Loaded:
    """Load work/llm-api/app.py fresh, with its own assistant.py, and find its FastAPI app."""
    if httpx is None:
        fail("FastAPI or httpx isn't installed in the course's environment. In the terminal, in "
             "the course folder, run `uv sync`, then check again.", see=UVICORN)
    folder = str(work_dir())
    if folder not in sys.path:
        sys.path.insert(0, folder)
    sys.modules.pop("assistant", None)  # the learner's own assistant.py, loaded fresh
    if not (work_dir() / "assistant.py").is_file():
        fail("There's no work/llm-api/assistant.py: app.py needs it. Copy it back from "
             "modules/llm-api/starter/assistant.py (it's given code, the same for everyone).",
             see=PROJECT)
    out, err = out or io.StringIO(), err or io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        module = load_solution(FILE)
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your app.py has no {name}. It came with the starter file: keep it as it was.",
                 see=PROJECT)
    app = getattr(module, "app", None)
    if not isinstance(app, FastAPI):
        fail("I can't find `app = FastAPI(...)` in your app.py. Keep the line from the starter, "
             "at the very left edge: uvicorn and the checks look for a variable called app.",
             see=FASTAPI)
    return Loaded(module, app, out, err)


def source(loaded) -> str:
    try:
        return open(loaded.module.__file__).read()
    except (OSError, TypeError):
        return ""


def route(loaded, path, method):
    """The endpoint function for METHOD path, or None."""
    for r in loaded.app.routes:
        if getattr(r, "path", None) == path and method in (getattr(r, "methods", None) or ()):
            return r.endpoint
    return None


def need_route(loaded, path, method, name, task, see):
    endpoint = route(loaded, path, method)
    if endpoint is None:
        other = [m for r in loaded.app.routes if getattr(r, "path", None) == path
                 for m in sorted(getattr(r, "methods", None) or ())]
        if other:
            fail(f"Your app has {path}, but for {', '.join(other)}, not {method}. Write the decorator "
                 f"as @app.{method.lower()}(\"{path}\").", see=see)
        if re.search(rf"^[ \t]+(async )?def {name}\(", source(loaded), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                 f"code above it. Move the decorator and `def {name}(` to the very left edge.",
                 see=FUNCTIONS_SECTION)
        fail(f"Your app has no {method} {path} endpoint yet. {task} adds it: "
             f"@app.{method.lower()}(\"{path}\") on the line above `def {name}(`.", see=see)
    return endpoint


# ---------------------------------------------------------------------------------------------
# Running it: a fake model, the settings, the app, and a TestClient


@dataclass
class Server:
    loaded: Loaded
    client: object
    llm: object

    @property
    def app(self):
        return self.loaded.app

    @property
    def printed(self) -> str:
        return self.loaded.out.getvalue()

    def log_lines(self):
        """The JSON lines the app printed, parsed (other lines left out)."""
        lines = []
        for line in self.printed.splitlines():
            line = line.strip()
            if line.startswith("{"):
                try:
                    data = json.loads(line)
                except ValueError:
                    continue
                if isinstance(data, dict):
                    lines.append(data)
        return lines


def explain_startup(exc, out=""):
    message = f"{type(exc).__name__}: {str(exc)[:300]}"
    head = f"Your app crashed while it started (in lifespan), with {message}\n"
    if isinstance(exc, NotImplementedError):
        fail(head + "Replace the `raise NotImplementedError` line with your code.", see=PROJECT)
    if type(exc).__name__ == "AssistantError":
        fail(head + "That's the assistant saying no while it built the index. Is lifespan calling "
             "assistant.load_settings(), then assistant.connect(settings), then "
             "assistant.build_index(client, settings), in that order?", see=LIFESPAN)
    if isinstance(exc, (TypeError, AttributeError)):
        fail(head + "Compare your lifespan with the one in Task 2, line by line: "
             "assistant.connect(settings) and assistant.build_index(app.state.client, settings).",
             see=LIFESPAN)
    fail(head + "Start it yourself to see the whole error: with the fake model running, run "
         "`uv run uvicorn app:app --port 8000` in work/llm-api/, and read the traceback from the "
         "bottom up.", see=READING)


@contextlib.contextmanager
def server(fake=None, lifespan=True, **env):
    """The learner's app with a fresh fake model, as `with server() as s: s.client.post(...)`.
    lifespan=False leaves the lifespan out (Task 1 needs no model)."""
    model = fake_llm(fake, api_key=LLM_KEY) if lifespan else contextlib.nullcontext()
    with settings(**env), model as llm:
        os.environ["LLM_BASE_URL"] = llm.base_url if llm else "http://127.0.0.1:9/v1"
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            loaded = load(out, err)
            client = TestClient(loaded.app)
            if not lifespan:
                yield Server(loaded, client, llm)
                return
            try:
                client.__enter__()
            except FriendlyFailure:
                raise
            except Exception as exc:  # noqa: BLE001 - the learner's lifespan, explained
                explain_startup(exc, out.getvalue())
            try:
                yield Server(loaded, client, llm)
            finally:
                with contextlib.suppress(Exception):
                    client.__exit__(None, None, None)


def need_state(s, *names, task="Task 2", see=LIFESPAN):
    for name in names:
        if not hasattr(s.app.state, name):
            fail(f"After your lifespan ran, app.state has no {name}. {task}'s lifespan keeps it "
                 f"there, as `app.state.{name} = ...`, before the `yield`: the given retrieve() and "
                 "your endpoints read it from there.", see=see)


def send(s, what, method, path, see, **kwargs):
    """One request through the TestClient; a crash in the app becomes a friendly failure."""
    try:
        return s.client.request(method, path, **kwargs)
    except NotImplementedError as exc:
        where = raised_in(exc)
        task, anchor = OWNER.get(where, ("", PROJECT))
        fail(f"{what} ran {where}(), which isn't written yet. Replace its `raise "
             f"NotImplementedError` line with your code{' (' + task + ')' if task else ''}.",
             see=anchor)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained
        explain_crash(what, exc, see)


def raised_in(exc):
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def explain_crash(what, exc, see):
    message = str(exc)
    head = (f"{what}: your app crashed with {type(exc).__name__}: {message[:300]}\nA client would "
            "get a 500 Internal Server Error. ")
    if type(exc).__name__ == "AssistantError":
        fail(head + "That's the model API saying no, and your endpoint let it through. Catch it, "
             "`except assistant.AssistantError`, and raise HTTPException(status_code=502, "
             "detail=SAFE_ERROR) instead.", see=ERRORS)
    if type(exc).__name__ == "ResponseValidationError":
        none = " Some of them are None: does Answer allow None, `model: str | None` and " \
               "`usage: dict | None`? (\"I don't know\" asks no model, so it has neither.)" \
            if "'input': None" in message else ""
        fail(head + "What your endpoint gave back doesn't fit its response model, Answer: read "
             f"the fields named above.{none}", see=MODELS)
    if isinstance(exc, AttributeError) and "State" in message:
        fail(head + "Something your code reads from app.state was never put there: the lifespan "
             "sets app.state.settings, app.state.client and app.state.index (Task 2), and "
             "app.state.stream_client (Task 3), before its `yield`.", see=LIFESPAN)
    if isinstance(exc, KeyError):
        fail(head + "A dictionary doesn't have that key. assistant.answer() gives back a "
             "dictionary with \"answer\", \"citations\", \"model\" and \"usage\" (and more).",
             see=MODELS)
    if isinstance(exc, TypeError) and ("unexpected keyword" in message or "positional" in message):
        fail(head + "A function got the wrong arguments. Compare the call with the lesson's: "
             "assistant.answer(state.client, state.index, state.settings, body.question).",
             see=see)
    if isinstance(exc, TypeError) and "non-ASCII" in message:
        fail(head + "secrets.compare_digest() refuses text with letters outside ASCII, and a "
             "client can send any key it likes. Compare bytes: "
             "secrets.compare_digest(given.encode(), key.encode()).", see=KEYS)
    if isinstance(exc, NameError):
        fail(head + "Keep the import lines at the top of the file, as the starter has them.",
             see=PROJECT)
    fail(head + "Try the same request yourself (see Try your function), and read the traceback "
         "in the terminal where uvicorn runs, from the bottom up.", see=TRY)


def json_of(response, what, see):
    try:
        return response.json()
    except ValueError:
        fail(f"{what} answered {response.status_code} with {response.text[:200]!r}, which isn't "
             "JSON. Return a dictionary (or a model): FastAPI turns it into JSON.", see=see)


def headers(key=API_KEY):
    return {"Authorization": f"Bearer {key}"}


def ask(s, question, key=API_KEY, path="/ask", see=TASK2):
    what = f'POST {path} with {{"question": {question!r}}}'
    return send(s, what, "POST", path, see, json={"question": question},
                headers=headers(key) if key else {})


# ---------------------------------------------------------------------------------------------
# Streams


def parse_events(text):
    """[(event, data)] from a text/event-stream body; data parsed as JSON when it is."""
    events = []
    for block in re.split(r"\r?\n\r?\n", text):
        name, data = None, []
        for line in block.splitlines():
            if line.startswith(":"):
                continue
            if line.startswith("event:"):
                name = line[6:].strip()
            elif line.startswith("data:"):
                data.append(line[5:].removeprefix(" "))
        if name is None and not data:
            continue
        raw = "\n".join(data)
        try:
            value = json.loads(raw)
        except ValueError:
            value = raw
        events.append((name, value))
    return events


def stream(s, question, key=API_KEY, see=TASK3):
    """POST /ask/stream through the TestClient: (response, [(event, data)])."""
    what = f'POST /ask/stream with {{"question": {question!r}}}'
    response = send(s, what, "POST", "/ask/stream", see, json={"question": question},
                    headers=headers(key) if key else {})
    return response, parse_events(response.text)


def event_as_pair(event):
    """(name, data) from what stream_answer() yields: a ServerSentEvent, or something else."""
    name = getattr(event, "event", None)
    data = getattr(event, "data", event)
    if hasattr(data, "model_dump"):
        data = data.model_dump()
    return name, data


class Recorder:
    """What the instrumented model client saw: requests, chunks read, streams closed."""

    def __init__(self, fail_after=None):
        self.requests, self.chunks, self.closed, self.fail_after = [], 0, 0, fail_after


if httpx is not None:
    class _CountingStream(httpx.AsyncByteStream):
        def __init__(self, inner, recorder):
            self.inner, self.recorder = inner, recorder

        async def __aiter__(self):
            n = 0
            async for chunk in self.inner:
                n += 1
                if self.recorder.fail_after is not None and n > self.recorder.fail_after:
                    raise httpx.ReadError("The connection to the model API broke.")
                self.recorder.chunks += 1
                yield chunk

        async def aclose(self):
            self.recorder.closed += 1
            await self.inner.aclose()

    class _RecordingTransport(httpx.AsyncBaseTransport):
        def __init__(self, recorder):
            self.inner, self.recorder = httpx.AsyncHTTPTransport(), recorder

        async def handle_async_request(self, request):
            try:
                self.recorder.requests.append(json.loads(request.content or b"null"))
            except ValueError:
                self.recorder.requests.append(None)
            response = await self.inner.handle_async_request(request)
            return httpx.Response(response.status_code, headers=response.headers,
                                  stream=_CountingStream(response.stream, self.recorder),
                                  extensions=response.extensions)

        async def aclose(self):
            await self.inner.aclose()


def instrument(s, fail_after=None) -> Recorder:
    """Swap app.state.stream_client for a client to the same fake that records what it does."""
    need_state(s, "stream_client", task="Task 3", see=TASK3)
    old = s.app.state.stream_client
    if not isinstance(old, httpx.AsyncClient):
        fail(f"app.state.stream_client is {type(old).__name__}, but it should be an "
             "httpx.AsyncClient: the stream reads the model's answer with `async for`.", see=ASYNC_GEN)
    recorder = Recorder(fail_after)
    s.app.state.stream_client = httpx.AsyncClient(
        base_url=s.llm.base_url, timeout=30, headers={"Authorization": f"Bearer {LLM_KEY}"},
        transport=_RecordingTransport(recorder))
    with contextlib.suppress(Exception):
        s.client.portal.call(old.aclose)
    return recorder


class StandIn:
    """A stand-in for the Request that stream_answer() gets: its app is the real one, and it
    says the client has gone after `after` calls to is_disconnected()."""

    def __init__(self, app, after=None):
        self.app, self.after, self.calls = app, after, 0
        self.chunks_at = []  # for each event: how many chunks of the model's reply were read by then

    async def is_disconnected(self):
        self.calls += 1
        return self.after is not None and self.calls > self.after


def drive(s, question, after=None, limit=30.0, recorder=None):
    """Run the learner's stream_answer(request, question) to the end, in the app's own event
    loop: ([(event, data)], the stand-in request). A crash is (events, request, error). With the
    recorder from instrument(), request.chunks_at says how much of the model's reply had been
    read when each event came out."""
    func = getattr(s.loaded.module, "stream_answer", None)
    if func is None or not callable(func):
        fail("I can't find a function called stream_answer in your app.py. Task 3 asks you to "
             "write `async def stream_answer(request, question):`, spelled exactly like that.",
             see=TASK3)
    if not inspect.isasyncgenfunction(func):
        if inspect.iscoroutinefunction(func):
            fail("stream_answer is an `async def`, but it has no `yield`: it should yield each "
                 "event as it has it (an async generator).", see=ASYNC_GEN)
        fail("stream_answer should be an async generator: `async def stream_answer(request, "
             "question):` with `yield` for each event.", see=ASYNC_GEN)
    request = StandIn(s.app, after)

    async def run():
        events = []
        try:
            async with asyncio.timeout(limit):
                async for event in func(request, question):
                    events.append(event_as_pair(event))
                    request.chunks_at.append(recorder.chunks if recorder else None)
        except TimeoutError:
            return events, TimeoutError(f"it was still going after {limit:.0f} seconds")
        except Exception as exc:  # noqa: BLE001 - the learner's error, explained by the caller
            return events, exc
        return events, None

    events, error = s.client.portal.call(run)
    return events, request, error


def tokens_text(events):
    return "".join(str(data.get("text", "")) for name, data in events
                   if name == "token" and isinstance(data, dict))


# ---------------------------------------------------------------------------------------------
# Is the server still answering while a slow call runs?


def health_time_during(s, slow, *args):
    """Start slow(*args) in a thread, then time GET /health while it runs (seconds)."""
    done = {}

    def run():
        try:
            done["result"] = slow(*args)
        except BaseException as exc:  # noqa: BLE001 - reported by the caller
            done["error"] = exc

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    time.sleep(0.4)
    started = time.perf_counter()
    s.client.get("/health")
    took = time.perf_counter() - started
    thread.join(timeout=30)
    if "error" in done and not isinstance(done["error"], FriendlyFailure):
        raise done["error"]
    return took
