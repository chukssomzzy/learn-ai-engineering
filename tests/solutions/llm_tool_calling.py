"""Reference solution for llm-tool-calling: a study-planner assistant built in 7 tasks
(Tasks 1-6 required, 7 optional). Task 6 runs it on a real model: its record is live_run.json.

The learner's file is the starter with five parts filled in. `build(**parts)` swaps a part for
other code, so a module test can plant one mistake and keep everything else right. Each task's
version of `ask` and `run_tool` is here too, as the lesson builds them up.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STARTER = (ROOT / "modules/llm-tool-calling/starter/planner.py").read_text()
FILE = "work/llm-tool-calling/planner.py"

# What the starter has in place of each part, word for word.
STUBS = {
    "exam_tool": "EXAM_DATE_TOOL = None\n",
    "session_tools": "ADD_SESSION_TOOL = None\nTOOLS = None\nFUNCTIONS = None\n",
    "models": "# Task 5: write the ExamDateArgs and AddSessionArgs models here, and ARGS.\n",
    "run_tool": STARTER[STARTER.index("def run_tool(call):"):STARTER.index("def ask(")],
    "ask": STARTER[STARTER.index("def ask("):STARTER.index("def main(")],
}

EXAM_TOOL = '''EXAM_DATE_TOOL = {
    "type": "function",
    "function": {
        "name": "get_exam_date",
        "description": "Look up the date of the exam for one course.",
        "parameters": {
            "type": "object",
            "properties": {
                "course": {"type": "string", "description": "The course, like git or python"},
            },
            "required": ["course"],
            "additionalProperties": False,
        },
    },
}
'''

SESSION_TOOLS = '''ADD_SESSION_TOOL = {
    "type": "function",
    "function": {
        "name": "add_session",
        "description": "Add a study session to the plan.",
        "parameters": {
            "type": "object",
            "properties": {
                "course": {"type": "string", "description": "The course, like git or python"},
                "day": {"type": "string", "enum": DAYS},
                "hours": {"type": "integer", "description": "How many hours, from 1 to 8"},
            },
            "required": ["course", "day", "hours"],
            "additionalProperties": False,
        },
    },
}
TOOLS = [EXAM_DATE_TOOL, ADD_SESSION_TOOL]
FUNCTIONS = {"get_exam_date": get_exam_date, "add_session": add_session}
'''

MODELS = '''class ExamDateArgs(BaseModel):
    course: str


class AddSessionArgs(BaseModel):
    course: str
    day: Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    hours: int = Field(gt=0, le=8)


ARGS = {"get_exam_date": ExamDateArgs, "add_session": AddSessionArgs}
'''

# Task 5 as the lesson writes it: no limits on hours yet (Task 7 adds them).
MODELS_TASK5 = MODELS.replace("    hours: int = Field(gt=0, le=8)\n", "    hours: int\n")

RUN_TOOL_TASK2 = '''def run_tool(call):
    name = call["function"]["name"]
    args = json.loads(call["function"]["arguments"])
    result = FUNCTIONS[name](**args)
    return {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)}


'''

RUN_TOOL = '''def run_tool(call):
    name = call["function"]["name"]
    try:
        if name not in FUNCTIONS:
            raise ToolError(f"there is no tool called {name!r}")
        args = ARGS[name].model_validate_json(call["function"]["arguments"])
        result = FUNCTIONS[name](**args.model_dump())
    except ValidationError as err:
        result = {"error": f"bad arguments for {name}: {describe(err)}"}
    except ToolError as err:
        result = {"error": str(err)}
    return {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)}


'''

ASK_TASK1 = '''def ask(client, model, question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    message = chat(client, model, messages, [EXAM_DATE_TOOL])
    if not message.get("tool_calls"):
        return message["content"]
    call = message["tool_calls"][0]
    args = json.loads(call["function"]["arguments"])
    result = get_exam_date(**args)
    messages.append(message)
    messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})
    message = chat(client, model, messages, [EXAM_DATE_TOOL])
    return message["content"]


'''

ASK_TASK2 = '''def ask(client, model, question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    message = chat(client, model, messages, TOOLS)
    if not message.get("tool_calls"):
        return message["content"]
    messages.append(message)
    messages.append(run_tool(message["tool_calls"][0]))
    message = chat(client, model, messages, TOOLS)
    return message["content"]


'''

ASK_TASK3 = '''def ask(client, model, question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    for step in range(max_steps):
        message = chat(client, model, messages, TOOLS)
        if not message.get("tool_calls"):
            return message["content"]
        messages.append(message)
        messages.append(run_tool(message["tool_calls"][0]))
    raise PlannerError(f"no answer after {max_steps} model calls")


'''

ASK_TASK4 = ASK_TASK3.replace(
    '''        messages.append(run_tool(message["tool_calls"][0]))
''', '''        for call in message["tool_calls"]:
            messages.append(run_tool(call))
''')

ASK_TASK5 = '''def ask(client, model, question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    failures = 0
    for step in range(max_steps):
        message = chat(client, model, messages, TOOLS)
        if not message.get("tool_calls"):
            return message["content"]
        messages.append(message)
        for call in message["tool_calls"]:
            reply = run_tool(call)
            messages.append(reply)
            if "error" in json.loads(reply["content"]):
                failures += 1
            else:
                failures = 0
        if failures >= max_failures:
            raise PlannerError(f"gave up after {failures} failed tool calls in a row")
    raise PlannerError(f"no answer after {max_steps} model calls")


'''

ASK = '''def ask(client, model, question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES,
        read_only=False):
    tools = [EXAM_DATE_TOOL] if read_only else TOOLS
    allowed = [tool["function"]["name"] for tool in tools]
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    failures = 0
    for step in range(max_steps):
        message = chat(client, model, messages, tools)
        if not message.get("tool_calls"):
            return message["content"]
        messages.append(message)
        for call in message["tool_calls"]:
            name = call["function"]["name"]
            if name in allowed:
                reply = run_tool(call)
            else:
                error = {"error": f"{name} isn't allowed here"}
                reply = {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(error)}
            messages.append(reply)
            if "error" in json.loads(reply["content"]):
                failures += 1
            else:
                failures = 0
        if failures >= max_failures:
            raise PlannerError(f"gave up after {failures} failed tool calls in a row")
    raise PlannerError(f"no answer after {max_steps} model calls")


'''

PARTS = {"exam_tool": EXAM_TOOL, "session_tools": SESSION_TOOLS, "models": MODELS,
         "run_tool": RUN_TOOL, "ask": ASK}

# The file as each required task leaves it (Task 5 is everything required).
TASK1 = dict(exam_tool=EXAM_TOOL, ask=ASK_TASK1)
TASK2 = dict(TASK1, session_tools=SESSION_TOOLS, run_tool=RUN_TOOL_TASK2, ask=ASK_TASK2)
TASK3 = dict(TASK2, ask=ASK_TASK3)
TASK4 = dict(TASK3, ask=ASK_TASK4)
TASK5 = dict(TASK4, models=MODELS_TASK5, run_tool=RUN_TOOL, ask=ASK_TASK5)


def build(**parts: str) -> str:
    """The learner's file: the starter, with these parts filled in (stubs for the rest)."""
    unknown = set(parts) - set(STUBS) - {"extra"}
    assert not unknown, unknown
    text = STARTER
    for name, stub in STUBS.items():
        if name in parts:
            assert stub in text, name
            text = text.replace(stub, parts[name], 1)
    return text + parts.get("extra", "")


