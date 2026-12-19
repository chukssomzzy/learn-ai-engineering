"""Reference solution for llm-agent-frameworks: research agents in LangGraph, built in 5 tasks
(Tasks 1-4 required, 5 optional). Task 4 runs the team on a real model: its record is
live_run.json.

The learner's files are the starter's graph.py and compare.py with their parts filled in.
`build(**parts)` swaps a part of graph.py for other code, so a module test can plant one mistake
and keep everything else right. Each task's version of a part is here too, as the lesson builds
them up.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STARTER = (ROOT / "modules/llm-agent-frameworks/starter/graph.py").read_text()
COMPARE_STARTER = (ROOT / "modules/llm-agent-frameworks/starter/compare.py").read_text()
FILE = "work/llm-agent-frameworks/graph.py"
COMPARE_FILE = "work/llm-agent-frameworks/compare.py"


def _between(start: str, end: str) -> str:
    begin = STARTER.index(start)
    return STARTER[begin:STARTER.index(end, begin)]


# What the starter has in place of each part, word for word.
STUBS = {
    "agent_state": _between("class AgentState(TypedDict):", "def run_tools("),
    "run_tools": _between("def run_tools(", "def route("),
    "route": _between("def route(", "def build_agent("),
    "build_agent": _between("def build_agent(", "def ask("),
    "ask": _between("def ask(", "# Task 2: the JSON schema"),
    "route_schema": "ROUTE = None\n",
    "pick_next": _between("def pick_next(", "def build_team("),
    "build_team": _between("def build_team(", "# Task 3: write the approve node here."),
    "approve": "# Task 3: write the approve node here.\n",
    "run_team": _between("def run_team(", "# -----"),
}

AGENT_STATE = '''class AgentState(TypedDict):
    messages: Annotated[list, operator.add]  # the conversation: each node adds to it
    steps: Annotated[list, operator.add]  # every tool call, {"tool", "arguments", "result"}
    calls: int  # model calls so far


'''

RUN_TOOLS = '''def run_tools(state):
    messages = []
    steps = []
    for call in state["messages"][-1]["tool_calls"]:
        message, step = run_tool(call)
        messages.append(message)
        steps.append(step)
    return {"messages": messages, "steps": steps}


'''

ROUTE_FN = '''def route(state):
    if state["messages"][-1].get("tool_calls") and state["calls"] < MAX_STEPS:
        return "tools"
    return END


'''

BUILD_AGENT = '''def build_agent(client, model):
    def agent(state):
        message = chat(client, model, state["messages"], TOOLS)
        return {"messages": [message], "calls": state["calls"] + 1}

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent)
    graph.add_node("tools", run_tools)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route, ["tools", END])
    graph.add_edge("tools", "agent")
    return graph.compile()


'''

ASK = '''def ask(client, model, task, system=AGENT_SYSTEM):
    graph = build_agent(client, model)
    start = {"messages": [{"role": "system", "content": system},
                          {"role": "user", "content": task}],
             "steps": [], "calls": 0}
    state = graph.invoke(start)
    last = state["messages"][-1]
    answer = GAVE_UP if last.get("tool_calls") else last.get("content") or ""
    return {"answer": answer, "steps": state["steps"], "calls": state["calls"]}


'''

ROUTE_SCHEMA = '''ROUTE = {
    "type": "object",
    "properties": {
        "next": {"type": "string", "enum": ["researcher", "writer", "done"]},
        "reason": {"type": "string"},
    },
    "required": ["next", "reason"],
    "additionalProperties": False,
}
'''

PICK_NEXT_TASK2 = '''def pick_next(state):
    if state["next"] in ("researcher", "writer") and len(state["decisions"]) < MAX_ROUNDS:
        return state["next"]
    if not state["draft"]:
        return "writer"
    return END


'''

PICK_NEXT = PICK_NEXT_TASK2.replace("    return END\n", '    return "approve"\n')

_BUILD_TEAM = '''def build_team(client, model, checkpointer=None):
    def supervisor(state):
        messages = [{"role": "system", "content": SUPERVISOR_SYSTEM},
                    {"role": "user", "content": briefing(state)}]
        decision = chat_json(client, model, messages, "route", ROUTE)
        return {"next": decision["next"], "decisions": [decision], "calls": state["calls"] + 1}

    def researcher(state):
        result = ask(client, model, state["task"], system=RESEARCHER_SYSTEM)
        return {"notes": [result["answer"]], "steps": result["steps"],
                "calls": state["calls"] + result["calls"]}

    def writer(state):
        messages = [{"role": "system", "content": WRITER_SYSTEM},
                    {"role": "user", "content": briefing(state)}]
        message = chat(client, model, messages)
        return {"draft": message.get("content") or GAVE_UP, "calls": state["calls"] + 1}

    graph = StateGraph(TeamState)
    graph.add_node("supervisor", supervisor)
    graph.add_node("researcher", researcher)
    graph.add_node("writer", writer)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", pick_next, ["researcher", "writer", END])
    graph.add_edge("researcher", "supervisor")
    graph.add_edge("writer", "supervisor")
    return graph.compile(checkpointer=checkpointer)


'''

BUILD_TEAM_TASK2 = _BUILD_TEAM
BUILD_TEAM = _BUILD_TEAM.replace(
    '["researcher", "writer", END])\n',
    '["researcher", "writer", "approve"])\n',
).replace(
    '    graph.add_node("writer", writer)\n',
    '    graph.add_node("writer", writer)\n    graph.add_node("approve", approve)\n',
).replace(
    '    graph.add_edge("writer", "supervisor")\n',
    '    graph.add_edge("writer", "supervisor")\n    graph.add_edge("approve", END)\n',
)

APPROVE = '''def approve(state):
    decision = interrupt({"task": state["task"], "draft": state["draft"]})
    if decision["action"] == "edit":
        return {"answer": decision["answer"]}
    return {"answer": state["draft"]}


'''

RUN_TEAM_TASK2 = '''def run_team(client, model, task, decide=auto_approve, thread_id=None):
    graph = build_team(client, model)
    state = graph.invoke(start_team(task))
    return {"answer": state["draft"], "notes": state["notes"], "steps": state["steps"],
            "decisions": state["decisions"], "calls": state["calls"]}


'''

RUN_TEAM = '''def run_team(client, model, task, decide=auto_approve, thread_id=None):
    graph = build_team(client, model, checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": thread_id or str(uuid.uuid4())}}
    state = graph.invoke(start_team(task), config)
    while "__interrupt__" in state:
        request = state["__interrupt__"][0].value
        state = graph.invoke(Command(resume=decide(request)), config)
    return {"answer": state["answer"], "notes": state["notes"], "steps": state["steps"],
            "decisions": state["decisions"], "calls": state["calls"]}


'''

PARTS = {"agent_state": AGENT_STATE, "run_tools": RUN_TOOLS, "route": ROUTE_FN,
         "build_agent": BUILD_AGENT, "ask": ASK, "route_schema": ROUTE_SCHEMA,
         "pick_next": PICK_NEXT, "build_team": BUILD_TEAM, "approve": APPROVE,
         "run_team": RUN_TEAM}

# The file as each required task leaves it (Task 3 is everything required).
TASK1 = dict(agent_state=AGENT_STATE, run_tools=RUN_TOOLS, route=ROUTE_FN, build_agent=BUILD_AGENT,
             ask=ASK)
TASK2 = dict(TASK1, route_schema=ROUTE_SCHEMA, pick_next=PICK_NEXT_TASK2,
             build_team=BUILD_TEAM_TASK2, run_team=RUN_TEAM_TASK2)
TASK3 = dict(TASK2, pick_next=PICK_NEXT, build_team=BUILD_TEAM, approve=APPROVE, run_team=RUN_TEAM)


def build(**parts: str) -> str:
    """The learner's graph.py: the starter, with these parts filled in (stubs for the rest)."""
    unknown = set(parts) - set(STUBS)
    assert not unknown, unknown
    text = STARTER
    for name, stub in STUBS.items():
        if name in parts:
            assert stub in text, name
            text = text.replace(stub, parts[name], 1)
    return text


