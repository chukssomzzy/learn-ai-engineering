"""Shared helpers for this module's task checks (not a test file itself).

The learner builds a research agent in work/llm-agents/agent.py and its eval in evals.py. The
checks load the given index.py once per check run, with its embedding function swapped for the
course's own cached one (course.embeddings.embed_cached), so the lessons are embedded at most
once, and build the search index once for every check. Anything that talks to a model talks to
the course's fake model server (src/course/fake_llm.py, with this module's fake_llm.json), on a
free port, started afresh for each check, so every task's runs count 1, 2, 3 from the start.
No real model is ever called.

The fake tells runs apart by counting them (docs/AUTHORING.md, "Variants by run"), and picks
each step's recorded reply by the task, which is the first user message, and by how many
messages the request has. So the checks judge what was SENT, and fail kindly when a request was
answered by the fake's default reply: that always means the conversation wasn't built the way
the lesson builds it.
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import json
import os
import sys

from course.testing import FriendlyFailure, expect, fail, fake_llm, load_solution, module_dir, work_dir, work_root

KEY = "course-test-key"
MODEL = "course-model"
AGENT_FILE = "agent.py"
EVALS_FILE = "evals.py"

# Lesson anchors
AGENT = "lesson.md#what-an-agent-is-and-isnt"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
TOOLS = "lesson.md#the-tools"
PLANS = "lesson.md#plans"
LOOP = "lesson.md#the-loop-react"
STATE = "lesson.md#state-and-the-trace"
STOPPING = "lesson.md#stopping"
REPEATS = "lesson.md#repeated-calls"
FAILURES = "lesson.md#why-agents-fail"
EVALUATING = "lesson.md#evaluating-an-agent"
RUNS = "lesson.md#several-runs-per-task"
EVERY_RUN = "lesson.md#when-every-run-must-pass"
COST = "lesson.md#cost-and-latency-per-step"
REAL = "lesson.md#real-models"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-make-a-plan"
TASK2 = "lesson.md#task-2-act-with-tools"
TASK3 = "lesson.md#task-3-keep-state"
TASK4 = "lesson.md#task-4-stop-when-done"
TASK5 = "lesson.md#task-5-run-an-agent-eval"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-add-a-step-budget-and-a-final-report"
TASK8 = "lesson.md#task-8-measure-passk"

GIVEN_AGENT = ("MAX_STEPS", "PLAN_SYSTEM", "PLAN_FORMAT", "FALLBACK_PLAN", "AGENT_SYSTEM",
               "REPEATED", "LAST_STEP", "AgentError", "search_lessons", "read_lesson", "TOOLS",
               "FUNCTIONS", "settings", "chat", "arguments_of", "tool_message", "show_trace",
               "main")
# Given values the fake model's recorded replies depend on: they must stay as the starter has them.
PINNED = ("MAX_STEPS", "PLAN_SYSTEM", "PLAN_FORMAT", "FALLBACK_PLAN", "AGENT_SYSTEM", "REPEATED",
          "LAST_STEP")
GIVEN_EVALS = ("agent", "TASKS", "RUNS", "LIVE_TASKS", "load_tasks", "report", "live", "main")
STATE_KEYS = ("task", "plan", "steps", "notes", "tools_used", "lessons", "answer", "status",
              "model_calls")
RECORD_KEYS = ("id", "run", "status", "outcome", "right_tools", "passed", "model_calls", "state")


# ---------------------------------------------------------------------------------------------
# Loading the learner's files


_index_module = None
_index = None


def index_module():
    """The learner's index.py (given code), loaded once per check run as the module `index`, so
    that `import index` in agent.py finds it. Its embed() is the course's cached one."""
    global _index_module
    if _index_module is not None:
        return _index_module
    path = work_dir() / "index.py"
    if not path.is_file():
        fail("I can't find work/llm-agents/index.py, the ready-made search index. Copy it back "
             "from modules/llm-agents/starter/index.py.", see=TOOLS)
    from course.embeddings import embed_cached

    spec = importlib.util.spec_from_file_location("index", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["index"] = module
    try:
        spec.loader.exec_module(module)
    except Exception as err:  # noqa: BLE001 - explained to the learner
        del sys.modules["index"]
        fail(f"work/llm-agents/index.py crashed while loading: {type(err).__name__}: {err}. It's "
             "ready-made: copy it back from modules/llm-agents/starter/index.py.", see=TOOLS)
    for name in ("build_index", "search", "load_lessons", "chunk_lesson"):
        if not hasattr(module, name):
            fail(f"work/llm-agents/index.py has no {name}(). It's ready-made, and this module "
                 "doesn't change it: copy it back from modules/llm-agents/starter/index.py.",
                 see=TOOLS)
    module.embed = lambda texts: embed_cached(list(texts))
    _index_module = module
    return module


def shared_index():
    global _index
    if _index is None:
        _index = index_module().build_index()
    return _index


def starter_values() -> dict:
    """The pinned constants, as the starter file has them."""
    tree = ast.parse((module_dir() / "starter" / AGENT_FILE).read_text())
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in PINNED:
                values[name] = ast.literal_eval(node.value)
    return values


def agent():
    """Load agent.py fresh, as the module `agent` (evals.py imports it by that name)."""
    index_module()
    module = load_solution(AGENT_FILE)
    missing = [name for name in GIVEN_AGENT if not hasattr(module, name)]
    if missing:
        fail(f"Your agent.py has no {', '.join(missing)}. It came with the starter file, ready-made: "
             "copy that definition from modules/llm-agents/starter/agent.py into your agent.py, "
             "where it was, and keep your own code as it is.", see=PROJECT)
    for name, value in starter_values().items():
        if getattr(module, name) != value:
            fail(f"Keep {name} in agent.py as the starter has it. The fake model's recorded "
                 "replies, and the checks, expect the starter's value: copy that one line (or "
                 f"block), `{name} = ...`, from modules/llm-agents/starter/agent.py over yours.",
                 see=PROJECT)
    names = [tool.get("function", {}).get("name") for tool in module.TOOLS] \
        if isinstance(module.TOOLS, list) else None
    if names != ["search_lessons", "read_lesson"]:
        fail("Keep TOOLS in agent.py as the starter has it: the definitions of search_lessons and "
             "read_lesson, in that order. Task 4's final_answer goes in FINAL_ANSWER_TOOL, and "
             "run_agent sends TOOLS + [FINAL_ANSWER_TOOL].", see=TOOLS)
    module._index = shared_index()
    sys.modules["agent"] = module
    return module


def evals():
    """Load evals.py fresh, with `import agent` finding a fresh agent.py."""
    a = agent()
    module = load_solution(EVALS_FILE)
    missing = [name for name in GIVEN_EVALS if not hasattr(module, name)]
    if missing:
        fail(f"Your evals.py has no {', '.join(missing)}. It came with the starter file, ready-made: "
             "copy that definition from modules/llm-agents/starter/evals.py into your evals.py, "
             "where it was, and keep your own code as it is.", see=PROJECT)
    if module.RUNS != 3:
        fail(f"Keep RUNS = 3 in evals.py (yours: {module.RUNS!r}). The fake model records 3 runs "
             "of each task, and the lesson's numbers are for 3.", see=RUNS)
    module.agent = a
    return module


def get_function(module, name, file):
    func = getattr(module, name, None)
    if func is None:
        source = (work_dir() / file).read_text()
        if f"\n    def {name}(" in source or f"\n\tdef {name}(" in source:
            fail(f"Your {file} has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your {file}. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def run(module, name, *args, task, see, file=AGENT_FILE, **kwargs):
    """Call one of the learner's functions; "not written yet" and crashes become kind messages."""
    func = get_function(module, name, file)
    shown = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    try:
        return func(*args, **kwargs)
    except NotImplementedError as err:
        where = str(err) or ""
        fail(f"{name}() isn't written yet{(' (' + where + ')') if where else ''}. {task} asks you "
             "to replace its `raise NotImplementedError` line with your code. (If it is written, "
             "a function it calls isn't yet.)", see=see)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"{name}({shown}) crashed with {type(err).__name__}: {err}"[:900] + explain_crash(err)
             + f" Try the same call at the prompt, `uv run python -i work/llm-agents/{file}`, "
             "to see the whole traceback.", see=crash_anchor(err) or see)


def explain_crash(err) -> str:
    text = str(err)
    if "answered 400" in text and "tool" in text.lower():
        return (" The fake model refused the conversation, like a real API would: after the "
                "model's message with tool_calls, append it, then one tool message per call, "
                "in order, with nothing in between.")
    if "answered 400" in text:
        return " The fake model refused the request: its message says what was wrong."
    if isinstance(err, KeyError):
        return " A dictionary didn't have that key."
    return ""


def crash_anchor(err) -> str | None:
    text = str(err)
    if "answered 400" in text:
        return LOOP
    if isinstance(err, (TypeError, KeyError)) and "NoneType" in text:
        return READING
    return None


def short(value) -> str:
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


# ---------------------------------------------------------------------------------------------
# The tasks, and the fake model's recorded runs


def load_tasks() -> list[dict]:
    path = work_root() / "data" / "agent-tasks.jsonl"
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def task(task_id: str) -> dict:
    return next(case for case in load_tasks() if case["id"] == task_id)


def script() -> dict:
    return json.loads((module_dir() / "fake_llm.json").read_text())


def recorded_plan(task_id: str, run: int) -> list[str]:
    rule = next(r for r in script()["rules"] if r["name"] == f"{task_id}-plan")
    return rule["reply"]["variants"][(run - 1) % 3]["json"]["steps"]


def recorded_answer(task_id: str, run: int) -> str | None:
    """The answer the fake gives in this run of the task (the same text whether it comes as
    final_answer or as plain text), or None for a run that never answers."""
    for rule in script()["rules"]:
        if rule["name"].startswith(f"{task_id}-turn") and rule["name"].endswith("-text"):
            reply = rule["reply"]["variants"][(run - 1) % 3]
            if "tool_calls" not in reply:
                return reply["text"]
    return None


@contextlib.contextmanager
def fake(script_dict=None):
    """The course's fake model, fresh, with LLM_BASE_URL, LLM_API_KEY and LLM_MODEL pointing at it
    (as `uv run course live` sets them, they beat any .env)."""
    names = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
    saved = {name: os.environ.get(name) for name in names}
    with fake_llm(script_dict, api_key=KEY) as llm:
        os.environ.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL)
        try:
            yield llm
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


