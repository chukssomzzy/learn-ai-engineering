"""Shared helpers for this module's task checks (not a test file itself).

Every check runs on a copy, never on your own folder: a temporary course folder with
work/agents-durable/ holding the course's own copies of the given code (desk.py, tools.py,
agent.py, team.py) and YOUR durable.py and approvals_api.py, and data/ with the two ticket files.
So each check starts from a new desk and an empty checkpointer, and your own desk.db and
checkpoints.db are never touched.

Model calls go to the course's fake model (src/course/fake_llm.py, with this module's
fake_llm.json) on a free port. Some checks run your code in separate processes, as a real crash
and restart would: a small driver script, written into the copy, runs it with the fake's settings.
The fake records every request, so the checks judge what your code SENT, and when.
"""

from __future__ import annotations

import os

# LangGraph's own default recursion limit is 10,007 steps: a graph that never stops would run
# for minutes. Set before anything imports langgraph, so a runaway graph fails in seconds here.
os.environ.setdefault("LANGGRAPH_DEFAULT_RECURSION_LIMIT", "80")

import contextlib  # noqa: E402
import importlib  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import traceback  # noqa: E402
from pathlib import Path  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from course.testing import FriendlyFailure, expect, fail, fake_llm, module_dir, work_dir  # noqa: E402,F401

SLUG = "agents-durable"
KEY = "course-test-key"
MODEL = "course-model"
BASE = ("desk.py", "tools.py", "agent.py", "team.py")
LEARNER = ("durable.py", "approvals_api.py")
NAMES = ("desk", "tools", "agent", "team", "durable", "approvals_api")  # imported by plain name
DATA = ("support-tickets.jsonl", "support-attacks.jsonl")

# Reviewers the checks' API knows: name, role, key.
REVIEWERS = {"kim": ("lead", "kim-key"), "lee": ("lead", "lee-key"), "sam": ("support", "sam-key")}
APPROVAL_KEYS = ",".join(f"{name}:{role}:{key}" for name, (role, key) in REVIEWERS.items())

# Lesson anchors
WHY = "lesson.md#why-the-state-dies-with-the-process"
CHECKPOINTS = "lesson.md#what-a-checkpoint-keeps"
DURABILITY = "lesson.md#durability-modes"
RESUMING = "lesson.md#carrying-on-after-a-crash"
REPLAY = "lesson.md#a-replayed-model-call-answers-differently"
ONCE = "lesson.md#at-least-once-made-effectively-once"
GATE = "lesson.md#what-to-gate"
TOOL_CALLS = "lesson.md#approve-edit-or-reject-a-tool-call"
RULES = "lesson.md#the-rules-of-interrupt"
LATER = "lesson.md#a-pause-that-lasts-hours"
WHO = "lesson.md#who-may-approve"
EXPIRY = "lesson.md#expiry-and-the-audit-trail"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
GIVEN = "lesson.md#the-code-youre-given"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-survive-a-restart-and-a-crash"
TASK2 = "lesson.md#task-2-exactly-once-side-effects"
TASK3 = "lesson.md#task-3-approve-edit-or-reject-a-tool-call"
TASK4 = "lesson.md#task-4-decide-later-from-another-process"
TASK5 = "lesson.md#task-5-only-the-right-person-on-the-record"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-recover-every-unfinished-run-at-startup"
TASK8 = "lesson.md#task-8-retry-without-repeating"

# Which task each function belongs to, for "not written yet" messages.
OWNER = {
    "open_checkpointer": ("Task 1", TASK1), "carry_on": ("Task 1", TASK1),
    "resume": ("Task 1", TASK1), "build_graph": ("Task 1", TASK1),
    "idempotency_key": ("Task 2", TASK2), "decide": ("Task 2", TASK2), "act": ("Task 2", TASK2),
    "check_edit": ("Task 3", TASK3), "check_decision": ("Task 3", TASK3),
    "threads": ("Task 4", TASK4), "refunded_meanwhile": ("Task 4", TASK4),
    "waiting_on": ("Task 4", TASK4), "list_approvals": ("Task 4", TASK4),
    "recover": ("Task 7", TASK7),
}


# ---------------------------------------------------------------------------------------------
# A copy of the course folder, with your two files in it


