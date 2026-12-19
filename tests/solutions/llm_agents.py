"""Reference solution for llm-agents: a research agent and its eval, built in 8 tasks (Tasks 1-6
required, 7 and 8 optional). Task 6 runs it on a real model: its record is live_run.json.

The learner writes two files: agent.py (Tasks 1-4 and 7) and evals.py (Tasks 5 and 8), each the
starter with its stubs filled in. `build_agent(**parts)` and `build_evals(**parts)` swap a part
(named after its function) for other code, so a module test can plant one mistake and keep
everything else right. run_agent is rewritten task by task: RUN_AGENT[n] is Task n's version.
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "modules/llm-agents"
AGENT_STARTER = (MODULE / "starter/agent.py").read_text()
EVALS_STARTER = (MODULE / "starter/evals.py").read_text()
AGENT_FILE = "work/llm-agents/agent.py"
EVALS_FILE = "work/llm-agents/evals.py"


def stubs(starter: str) -> dict:
    """Each function's stub in a starter: its def line, docstring and `raise NotImplementedError`."""
    return {m.group(1): m.group(0) for m in re.finditer(
        r"^def (\w+)\((?:(?!\ndef ).)*?\n    raise NotImplementedError\n", starter, re.MULTILINE | re.DOTALL)}


AGENT_STUBS = {**stubs(AGENT_STARTER), "FINAL_ANSWER_TOOL": "FINAL_ANSWER_TOOL = None\n"}
EVALS_STUBS = stubs(EVALS_STARTER)

AGENT_CODE = {
    "make_plan": '''def make_plan(task):
    """Task 1: ask the model for a short plan for the task. Give back its steps."""
    messages = [
        {"role": "system", "content": PLAN_SYSTEM},
        {"role": "user", "content": task},
    ]
    message = chat(messages, response_format=PLAN_FORMAT)
    try:
        return json.loads(message["content"])["steps"]
    except (ValueError, TypeError, KeyError):
        return list(FALLBACK_PLAN)
''',
    "numbered": '''def numbered(plan):
    """Task 1: the plan's steps as numbered lines."""
    return "\\n".join(f"{n}. {step}" for n, step in enumerate(plan, start=1))
''',
    "first_messages": '''def first_messages(task, plan):
    """Task 2: the system prompt, the task, then the plan."""
    return [
        {"role": "system", "content": AGENT_SYSTEM},
        {"role": "user", "content": task},
        {"role": "user", "content": f"Your plan:\\n{numbered(plan)}"},
    ]
''',
    "run_tool": '''def run_tool(name, arguments):
    """Task 2: run one tool. Give back its result, or {"error": "..."}."""
    if name not in FUNCTIONS:
        return {"error": f"there's no tool called {name!r}"}
    if arguments is None:
        return {"error": f"the arguments for {name} aren't a JSON object"}
    try:
        return FUNCTIONS[name](**arguments)
    except (TypeError, ValueError) as err:
        return {"error": f"bad arguments for {name}: {err}"}
''',
    "new_state": '''def new_state(task, plan):
    """Task 3: the agent's state at the start of a task."""
    return {
        "task": task,
        "plan": plan,
        "steps": [],
        "notes": [],
        "tools_used": [],
        "lessons": [],
        "answer": None,
        "status": "running",
        "model_calls": 1,
    }
''',
    "record_step": '''def record_step(state, name, arguments, result):
    """Task 3: add one tool call, and what it gave back, to the state."""
    state["steps"].append({"tool": name, "arguments": arguments, "result": result})
    if name not in state["tools_used"]:
        state["tools_used"].append(name)
    if name == "search_lessons" and isinstance(result, list):
        for chunk in result:
            if chunk["lesson"] not in state["lessons"]:
                state["lessons"].append(chunk["lesson"])
''',
    "is_repeat": '''def is_repeat(state, name, arguments):
    """Task 4: True if the state already has a step with this tool and these arguments."""
    for step in state["steps"]:
        if step["tool"] == name and step["arguments"] == arguments:
            return True
    return False
''',
    "FINAL_ANSWER_TOOL": '''FINAL_ANSWER_TOOL = {
    "type": "function",
    "function": {
        "name": "final_answer",
        "description": "Give your final answer to the task. Call it once, when you know the answer.",
        "parameters": {
            "type": "object",
            "properties": {
                "answer": {"type": "string",
                           "description": "The answer, with the lessons' exact commands or names"},
            },
            "required": ["answer"],
        },
    },
}
''',
}