SOLUTION = build(**PARTS)

# Optional Task 5: compare.py's evaluate.
EVALUATE_STUB = COMPARE_STARTER[COMPARE_STARTER.index("def evaluate("):COMPARE_STARTER.index("def main(")]
EVALUATE = '''def evaluate(agent, client, model, tasks, runs=RUNS):
    results = []
    for task in tasks:
        marks = []
        for _ in range(runs):
            result = agent(client, model, task["task"])
            score = check_run(task, result)
            results.append((score["passed"], result["calls"]))
            marks.append("✓" if score["passed"] else "✗")
        print(f"  {task['id']}  {' '.join(marks)}")
    passed = sum(1 for ok, _ in results if ok)
    return {"runs": len(results), "passed": passed, "success_rate": passed / len(results),
            "mean_calls": sum(calls for _, calls in results) / len(results)}


'''


def compare_file(evaluate: str = EVALUATE) -> str:
    assert EVALUATE_STUB in COMPARE_STARTER
    return COMPARE_STARTER.replace(EVALUATE_STUB, evaluate, 1)


def write(learner: Path, **parts: str) -> None:
    """Write graph.py: the full solution, with some parts replaced."""
    (learner / FILE).write_text(build(**{**PARTS, **parts}))


def write_only(learner: Path, **parts: str) -> None:
    """Write graph.py with only these parts filled in: the rest stay the starter's stubs."""
    (learner / FILE).write_text(build(**parts))


LIVE = "work/llm-agent-frameworks/live_run.json"


def live_call(preview: str, *, status: int = 200, model: str = "gemini-3.5-flash-lite",
              finish: str = "stop", messages: int = 2) -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": finish if status == 200 else None,
            "usage": {"prompt_tokens": 400, "completion_tokens": 40, "total_tokens": 440},
            "reply_preview": preview, "seconds": 1.1, "message_count": messages}


# A good live run of t10 through the team: supervisor, researcher (two searches, then notes),
# supervisor, writer, supervisor.
LIVE_CALLS = [
    live_call('{"next": "researcher", "reason": "No notes yet."}'),
    live_call('search_lessons({"query": "KeyError missing dictionary key"})', finish="tool_calls"),
    live_call('search_lessons({"query": "catch an exception with try and except"})',
              finish="tool_calls", messages=4),
    live_call("A missing key raises KeyError [python-errors#6]; catch it with try/except "
              "[python-errors#2].", messages=6),
    live_call('{"next": "writer", "reason": "The notes cover both halves."}'),
    live_call("Python raises a KeyError for a missing key. Wrap the lookup in try and catch it "
              "with except KeyError, and the program goes on."),
    live_call('{"next": "done", "reason": "The draft answers the task."}'),
]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-agent-frameworks", "when": "2026-12-18T10:00:00+00:00",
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
    (learner / COMPARE_FILE).write_text(compare_file())
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-4, as the lesson leaves them: Task 5 isn't done."""
    write_only(learner, **TASK3)
    write_live_run(learner)