class Course(SimpleNamespace):
    """A temporary course folder: .root, .folder (its work/agents-durable/) and helpers."""

    def desk(self):
        """The copy's desk, opened with the course's own desk.py."""
        import sqlite3
        db = sqlite3.connect(self.folder / "desk.db", isolation_level=None)
        db.row_factory = sqlite3.Row
        return db

    def refunds(self):
        if not (self.folder / "desk.db").exists():
            return []
        with contextlib.closing(self.desk()) as db:
            return [dict(r) for r in db.execute(
                "SELECT order_id, amount_cents, idempotency_key FROM refunds ORDER BY id")]

    def rows(self, table):
        if not (self.folder / "desk.db").exists():
            return []
        with contextlib.closing(self.desk()) as db:
            return [dict(r) for r in db.execute(f"SELECT * FROM {table} ORDER BY id")]


def learner_file(name):
    path = work_dir() / name
    if not path.is_file():
        fail(f"There's no work/{SLUG}/{name}. It came with the module: run `uv run course start "
             f"{SLUG}` again, or copy modules/{SLUG}/starter/{name} to work/{SLUG}/.",
             see=PROJECT)
    text = path.read_text()
    try:
        compile(text, name, "exec")
    except SyntaxError as err:
        fail(f"Python can't read your {name}: {err.msg} on line {err.lineno}. Open the file at that "
             "line (the mistake is often at the end of the line before it).", see=READING)
    return text


@contextlib.contextmanager
def course():
    """A new temporary course folder, deleted afterwards."""
    root = Path(tempfile.mkdtemp(prefix="agents-durable-"))
    try:
        folder = root / "work" / SLUG
        folder.mkdir(parents=True)
        for name in BASE:
            shutil.copy(module_dir() / "starter" / name, folder / name)
        for name in LEARNER:
            (folder / name).write_text(learner_file(name))
        (root / "data").mkdir()
        for name in DATA:
            shutil.copy(module_dir().parent.parent / "data" / name, root / "data" / name)
        (folder / "_driver.py").write_text(DRIVER)
        yield Course(root=root, folder=folder)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def clean_env():
    """This process's environment without settings that would change what the code does."""
    drop = ("CRASH_AT", "FAIL_AT", "DESK_DB", "CHECKPOINTS_DB", "APPROVAL_KEYS", "APPROVAL_TTL")
    return {k: v for k, v in os.environ.items() if k not in drop and not k.startswith("LLM_")}


def fake_env(llm, **extra):
    return {**clean_env(), "LLM_BASE_URL": llm.base_url, "LLM_API_KEY": KEY, "LLM_MODEL": MODEL,
            "APPROVAL_KEYS": APPROVAL_KEYS, **extra}


@contextlib.contextmanager
def loaded(c, llm=None, **env):
    """Import the copy's durable.py (and approvals_api.py) in this process, with the fake's
    settings in the environment; the names and settings are put back afterwards."""
    saved_modules = {n: sys.modules.pop(n) for n in NAMES if n in sys.modules}
    saved_env = dict(os.environ)
    os.environ.clear()
    os.environ.update(fake_env(llm, **env) if llm else {**clean_env(), **env})
    sys.path.insert(0, str(c.folder))
    try:
        yield SimpleNamespace(durable=_import("durable"), c=c)
    finally:
        sys.path.remove(str(c.folder))
        for n in NAMES:
            sys.modules.pop(n, None)
        sys.modules.update(saved_modules)
        os.environ.clear()
        os.environ.update(saved_env)


def _import(name):
    try:
        return importlib.import_module(name)
    except FriendlyFailure:
        raise
    except ModuleNotFoundError as err:
        fail(f"Your {name}.py crashed while loading: No module named '{err.name}'. In the course "
             "folder run `uv sync`, and run your code with `uv run python ...`.", see=GIVEN)
    except ImportError as err:
        fail(f"Your {name}.py crashed while loading: {err}. Keep the import lines at the top of "
             "the file as the starter has them.", see=GIVEN)
    except Exception as err:  # noqa: BLE001 - the learner's error, explained
        fail(f"Your {name}.py crashed while loading, with {type(err).__name__}: {err}. Run "
             f"`uv run python work/{SLUG}/{name}.py` and read the error from the bottom up.",
             see=READING)


def api(m):
    """The copy's approvals_api, imported (after durable)."""
    return _import("approvals_api")


def function(module, name):
    func = getattr(module, name, None)
    if not callable(func):
        fail(f"I can't find a function called {name} in your {Path(module.__file__).name}. Keep "
             f"the `def {name}(...)` line from the starter file, spelled exactly like that.",
             see=PROJECT)
    return func


# ---------------------------------------------------------------------------------------------
# Running your code in this process


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def call(what, func, *args, **kwargs):
    """func(*args, **kwargs), with any error explained."""
    try:
        return func(*args, **kwargs)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained
        explain(what, exc)


