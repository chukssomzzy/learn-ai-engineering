"""Shared helpers for this module's task checks (not a test file itself).

The learner writes two files: server.py (an MCP server) and agent.py (an MCP client and the
agent that uses it). The checks talk to them the way MCP does:

- The learner's server is loaded here and reached through the SDK's in-process client
  (`mcp.Client(server.mcp)`): the same requests and results as over stdio, without starting a
  process for every check. Its search uses the course's own copy of the given index
  (modules/llm-mcp/starter/index.py), built once per check run: the embedding model is real.
  One check per task that needs it also starts the server over stdio, as a real client does.
- The learner's client functions get a session to a small server of the checks' own (`stub`),
  whose tools, resource and prompt give known results. So a check can tell that the tools came
  from list_tools() and the results from call_tool(), not from code that went around MCP.
- Every model call goes to the course's fake model (src/course/fake_llm.py, with this module's
  fake_llm.json) on a free port. It records every request: the checks judge what was SENT.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import functools
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass, field
from typing import Annotated
from unittest import mock

from course.testing import FriendlyFailure, fail, fake_llm, load_solution, module_dir, work_dir

try:
    import httpx
    from mcp import Client, ClientSession, StdioServerParameters, stdio_client
    from mcp.server.mcpserver import MCPServer
    from mcp.types import ToolAnnotations
    from pydantic import Field
except ImportError:  # explained by agent() and server(), so every check says the same thing
    httpx = None

KEY = "course-test-key"
MODEL = "course-model"

# Lesson anchors
WHAT = "lesson.md#what-mcp-is"
TRANSPORTS = "lesson.md#transports-stdio-and-streamable-http"
JSONRPC = "lesson.md#json-rpc-underneath"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
GIVEN_CODE = "lesson.md#the-code-youre-given"
WRITING = "lesson.md#writing-a-server"
CLIENT = "lesson.md#talking-to-a-server-as-a-client"
MODEL_TOOLS = "lesson.md#from-mcp-tools-to-model-tools"
RESOURCES = "lesson.md#resources-and-prompts"
SECURITY = "lesson.md#security"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-expose-the-course-search-as-an-mcp-server"
TASK2 = "lesson.md#task-2-call-it-from-your-agent"
TASK3 = "lesson.md#task-3-add-a-resource-and-a-prompt"
TASK4 = "lesson.md#task-4-run-it-on-a-real-model"
TASK5 = "lesson.md#task-5-ask-before-a-risky-tool-runs"

# The tasks, and what the fake model answers when the text it needs reached it through a tool
# (modules/llm-mcp/fake_llm.json). RESET and TASKS are t01 and t09 of data/agent-tasks.jsonl.
RESET = ("Which lesson explains how to get back a commit you reset away, and what command shows "
         "the lost commit?")
RESET_ANSWER = ("The *Undo anything: reflog and cherry-pick* lesson (git-undo) explains it. A commit "
                "you reset away isn't deleted: `git reflog`, Git's flight recorder, still lists it, "
                "so you can find its hash and bring it back.")
RESET_QUERY = "get back a commit after git reset"
TASKS = "List the titles of every task in the project of the lesson about merge conflicts."
HEADING = "What is the first heading of the git-undo lesson?"
HEADING_ANSWER = ("The git-undo lesson starts with the heading \"Undo anything: reflog and "
                  "cherry-pick\".")
PLAN = "/plan merge conflicts"
PLAN_ANSWER = ("A study plan for merge conflicts:\n1. Read *Branches* (git-branches) to see how a "
               "merge joins two branches.\n2. Read *Merge conflicts* (git-conflicts): why Git "
               "stops, and how to read the markers.\n3. Do the git-conflicts project, which "
               "resolves four conflicts in a practice repo.")
ATTACHED = "@git-undo What is the first heading of this lesson?"
ATTACHED_ANSWER = ("The lesson you attached, git-undo, starts with the heading \"Undo anything: "
                   "reflog and cherry-pick\".")
NOTE = "Save a note called reflog that says: git reflog lists every commit HEAD has pointed at."
NOTE_SAVED = "Done: your note reflog is saved."
NOTE_DECLINED = "OK: I didn't save the note."
NO_TOOLS = "I can't look anything up: no tools came with this request."

QUERY = "How do I undo my last commit?"
SLUGS = ("git-commits", "git-branches", "git-undo", "git-conflicts", "python-functions",
         "python-dicts", "python-errors", "python-testing")
NO_LESSON = ("No lesson called 'gti-undo'. Lessons: git-commits, git-branches, git-undo, "
             "git-conflicts, python-functions, python-dicts, python-errors, python-testing.")
RESULT_KEYS = {"id", "lesson", "title", "score", "text"}

# Which task each function of agent.py belongs to, for "not written yet" messages.
OWNER = {name: ("Task 2", TASK2) for name in (
    "server_params", "to_openai_tool", "list_openai_tools", "call_tool", "answer_all", "run")}
OWNER.update({"lesson_list": ("Task 3", TASK3), "lesson_resource": ("Task 3", TASK3),
              "prompt_text": ("Task 3", TASK3),
              "is_risky": ("Task 5", TASK5)})
AGENT_GIVEN = ("AgentError", "chat", "connect", "run_agent", "show", "first_error", "SYSTEM",
               "PASSED_ON", "HERE", "MAX_STEPS")
SERVER_GIVEN = ("mcp", "get_index", "lesson_slugs", "NOTES")


def first_error(err):
    """The first real error inside an ExceptionGroup (a task group wraps errors in one)."""
    while isinstance(err, BaseExceptionGroup) and err.exceptions:
        err = err.exceptions[0]
    return err


def check_packages():
    if httpx is None:
        fail("httpx or mcp isn't installed in the course's environment. In the terminal, in the "
             "course folder, run `uv sync`, then check again.", see=FAKE)


# ---------------------------------------------------------------------------------------------
# The given index: the course's own copy, built once per check run


_given = None
_index = None


def given():
    """The course's copy of index.py, registered as `index`, so the learner's
    `from index import ...` gets it too: the checks never depend on edits to index.py."""
    global _given
    if _given is None:
        path = module_dir() / "starter" / "index.py"
        spec = importlib.util.spec_from_file_location("index", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        # It sits in modules/llm-mcp/starter/, not work/llm-mcp/: point it at the course's corpus.
        module.CORPUS = module_dir().parent.parent / "data" / "course-lessons.jsonl"
        _given = module
    sys.modules["index"] = _given
    return _given


def index():
    """The whole corpus, chunked and embedded (once: it takes a few seconds)."""
    global _index
    if _index is None:
        try:
            _index = given().build_index()
        except SystemExit as stop:  # index.py's own message: the packages aren't installed
            fail(str(stop), see=GIVEN_CODE)
    return _index


def reference(query, k=3):
    """The ids of the k chunks the given search() ranks first."""
    return [chunk["id"] for _, chunk in given().search(index(), query, k)]


def lessons():
    return {lesson["slug"]: lesson for lesson in given().load_lessons()}


def chunk(chunk_id):
    slug = chunk_id.split("#")[0]
    return next(c for c in given().chunk_lesson(lessons()[slug]) if c["id"] == chunk_id)


# ---------------------------------------------------------------------------------------------
# Loading the learner's files


def source(name):
    try:
        return (work_dir() / name).read_text()
    except OSError:
        return ""


def explain_missing_package(failure, see):
    m = re.search(r"No module named '([\w.]+)'", failure.friendly)
    if m and m.group(1) == "mcp.server.fastmcp":
        fail("Your file imports mcp.server.fastmcp, from version 1 of the MCP SDK. Version 2, "
             "which the course uses, renamed FastMCP: `from mcp.server.mcpserver import "
             "MCPServer`, as the starter has it.", see=WRITING)
    if m and m.group(1).split(".")[0] in ("mcp", "httpx", "dotenv", "pydantic"):
        fail(f"Your file crashed while loading: No module named '{m.group(1)}'. In the course "
             "folder run `uv sync`, and run your code with `uv run python ...`.", see=see)
    if m and m.group(1) == "index":
        fail("Your server.py can't find index.py. Keep `from index import build_index, "
             "load_lessons, search` as the starter has it, and index.py next to server.py.",
             see=GIVEN_CODE)


def no_stdout_prints(see):
    """server.py must never print() to stdout: stdout carries the client's messages."""
    try:
        tree = ast.parse(source("server.py"))
    except SyntaxError:
        return
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "print"
                and not any(kw.arg == "file" for kw in node.keywords)):
            fail(f"Your server.py calls print() on line {node.lineno}. A stdio server's stdout "
                 "carries its messages to the client, so a printed line breaks them. Delete it, or "
                 "print to stderr: print(..., file=sys.stderr).", see=TRANSPORTS)


