"""Shared helpers for this module's task checks (not a test file itself).

The checks search the lessons with the course's own copy of the given code
(modules/llm-agent-frameworks/starter/index.py and shared.py), so they never depend on edits to
it. The index is built once per check run, with the real embedding model: retrieval is real.
Every model call goes to the course's fake model server (src/course/fake_llm.py, with this
module's fake_llm.json) on a free port: nothing goes on the internet. The server records every
request, so the checks judge what the learner's code SENT, and through which graph.
"""

from __future__ import annotations

import os

# LangGraph's own default recursion limit is 10,007 steps: a graph that never stops would run
# for minutes. Set before anything imports langgraph, so a runaway graph fails in seconds here.
os.environ.setdefault("LANGGRAPH_DEFAULT_RECURSION_LIMIT", "80")

import contextlib  # noqa: E402
import importlib.util  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import operator  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402
import typing  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402

from course.testing import FriendlyFailure, fail, fake_llm, load_solution, module_dir  # noqa: E402

try:
    import httpx
except ImportError:  # explained by solution(), so every check says the same useful thing
    httpx = None

FILE = "graph.py"
COMPARE = "compare.py"
SLUG = "llm-agent-frameworks"
KEY = "course-test-key"
MODEL = "course-model"
CALL_LIMIT = 30  # a check stops the learner's code after this many model calls on one task

# Lesson anchors
FRAMEWORK = "lesson.md#what-a-framework-adds"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
GIVEN = "lesson.md#the-code-youre-given"
STATE = "lesson.md#state-and-reducers"
NODES = "lesson.md#nodes-and-edges"
LOOP = "lesson.md#a-loop-in-a-graph"
SUPERVISOR = "lesson.md#a-supervisor-and-two-workers"
ROUTING = "lesson.md#routing-with-structured-output"
HUMAN = "lesson.md#a-human-in-the-loop"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-in-langgraph"
TASK2 = "lesson.md#task-2-a-supervisor-with-two-worker-agents"
TASK3 = "lesson.md#task-3-a-human-approval-step"
TASK4 = "lesson.md#task-4-run-it-on-a-real-model"
TASK5 = "lesson.md#task-5-compare-it-with-your-hand-built-agent"

# Which task each function belongs to, for "not written yet" messages.
OWNER = {"run_tools": ("Task 1", TASK1), "route": ("Task 1", TASK1),
         "build_agent": ("Task 1", TASK1), "ask": ("Task 1", TASK1),
         "pick_next": ("Task 2", TASK2), "build_team": ("Task 2", TASK2),
         "run_team": ("Task 2", TASK2), "evaluate": ("Task 5", TASK5)}
GIVEN_NAMES = ("AgentError", "TeamState", "start_team", "briefing", "auto_approve", "ask_human",
               "show", "MAX_STEPS", "MAX_ROUNDS", "GAVE_UP", "AGENT_SYSTEM", "RESEARCHER_SYSTEM",
               "WRITER_SYSTEM", "SUPERVISOR_SYSTEM")
STATE_KEYS = ("messages", "steps", "calls", "task", "notes", "decisions", "next", "draft", "answer")
NODE_NAMES = ("agent", "tools", "supervisor", "researcher", "writer", "approve", "done")


# ---------------------------------------------------------------------------------------------
# The tasks, and what the fake model answers (read from modules/<slug>/fake_llm.json)


def script():
    return json.loads((module_dir() / "fake_llm.json").read_text())


def reply_text(rule):
    """The text a rule of the fake's script answers with (its first variant's, if it has some)."""
    reply = next(r for r in script()["rules"] if r["name"] == rule)["reply"]
    if "variants" in reply:
        reply = reply["variants"][0]
    return reply["text"]


def tasks():
    path = module_dir().parent.parent / "data" / "agent-tasks.jsonl"
    with open(path, encoding="utf-8") as f:
        return {task["id"]: task for task in (json.loads(line) for line in f if line.strip())}


def final_step(task_id):
    """The name of the rule that gives a task's final answer: its last step."""
    names = [r["name"] for r in script()["rules"] if r["name"].startswith(f"{task_id}-step")]
    return names[-1]


# ---------------------------------------------------------------------------------------------
# The given code: the course's own copy, loaded once per check run


_given = {}
_index = None


