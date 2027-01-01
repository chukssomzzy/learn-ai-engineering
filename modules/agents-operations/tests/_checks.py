"""Shared helpers for this module's task checks (not a test file itself).

The learner puts the support desk on a leash in work/agents-operations/ops.py, and writes alert
rules in alerts.py. Checks load both fresh, in this process, beside the given desk (desk.py,
tools.py, agent.py and team.py, which they import by plain name), and run them against the
course's fake model server (this module's fake_llm.json), started afresh for each check. Every
run gets a new desk (":memory:", or a file in a temporary folder). Spans are caught with
OpenTelemetry's InMemorySpanExporter on a provider made here, so the global tracer provider is
never set. Alerts go to a tiny webhook receiver started here (the standard library's HTTP server).
"""

from __future__ import annotations

import ast
import atexit
import contextlib
import json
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
BASE = ("desk", "tools", "agent", "team")
LOOP_USAGE = (1500, 25)  # every reply of the loop tickets T-113 to T-115
UNLIMITED = {"tokens": None, "usd": None, "seconds": None}

# Lesson anchors
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
GIVEN_CODE = "lesson.md#the-code-youre-given"
RUNAWAY = "lesson.md#runaway-agents"
BUDGETS = "lesson.md#a-budget-per-run"
WRAP_UP = "lesson.md#a-graceful-last-step"
LOOPS = "lesson.md#loops-that-arent-repeats"
SPANS = "lesson.md#agent-span-trees"
TEAM = "lesson.md#a-teams-tree"
EXPORTER = "lesson.md#your-own-exporter-again"
METRICS = "lesson.md#metrics-from-traces"
RULES = "lesson.md#alert-rules-and-their-noise"
WEBHOOKS = "lesson.md#webhooks"
KILL = "lesson.md#kill-switches-and-circuit-breakers"
CAPS = "lesson.md#a-daily-cap-per-customer"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-a-budget-per-run"
TASK2 = "lesson.md#task-2-catch-loops-that-arent-repeats"
TASK3 = "lesson.md#task-3-trace-the-agent-and-a-team"
TASK4 = "lesson.md#task-4-alerts"
TASK5 = "lesson.md#task-5-a-kill-switch"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-a-daily-cap-per-customer"

GIVEN = ("HERE", "TRACES", "SERVICE", "AGENT_NAME", "TEAM_NAME", "PRICES", "BUDGET", "STOPPED",
         "SIMILAR", "NEAR_REPEATS", "STALE_STEPS", "PAUSED", "Leash", "load_budget",
         "provider_name", "found", "JsonlExporter", "run_calls", "stopped", "run", "read_traces",
         "show_tree", "main", "agent", "team")
PINNED = ("SERVICE", "AGENT_NAME", "TEAM_NAME", "STOPPED", "SIMILAR", "NEAR_REPEATS", "STALE_STEPS",
          "PAUSED")
ALERTS_GIVEN = ("read_traces", "percentile", "load_state", "save_state", "listen", "replay",
                "main", "WINDOW_MINUTES", "MIN_RUNS", "RULES")
ALERTS_PINNED = ("WINDOW_MINUTES", "MIN_RUNS", "RULES")


def starter_values(filename, names):
    """The pinned constants, as the starter file has them (literal values only)."""
    tree = ast.parse((module_dir() / "starter" / filename).read_text())
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in names:
                values[name] = ast.literal_eval(node.value)
    return values


def _forget_imports():
    for name in (*BASE, "ops", "alerts", "live"):
        sys.modules.pop(name, None)
    if str(work_dir()) not in sys.path:
        sys.path.insert(0, str(work_dir()))


def _load(filename, given, pinned):
    for name in BASE:
        if not (work_dir() / f"{name}.py").is_file():
            fail(f"I can't find work/agents-operations/{name}.py. It came with the starter: copy it "
                 f"back from modules/agents-operations/starter/{name}.py.", see=GIVEN_CODE)
    _forget_imports()
    module = load_solution(filename)
    missing = [name for name in given if not hasattr(module, name)]
    if missing:
        fail(f"Your {filename} has no {', '.join(missing)}. It came with the starter file, "
             f"ready-made: copy just that definition from modules/agents-operations/starter/"
             f"{filename} into yours, where it was, and keep your own code.", see=GIVEN_CODE)
    for name, value in starter_values(filename, pinned).items():
        if getattr(module, name) != value:
            fail(f"Keep {name} in {filename} as the starter has it: the checks (and the fake "
                 f"model's replies) expect it. Copy just the `{name} = ...` lines from "
                 f"modules/agents-operations/starter/{filename} over yours.", see=GIVEN_CODE)
    return module


def ops():
    """Load ops.py fresh, with the given desk fresh beside it."""
    return _load("ops.py", GIVEN, PINNED)


def alerts():
    """Load alerts.py fresh."""
    return _load("alerts.py", ALERTS_GIVEN, ALERTS_PINNED)


# ---------------------------------------------------------------------------------------------
# Calling the learner's code


def get_function(module, name, filename="ops.py"):
    func = getattr(module, name, None)
    if func is None:
        source = (work_dir() / filename).read_text()
        if f"\n    def {name}(" in source:
            fail(f"Your {filename} has `def {name}(` but it's indented, so Python treats it as part "
                 f"of the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your {filename}. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def short(value) -> str:
    text = repr(value)
    return text if len(text) <= 70 else text[:67] + "..."


def call(module, name, *args, task, see, filename="ops.py", **kwargs):
    """Call one of the learner's functions; "not written yet" and crashes become kind messages."""
    func = get_function(module, name, filename)
    shown = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    try:
        return func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet (or a function it calls isn't). {task} asks you to "
             "replace its `raise NotImplementedError` line with your code.", see=see)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"{name}({shown}) crashed with {type(err).__name__}: {err}"[:900] + explain(err)
             + " Try it yourself (see Try your function) to see the whole traceback.", see=see)