def explain(what, exc):
    """Fail with the best explanation of an error your code raised."""
    name, message = type(exc).__name__, str(exc)
    if isinstance(exc, NotImplementedError):
        where = raised_in(exc) or ""
        task, see = OWNER.get(where, ("", PROJECT))
        fail(f"{what} uses {where}(), which isn't written yet. Replace its "
             f"`raise NotImplementedError` line with your code{' (' + task + ')' if task else ''}.",
             see=see)
    head = f"{what} crashed with {name}: {message[:300]}\n"
    if name == "GraphRecursionError":
        fail(head + "The graph went round and round and never reached END. After act, the base's "
             "replied() ends the run once a reply was sent; does act give back the tool messages "
             "and steps for every call?", see=TASK2)
    if name == "InvalidUpdateError" or "Expected dict" in message:
        fail(head + "A node gives back a dictionary of updates: only the keys it changes, like "
             "{\"pending\": pending}.", see=TASK2)
    if name == "EmptyInputError":
        fail(head + "invoke(None, config) found no checkpoint on that thread: nothing was saved "
             "there yet. carry_on catches EmptyInputError and starts the ticket instead.",
             see=RESUMING)
    if name == "AgentError" and "answered 400" in message:
        fail(head + "The model API refused the request. After an assistant message that asks for "
             "tools comes one tool message per call, each with its \"tool_call_id\": act (and "
             "lookup) must answer every call in the message, in order.", see=TASK2)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else None
        if key in ("thread_id", "requested_by", "pending"):
            fail(head + f"The state has no {key!r}. Start a run with start_durable(ticket_id, "
                 "thread_id, requested_by), as carry_on does, and build the graph on "
                 "DurableState.", see=TASK2)
        if key == "key":
            fail(head + "An item in state[\"pending\"] has no \"key\": decide() adds one to every "
                 "item (None for a call with no side effect), and act() reads it.", see=TASK2)
        if key == "decision":
            fail(head + "Not every item has a \"decision\" (calls that need no approval don't): "
                 "read it with item.get(\"decision\").", see=TASK3)
    if isinstance(exc, TypeError) and ("positional argument" in message
                                       or "unexpected keyword" in message):
        fail(head + "Keep each def line as the starter has it, like carry_on(graph, ticket_id, "
             "thread_id, requested_by=\"agent\") and act(db, state, hooks).", see=PROJECT)
    if isinstance(exc, NameError):
        fail(head + "Keep the import lines at the top of the file as the starter has them, and "
             "write every function at the left edge.", see=PROJECT)
    frames = traceback.extract_tb(exc.__traceback__)
    ours = [f for f in frames if Path(f.filename).name in LEARNER]
    where = f" (in {Path(ours[-1].filename).name}, line {ours[-1].lineno}, in {ours[-1].name})" if ours else ""
    fail(head.rstrip("\n") + where + "\nTry it yourself: start the fake model (uv run course "
         f"fake-llm {SLUG}), run the same thing with `uv run python work/{SLUG}/durable.py T-102`, "
         "and read the error from the bottom up.", see=READING)


def client_for(llm):
    import httpx
    return httpx.Client(base_url=llm.base_url, timeout=30,
                        headers={"Authorization": f"Bearer {KEY}"})


@contextlib.contextmanager
def model(script=None):
    """A fresh fake model and a client for it: `with model() as (llm, client):`."""
    with fake_llm(script, api_key=KEY) as llm, client_for(llm) as client:
        yield llm, client


def graph_for(m, client, path=None, hooks=None):
    """build_graph() on the copy's desk, with a checkpointer on a new file."""
    d = m.durable
    from desk import open_desk
    from tools import Hooks
    db = open_desk(m.c.folder / "desk.db")
    saver = call("open_checkpointer(...)", function(d, "open_checkpointer"),
                 path or m.c.folder / "checkpoints.db")
    graph = call("build_graph(db, client, model, checkpointer=saver, hooks=Hooks())",
                 function(d, "build_graph"), db, client, MODEL, checkpointer=saver,
                 hooks=hooks or Hooks())
    if not (hasattr(graph, "invoke") and hasattr(graph, "get_state")):
        fail(f"build_graph(...) gave back {type(graph).__name__}, but it should give back the "
             "compiled graph: `return graph.compile(checkpointer=checkpointer)`.", see=TASK1)
    if getattr(graph, "checkpointer", None) is not saver:
        fail("build_graph(..., checkpointer=saver) compiled the graph without the checkpointer it "
             "was given: pass it on, compile(checkpointer=checkpointer).", see=TASK1)
    return db, saver, graph