RUN_AGENT = {
    2: '''def run_agent(task, max_steps=MAX_STEPS):
    """Task 2: plan, then the tool loop."""
    plan = make_plan(task)
    messages = first_messages(task, plan)
    answer = None
    for step in range(max_steps):
        message = chat(messages, TOOLS)
        if not message.get("tool_calls"):
            answer = message["content"]
            break
        messages.append(message)
        for call in message["tool_calls"]:
            result = run_tool(call["function"]["name"], arguments_of(call))
            messages.append(tool_message(call, result))
    return {"task": task, "plan": plan, "answer": answer}
''',
    3: '''def run_agent(task, max_steps=MAX_STEPS):
    """Task 3: the tool loop, keeping the agent's state."""
    plan = make_plan(task)
    state = new_state(task, plan)
    messages = first_messages(task, plan)
    for step in range(max_steps):
        message = chat(messages, TOOLS)
        state["model_calls"] += 1
        if not message.get("tool_calls"):
            state["answer"] = message["content"]
            state["status"] = "done"
            break
        if message.get("content"):
            state["notes"].append(message["content"])
        messages.append(message)
        for call in message["tool_calls"]:
            name, arguments = call["function"]["name"], arguments_of(call)
            result = run_tool(name, arguments)
            messages.append(tool_message(call, result))
            record_step(state, name, arguments, result)
    return state
''',
    4: '''def run_agent(task, max_steps=MAX_STEPS):
    """Task 4: stop when done, give up at the step limit, and spot repeated calls."""
    plan = make_plan(task)
    state = new_state(task, plan)
    messages = first_messages(task, plan)
    for step in range(max_steps):
        message = chat(messages, TOOLS + [FINAL_ANSWER_TOOL])
        state["model_calls"] += 1
        calls = message.get("tool_calls") or []
        if not calls:
            state["answer"] = message["content"]
            state["status"] = "done"
            return state
        if message.get("content"):
            state["notes"].append(message["content"])
        for call in calls:
            if call["function"]["name"] == "final_answer":
                state["answer"] = (arguments_of(call) or {}).get("answer")
                state["status"] = "done"
                return state
        messages.append(message)
        for call in calls:
            name, arguments = call["function"]["name"], arguments_of(call)
            if is_repeat(state, name, arguments):
                result = {"error": REPEATED}
            else:
                result = run_tool(name, arguments)
            messages.append(tool_message(call, result))
            record_step(state, name, arguments, result)
    state["status"] = "gave_up"
    return state
''',
    7: '''def run_agent(task, max_steps=MAX_STEPS, report=False):
    """Task 7: with report=True, warn the model before its last step, and keep its report."""
    plan = make_plan(task)
    state = new_state(task, plan)
    messages = first_messages(task, plan)
    for step in range(max_steps):
        last = report and step == max_steps - 1
        if last:
            messages.append({"role": "user", "content": LAST_STEP})
        message = chat(messages, TOOLS + [FINAL_ANSWER_TOOL])
        state["model_calls"] += 1
        calls = message.get("tool_calls") or []
        if not calls:
            state["answer"] = message["content"]
            state["status"] = "partial" if last else "done"
            return state
        if message.get("content"):
            state["notes"].append(message["content"])
        for call in calls:
            if call["function"]["name"] == "final_answer":
                state["answer"] = (arguments_of(call) or {}).get("answer")
                state["status"] = "partial" if last else "done"
                return state
        messages.append(message)
        for call in calls:
            name, arguments = call["function"]["name"], arguments_of(call)
            if is_repeat(state, name, arguments):
                result = {"error": REPEATED}
            else:
                result = run_tool(name, arguments)
            messages.append(tool_message(call, result))
            record_step(state, name, arguments, result)
    state["status"] = "gave_up"
    return state
''',
}

EVALS_CODE = {
    "outcome_ok": '''def outcome_ok(case, state):
    """Task 5: True if the answer contains every must_say phrase, ignoring capitals."""
    answer = (state["answer"] or "").lower()
    return all(phrase.lower() in answer for phrase in case["must_say"])
''',
    "right_tools_ok": '''def right_tools_ok(case, state):
    """Task 5: True if every tool ran, and the searches found every lesson."""
    tools_ok = all(tool in state["tools_used"] for tool in case["tools"])
    lessons_ok = all(lesson in state["lessons"] for lesson in case["lessons"])
    return tools_ok and lessons_ok
''',
    "run_eval": '''def run_eval(cases, runs=RUNS):
    """Task 5: run each task `runs` times in a row, and grade every run."""
    records = []
    for case in cases:
        for run in range(1, runs + 1):
            state = agent.run_agent(case["task"])
            outcome = outcome_ok(case, state)
            right_tools = right_tools_ok(case, state)
            records.append({
                "id": case["id"],
                "run": run,
                "status": state["status"],
                "outcome": outcome,
                "right_tools": right_tools,
                "passed": outcome and right_tools,
                "model_calls": state["model_calls"],
                "state": state,
            })
    return records
''',
    "success_rate": '''def success_rate(records):
    """Task 5: the share of the runs that passed."""
    return sum(record["passed"] for record in records) / len(records)
''',
    "mean_model_calls": '''def mean_model_calls(records):
    """Task 5: the average number of model calls per run."""
    return sum(record["model_calls"] for record in records) / len(records)
''',
    "pass_hat_k": '''def pass_hat_k(records, k):
    """Task 8 (optional): pass^k, averaged over the tasks."""
    ids = sorted({record["id"] for record in records})
    total = 0
    for task_id in ids:
        runs = [record for record in records if record["id"] == task_id]
        n = len(runs)
        c = sum(record["passed"] for record in runs)
        total += math.comb(c, k) / math.comb(n, k)
    return total / len(ids)
''',
    "pass_at_k": '''def pass_at_k(records, k):
    """Task 8 (optional): pass@k, averaged over the tasks."""
    ids = sorted({record["id"] for record in records})
    total = 0
    for task_id in ids:
        runs = [record for record in records if record["id"] == task_id]
        n = len(runs)
        c = sum(record["passed"] for record in runs)
        total += 1 - math.comb(n - c, k) / math.comb(n, k)
    return total / len(ids)
''',
}

