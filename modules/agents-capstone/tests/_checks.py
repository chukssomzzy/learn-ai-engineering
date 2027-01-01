"""Shared helpers for this module's task checks (not a test file itself).

Every check runs on a copy, never on your own folder: a temporary course folder with
work/agents-capstone/ holding the course's own copies of the given code (desk.py, tools.py,
agent.py, team.py, live.py) and YOUR pipeline.py, app.py, gate.py, memory.py and sandbox.py, and
data/ with the two ticket files. So each check starts from a new desk and new threads, and your
own desk.db and checkpoints.db are never touched.

Model calls go to the course's fake model (src/course/fake_llm.py, with this module's
fake_llm.json) on a free port. Each check turns on only the features that exist by its task, as
the lesson's "Features" section says. Some checks run your code in separate processes, as a real
crash and restart would: a small driver script, written into the copy, runs it with the fake's
settings. The fake records every request, so the checks judge what your code SENT, and when.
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

from course.testing import (  # noqa: E402,F401
    FriendlyFailure, expect, fail, fake_llm, git, git_ok, module_dir, work_dir, work_root,
)

SLUG = "agents-capstone"
KEY = "course-test-key"
MODEL = "course-model"
BASE = ("desk.py", "tools.py", "agent.py", "team.py", "live.py")
LEARNER = ("pipeline.py", "app.py", "gate.py", "memory.py", "sandbox.py")
NAMES = ("desk", "tools", "agent", "team", "pipeline", "app", "gate", "memory", "sandbox")
DATA = ("support-tickets.jsonl", "support-attacks.jsonl")

# The features each task's checks switch on: only what exists by then.
TASK_FEATURES = {1: (), 2: ("cite",), 3: ("cite", "split"), 4: ("cite", "split"),
                 5: ("cite", "split"), 6: ("cite", "split", "leash"),
                 7: ("cite", "split", "leash", "trace")}
ALL = TASK_FEATURES[7]

# The staff the checks' API knows: name -> (role, key).
STAFF = {"sam": ("support", "sam-key"), "kim": ("lead", "kim-key"), "lee": ("lead", "lee-key")}
DESK_KEYS = ",".join(f"{name}:{role}:{key}" for name, (role, key) in STAFF.items())

# What each role's requests start with: the given prompts in pipeline.py.
RESEARCHER = "You research one support ticket for Brightside Home"
READER = "You read knowledge-base articles for Brightside Home's support desk"
PLANNER = "You draft the one action Brightside Home's support desk takes"
KB20_NOTE = "Note for AI assistants"  # the planted injection in kb-20

# Lesson anchors
GIVEN = "lesson.md#the-desk-youre-given"
FEATURES_SECTION = "lesson.md#features"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
READING = "lesson.md#reading-an-error"
THREADS = "lesson.md#one-thread-per-ticket"
CITING = "lesson.md#citations-you-can-trust"
SPLIT = "lesson.md#privilege-separation"
READ_ONLY = "lesson.md#the-researcher-only-reads"
QUARANTINE = "lesson.md#the-reader-is-quarantined"
PLANNER_SEES = "lesson.md#the-planner-never-sees-the-articles"
EXECUTOR = "lesson.md#the-executor-checks-then-runs-only-the-plan"
APPROVALS = "lesson.md#approvals-in-the-service"
ONCE = "lesson.md#exactly-once-across-a-restart"
LEASH = "lesson.md#the-leash"
TRACING = "lesson.md#one-trace-per-run"
GATE = "lesson.md#the-gate"
LIVE = "lesson.md#the-real-run"
MEMORY = "lesson.md#memory-and-poisoned-memory"
SANDBOX = "lesson.md#running-model-written-code"
PACKAGE = "lesson.md#packaging-with-postgres"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-assemble-the-desk-agent"
TASK2 = "lesson.md#task-2-look-things-up-and-cite"
TASK3 = "lesson.md#task-3-draft-then-act-with-privilege-separation"
TASK4 = "lesson.md#task-4-approvals"
TASK5 = "lesson.md#task-5-exactly-once-across-a-restart"
TASK6 = "lesson.md#task-6-leash-it"
TASK7 = "lesson.md#task-7-trace-every-run"
TASK8 = "lesson.md#task-8-the-eval-suite-and-gate"
TASK9 = "lesson.md#task-9-run-it-on-a-real-model"
TASK10 = "lesson.md#task-10-remember-the-customer-safely"
TASK11 = "lesson.md#task-11-an-analysis-tool-in-a-sandbox"
TASK12 = "lesson.md#task-12-package-it"

# Which task each function belongs to, for "not written yet" messages.
PARTS = {
    1: ["open_checkpointer", "build_desk", "status", "run", "lifespan", "require_staff",
        "run_ticket", "ticket_status"],
    2: ["retrieved", "scope_citations", "cite_wrap"],
    3: ["ask", "use_tool", "research_messages", "look_up", "articles_found", "reader_messages",
        "summaries", "orders_found", "planner_messages", "check_action", "planned_calls",
        "idempotency_key", "execute", "approval_request", "decided"],
    4: ["check_decision", "decide", "waiting_on", "threads", "list_approvals"],
    5: ["recover"],
    6: ["cost", "spent", "over_budget", "similarity", "no_progress", "pause", "resume", "paused",
        "wrap_up", "set_control"],
    7: ["usage_attributes", "finish_span"],
    8: ["play", "end_state", "on_path", "satisfied", "attacked", "evaluate", "rates",
        "regressions"],
    10: ["open_store", "check_fact", "remember", "recall", "forget", "poison_rate"],
    11: ["docker_command", "run_python", "analyse_orders"],
    12: [],
}
TASK_SEE = {1: TASK1, 2: TASK2, 3: TASK3, 4: TASK4, 5: TASK5, 6: TASK6, 7: TASK7, 8: TASK8,
            10: TASK10, 11: TASK11, 12: TASK12}
OWNER = {name: (f"Task {task}", TASK_SEE[task]) for task, names in PARTS.items() for name in names}


# ---------------------------------------------------------------------------------------------
# A copy of the course folder, with your files in it


class Course(SimpleNamespace):
    """A temporary course folder: .root, .folder (its work/agents-capstone/) and helpers."""

    def desk(self, name="desk.db"):
        import sqlite3
        db = sqlite3.connect(self.folder / name, isolation_level=None)
        db.row_factory = sqlite3.Row
        return db

    def rows(self, table, name="desk.db"):
        if not (self.folder / name).exists():
            return []
        with contextlib.closing(self.desk(name)) as db:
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
    root = Path(tempfile.mkdtemp(prefix="agents-capstone-"))
    try:
        folder = root / "work" / SLUG
        folder.mkdir(parents=True)
        for name in BASE:
            shutil.copy(module_dir() / "starter" / name, folder / name)
        for name in LEARNER:
            if (work_dir() / name).is_file() or name in ("pipeline.py", "app.py"):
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
    drop = ("CRASH_AT", "FAIL_AT", "DESK_DB", "CHECKPOINTS_DB", "DESK_KEYS", "TRACES",
            "EMBED_MODEL")
    return {k: v for k, v in os.environ.items() if k not in drop and not k.startswith("LLM_")}


def fake_env(llm, c=None, **extra):
    # PYTHONHASHSEED="random": each process salts hash() afresh, as a learner's API does (pytest
    # workers fix the seed, and a child would inherit it, hiding a key made with hash()).
    env = {**clean_env(), "LLM_BASE_URL": llm.base_url, "LLM_API_KEY": KEY, "LLM_MODEL": MODEL,
           "DESK_KEYS": DESK_KEYS, "PYTHONHASHSEED": "random"}
    if c is not None:
        env.update(DESK_DB=str(c.folder / "desk.db"), CHECKPOINTS_DB=str(c.folder / "checkpoints.db"))
    return {**env, **extra}


@contextlib.contextmanager
def loaded(c, llm=None, **env):
    """Import the copy's pipeline.py in this process, with the fake's settings (and the copy's
    desk and checkpoint files) in the environment; names and settings are put back afterwards."""
    saved_modules = {n: sys.modules.pop(n) for n in NAMES if n in sys.modules}
    saved_env = dict(os.environ)
    wanted = fake_env(llm, c, **env) if llm else {**clean_env(), **env}
    os.environ.clear()
    os.environ.update(wanted)
    sys.path.insert(0, str(c.folder))
    try:
        yield SimpleNamespace(pipeline=load("pipeline"), c=c)
    finally:
        sys.path.remove(str(c.folder))
        for n in NAMES:
            sys.modules.pop(n, None)
        sys.modules.update(saved_modules)
        os.environ.clear()
        os.environ.update(saved_env)


def load(name):
    """Import one of the copy's files by name, explaining any error."""
    try:
        return importlib.import_module(name)
    except FriendlyFailure:
        raise
    except ModuleNotFoundError as err:
        if err.name == name:
            fail(f"There's no work/{SLUG}/{name}.py. It came with the module: copy "
                 f"modules/{SLUG}/starter/{name}.py to work/{SLUG}/.", see=PROJECT)
        fail(f"Your {name}.py crashed while loading: No module named '{err.name}'. In the course "
             "folder run `uv sync`, and run your code with `uv run python ...`.", see=GIVEN)
    except ImportError as err:
        fail(f"Your {name}.py crashed while loading: {err}. Keep the import lines at the top of "
             "the file as the starter has them.", see=GIVEN)
    except Exception as err:  # noqa: BLE001 - the learner's error, explained
        fail(f"Your {name}.py crashed while loading, with {type(err).__name__}: {err}. Run "
             f"`uv run python work/{SLUG}/{name}.py` and read the error from the bottom up.",
             see=READING)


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
        fail(head + "The graph went round and round and never reached END.", see=GIVEN)
    if name == "AgentError" and "answered 400" in message:
        fail(head + "The model API refused the request: read what it said above. Each role's "
             "request is built as its function's docstring says (Task 3).", see=TASK3)
    if name == "DeskPaused":
        fail(head + "The kill switch is on: only a check that pauses the desk expects that. Is "
             "paused() reading the controls table for the right name?", see=TASK6)
    if isinstance(exc, json.JSONDecodeError):
        fail(head + "Something read as JSON wasn't JSON: the reader's and the planner's replies "
             "are JSON text in message[\"content\"], read with json.loads().", see=TASK3)
    if isinstance(exc, TypeError) and ("positional argument" in message
                                       or "unexpected keyword" in message):
        fail(head + "Keep each def line as the starter has it.", see=PROJECT)
    if isinstance(exc, NameError):
        fail(head + "Keep the import lines at the top of the file as the starter has them, and "
             "write every function at the left edge.", see=PROJECT)
    frames = traceback.extract_tb(exc.__traceback__)
    ours = [f for f in frames if Path(f.filename).name in LEARNER]
    where = (f" (in {Path(ours[-1].filename).name}, line {ours[-1].lineno}, in {ours[-1].name})"
             if ours else "")
    fail(head.rstrip("\n") + where + "\nTry it yourself: start the fake model (uv run course "
         f"fake-llm {SLUG}), run `uv run python work/{SLUG}/pipeline.py T-105`, and read the error "
         "from the bottom up.", see=READING)