def _load_given(name):
    path = module_dir() / "starter" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def given():
    """The course's copies of index.py, shared.py and handmade.py, registered under those names,
    so the learner's `from shared import ...` gets them: the checks never depend on edits to
    given code."""
    if not _given:
        data = module_dir().parent.parent / "data"
        index = _load_given("index")
        index.CORPUS = data / "course-lessons.jsonl"
        shared = _load_given("shared")
        shared.CORPUS = data / "course-lessons.jsonl"
        shared.TASKS = data / "agent-tasks.jsonl"
        _given.update(index=index, shared=shared)
        _given["handmade"] = _load_given("handmade")
    for name, module in _given.items():
        sys.modules[name] = module
    build_index()
    return _given


def build_index():
    """The whole corpus, chunked as index.py does and embedded with the course's model. The
    chunks' vectors come from the course's on-disk cache, so a second check run is quick."""
    global _index
    if _index is None:
        from course.embeddings import embed, embed_cached
        index = _given["index"]
        try:
            chunks = [c for lesson in index.load_lessons() for c in index.chunk_lesson(lesson)]
            vectors = embed_cached([c["text"] for c in chunks])
        except SystemExit as stop:
            fail(str(stop), see=GIVEN)
        index.embed = embed  # queries too: the course's model, kept in memory
        _index = {"chunks": chunks, "vectors": vectors}
    _given["shared"]._index = _index
    return _index


# ---------------------------------------------------------------------------------------------
# Loading the learner's files


def _load(filename):
    if httpx is None:
        fail("httpx isn't installed in the course's environment. In the terminal, in the course "
             "folder, run `uv sync`, then check again.", see=FAKE)
    given()
    try:
        return load_solution(filename)
    except FriendlyFailure as failure:
        m = re.search(r"No module named '([\w.]+)'", failure.friendly)
        if m:
            fail(f"Your file crashed while loading: No module named '{m.group(1)}'. In the course "
                 "folder run `uv sync --group retrieval`, and run your code with "
                 "`uv run python ...`.", see=GIVEN)
        raise


def solution():
    """Load graph.py fresh."""
    module = _load(FILE)
    for name in GIVEN_NAMES:
        if not hasattr(module, name):
            fail(f"Your graph.py has no {name}. It came with the starter file: keep it as it was. "
                 "(To see the starter, open modules/llm-agent-frameworks/starter/graph.py.)",
                 see=PROJECT)
    return module