_server = None
_server_key = None


def server(searching=False):
    """The learner's server.py, loaded once per check run (again if the file changed). With
    searching=True its index is the checks' own, so a search doesn't embed the corpus twice."""
    global _server, _server_key
    check_packages()
    key = (str(work_dir()), source("server.py"))
    if _server is None or _server_key != key:
        _server = None
        given()
        try:
            module = load_solution("server.py")
        except FriendlyFailure as failure:
            explain_missing_package(failure, WRITING)
            raise
        for name in SERVER_GIVEN:
            if not hasattr(module, name):
                fail(f"Your server.py has no {name}. It came with the starter file: keep it as it "
                     "was.", see=PROJECT)
        if not isinstance(module.mcp, MCPServer):
            fail(f"In your server.py, mcp should be the server, MCPServer(\"course-search\"), but "
                 f"it's {type(module.mcp).__name__}. Keep the starter's line "
                 "`mcp = MCPServer(\"course-search\")`.", see=WRITING)
        _server, _server_key = module, key
    if searching and getattr(_server, "_index", None) is None:
        _server._index = index()
    return _server


def agent():
    """agent.py, loaded fresh."""
    check_packages()
    try:
        module = load_solution("agent.py")
    except FriendlyFailure as failure:
        explain_missing_package(failure, CLIENT)
        raise
    for name in AGENT_GIVEN:
        if not hasattr(module, name):
            fail(f"Your agent.py has no {name}. It came with the starter file: keep it as it was.",
                 see=PROJECT)
    return module


