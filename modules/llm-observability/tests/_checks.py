"""Shared helpers for this module's task checks (not a test file itself).

The learner traces the course assistant in work/llm-observability/observe.py, and edits their copy
of assistant.py beside it. Checks load both fresh, in this process, and run them against the
course's fake model server (this module's fake_llm.json, or a copy with delays or errors added),
started afresh for each check. Spans are caught with OpenTelemetry's InMemorySpanExporter on the
provider the learner's setup_tracing() gives back, so the global tracer provider is never set.
Task 3's spans really travel over HTTP, to a tiny OTLP receiver started here (the standard
library's HTTP server and opentelemetry-proto's classes), so no check ever needs Docker.
"""

from __future__ import annotations

import contextlib
import copy
import gzip
import json
import logging
import atexit
import os
import shutil
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from course.testing import FriendlyFailure, expect, fail, fake_llm, load_solution, module_dir, work_dir

KEY = "course-test-key"
MODEL = "course-model"
EMBED = "course-embed"
FILE = "observe.py"
SERVICE = "course-assistant"
UNDO = "How do I undo my last commit?"
PASTA = "What's a good recipe for pasta?"
STASH = "Where can I put my unfinished changes before switching branches?"
CHAT_SPAN = f"chat {MODEL}"
EMBED_SPAN = f"embeddings {EMBED}"
STEPS = (EMBED_SPAN, "retrieve", CHAT_SPAN)

# Lesson anchors
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
LEVELS = "lesson.md#logging-with-levels"
SPANS = "lesson.md#spans-and-traces"
PARTS = "lesson.md#opentelemetrys-parts"
GENAI = "lesson.md#the-genai-conventions"
ERRORS = "lesson.md#errors-on-a-span"
PRIVACY = "lesson.md#privacy"
PHOENIX = "lesson.md#phoenix-in-docker"
EXPORTERS = "lesson.md#sending-spans-processors-and-exporters"
FLUSH = "lesson.md#flush-before-you-exit"
COST = "lesson.md#tokens-and-cost"
OWN = "lesson.md#your-own-exporter"
PERCENTILES = "lesson.md#p50-and-p95"
EVAL = "lesson.md#from-a-bad-trace-to-an-eval-case"
REAL = "lesson.md#real-models"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-log-with-levels"
TASK2 = "lesson.md#task-2-trace-every-request"
TASK3 = "lesson.md#task-3-view-traces-in-phoenix"
TASK4 = "lesson.md#task-4-cost-and-tokens-per-step"
TASK5 = "lesson.md#task-5-find-the-slow-step"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-turn-a-bad-trace-into-an-eval-case"

GIVEN = ("HERE", "TRACES", "SERVICE", "K", "PRICES", "QUESTIONS", "LIVE_QUESTIONS", "log",
         "capture_content", "provider_name", "embed_question", "retrieve", "call_model",
         "read_traces", "show_summary", "report", "ask_patiently", "main", "JsonlExporter",
         "stop_on_sigterm")
PINNED = ("SERVICE", "QUESTIONS", "LIVE_QUESTIONS")

def cache_dir() -> str:
    """The checks' own embeddings cache, kept between check runs: the fake's vectors for a text
    never change, so the lessons are embedded once (about a minute), not on every check. Never
    your course folder's .cache/, so your own runs and the checks' never mix."""
    return str(Path(tempfile.gettempdir()) / "course-llm-observability-cache")


def corpus() -> str:
    return str(module_dir().parents[1] / "data" / "course-lessons.jsonl")


def starter_module():
    import ast
    tree = ast.parse((module_dir() / "starter" / FILE).read_text())
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in PINNED:  # literals, or slices of the ones above (LIVE_QUESTIONS)
                values[name] = eval(compile(ast.Expression(node.value), FILE, "eval"),  # noqa: S307
                                    {"__builtins__": {}}, dict(values))
    return values


def observe():
    """Load observe.py fresh, with your assistant.py fresh beside it (its `import assistant`)."""
    if not (work_dir() / "assistant.py").is_file():
        fail("I can't find work/llm-observability/assistant.py. It came with the starter: copy it "
             "back from modules/llm-observability/starter/assistant.py.", see=PROJECT)
    sys.modules.pop("assistant", None)
    if str(work_dir()) not in sys.path:
        sys.path.insert(0, str(work_dir()))
    module = load_solution(FILE)
    missing = [name for name in GIVEN if not hasattr(module, name)]
    if missing:
        fail(f"Your observe.py has no {', '.join(missing)}. It came with the starter file, "
             "ready-made: copy just that definition from modules/llm-observability/starter/"
             "observe.py into your observe.py, where it was, and keep your own code.", see=PROJECT)
    for name, value in starter_module().items():
        if getattr(module, name) != value:
            fail(f"Keep {name} in observe.py as the starter has it: the fake model's recorded "
                 f"replies, and the checks, expect it. Copy just the `{name} = ...` lines from "
                 "modules/llm-observability/starter/observe.py over yours.", see=PROJECT)
    if not hasattr(module, "assistant"):
        fail("Your observe.py no longer has `import assistant` at the top. Put it back: every "
             "step calls the given assistant.", see=PROJECT)
    return module