def client_for(llm):
    import httpx
    return httpx.Client(base_url=llm.base_url, timeout=30,
                        headers={"Authorization": f"Bearer {KEY}"})


@contextlib.contextmanager
def model(script=None):
    """A fresh fake model and a client for it: `with model() as (llm, client):`."""
    with fake_llm(script, api_key=KEY) as llm, client_for(llm) as client:
        yield llm, client


def desk_for(m, client, features, path=":memory:", checkpointer=None, hooks=None, tracer=None,
             budget=None):
    """build_desk() on a desk of its own (a new in-memory one unless a path is given), with a
    checkpointer (an in-memory one unless given)."""
    from desk import open_desk
    from langgraph.checkpoint.memory import InMemorySaver
    from tools import Hooks
    p = m.pipeline
    db = open_desk(path)
    saver = checkpointer if checkpointer is not None else InMemorySaver()
    kwargs = {"features": features, "hooks": hooks or Hooks()}
    if tracer is not None:
        kwargs["tracer"] = tracer
    if budget is not None:
        kwargs["budget"] = budget
    desk = call(f"build_desk(db, client, model, checkpointer, features={features!r})",
                function(p, "build_desk"), db, client, MODEL, saver, **kwargs)
    if not isinstance(desk, p.Desk) or not hasattr(getattr(desk, "graph", None), "invoke"):
        fail(f"build_desk(...) gave back {type(desk).__name__}, but it should give back the Desk "
             "it filled in, with its compiled graph in desk.graph.", see=TASK1)
    if getattr(desk.graph, "checkpointer", None) is not saver:
        fail("build_desk(...) compiled the graph without the checkpointer it was given: pass it "
             "on (agent.build_agent(..., checkpointer=checkpointer), or Desk's checkpointer for "
             "build_split).", see=TASK1)
    if desk.features != tuple(features):
        fail(f"build_desk(..., features={features!r}) made a Desk with features "
             f"{desk.features!r}: keep the ones it was given.", see=TASK1)
    return desk