def plan_requests(llm) -> list[dict]:
    return [r for r in llm.model_requests if not (r["body"] or {}).get("tools")]


def loop_requests(llm) -> list[dict]:
    return [r for r in llm.model_requests if (r["body"] or {}).get("tools")]


def expect_requests_answered(llm, see):
    """No request sent `seed`, and none fell through to the fake's default reply."""
    for r in llm.model_requests:
        body = r["body"] or {}
        if "seed" in body:
            fail("Your request body has a \"seed\". Leave it out: Gemini's OpenAI-compatible "
                 "endpoint refuses any request that has one, with a 400, so your real-model run "
                 "would fail. Use chat() as it is given.", see=RUNS)
    defaults = [r for r in llm.model_requests if r["rule"] == "default"]
    if defaults:
        body = defaults[0]["body"] or {}
        roles = [m.get("role") for m in body.get("messages", [])]
        if body.get("tools"):
            fail(f"The fake model had no recorded reply for one of your tool-loop requests: its "
                 f"messages had the roles {roles}. The fake finds each task by its FIRST user "
                 "message, which must be the task itself, word for word, and each step by how many "
                 "messages there are. Start the loop from first_messages(task, plan) (the system "
                 "prompt, the task, then the plan), and append exactly the model's message and one "
                 "tool message per call each time round.", see=LOOP)
        fail(f"The fake model had no recorded reply for your plan request (roles {roles}). Send "
             "PLAN_SYSTEM as the system message, the task as the one user message, "
             "response_format=PLAN_FORMAT, and no tools.", see=PLANS)