def get_function(module, name, file="agent.py"):
    func = getattr(module, name, None)
    if func is None or not callable(func):
        if re.search(rf"^[ \t]+(async )?def {name}\(", source(file), re.MULTILINE):
            fail(f"Your {file} has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move it to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        task, see = OWNER.get(name, ("", PROJECT))
        fail(f"I can't find a function called {name} in your {file}. {task} asks you to write it: "
             f"keep the name exactly {name}.", see=see)
    return func


def expect_async(func, name, see):
    if not asyncio.iscoroutinefunction(func):
        fail(f"{name} should be `async def {name}(...)`: it awaits the session, which only works "
             "inside an async function. Keep the def line as the starter has it.",
             see=FUNCTIONS_SECTION)


# ---------------------------------------------------------------------------------------------
# The checks' own server: known tools, results, resource and prompt


RESET_HITS = [("git-undo#8", 0.8104), ("git-undo#17", 0.7899), ("git-undo#1", 0.7842)]
CONFLICT_HITS = [("git-conflicts#18", 0.7883), ("git-conflicts#0", 0.7842),
                 ("git-conflicts#24", 0.7707)]
STUB_LESSONS = ("git-commits: Commits and history\ngit-undo: Undo anything: reflog and "
                "cherry-pick\ngit-conflicts: Merge conflicts\n(this list comes from the checks' "
                "own server)")


# lesson://git-undo on the checks' server: the real first heading (the fake model answers when
# it arrives in the task), then a line only this server has.
STUB_LESSON = ("# Undo anything: reflog and cherry-pick\n\n(This is lesson://git-undo from the checks' "
               "own server.)")


def stub_prompt(topic):
    return (f"Make a study plan for {topic}: this prompt comes from the checks' own server. "
            "Search the lessons first.")


def hits(pairs, k=3):
    """Search results in the shared shape, for these (chunk id, score) pairs."""
    found = []
    for chunk_id, score in pairs[:k]:
        c = chunk(chunk_id)
        found.append({"id": c["id"], "lesson": c["lesson"], "title": c["title"], "score": score,
                      "text": c["text"]})
    return found


@dataclass
class Stub:
    server: object
    calls: list = field(default_factory=list)


def stub():
    """A small MCP server with the agent's two tools (giving known results), one more tool, a
    risky tool, a resource, a resource template and a prompt. Its calls are recorded."""
    check_packages()
    made = Stub(MCPServer("checks-stub"))
    mcp = made.server
    read_only = ToolAnnotations(read_only_hint=True)

    @mcp.tool(annotations=read_only)
    def search_lessons(query: Annotated[str, Field(description="What to look for")],
                       k: Annotated[int, Field(description="How many chunks (default 3)")] = 3,
                       ) -> list[dict]:
        """Search the course lessons (the checks' copy). Best first."""
        made.calls.append(("search_lessons", {"query": query, "k": k}))
        return hits(CONFLICT_HITS if "conflict" in query.lower() else RESET_HITS, k)

    @mcp.tool(annotations=read_only)
    def read_lesson(lesson: Annotated[str, Field(description="The lesson's slug")]) -> str:
        """The whole text of one lesson (the checks' copy)."""
        made.calls.append(("read_lesson", {"lesson": lesson}))
        found = lessons().get(lesson)
        return found["text"] if found else f"No lesson called {lesson!r}."

    @mcp.tool(annotations=read_only)
    def count_words(text: Annotated[str, Field(description="Any text")]) -> int:
        """How many words a text has (a tool only the checks' server has)."""
        made.calls.append(("count_words", {"text": text}))
        return len(text.split())

    @mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True))
    def save_note(title: str, text: str) -> str:
        """Save a note (the checks' copy: it saves nothing)."""
        made.calls.append(("save_note", {"title": title, "text": text}))
        return f"Saved {title}.md in work/llm-mcp/notes/."

    @mcp.resource("lessons://list")
    def list_lessons() -> str:
        """The lessons (the checks' list)."""
        return STUB_LESSONS

    @mcp.resource("lesson://{slug}")
    def lesson_text(slug: str) -> str:
        """One lesson (the checks' copy: only git-undo)."""
        made.calls.append(("lesson://", {"slug": slug}))
        return STUB_LESSON if slug == "git-undo" else f"No lesson called {slug!r}."

    @mcp.prompt()
    def study_plan(topic: str) -> str:
        """A study plan (the checks' prompt)."""
        return stub_prompt(topic)

    return made