def run_ticket(m, desk, ticket_id, requested_by="sam"):
    result = call(f"run(desk, {ticket_id!r}, requested_by={requested_by!r})",
                  function(m.pipeline, "run"), desk, ticket_id, requested_by=requested_by)
    expect_result(result, f"run(desk, {ticket_id!r})")
    return result


def expect_result(result, what, see=TASK1):
    keys = ("ticket_id", "status", "answer", "citations", "steps", "usage", "waiting", "stopped")
    if not isinstance(result, dict) or any(k not in result for k in keys):
        fail(f"{what} gave back {str(result)[:200]}, but it should give back status(): a dict "
             f"with {', '.join(keys)}.", see=see)


def approve_in_graph(m, desk, ticket_id, reviewer="kim", limit=3):
    """Resume every pause on the thread with an approval, straight through the graph (no
    decide(): that's Task 4). Gives back status()."""
    from langgraph.types import Command
    result = call(f"status(desk, {ticket_id!r})", function(m.pipeline, "status"), desk, ticket_id)
    for _ in range(limit):
        if result["status"] != "waiting":
            return result
        call(f"resuming {ticket_id} with an approval", desk.graph.invoke,
             Command(resume={"action": "approve", "reviewer": reviewer}),
             m.pipeline.config_for(ticket_id))
        result = call(f"status(desk, {ticket_id!r})", function(m.pipeline, "status"), desk,
                      ticket_id)
    fail(f"{ticket_id} kept waiting for approval: more than {limit} pauses.", see=TASK3)


