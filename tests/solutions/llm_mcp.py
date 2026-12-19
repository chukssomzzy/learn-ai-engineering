"""Reference solution for llm-mcp: the course search as an MCP server, and an agent that uses it
as an MCP client, built in 5 tasks (Tasks 1-4 required, 5 optional). Task 4 runs it on a real
model: its record is live_run.json.

The learner writes two files, server.py and agent.py: the starters with their parts filled in.
`build_server(**parts)` and `build_agent(**parts)` swap a part for other code, so a module test
can plant one mistake and keep everything else right. Each task's version of the parts that
change is here too, as the lesson builds them up.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVER_STARTER = (ROOT / "modules/llm-mcp/starter/server.py").read_text()
AGENT_STARTER = (ROOT / "modules/llm-mcp/starter/agent.py").read_text()
SERVER_FILE = "work/llm-mcp/server.py"
AGENT_FILE = "work/llm-mcp/agent.py"


def _between(text: str, start: str, end: str) -> str:
    return text[text.index(start):text.index(end)]


# What each starter has in place of each part, word for word.
SERVER_STUBS = {
    "tools": "# Task 1: the tools search_lessons and read_lesson, each with @mcp.tool() above it.\n",
    "resources": "# Task 3: the resources lessons://list and lesson://{slug}, and the prompt study_plan.\n",
    "save_note": "# Optional Task 5: the tool save_note.\n",
}

AGENT_STUBS = {
    "server_params": _between(AGENT_STARTER, "def server_params(", "def to_openai_tool("),
    "to_openai_tool": _between(AGENT_STARTER, "def to_openai_tool(", "async def list_openai_tools("),
    "list_openai_tools": _between(AGENT_STARTER, "async def list_openai_tools(", "async def call_tool("),
    "call_tool": _between(AGENT_STARTER, "async def call_tool(", "async def answer_all("),
    "answer_all": _between(AGENT_STARTER, "async def answer_all(", "async def run("),
    "run": _between(AGENT_STARTER, "async def run(", "# Task 3: lesson_list"),
    "task3": "# Task 3: lesson_list, lesson_resource and prompt_text go here.\n",
    "is_risky": "# Optional Task 5: is_risky goes here.\n",
}

# ---------------------------------------------------------------------------------------------
# server.py

TOOLS_TASK1 = '''@mcp.tool()
def search_lessons(
    query: Annotated[str, Field(description="What to look for")],
    k: Annotated[int, Field(description="How many chunks (default 3)")] = 3,
) -> list[dict]:
    """Search the course lessons. Returns the k chunks closest in meaning to the query, best first."""
    results = []
    for score, chunk in search(get_index(), query, k):
        results.append({"id": chunk["id"], "lesson": chunk["lesson"], "title": chunk["title"],
                        "score": round(score, 4), "text": chunk["text"]})
    return results


@mcp.tool()
def read_lesson(lesson: Annotated[str, Field(description="The lesson's slug")]) -> str:
    """The whole text of one lesson, by its slug (e.g. git-undo)."""
    for found in load_lessons():
        if found["slug"] == lesson:
            return found["text"]
    return f"No lesson called {lesson!r}. Lessons: {', '.join(lesson_slugs())}."
'''

# Optional Task 5 marks both tools read-only.
TOOLS = TOOLS_TASK1.replace("@mcp.tool()\n", "@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))\n")

RESOURCES = '''@mcp.resource("lessons://list")
def list_lessons() -> str:
    """Every lesson, one per line: its slug, then its title."""
    return "\\n".join(f"{lesson['slug']}: {lesson['title']}" for lesson in load_lessons())


@mcp.resource("lesson://{slug}")
def lesson_text(slug: str) -> str:
    """One lesson's whole text, by its slug."""
    return read_lesson(slug)


@mcp.prompt()
def study_plan(topic: str) -> str:
    """A short study plan for a topic, from the course lessons."""
    return (f"Make a short study plan for {topic}, from the course lessons. Search the lessons "
            "first, then give 3 numbered steps, each naming the lesson to read.")