# ---------------------------------------------------------------------------------------------
# Calling the learner's code


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        source = (work_dir() / FILE).read_text()
        if f"\n    def {name}(" in source:
            fail(f"Your {FILE} has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your {FILE}. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def short(value) -> str:
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


def run(module, name, *args, task, see, **kwargs):
    """Call one of the learner's functions; "not written yet" and crashes become kind messages."""
    func = get_function(module, name)
    shown = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    try:
        return func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet. {task} asks you to replace its `raise "
             "NotImplementedError` line with your code. (If it is written, a function it calls "
             "isn't yet.)", see=see)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"{name}({shown}) crashed with {type(err).__name__}: {err}"[:900] + explain(err)
             + " Try it yourself (see Try your function) to see the whole traceback.", see=see)


def explain(err) -> str:
    text = str(err)
    if isinstance(err, AttributeError) and "NonRecordingSpan" in text:
        return (" A span that records nothing has no .attributes or .name: set attributes with "
                "span.set_attribute(), and read them back from the finished spans.")
    if isinstance(err, TypeError) and "Invalid type" in text:
        return " A span attribute must be a str, bool, int or float, or a list of one of those."
    if isinstance(err, AttributeError) and "'tuple' object" in text:
        return " assistant.search() gives back (score, chunk) pairs: `for score, chunk in ...`."
    if isinstance(err, KeyError):
        return " A dictionary didn't have that key."
    if "Unknown level" in text:
        return " LOG_LEVEL must be a level's name: DEBUG, INFO, WARNING or ERROR."
    return ""


# ---------------------------------------------------------------------------------------------
# The fake model, and the settings a check gives the learner's code


def script(chat_delay: float = 0, embed_delay: float = 0, chat_error: int | None = None) -> dict:
    """This module's fake_llm.json, with delays or a failing chat call added."""
    data = json.loads((module_dir() / "fake_llm.json").read_text())
    data = copy.deepcopy(data)
    if chat_delay:
        for rule in data["rules"]:
            rule["reply"]["delay"] = chat_delay
    if embed_delay:
        data["rules"].insert(0, {"name": "slow-embeddings", "when": {"api": "embeddings"},
                                 "reply": {"delay": embed_delay}})
    if chat_error:
        data["rules"].insert(0, {"name": "down", "when": {"api": "openai"},
                                 "reply": {"error": {"status": chat_error,
                                                     "message": "The model is overloaded."}}})
    return data


@contextlib.contextmanager
def fake(fake_script=None, *, capture: bool = True, **env):
    """The course's fake model, fresh, with every setting your code reads pointing at it. The
    settings are set before your code runs, so a .env file never replaces them. The environment
    is put back as it was afterwards."""
    saved = dict(os.environ)
    with fake_llm(fake_script, api_key=KEY) as llm:
        os.environ.update(dict(
            LLM_BASE_URL=llm.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL, LLM_EMBED_MODEL=EMBED,
            LLM_EMBED_DIMENSIONS="", ASSISTANT_MIN_SCORE="", ASSISTANT_CORPUS=corpus(),
            ASSISTANT_CACHE=cache_dir(), LOG_LEVEL="INFO", OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="",
            OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT="SPAN_ONLY" if capture else "")
            | env)
        try:
            yield llm
        finally:
            os.environ.clear()
            os.environ.update(saved)


def settings_and_index(module):
    """Your assistant's settings, a client, and the index (from the cache after the first time)."""
    a = module.assistant
    try:
        settings = a.load_settings()
        client = a.connect(settings)
        index = a.build_index(client, settings)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001
        fail(f"Your assistant.py couldn't build its index: {type(err).__name__}: {err}"[:700]
             + " Did an edit in Task 1 or Task 4 break it? Run "
             "`uv run python work/llm-observability/observe.py \"How do I undo my last commit?\"` "
             "to see the whole traceback.", see=READING)
    return settings, client, index


class Memory:
    """The spans one run made, caught with InMemorySpanExporter, as simple dictionaries."""

    def __init__(self, spans):
        self.raw = spans
        self.spans = [{"name": s.name, "span_id": s.context.span_id, "trace_id": s.context.trace_id,
                       "parent_id": s.parent.span_id if s.parent else None, "kind": s.kind.name,
                       "status": s.status.status_code.name, "attributes": dict(s.attributes or {}),
                       "events": [e.name for e in s.events], "start": s.start_time,
                       "ms": (s.end_time - s.start_time) / 1e6, "resource": dict(s.resource.attributes)}
                      for s in spans]

    def named(self, name):
        return [s for s in self.spans if s["name"] == name]

    def roots(self):
        return [s for s in self.spans if s["parent_id"] is None]

    def children(self, span):
        return sorted((s for s in self.spans if s["parent_id"] == span["span_id"]),
                      key=lambda s: s["start"])