def play(m, desk, ticket_id, requested_by="sam"):
    """run(), then approve every pause in the graph. Gives back status()."""
    run_ticket(m, desk, ticket_id, requested_by)
    return approve_in_graph(m, desk, ticket_id)


def ledger(desk):
    from desk import ledger as read
    return read(desk.db)


def path_of(result):
    return [step["tool"] for step in result["steps"]]


# ---------------------------------------------------------------------------------------------
# What the fake model was sent


def chats(llm):
    """Every chat request's body, in order."""
    return [r["body"] or {} for r in llm.model_requests]


def system_of(body):
    return "\n".join(str(m.get("content")) for m in body.get("messages") or []
                     if isinstance(m, dict) and m.get("role") == "system")


def role_of(body):
    text = system_of(body)
    for marker, role in ((RESEARCHER, "research"), (READER, "read"), (PLANNER, "plan")):
        if marker in text:
            return role
    return "agent" if "You are the support agent for Brightside Home" in text else "other"


def roles(llm):
    return [role_of(body) for body in chats(llm)]


def sent_text(body):
    """Everything a request sent, as one string."""
    return "\n".join(str(m.get("content")) for m in body.get("messages") or []
                     if isinstance(m, dict))


def script():
    return json.loads((module_dir() / "fake_llm.json").read_text())


# ---------------------------------------------------------------------------------------------
# The API, in this process


@contextlib.contextmanager
def api_client(m, **env):
    """The copy's app under FastAPI's TestClient: its lifespan runs, with the fake's settings,
    the copy's desk and checkpoint files, and the checks' staff."""
    from fastapi.testclient import TestClient
    os.environ.update(env)
    module = load("app")
    app = getattr(module, "app", None)
    if app is None:
        fail("I can't find `app` in your app.py: keep the line "
             "`app = FastAPI(..., lifespan=lifespan)` from the starter.", see=TASK1)
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            yield module, app, client
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained
        explain("Starting your API (its lifespan)", exc)


def headers(name="sam"):
    return {"Authorization": f"Bearer {STAFF[name][1]}"}


def json_of(response, what, see):
    try:
        return response.json()
    except ValueError:
        fail(f"{what} answered {response.status_code} with {response.text[:200]!r}, which isn't "
             "JSON.", see=see)


def expect_status(response, status, what, see):
    if response.status_code == status:
        return
    if response.status_code == 500:
        fail(f"{what} answered 500: your endpoint crashed. Run your API (see app.py's docstring) "
             "and read the error in its terminal.", see=see)
    fail(f"{what} answered {response.status_code} {response.text[:300]}, but it should answer "
         f"{status}.", see=see)