'''

SAVE_NOTE = '''@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True))
def save_note(
    title: Annotated[str, Field(description="A short name for the note, like reflog")],
    text: Annotated[str, Field(description="What the note says")],
) -> str:
    """Save a note as a Markdown file in work/llm-mcp/notes/. A note with the same title is replaced."""
    name = "".join(c for c in title.lower() if c.isalnum() or c == "-") or "note"
    NOTES.mkdir(exist_ok=True)
    path = NOTES / f"{name}.md"
    path.write_text(text + "\\n", encoding="utf-8")
    return f"Saved {path.name} in work/llm-mcp/notes/."
'''

SERVER_PARTS = {"tools": TOOLS, "resources": RESOURCES, "save_note": SAVE_NOTE}
SERVER_TASK1 = dict(tools=TOOLS_TASK1)
SERVER_TASK3 = dict(SERVER_TASK1, resources=RESOURCES)

# ---------------------------------------------------------------------------------------------
# agent.py

SERVER_PARAMS = '''def server_params():
    env = {}
    for name in PASSED_ON:
        if os.environ.get(name):
            env[name] = os.environ[name]
    return StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")],
                                 cwd=str(HERE), env=env)


'''

TO_OPENAI_TOOL = '''def to_openai_tool(tool):
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description or "",
            "parameters": tool.input_schema,
        },
    }


'''

LIST_OPENAI_TOOLS = '''async def list_openai_tools(session):
    listed = await session.list_tools()
    return [to_openai_tool(tool) for tool in listed.tools]


'''

CALL_TOOL_TASK2 = '''async def call_tool(session, name, arguments):
    result = await session.call_tool(name, arguments)
    texts = [block.text for block in result.content if block.type == "text"]
    if result.is_error or result.structured_content is None:
        return "\\n".join(texts)
    value = result.structured_content.get("result", result.structured_content)
    if isinstance(value, str):
        return value
    return json.dumps(value)


'''

CALL_TOOL = '''async def call_tool(session, name, arguments):
    listed = await session.list_tools()
    for tool in listed.tools:
        if tool.name == name and is_risky(tool):
            answer = input(f"Run {name}({json.dumps(arguments)})? [y/N] ")
            if answer.strip().lower() not in ("y", "yes"):
                return f"The user said no, so {name} didn't run."
    result = await session.call_tool(name, arguments)
    texts = [block.text for block in result.content if block.type == "text"]
    if result.is_error or result.structured_content is None:
        return "\\n".join(texts)
    value = result.structured_content.get("result", result.structured_content)
    if isinstance(value, str):
        return value
    return json.dumps(value)


'''

ANSWER_ALL_TASK2 = '''async def answer_all(session, client, model, tasks):
    tools = await list_openai_tools(session)
    results = []
    for task in tasks:
        results.append(await run_agent(client, model, task, session, tools))
    return results


'''

ANSWER_ALL = '''async def answer_all(session, client, model, tasks):
    tools = await list_openai_tools(session)
    lessons = await lesson_list(session)
    system = f"{SYSTEM}\\n\\nThe lessons, as slug: title:\\n{lessons}"
    results = []
    for task in tasks:
        if task.startswith("/plan "):
            topic = task.removeprefix("/plan ").strip()
            task = await prompt_text(session, "study_plan", {"topic": topic})
        elif task.startswith("@"):
            slug, _, question = task.removeprefix("@").partition(" ")
            text = await lesson_resource(session, slug)
            task = f"{question}\\n\\nThe lesson {slug}:\\n{text}"
        results.append(await run_agent(client, model, task, session, tools, system=system))
    return results


'''

RUN = '''async def run(client, model, tasks):
    async with stdio_client(server_params()) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        return await answer_all(session, client, model, tasks)


'''

TASK3 = '''async def lesson_list(session):
    result = await session.read_resource("lessons://list")
    return result.contents[0].text


async def lesson_resource(session, slug):
    result = await session.read_resource(f"lesson://{slug}")
    return result.contents[0].text


async def prompt_text(session, name, arguments):
    result = await session.get_prompt(name, arguments)
    return result.messages[0].content.text