def scratch(prefix):
    """A new temporary folder, removed when the check run ends, so checks leave nothing behind."""
    folder = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    return Path(folder)


def traced_run(module, questions, *, fake_script=None, capture=True, traces=None, task="Task 2",
               see=TASK2, tolerate=(), k=None):
    """Ask questions with your ask(), traced through your setup_tracing() provider. Gives back
    (results, Memory of spans, the fake's requests). A question that raises an error in
    `tolerate` gets the error as its result. With k, ask() is called with k=k."""
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    traces = traces or scratch("obs-traces-") / "traces.jsonl"
    with fake(fake_script, capture=capture) as llm:
        settings, client, index = settings_and_index(module)
        provider = run(module, "setup_tracing", traces, task=task, see=see)
        if not isinstance(provider, TracerProvider):
            fail(f"setup_tracing() gave back {short(provider)}, not a TracerProvider. Build one "
                 "with TracerProvider(resource=...), and end the function with `return provider`.",
                 see=PARTS)
        memory = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(memory))
        tracer = provider.get_tracer("check")
        results = []
        try:
            with contextlib.closing(client):  # build_index() may have used it already
                for question in questions:
                    try:
                        extra = {} if k is None else {"k": k}
                        results.append(run(module, "ask", client, index, settings, question, tracer,
                                           task=task, see=see, **extra))
                    except FriendlyFailure as err:
                        cause = err.__context__
                        if tolerate and isinstance(cause, tolerate):
                            results.append(cause)
                        else:
                            raise
        finally:
            provider.shutdown()
        requests = list(llm.requests)
    return results, Memory(memory.get_finished_spans()), requests


def ask_error(module, status):
    """Ask UNDO while every chat call fails with `status`: what ask() raised, and the spans."""
    a = module.assistant
    results, memory, _ = traced_run(module, [UNDO], fake_script=script(chat_error=status),
                                    tolerate=(a.AssistantError,))
    return results[0], memory


# ---------------------------------------------------------------------------------------------
# Logs


class Catch(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.records = []

    def emit(self, record):
        self.records.append(record)

    def lines(self, levelno=None):
        return [(r.levelname, r.name, r.getMessage()) for r in self.records
                if levelno is None or r.levelno == levelno]


@contextlib.contextmanager
def logs(module, level):
    """Your setup_logging() with LOG_LEVEL=level, then every log record caught."""
    os.environ["LOG_LEVEL"] = level
    root = logging.getLogger()
    run(module, "setup_logging", task="Task 1", see=TASK1)
    catch = Catch()
    root.addHandler(catch)
    try:
        yield catch
    finally:
        root.removeHandler(catch)


# ---------------------------------------------------------------------------------------------
# A tiny OTLP/HTTP receiver: what Phoenix does with your spans, minus the web page


class Receiver:
    """Receives OTLP/HTTP protobuf on http://127.0.0.1:<port>/v1/traces, like Phoenix on 6006."""

    def __init__(self):
        from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
            ExportTraceServiceRequest, ExportTraceServiceResponse)

        self.requests = []
        receiver = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802 - the name http.server calls
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                if self.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                ok = self.path == "/v1/traces"
                if ok:
                    receiver.requests.append(ExportTraceServiceRequest.FromString(body))
                answer = ExportTraceServiceResponse().SerializeToString()
                self.send_response(200 if ok else 404)
                self.send_header("Content-Type", "application/x-protobuf")
                self.send_header("Content-Length", str(len(answer)))
                self.end_headers()
                self.wfile.write(answer)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1/traces"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def spans(self):
        """Every span received: name, ids, attributes, and its resource's attributes."""
        def value(v):
            kind = v.WhichOneof("value")
            if kind == "array_value":
                return [value(x) for x in v.array_value.values]
            return getattr(v, kind) if kind else None

        found = []
        for request in self.requests:
            for resource_spans in request.resource_spans:
                resource = {a.key: value(a.value) for a in resource_spans.resource.attributes}
                for scope in resource_spans.scope_spans:
                    for span in scope.spans:
                        found.append({"name": span.name, "span_id": span.span_id.hex(),
                                      "parent_id": span.parent_span_id.hex() or None,
                                      "attributes": {a.key: value(a.value) for a in span.attributes},
                                      "resource": resource})
        return found


__all__ = ["expect", "fail"]