SOLUTION = build(**PARTS)


def write(learner: Path, **parts: str) -> None:
    """Write planner.py: the full solution, with some parts replaced."""
    (learner / FILE).write_text(build(**{**PARTS, **parts}))


def write_only(learner: Path, **parts: str) -> None:
    """Write planner.py with only these parts filled in: the rest stay the starter's stubs."""
    (learner / FILE).write_text(build(**parts))


LIVE = "work/llm-tool-calling/live_run.json"


def live_call(finish_reason: str, preview: str, *, status: int = 200,
              model: str = "gemini-3.5-flash-lite") -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": finish_reason,
            "usage": {"prompt_tokens": 310, "completion_tokens": 24, "total_tokens": 334},
            "reply_preview": preview, "seconds": 1.2, "message_count": 2}


# A good live run: the exam date, then the session, then the answer.
LIVE_CALLS = [
    live_call("tool_calls", 'get_exam_date({"course":"python"})'),
    live_call("tool_calls", 'add_session({"course":"python","day":"thursday","hours":3})'),
    live_call("stop", "Done: 3 hours of python on Thursday 14 January, the day before your exam."),
]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write work/llm-tool-calling/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-tool-calling", "when": "2026-12-11T10:00:00+00:00",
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
    """Tasks 1-6, as the lesson leaves them: Task 7 isn't done."""
    write_only(learner, **TASK5)
    write_live_run(learner)