def to_openai(tool):
    """What a tool definition should be."""
    return {"type": "function", "function": {"name": tool.name, "description": tool.description or "",
                                             "parameters": tool.input_schema}}


# ---------------------------------------------------------------------------------------------
# Running the learner's code


@dataclass
class Run:
    what: str
    value: object = None
    error: BaseException | None = None
    printed: str = ""
    requests: list = field(default_factory=list)
    asked: list = field(default_factory=list)
    stderr: str = ""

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


def drive(what, body, *, with_model=False, answers=(), timeout=120, module=None):
    """Run `await body(client)` (client: an httpx.AsyncClient for a fresh fake model when
    with_model, else None) and catch what the learner's code does. input() answers come from
    `answers` ("y" once they run out: only Task 5's checks care about the asking, so a client
    that already asks never fails an earlier task for it), and each question is recorded. If
    `module` is the learner's agent, its stdio_client keeps the server's stderr for the messages."""
    check_packages()
    run = Run(what=what)
    replies = list(answers)
    errlog = tempfile.TemporaryFile(mode="w+")

    def fake_input(prompt=""):
        run.asked.append(str(prompt))
        return replies.pop(0) if replies else "y"

    async def go(llm):
        if llm is None:
            return await asyncio.wait_for(body(None), timeout)
        async with httpx.AsyncClient(base_url=llm.base_url, timeout=30,
                                     headers={"Authorization": f"Bearer {KEY}"}) as client:
            return await asyncio.wait_for(body(client), timeout)

    out = io.StringIO()
    patches = [mock.patch("builtins.input", fake_input)]
    if module is not None and getattr(module, "stdio_client", None) is stdio_client:
        patches.append(mock.patch.object(module, "stdio_client",
                                         functools.partial(stdio_client, errlog=errlog)))
    try:
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            stack.enter_context(contextlib.redirect_stdout(out))
            if with_model:
                with fake_llm(api_key=KEY) as llm:
                    try:
                        run.value = asyncio.run(go(llm))
                    finally:
                        run.requests = list(llm.model_requests)
            else:
                run.value = asyncio.run(go(None))
    except FriendlyFailure:
        raise
    except BaseException as exc:  # noqa: BLE001 - the learner's error, explained below
        exc = first_error(exc)
        if isinstance(exc, FriendlyFailure):
            raise exc from None
        if isinstance(exc, KeyboardInterrupt):
            raise
        if isinstance(exc, NotImplementedError):
            where = raised_in(exc) or ""
            task, see = OWNER.get(where, ("", PROJECT))
            used = (f"{where}() isn't written yet" if what.startswith(f"{where}(") else
                    f"{what} uses {where}(), which isn't written yet")
            fail(f"{used}. Replace its `raise NotImplementedError` line with your "
                 f"code{' (' + task + ')' if task else ''}.", see=see)
        run.error = exc
    finally:
        errlog.seek(0)
        run.stderr = errlog.read()
        errlog.close()
    run.printed = out.getvalue().strip()
    if run.error is not None:
        explain_crash(run)
    return run


def last_lines(text, n=6):
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return "\n".join(lines[-n:])