def compare_solution():
    """Load compare.py fresh, with `graph` being the learner's graph.py."""
    graph = solution()
    sys.modules["graph"] = graph
    try:
        return _load(COMPARE)
    finally:
        sys.modules.pop("graph", None)


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    try:
        return open(path).read() if path else ""
    except OSError:
        return ""


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None or not callable(func):
        if re.search(rf"^[ \t]+def {name}\(", source_of(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


# ---------------------------------------------------------------------------------------------
# Running the learner's code


class TooManyCalls(Exception):
    """Raised by the checks' client: the learner's graph made too many model calls."""


@dataclass
class Run:
    what: str
    value: object = None
    error: BaseException | None = None
    printed: str = ""
    requests: list = field(default_factory=list)

    @property
    def bodies(self):
        return [r["body"] or {} for r in self.requests]


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def call_learner(run, func, *args, **kwargs):
    """func(*args, **kwargs) into run.value / run.error / run.printed. A function that isn't
    written yet is explained, naming its task."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            run.value = func(*args, **kwargs)
    except NotImplementedError as exc:
        where = raised_in(exc) or ""
        task, see = OWNER.get(where, ("", PROJECT))
        fail(f"{run.what} uses {where}(), which isn't written yet. Replace its "
             f"`raise NotImplementedError` line with your code{' (' + task + ')' if task else ''}.",
             see=see)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained by the caller
        run.error = exc
    run.printed = out.getvalue().strip()
    return run


def client_for(llm, limit=CALL_LIMIT):
    """A client for the fake model that refuses to send more than `limit` requests."""
    sent = []

    def count(request):
        if len(sent) >= limit:
            raise TooManyCalls(f"more than {limit} model calls")
        sent.append(request.url.path)

    return httpx.Client(base_url=llm.base_url, timeout=10,
                        headers={"Authorization": f"Bearer {KEY}"},
                        event_hooks={"request": [count]})


def run_local(what, func, *args, **kwargs) -> Run:
    """Call a learner function that needs no model."""
    run = call_learner(Run(what=what), func, *args, **kwargs)
    if run.error is not None:
        explain_crash(run)
    return run


@contextlib.contextmanager
def model(limit=CALL_LIMIT):
    """A fresh fake model and a client for it: `with model() as (llm, client):`."""
    with fake_llm(api_key=KEY) as llm, client_for(llm, limit) as client:
        yield llm, client


def run_with(llm, client, what, func, *args, explain=True, **kwargs) -> Run:
    """func(client, MODEL, ...) on a fake model that's already running; run.requests are the
    requests this call sent."""
    before = len(llm.model_requests)
    run = call_learner(Run(what=what), func, client, MODEL, *args, **kwargs)
    run.requests = list(llm.model_requests[before:])
    if explain and run.error is not None:
        explain_crash(run)
    expect_no_seed(run)
    return run


def run_with_model(what, func, *args, **kwargs) -> Run:
    """func(client, MODEL, ...) on a fresh fake model."""
    with model() as (llm, client):
        return run_with(llm, client, what, func, *args, **kwargs)


def expect_no_seed(run):
    for body in run.bodies:
        if "seed" in body:
            fail(f"{run.what} sent \"seed\" in its request. Gemini's OpenAI-compatible API rejects "
                 "it with a 400, so your live run would fail: leave it out. Use chat() and "
                 "chat_json() from shared.py, which never send it.", see=GIVEN)


def explain_crash(run):
    """Fail with the best explanation of an error the learner's code raised."""
    exc = run.error
    name = type(exc).__name__
    message = str(exc)
    head = f"{run.what} crashed with {name}: {message[:400]}\n"
    if isinstance(exc, TooManyCalls):
        fail(f"{run.what} kept calling the model: more than {CALL_LIMIT} calls, and it hadn't "
             "stopped. A loop in a graph only ends when a routing function sends it to END. Does "
             "route() send it to END when the last message has no tool calls, or when "
             "state[\"calls\"] reaches MAX_STEPS? Does the agent node add 1 to \"calls\"?",
             see=LOOP)
    if name == "GraphRecursionError":
        fail(head + "The graph went round and round and never reached END. A routing function "
             "decides when it stops: route() must send it to END when the model stops asking for "
             "tools or the calls reach MAX_STEPS, and pick_next() when the supervisor is done.",
             see=LOOP)
    if name == "InvalidUpdateError" or "Expected dict" in message:
        fail(head + "A node gives back a dictionary of updates: only the keys it changes, like "
             "{\"messages\": [message], \"calls\": state[\"calls\"] + 1}.", see=NODES)
    if name == "AgentError":
        m = re.match(r"the model API answered (\d+)", message)
        if m and m.group(1) == "400" and "response_format" in message:
            fail(head + "The model API refused your schema. A strict schema needs "
                 "\"additionalProperties\": False on each object, and every key of "
                 "\"properties\" listed in \"required\".", see=ROUTING)
        if m and m.group(1) == "400":
            fail(head + "The model API refused the request. Read its message above. Each message "
                 "must be a dictionary with a \"role\" and a \"content\"; after an assistant "
                 "message that asks for tools comes one tool message per call: keep the messages "
                 "in order with the operator.add reducer.", see=STATE)
        if m:
            fail(head + "The model API said no. Read its message above.", see=READING)
        if "isn't JSON" in message:
            fail(head + "The supervisor asked for JSON but didn't get it. Ask with "
                 "chat_json(client, model, messages, \"route\", ROUTE).", see=ROUTING)
    if isinstance(exc, AttributeError):
        if "'StateGraph' object has no attribute" in message:
            fail(head + "A StateGraph is the plan of a graph: it can't run until you compile it. "
                 "End build_agent() and build_team() with `return graph.compile()`.", see=NODES)
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", message)
        if m and m.group(1) in ("AIMessage", "HumanMessage", "ToolMessage", "SystemMessage"):
            fail(head + "Your messages became LangChain message objects. That's what the "
                 "add_messages reducer does: use Annotated[list, operator.add] for \"messages\", "
                 "so they stay the dictionaries the model API sends.", see=STATE)
        if m and m.group(1) == "dict":
            fail(head + f"Messages and the state are dictionaries: use square brackets, "
                 f"[\"{m.group(2)}\"], not a dot.", see=STATE)
    if isinstance(exc, TypeError):
        if "is not JSON serializable" in message and "Message" in message:
            fail(head + "Your messages became LangChain message objects, which the model API "
                 "can't read. That's what the add_messages reducer does: use "
                 "Annotated[list, operator.add] for \"messages\".", see=STATE)
        if "can only concatenate list" in message:
            fail(head + "A key with the operator.add reducer adds lists together, so a node must "
                 "give back a LIST for it: {\"messages\": [message]}, not {\"messages\": message}.",
                 see=STATE)
        if "unexpected keyword argument" in message or "positional argument" in message:
            fail(head + "Keep each def line as the starter has it: build_agent(client, model), "
                 "ask(client, model, task, system=AGENT_SYSTEM), build_team(client, model, "
                 "checkpointer=None), run_team(client, model, task, decide=auto_approve, "
                 "thread_id=None). A node takes one argument, the state.", see=FUNCTIONS_SECTION)
        if "NoneType" in message:
            fail(head + "Something is still None. Did you fill in ROUTE (Task 2)? Do your "
                 "functions return their result, rather than print it?", see=PROJECT)
    if isinstance(exc, RuntimeError) and "without checkpointer" in message:
        fail(head + "Resuming needs the graph's saved state: compile the team with a "
             "checkpointer, build_team(client, model, checkpointer=InMemorySaver()), and pass "
             "it on: graph.compile(checkpointer=checkpointer).", see=HUMAN)
    if isinstance(exc, ValueError) and "thread_id" in message:
        fail(head + "A graph with a checkpointer needs a thread id in its config: "
             "config = {\"configurable\": {\"thread_id\": ...}}, passed to every invoke().",
             see=HUMAN)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else None
        if key in NODE_NAMES or key == "__end__":
            fail(head + f"A routing function gave back {key!r}, and there's no node with that "
                 "name in the graph. It must give back the name of a node you added, or END.",
                 see=NODES)
        if key in STATE_KEYS:
            fail(head + f"The state has no {key!r}. Start the graph with every key it reads: "
                 "for the agent, {\"messages\": [...], \"steps\": [], \"calls\": 0}; for the team, "
                 "start_team(task). When you resume, use the same thread_id, so the graph finds "
                 "its saved state.", see=STATE)
        if key in ("tool_calls", "content"):
            fail(head + f"Not every message has {key!r}: read it with "
                 f".get(\"{key}\"), like state[\"messages\"][-1].get(\"tool_calls\").", see=LOOP)
        if key in ("action", "answer", "draft"):
            fail(head + "decide() gives back {\"action\": \"approve\"} or {\"action\": \"edit\", "
                 "\"answer\": ...}, and the approve node reads it; interrupt() hands the node "
                 "what you resumed with.", see=HUMAN)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        missing = m.group(1) if m else ""
        if missing in ("operator", "Annotated", "TypedDict", "StateGraph", "START", "END",
                       "interrupt", "Command", "InMemorySaver", "uuid", "chat", "chat_json",
                       "run_tool", "TOOLS", "check_run", "ask", "approve"):
            fail(head + f"{missing} isn't defined. Keep the import lines at the top of the file, "
                 "as the starter has them, and write every function at the left edge.",
                 see=PROJECT)
    if httpx is not None and isinstance(exc, httpx.HTTPError):
        fail(head + "Send every request through the client you were given, with chat() or "
             "chat_json().", see=GIVEN)
    fail(head + "Try the same call yourself: start the fake model (uv run course fake-llm "
         f"{SLUG}), then run `uv run python -i work/{SLUG}/graph.py` and read the error from the "
         "bottom up.", see=READING)


# ---------------------------------------------------------------------------------------------
# Looking at a compiled graph


def graph_shape(graph, what, see):
    """The nodes and edges of a compiled graph: ({names}, {(source, target, conditional)})."""
    if type(graph).__name__ == "StateGraph":
        fail(f"{what} gave back the StateGraph itself. It can't run until it's compiled: end with "
             "`return graph.compile()`.", see=see)
    if not (hasattr(graph, "get_graph") and hasattr(graph, "invoke")):
        fail(f"{what} gave back {type(graph).__name__} {str(graph)[:100]}, but it should give back "
             "the compiled graph: `return graph.compile()`.", see=see)
    drawn = graph.get_graph()
    nodes = set(drawn.nodes) - {"__start__", "__end__"}
    edges = {(e.source, e.target, bool(e.conditional)) for e in drawn.edges}
    return nodes, edges


def reducer_of(state_class, key):
    """The reducer on a TypedDict key, or None."""
    hints = typing.get_type_hints(state_class, include_extras=True)
    hint = hints.get(key)
    meta = getattr(hint, "__metadata__", ())
    return meta[0] if meta else None


def uses_add(state_class, key):
    return reducer_of(state_class, key) is operator.add


def system_of(body):
    for message in body.get("messages") or []:
        if isinstance(message, dict) and message.get("role") == "system":
            return message.get("content") or ""
    return ""


def last_user(body):
    users = [m for m in body.get("messages") or [] if isinstance(m, dict) and m.get("role") == "user"]
    return (users[-1].get("content") or "") if users else ""