def expect_runs_in_order(llm, see):
    """Each task's requests belong to runs 1, 2, 3, ... in order, never overlapping."""
    latest = {}
    for r in llm.model_requests:
        messages = (r["body"] or {}).get("messages", [])
        first = next((m.get("content") for m in messages if m.get("role") == "user"), None)
        if r["run"] is None:
            continue
        before = latest.get(first, 0)
        if r["run"] < before:
            fail("Your runs of one task overlapped: a request of an earlier run came after a later "
                 "run had started. Run each task's runs one after the other, never at the same "
                 "time.", see=RUNS)
        latest[first] = r["run"]


# ---------------------------------------------------------------------------------------------
# The reference grading, computed here from the learner's own states


def ref_outcome(case, state) -> bool:
    answer = (state.get("answer") or "").lower()
    return all(phrase.lower() in answer for phrase in case["must_say"])


def ref_right_tools(case, state) -> bool:
    return (all(tool in state.get("tools_used", []) for tool in case["tools"])
            and all(lesson in state.get("lessons", []) for lesson in case["lessons"]))


def ref_lessons(steps) -> list[str]:
    lessons = []
    for step in steps:
        if step["tool"] == "search_lessons" and isinstance(step["result"], list):
            for chunk in step["result"]:
                if chunk["lesson"] not in lessons:
                    lessons.append(chunk["lesson"])
    return lessons


def expect_state(state, what, see):
    if not isinstance(state, dict):
        fail(f"run_agent() should give back the agent's state, a dictionary, but {what} it gave "
             f"back {short(state)}.", see=see)
    missing = [key for key in STATE_KEYS if key not in state]
    if missing:
        fail(f"The state run_agent() gave back {what} has no {', '.join(repr(k) for k in missing)}. "
             f"new_state() makes every key: {', '.join(STATE_KEYS)}.", see=STATE)


__all__ = ["expect", "fail"]