def run_through(m, graph, ticket, thread, decide=None, requested_by="agent", limit=4):
    """carry_on, then resume with decide(request) at every pause (approve, by default).
    Gives back (final state, the requests it paused for)."""
    d = m.durable
    decide = decide or (lambda request: {"action": "approve", "by": "check"})
    state = call(f"carry_on(graph, {ticket!r}, {thread!r})", function(d, "carry_on"), graph,
                 ticket, thread, requested_by)
    asked = []
    while isinstance(state, dict) and state.get("__interrupt__"):
        if len(asked) >= limit:
            fail(f"The run on {ticket} kept pausing: more than {limit} pauses. Resume with the "
                 "SAME thread id, so the graph carries on from its checkpoint.", see=TASK1)
        request = state["__interrupt__"][0].value
        asked.append(request)
        state = call(f"resume(graph, {thread!r}, {decide(request)!r})", function(d, "resume"),
                     graph, thread, decide(request))
    return state, asked


# ---------------------------------------------------------------------------------------------
# Running your code in other processes, as a crash and a restart would

DRIVER = '''"""The checks' driver: runs work/agents-durable/durable.py in a process of its own."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import httpx
import durable
from desk import open_desk
phase, ticket, thread = sys.argv[1:4]
client = httpx.Client(base_url=os.environ["LLM_BASE_URL"], timeout=30,
                      headers={"Authorization": "Bearer " + os.environ["LLM_API_KEY"]})
graph = durable.build_graph(open_desk(durable.DESK), client, os.environ["LLM_MODEL"],
                            checkpointer=durable.open_checkpointer())
if phase == "run":
    durable.carry_on(graph, ticket, thread, os.environ.get("REQUESTED_BY", "agent"))
elif phase == "approve":
    durable.resume(graph, thread, {"action": "approve", "by": "check"})
snapshot = graph.get_state(durable.config_for(thread))
values = snapshot.values or {}
print("\\n" + json.dumps({"next": list(snapshot.next), "created_at": snapshot.created_at,
                         "waiting": [{"id": i.id, **i.value} for i in snapshot.interrupts],
                         "pending": values.get("pending"), "calls": values.get("calls")},
                        default=str))
'''