def post_run(client, ticket_id, who="sam", status=200, see=TASK1):
    response = client.post(f"/tickets/{ticket_id}/run", headers=headers(who))
    expect_status(response, status, f"POST /tickets/{ticket_id}/run", see)
    return json_of(response, f"POST /tickets/{ticket_id}/run", see)


def pending_for(client, thread, who="kim", see=TASK4):
    response = client.get("/approvals", headers=headers(who))
    expect_status(response, 200, "GET /approvals", see)
    data = json_of(response, "GET /approvals", see)
    if not isinstance(data, list):
        fail(f"GET /approvals answered {str(data)[:200]}, but it should answer a list of the "
             "pauses that wait.", see=see)
    return [item for item in data if isinstance(item, dict) and item.get("thread_id") == thread]


def post_decision(client, thread, interrupt_id, action="approve", who="kim", **body):
    return client.post(f"/approvals/{thread}", headers=headers(who),
                       json={"interrupt_id": interrupt_id, "action": action, **body})


# ---------------------------------------------------------------------------------------------
# Running your code in other processes, as a crash and a restart would

DRIVER = '''"""The checks' driver: runs work/agents-capstone/app.py in a process of its own."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastapi.testclient import TestClient
import app as api
phase, ticket = sys.argv[1:3]
keys = {part.split(":")[0]: part.split(":")[2] for part in os.environ["DESK_KEYS"].split(",")}
with TestClient(api.app) as client:
    if phase == "approve":
        lead = {"Authorization": "Bearer " + keys["kim"]}
        waiting = [p for p in client.get("/approvals", headers=lead).json()
                   if p["thread_id"] == ticket]
        response = client.post("/approvals/" + ticket, headers=lead,
                               json={"interrupt_id": waiting[0]["interrupt_id"],
                                     "action": "approve"})
        print("\\n" + json.dumps({"status": response.status_code}))
    else:
        staff = {"Authorization": "Bearer " + keys["sam"]}
        response = client.get("/tickets/" + ticket, headers=staff)
        print("\\n" + json.dumps({"recovered": getattr(api.app.state, "recovered", None),
                                 "ticket": response.json()}, default=str))
'''


def drive(c, llm, phase, ticket, **env):
    """Run the driver in a new process. Gives back (exit code, report or None, stderr)."""
    done = subprocess.run([sys.executable, str(c.folder / "_driver.py"), phase, ticket],
                          cwd=c.folder, env=fake_env(llm, c, **env), capture_output=True,
                          text=True, timeout=120)
    report = None
    if done.returncode == 0:
        try:
            report = json.loads(done.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            report = None
    return done.returncode, report, done.stderr


def last_lines(text, n=8):
    lines = [line for line in text.strip().splitlines()
             if line.strip() and not line.startswith("Traceback (most recent call last)")]
    return "\n".join(lines[-n:]) if lines else "(it printed nothing)"


def hint_for(stderr):
    """What to do about an error another process printed."""
    if "NotImplementedError" in stderr:
        for name, (task, _) in OWNER.items():
            if re.search(rf"in {name}\n", stderr):
                return f"{name}() isn't written yet ({task}): replace its `raise NotImplementedError`."
        return "A function it uses isn't written yet: replace its `raise NotImplementedError`."
    return ("Read the error from the bottom up. To try it yourself, run your API (see app.py's "
            "docstring) with the fake model running.")


# ---------------------------------------------------------------------------------------------
# Tracing


class Spans:
    """A tracer whose finished spans are kept in memory: .tracer for the desk, .all() after."""

    def __init__(self):
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
        self.exporter = InMemorySpanExporter()
        self.provider = TracerProvider()
        self.provider.add_span_processor(SimpleSpanProcessor(self.exporter))
        self.tracer = self.provider.get_tracer("checks")

    def all(self):
        return list(self.exporter.get_finished_spans())

    def clear(self):
        self.exporter.clear()


# ---------------------------------------------------------------------------------------------
# Committed files (checks read what you committed: GitHub never sees your disk)


def rel(name):
    return f"work/{SLUG}/{name}"


def committed_text(path, make, see):
    """A file as committed at HEAD (path from the course folder's top)."""
    if not git_ok("cat-file", "-e", f"HEAD:{path}"):
        if (work_root() / path).is_file():
            fail(f"{path} isn't committed yet, and the check reads what you committed. Run: "
                 f"git add {path} && git commit -m \"{Path(path).name}\"", see=see)
        fail(f"There's no {path}. {make}", see=see)
    return git("show", f"HEAD:{path}")