def explain(err) -> str:
    text = str(err)
    if isinstance(err, KeyError):
        return " A dictionary didn't have that key."
    if "InvalidUpdateError" in type(err).__name__ or "InvalidUpdateError" in text:
        return (" A node may only give back keys the state has (messages, steps, usage, calls): "
                "a wrap-up gives back just {\"messages\": [...]}.")
    if isinstance(err, TypeError) and "Invalid type" in text:
        return " A span attribute must be a str, bool, int or float, or a list of one of those."
    if isinstance(err, TypeError) and "not supported between" in text and "NoneType" in text:
        return (" A None is a limit that doesn't apply, or a cost nobody knows: check `is not None` "
                "before you compare.")
    if isinstance(err, TypeError) and "NoneType" in text:
        return " Something was None where a number or a dict was expected: a function gave back nothing?"
    if "idempotency key" in text:
        return (" Each ledger write needs its own key: leash.run_id makes a wrap-up's key unique "
                "to the run.")
    return ""


def scratch(prefix):
    """A new temporary folder, removed when the check run ends, so checks leave nothing behind."""
    folder = tempfile.mkdtemp(prefix=prefix)
    atexit.register(shutil.rmtree, folder, ignore_errors=True)
    return Path(folder)


# ---------------------------------------------------------------------------------------------
# The fake model, tracing, and one run


@contextlib.contextmanager
def fake(script=None):
    """The course's fake model, fresh, and an httpx client for it (as agent.connect() makes)."""
    import httpx

    saved = dict(os.environ)
    with fake_llm(script, api_key=KEY) as llm:
        os.environ.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL)
        for name in ("CRASH_AT", "FAIL_AT", "RUN_BUDGET_TOKENS", "RUN_BUDGET_USD", "RUN_BUDGET_SECONDS"):
            os.environ.pop(name, None)
        client = httpx.Client(base_url=llm.base_url, timeout=30,
                              headers={"Authorization": f"Bearer {KEY}"})
        try:
            yield llm, client
        finally:
            client.close()
            os.environ.clear()
            os.environ.update(saved)


class Memory:
    """The spans runs made, caught with InMemorySpanExporter, as simple dictionaries."""

    def __init__(self):
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        self.exporter = InMemorySpanExporter()
        self.provider = TracerProvider()
        self.provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.tracer = self.provider.get_tracer("check")

    @property
    def spans(self):
        return [{"name": s.name, "span_id": s.context.span_id, "trace_id": s.context.trace_id,
                 "parent_id": s.parent.span_id if s.parent else None, "kind": s.kind.name,
                 "status": s.status.status_code.name, "attributes": dict(s.attributes or {}),
                 "start": s.start_time}
                for s in self.exporter.get_finished_spans()]

    def clear(self):
        self.exporter.clear()

    def roots(self):
        return [s for s in self.spans if s["parent_id"] is None]

    def children(self, span):
        return sorted((s for s in self.spans if s["parent_id"] == span["span_id"]),
                      key=lambda s: s["start"])


def open_desk(path=":memory:"):
    import desk  # the given desk, from work/agents-operations/ (ops() put it on sys.path)
    return desk.open_desk(path)


def ledger(db):
    import desk
    return desk.ledger(db)


def leashed_run(module, client, ticket_id, *, budget, memory=None, db=None, decide=None,
                task="Task 1", see=TASK1, **options):
    """Your run() on one ticket, on a new desk unless one is given. Gives back (result, db)."""
    memory = memory or Memory()
    db = open_desk() if db is None else db
    extra = {"decide": decide} if decide else {}
    result = call(module, "run", db, client, MODEL, ticket_id, memory.tracer, budget=budget,
                  task=task, see=see, **extra, **options)
    expect(isinstance(result, dict) and "answer" in result,
           f"run() gave back {short(result)}, not agent.run_ticket()'s result. Keep the given lines "
           "of run() that call agent.run_ticket() and give its result back.", see=GIVEN_CODE)
    return result, db


def base_steps(client, ticket_id, hooks=None):
    """The steps the given agent takes on a ticket with no leash at all (a new desk)."""
    import agent
    import tools

    graph = agent.build_agent(open_desk(), client, MODEL, hooks=hooks or tools.Hooks())
    return agent.run_ticket(graph, ticket_id)["steps"]


def tickets():
    import desk
    return {t["id"]: t for t in desk.load_tickets()}


def usage(prompt, completion, model=MODEL):
    return {"model": model, "prompt_tokens": prompt, "completion_tokens": completion,
            "total_tokens": prompt + completion}


def step(tool, arguments, result):
    return {"tool": tool, "arguments": arguments, "result": result}


# ---------------------------------------------------------------------------------------------
# A webhook receiver: what Slack or PagerDuty does with an alert, minus the phone buzzing


class Receiver:
    """Receives JSON POSTs on http://127.0.0.1:<port>/alerts, and answers `status`."""

    def __init__(self, status=204):
        self.bodies, self.raw = [], []
        receiver = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802 - the name http.server calls
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                receiver.raw.append((self.path, self.headers.get("Content-Type", ""), body))
                with contextlib.suppress(ValueError):
                    receiver.bodies.append(json.loads(body))
                self.send_response(status)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/alerts"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def sample_path():
    """The starter's sample_traces.jsonl (never the learner's copy, which they may have edited)."""
    return module_dir() / "starter" / "sample_traces.jsonl"


__all__ = ["expect", "fail"]