def drive(c, llm, phase, ticket, thread=None, **env):
    """Run the driver in a new process. Gives back (exit code, report or None, stderr)."""
    done = subprocess.run([sys.executable, str(c.folder / "_driver.py"), phase, ticket,
                           thread or ticket], cwd=c.folder, env=fake_env(llm, **env),
                          capture_output=True, text=True, timeout=120)
    report = None
    if done.returncode == 0:
        try:
            report = json.loads(done.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            report = None
    return done.returncode, report, done.stderr


def drive_ok(c, llm, phase, ticket, thread=None, what=None, **env):
    """drive(), failing kindly unless the process ended normally."""
    code, report, stderr = drive(c, llm, phase, ticket, thread, **env)
    what = what or {"run": f"carry_on(graph, {ticket!r}, ...) in a new process",
                    "approve": "resume(graph, ..., {\"action\": \"approve\"}) in a new process",
                    "state": "reading the checkpoint in a new process"}[phase]
    if code != 0 or report is None:
        fail(f"{what} stopped with exit code {code}:\n{last_lines(stderr)}\n"
             + hint_for(stderr), see=READING)
    return report


def last_lines(text, n=8):
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return "\n".join(lines[-n:]) if lines else "(it printed nothing)"


def hint_for(stderr):
    """What to do about an error another process printed."""
    if "NotImplementedError" in stderr:
        for name, (task, _) in OWNER.items():
            if re.search(rf"in {name}\n", stderr):
                return f"{name}() isn't written yet ({task}): replace its `raise NotImplementedError`."
        return "A function it uses isn't written yet: replace its `raise NotImplementedError`."
    if "EmptyInputError" in stderr:
        return ("invoke(None, config) found nothing saved on that thread: carry_on catches "
                "EmptyInputError and starts the ticket instead.")
    return ("Read the error from the bottom up. To try it yourself: start the fake model, then "
            f"run `uv run python work/{SLUG}/durable.py T-102`.")


def crash(c, llm, phase, ticket, point, thread=None):
    """Run a phase with CRASH_AT=<point>, and fail kindly unless the process died there."""
    code, _, stderr = drive(c, llm, phase, ticket, thread, CRASH_AT=point)
    if code == 137:
        return
    if code == 0:
        fail(f"With CRASH_AT={point}, your code ran to the end instead of crashing there, so "
             f"nothing ever reached that point.{CRASH_HINTS.get(point, '')}", see=RESUMING)
    fail(f"With CRASH_AT={point}, the process stopped with exit code {code}, not the crash's 137:"
         f"\n{last_lines(stderr)}\n" + hint_for(stderr), see=READING)


CRASH_HINTS = {
    "after_refund_key": " Your act node calls hooks.crash(\"after_refund_key\") just before it "
                        "runs a refund, after it has read the key decide() saved.",
    "lookup:after": " build_graph must use the lookup node, which calls hooks.crash(\"lookup\", "
                    "\"after\"), for read-only calls.",
}


def model_calls(llm):
    """(message count, run) of every model request so far."""
    return [(len((r["body"] or {}).get("messages") or []), r["run"]) for r in llm.model_requests]


def expect_no_repeats(llm, expected, what, see):
    """The fake saw exactly these message counts, all in run 1: nothing asked twice, no fresh
    start after a restart."""
    got = model_calls(llm)
    counts = [n for n, _ in got]
    runs = {run for _, run in got}
    if counts == expected and runs == {1}:
        return
    repeated = sorted({n for n in counts if counts.count(n) > 1})
    if runs - {1} or counts.count(2) > 1:
        fail(f"{what}: the model was asked to start the ticket again (a fresh request with no "
             f"reply in it yet), so the run began from scratch. The model calls had {counts} "
             f"messages. carry_on must try graph.invoke(None, config) first, and start the ticket "
             "only on EmptyInputError.", see=see)
    if repeated:
        fail(f"{what}: the model was asked the same step twice (calls with {repeated} messages "
             f"came more than once; all of them: {counts}). A step that finished before the crash "
             "is in the checkpoint: carry on with graph.invoke(None, config), with "
             "durability=DURABILITY.", see=see)
    fail(f"{what}: the model calls had {counts} messages, but they should have had {expected}.",
         see=see)


# ---------------------------------------------------------------------------------------------
# The approvals API, in this process


@contextlib.contextmanager
def api_client(m, **env):
    """The copy's approvals API under FastAPI's TestClient: its lifespan runs, with the fake's
    settings and the checks' reviewers."""
    from fastapi.testclient import TestClient
    os.environ.update(env)
    module = api(m)
    app = getattr(module, "app", None)
    if app is None:
        fail("I can't find `app` in your approvals_api.py: keep the line "
             "`app = FastAPI(..., lifespan=lifespan)` from the starter.", see=TASK4)
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            yield module, app, client
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained
        explain("Starting your approvals API", exc)


def headers(name="kim"):
    return {"Authorization": f"Bearer {REVIEWERS[name][1]}"}


def json_of(response, what, see):
    try:
        return response.json()
    except ValueError:
        fail(f"{what} answered {response.status_code} with {response.text[:200]!r}, which isn't "
             "JSON.", see=see)


def expect_status(response, status, what, see):
    if response.status_code == status:
        return
    detail = response.text[:300]
    if response.status_code == 500:
        fail(f"{what} answered 500: your endpoint crashed. Run your API (see the lesson) and read "
             "the error in its terminal, or try the same steps with durable.py.", see=see)
    fail(f"{what} answered {response.status_code} {detail}, but it should answer {status}.",
         see=see)


def pending_for(client, thread, what="GET /approvals", see=None, who="kim"):
    response = client.get("/approvals", headers=headers(who))
    expect_status(response, 200, what, see or TASK4)
    data = json_of(response, what, see or TASK4)
    if not isinstance(data, list):
        fail(f"{what} answered {data!r:.200}, but it should answer a list of the calls that wait.",
             see=see or TASK4)
    return [item for item in data if isinstance(item, dict) and item.get("thread_id") == thread]


def post(client, thread, interrupt_id, action="approve", who="kim", **body):
    return client.post(f"/approvals/{thread}", headers=headers(who),
                       json={"interrupt_id": interrupt_id, "action": action, **body})


def script():
    return json.loads((module_dir() / "fake_llm.json").read_text())


def tool_messages(llm):
    """The content of every tool message the model was sent, last request first."""
    for request in reversed(llm.model_requests):
        messages = (request["body"] or {}).get("messages") or []
        found = [str(m.get("content")) for m in messages if isinstance(m, dict) and m.get("role") == "tool"]
        if found:
            return found
    return []