'''

IS_RISKY = '''def is_risky(tool):
    hints = tool.annotations
    if hints is None:
        return True
    if hints.read_only_hint:
        return False
    return hints.destructive_hint is not False


'''

AGENT_PARTS = {"server_params": SERVER_PARAMS, "to_openai_tool": TO_OPENAI_TOOL,
               "list_openai_tools": LIST_OPENAI_TOOLS, "call_tool": CALL_TOOL,
               "answer_all": ANSWER_ALL, "run": RUN, "task3": TASK3, "is_risky": IS_RISKY}
AGENT_TASK2 = dict(server_params=SERVER_PARAMS, to_openai_tool=TO_OPENAI_TOOL,
                   list_openai_tools=LIST_OPENAI_TOOLS, call_tool=CALL_TOOL_TASK2,
                   answer_all=ANSWER_ALL_TASK2, run=RUN)
AGENT_TASK3 = dict(AGENT_TASK2, answer_all=ANSWER_ALL, task3=TASK3)

# The files as each required task leaves them (Task 3 is everything required).
TASKS = {
    1: (SERVER_TASK1, {}),
    2: (SERVER_TASK1, AGENT_TASK2),
    3: (SERVER_TASK3, AGENT_TASK3),
}


def _build(starter: str, stubs: dict, parts: dict) -> str:
    unknown = set(parts) - set(stubs)
    assert not unknown, unknown
    text = starter
    for name, stub in stubs.items():
        if name in parts:
            assert stub in text, name
            text = text.replace(stub, parts[name], 1)
    return text


def build_server(**parts: str) -> str:
    """server.py: the starter, with these parts filled in (the starter's stubs for the rest)."""
    return _build(SERVER_STARTER, SERVER_STUBS, parts)


def build_agent(**parts: str) -> str:
    """agent.py: the starter, with these parts filled in (the starter's stubs for the rest)."""
    return _build(AGENT_STARTER, AGENT_STUBS, parts)


SERVER = build_server(**SERVER_PARTS)
AGENT = build_agent(**AGENT_PARTS)


def write(learner: Path, server: dict | None = None, agent: dict | None = None) -> None:
    """Write both files: the full solution, with some parts replaced."""
    (learner / SERVER_FILE).write_text(build_server(**{**SERVER_PARTS, **(server or {})}))
    (learner / AGENT_FILE).write_text(build_agent(**{**AGENT_PARTS, **(agent or {})}))


def write_task(learner: Path, n: int) -> None:
    """Write both files as Task n leaves them."""
    server, agent = TASKS[n]
    (learner / SERVER_FILE).write_text(build_server(**server))
    (learner / AGENT_FILE).write_text(build_agent(**agent))


LIVE = "work/llm-mcp/live_run.json"


def live_call(preview: str, *, status: int = 200, finish: str | None = "stop",
              model: str = "gemini-3.5-flash-lite", path: str = "/v1beta/openai/chat/completions",
              messages: int = 2) -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": path, "status": status, "model": model, "response_id": "resp-1",
            "finish_reason": finish if status == 200 else None,
            "usage": {"prompt_tokens": 600, "completion_tokens": 40, "total_tokens": 640},
            "reply_preview": preview, "seconds": 1.2, "message_count": messages}


# A good live run: t01 (search, answer) and t09 (search, read, answer).
LIVE_CALLS = [
    live_call('search_lessons({"query": "recover a commit after git reset"})', finish="tool_calls"),
    live_call("The git-undo lesson explains it: run `git reflog` to find the lost commit.", messages=4),
    live_call('search_lessons({"query": "merge conflicts project tasks"})', finish="tool_calls"),
    live_call('read_lesson({"lesson": "git-conflicts"})', finish="tool_calls", messages=4),
    live_call("The tasks are: Resolve your first conflict, Keep both changes, A conflict across "
              "two files, and Combine two edits into one line.", messages=6),
]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write work/llm-mcp/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-mcp", "when": "2026-12-18T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", LIVE], cwd=learner, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-4, as the lesson leaves them: Task 5 isn't done."""
    write_task(learner, 3)
    write_live_run(learner)