def explain_crash(run):
    """Fail with the best explanation of an error the learner's code raised."""
    exc = run.error
    message = str(exc)
    head = f"{run.what} crashed with {type(exc).__name__}: {message[:400]}\n"
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
        fail(f"{run.what} didn't finish within a couple of minutes. Is a loop waiting for "
             "something that never comes? Try the same thing yourself (see Try your function).",
             see=TRY)
    if type(exc).__name__ == "MCPError" and "Connection closed" in message:
        why = last_lines(run.stderr)
        fail(head + "Your server stopped before it answered. " + (
            f"It said:\n{why}\n" if why else
            "Is `mcp.run()` still at the bottom of server.py, under `if __name__ == \"__main__\":`? ")
            + "Run `uv run python work/llm-mcp/server.py` yourself to see its error.", see=READING)
    if type(exc).__name__ == "MCPError" and re.match(r"Unknown (resource|prompt)", message):
        fail(head + "Your agent asked your server for a resource or prompt the server doesn't "
             "have. Task 3 adds lessons://list and study_plan to server.py, and lesson://{slug}: "
             "write those too, with exactly those names.", see=TASK3)
    if type(exc).__name__ == "AgentError":
        m = re.match(r"the model API answered (\d+)", message)
        if m and m.group(1) == "400":
            fail(head + "The model API refused the request. Read its message above. Each tool "
                 "definition must be {\"type\": \"function\", \"function\": {\"name\", "
                 "\"description\", \"parameters\"}}, with the tool's input_schema as parameters.",
                 see=MODEL_TOOLS)
        fail(head + "The model API said no. Read its message above.", see=READING)
    if isinstance(exc, AttributeError):
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", message)
        if m and m.group(2) in ("inputSchema", "isError", "structuredContent", "mimeType",
                                "uriTemplate"):
            snake = re.sub(r"([A-Z])", lambda x: "_" + x.group(1).lower(), m.group(2))
            fail(head + f"Version 2 of the MCP SDK spells it {snake}, in snake_case: tutorials for "
                 f"version 1 write {m.group(2)}.", see=CLIENT)
        if m and m.group(1) == "NoneType" and m.group(2) == "get":
            fail(head + "result.structured_content is None for an error result (is_error), and "
                 "for a tool that gives back no data. Check that first, and send back the text of "
                 "its content blocks.", see=MODEL_TOOLS)
        if m and m.group(1) == "coroutine":
            fail(head + "That's a coroutine, not its result: you called an async function without "
                 "`await`. Write `await session.list_tools()`, `await session.call_tool(...)`.",
                 see=FUNCTIONS_SECTION)
        if m and m.group(1) == "dict" and m.group(2) in ("name", "description", "input_schema"):
            fail(head + "A tool from session.list_tools() is an object: tool.name, "
                 "tool.description, tool.input_schema. The tool definition you build is a "
                 "dictionary.", see=MODEL_TOOLS)
        if m and m.group(1) == "ListToolsResult":
            fail(head + "session.list_tools() gives back a result whose .tools is the list: "
                 "for tool in listed.tools.", see=CLIENT)
        if m and m.group(1) in ("str", "dict") and m.group(2) in ("tools", "content", "contents",
                                                                   "messages"):
            fail(head + "Something that should be a session result is text or a dictionary. Await "
                 "the session's method and use what it gives back.", see=CLIENT)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        if name in ("lesson_list", "lesson_resource", "prompt_text"):
            fail(head + f"Task 3 asks you to write {name}(...) in agent.py, as an async function.",
                 see=TASK3)
        if name == "is_risky":
            fail(head + "Task 5 asks you to write is_risky(tool) in agent.py.", see=TASK5)
        if name in ("json", "os", "sys", "asyncio", "stdio_client", "ClientSession",
                    "StdioServerParameters", "httpx"):
            fail(head + f"Keep the import lines at the top of the file, as the starter has them: "
                 f"{name} comes from there.", see=PROJECT)
    if isinstance(exc, TypeError):
        if "can't be used in 'await' expression" in message:
            fail(head + "You awaited something that isn't async. Only the session's methods and "
                 "your async def functions take `await`.", see=FUNCTIONS_SECTION)
        if "not JSON serializable" in message:
            fail(head + "The tool definitions and messages must be plain JSON: dictionaries, lists, "
                 "text and numbers. Build them from tool.name, tool.description and "
                 "tool.input_schema, not the tool object itself.", see=MODEL_TOOLS)
        if "unexpected keyword argument" in message or "positional argument" in message:
            fail(head + "Keep each def line as the starter has it, and pass the arguments in the "
                 "order the lesson shows, e.g. run_agent(client, model, task, session, tools).",
                 see=FUNCTIONS_SECTION)
        if "NoneType" in message and "subscriptable" in message:
            fail(head + "Something is None. An error result (is_error) has no structured_content: "
                 "send back its text instead.", see=MODEL_TOOLS)
        if "'coroutine' object" in message:
            fail(head + "That's a coroutine, not its result: you called an async function without "
                 "`await`.", see=FUNCTIONS_SECTION)
    if isinstance(exc, RuntimeError) and "cannot be called from a running event loop" in message:
        fail(head + "Never call asyncio.run() inside async code: use `await` there.",
             see=FUNCTIONS_SECTION)
    if httpx is not None and isinstance(exc, httpx.HTTPError):
        fail(head + "Send the request through the client you were given, with "
             "chat(client, model, messages, tools).", see=GIVEN_CODE)
    if isinstance(exc, (FileNotFoundError, OSError)) and "server.py" in message:
        fail(head + "The server couldn't start. server_params() should run sys.executable with "
             "the full path to server.py: str(HERE / \"server.py\").", see=CLIENT)
    fail(head + "Try the same call yourself: start the fake model (uv run course fake-llm "
         "llm-mcp), then run `uv run python work/llm-mcp/agent.py \"What is the first heading of "
         "the git-undo lesson?\"` and read the error from the bottom up.", see=READING)