AGENT_TASKS = {1: ["make_plan", "numbered"], 2: ["first_messages", "run_tool", "run_agent"],
               3: ["new_state", "record_step"], 4: ["is_repeat", "FINAL_ANSWER_TOOL"]}
EVALS_TASKS = {5: ["outcome_ok", "right_tools_ok", "run_eval", "success_rate", "mean_model_calls"],
               8: ["pass_hat_k", "pass_at_k"]}


def build(starter: str, stub_map: dict, parts: dict) -> str:
    unknown = set(parts) - set(stub_map)
    assert not unknown, unknown
    text = starter
    for name, code in parts.items():
        assert stub_map[name] in text, name
        text = text.replace(stub_map[name], code, 1)
    return text


def agent_parts(task: int) -> dict:
    """agent.py's parts written by the end of this task (7 for the optional one)."""
    parts = {name: AGENT_CODE[name] for n, names in AGENT_TASKS.items() if n <= task
             for name in names if name != "run_agent"}
    if task >= 2:
        parts["run_agent"] = RUN_AGENT[max(n for n in RUN_AGENT if n <= task)]
    return parts


def evals_parts(task: int) -> dict:
    return {name: EVALS_CODE[name] for n, names in EVALS_TASKS.items() if n <= task
            for name in names}


def build_agent(**parts: str) -> str:
    return build(AGENT_STARTER, AGENT_STUBS, parts)


def build_evals(**parts: str) -> str:
    return build(EVALS_STARTER, EVALS_STUBS, parts)


AGENT_SOLUTION = build_agent(**agent_parts(7))
EVALS_SOLUTION = build_evals(**evals_parts(8))


def write(learner: Path, agent: dict | None = None, evals: dict | None = None) -> None:
    """Write both files: the given parts (all of them by default), stubs for the rest."""
    (learner / AGENT_FILE).write_text(build_agent(**(agent_parts(7) if agent is None else agent)))
    (learner / EVALS_FILE).write_text(build_evals(**(evals_parts(8) if evals is None else evals)))


def upto(task: int) -> tuple[dict, dict]:
    """Both files' parts by the end of this required task."""
    return agent_parts(min(task, 4)), evals_parts(5 if task >= 5 else 0)


LIVE = "work/llm-agents/live_run.json"


def live_call(preview: str, *, message_count: int, status: int = 200,
              model: str = "gemini-3.5-flash-lite", finish: str = "stop") -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": finish if status == 200 else None,
            "usage": {"prompt_tokens": 900, "completion_tokens": 60, "total_tokens": 960},
            "reply_preview": preview, "seconds": 1.4, "message_count": message_count}


# A good live run: t01 (plan, search, answer) and t11 (plan, search, search, answer).
LIVE_CALLS = [
    live_call('{"steps": ["Search the lessons for a lost commit.", "Answer."]}', message_count=2),
    live_call('search_lessons({"query": "recover a commit after git reset"})', message_count=3,
              finish="tool_calls"),
    live_call('final_answer({"answer": "Run git reflog (git-undo)."})', message_count=5,
              finish="tool_calls"),
    live_call('{"steps": ["Search for merging.", "Search for conflicts.", "Answer."]}',
              message_count=2),
    live_call('search_lessons({"query": "merge a branch into main"})', message_count=3,
              finish="tool_calls"),
    live_call('search_lessons({"query": "finish a merge after a conflict"})', message_count=5,
              finish="tool_calls"),
    live_call('final_answer({"answer": "git merge, then git add and git commit."})',
              message_count=7, finish="tool_calls"),
]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write work/llm-agents/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-agents", "when": "2026-12-18T10:00:00+00:00",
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
    """Tasks 1-6: Tasks 7 and 8 aren't done."""
    agent, evals = upto(5)
    write(learner, agent, evals)
    write_live_run(learner)