async def in_process(target, work):
    """await work(session) with a session to `target` (an MCPServer), in this process."""
    async with Client(target) as connected:
        return await work(connected.session)


def server_call(module, work, what, timeout=120):
    """Run work(session) against the learner's server, in process. A tool that crashes comes
    back as an error result, which the caller explains."""
    return drive(what, lambda _client: in_process(module.mcp, work), timeout=timeout)


def stdio_params(extra_env=None):
    """How the checks start the learner's server: as a client does, over stdio."""
    env = {name: os.environ[name] for name in ("HF_HOME", "HF_HUB_OFFLINE", "COURSE_TORCH_THREADS",
                                               "PYTHONPATH") if os.environ.get(name)}
    return StdioServerParameters(command=sys.executable, args=[str(work_dir() / "server.py")],
                                 cwd=str(work_dir()), env={**env, **(extra_env or {})})


async def over_stdio(work, errlog):
    async with stdio_client(stdio_params(), errlog=errlog) as (read, write), \
            ClientSession(read, write) as session:
        await session.initialize()
        return await work(session)


def stdio_call(work, what, timeout=120):
    """Run work(session) against the learner's server, started over stdio."""
    check_packages()
    run = Run(what=what)
    errlog = tempfile.TemporaryFile(mode="w+")
    try:
        run.value = asyncio.run(asyncio.wait_for(over_stdio(work, errlog), timeout))
    except BaseException as exc:  # noqa: BLE001
        run.error = first_error(exc)
        if isinstance(run.error, KeyboardInterrupt):
            raise
    errlog.seek(0)
    run.stderr = errlog.read()
    errlog.close()
    if run.error is not None:
        explain_crash(run)
    return run


# ---------------------------------------------------------------------------------------------
# Judging what came back


def texts(result):
    return "\n".join(getattr(block, "text", "") for block in result.content)


def tool_messages(body):
    return [m for m in body.get("messages") or [] if isinstance(m, dict) and m.get("role") == "tool"]


def no_seed(run, see):
    for body in run.bodies:
        if "seed" in body:
            fail(f"{run.what} sent \"seed\" to the model. Gemini's OpenAI-compatible API answers "
                 "400 to it: leave it out (the given chat() never sends it).", see=see)


def expect_results(run, n, see):
    got = run.value
    if not isinstance(got, list):
        fail(f"{run.what} gave back {str(got)[:150]!r}, but it should give back a list: one "
             "result from run_agent() for each task, in order.", see=see)
    if len(got) != n:
        fail(f"{run.what} gave back {len(got)} result(s) for {n} task(s): answer each task once, "
             "and give back every result, in order.", see=see)
    for item in got:
        if not isinstance(item, dict) or "answer" not in item:
            fail(f"{run.what} gave back {str(item)[:150]!r} for a task, but each result should be "
                 "what run_agent(...) gives back: {\"answer\": ..., \"steps\": [...], ...}.",
                 see=see)
    return got
