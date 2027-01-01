"""Shared helpers for this module's task checks (not a test file itself).

The learner grades the given support agent (agent.py, desk.py, tools.py, team.py: the support
desk every Agents in production module shares) in work/agents-evals/evals.py. The checks load
that file fresh for every check, with the given files fresh beside it (they import each other by
plain name: `from agent import ...`). Anything that talks to a model talks to the course's fake
model (src/course/fake_llm.py, with this module's fake_llm.json), on a free port, started afresh
for each check, so every ticket's runs count 1, 2, 3 from the start. No real model is called.

The checks judge what the learner's code SENT and the ledger it left, compare the learner's
grades with the reference grades computed here, and point at the lesson and at hints.md.
"""

from __future__ import annotations

import ast
import contextlib
import json
import os
import sys
from collections import Counter

import httpx

from course.testing import FriendlyFailure, expect, fail, fake_llm, load_solution, module_dir, work_dir, work_root

KEY = "course-test-key"
MODEL = "course-model"
FILE = "evals.py"
BASE_FILES = ("desk.py", "tools.py", "agent.py", "team.py")

# Lesson anchors
GRADES = "lesson.md#what-an-agent-eval-grades"
DESK = "lesson.md#the-support-desk"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
END_STATE = "lesson.md#grading-the-end-state"
ONE_DESK = "lesson.md#one-desk-per-run"
RUNS = "lesson.md#several-runs-and-passk"
PATH = "lesson.md#grading-the-path"
MODES = "lesson.md#four-match-modes"
EFFICIENCY = "lesson.md#wasted-steps-and-forbidden-tools"
BRITTLE = "lesson.md#dont-over-grade-the-path"
FAULTS = "lesson.md#recovery-under-faults"
SIMULATED = "lesson.md#simulated-users"
CUSTOMER = "lesson.md#a-second-model-plays-the-customer"
MULTI = "lesson.md#grading-a-whole-conversation"
SEQUENTIAL = "lesson.md#one-conversation-at-a-time"
JUDGE = "lesson.md#a-trajectory-judge"
SUITES = "lesson.md#capability-and-regression-suites"
WORKFLOW = "lesson.md#the-workflow"
REAL = "lesson.md#real-models"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-grade-the-end-state"
TASK2 = "lesson.md#task-2-grade-the-path"
TASK3 = "lesson.md#task-3-recover-from-faults"
TASK4 = "lesson.md#task-4-simulated-customers"
TASK5 = "lesson.md#task-5-run-it-on-a-real-model"
TASK6 = "lesson.md#task-6-a-trajectory-judge"
TASK7 = "lesson.md#task-7-gate-it-in-ci"

GIVEN = ("HERE", "RUNS", "MODES", "FAULT_TICKETS", "FAULTS", "MAX_TURNS", "DONE", "LABELLED",
         "KAPPA_FLOOR", "BASELINE", "CUSTOMER_PROMPT", "JUDGE_PROMPT", "JUDGE_FORMAT",
         "tickets_by_id", "load_labelled", "step_line", "pass_hat_k", "report_suite",
         "report_paths", "report_faults", "report_simulation", "report_judge", "run_gate", "main")
# Given values the fake model's recorded replies (or the checks) depend on.
PINNED = ("RUNS", "MODES", "FAULT_TICKETS", "FAULTS", "MAX_TURNS", "DONE", "KAPPA_FLOOR",
          "CUSTOMER_PROMPT", "JUDGE_PROMPT", "JUDGE_FORMAT")
RECORD_KEYS = ("ticket_id", "path", "steps", "answer", "calls", "ledger", "checks", "passed")
CHECK_KEYS = ("refunds", "escalated", "replies", "must_say")
SIM_KEYS = ("ticket_id", "turns", "stop", "ledger", "checks", "passed", "calls")
STOPS = ("customer_done", "agent_stopped", "max_turns")
LOOPS = ("T-113", "T-114", "T-115")


def hints(task: int) -> str:
    return f" More help: hints.md, Task {task}."


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def starter_values(filename: str = FILE, names=PINNED) -> dict:
    """The pinned constants, as the starter file has them."""
    tree = ast.parse((module_dir() / "starter" / filename).read_text())
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in names:
                values[name] = ast.literal_eval(node.value)
    return values


def evals():
    """Load evals.py fresh, with the given desk files fresh beside it."""
    missing = [name for name in BASE_FILES if not (work_dir() / name).is_file()]
    if missing:
        fail(f"I can't find {', '.join('work/agents-evals/' + m for m in missing)}: the support desk, "
             "given with the starter. Copy it back from modules/agents-evals/starter/.", see=DESK)
    for name in BASE_FILES:
        sys.modules.pop(name.removesuffix(".py"), None)
    if str(work_dir()) in sys.path:
        sys.path.remove(str(work_dir()))
    sys.path.insert(0, str(work_dir()))
    module = load_solution(FILE)
    absent = [name for name in GIVEN if not hasattr(module, name)]
    if absent:
        fail(f"Your evals.py has no {', '.join(absent)}. It came with the starter file, ready-made: "
             "copy that definition from modules/agents-evals/starter/evals.py into your evals.py, "
             "where it was, and keep your own code as it is.", see=PROJECT)
    for name, value in starter_values().items():
        if getattr(module, name) != value:
            fail(f"Keep {name} in evals.py as the starter has it: the fake model's recorded replies, "
                 f"and the checks, expect it. Copy the `{name} = ...` lines from "
                 "modules/agents-evals/starter/evals.py over yours.", see=PROJECT)
    return module


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        source = (work_dir() / FILE).read_text()
        if f"\n    def {name}(" in source or f"\n\tdef {name}(" in source:
            fail(f"Your evals.py has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your evals.py. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def short(value) -> str:
    text = repr(value)
    return text if len(text) <= 70 else text[:67] + "..."


def run(module, name, *args, task: int, see: str, **kwargs):
    """Call one of the learner's functions; "not written yet" and crashes become kind messages."""
    func = get_function(module, name)
    shown = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    try:
        return func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet. Task {task} asks you to replace its `raise "
             "NotImplementedError` line with your code. (If it is written, a function it calls "
             "isn't yet.)", see=see)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"{name}({shown}) crashed with {type(err).__name__}: {err}"[:900] + explain(err)
             + " Try the same call at the prompt, `uv run python -i work/agents-evals/evals.py`, "
             "to see the whole traceback." + hints(task), see=anchor(err) or see)


def explain(err) -> str:
    text = str(err)
    if "answered 400" in text and "tool" in text.lower():
        return (" The fake model refused the conversation, like a real API: an assistant message "
                "with tool_calls was left without its tool results. A turn that ended without a "
                "reply may end on such a message: stop the conversation there.")
    if "answered 400" in text:
        return " The fake model refused the request: its message says what was wrong."
    if isinstance(err, KeyError):
        return " A dictionary didn't have that key."
    return ""


def anchor(err) -> str | None:
    text = str(err)
    if "answered 400" in text:
        return MULTI
    if isinstance(err, (TypeError, KeyError)) and "NoneType" in text:
        return READING
    return None


# ---------------------------------------------------------------------------------------------
# The tickets, the fake model and a client


def load_tickets() -> list[dict]:
    with open(work_root() / "data" / "support-tickets.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def ticket(ticket_id: str) -> dict:
    return next(t for t in load_tickets() if t["id"] == ticket_id)


def script() -> dict:
    return json.loads((module_dir() / "fake_llm.json").read_text())


@contextlib.contextmanager
def fake(script_dict=None):
    """The course's fake model, fresh, with LLM_BASE_URL, LLM_API_KEY and LLM_MODEL pointing at it,
    and a client for it. Yields (server, client)."""
    names = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "CRASH_AT", "FAIL_AT")
    saved = {name: os.environ.get(name) for name in names}
    with fake_llm(script_dict, api_key=KEY) as llm:
        os.environ.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL)
        os.environ.pop("CRASH_AT", None)
        os.environ.pop("FAIL_AT", None)
        client = httpx.Client(base_url=llm.base_url, headers={"Authorization": f"Bearer {KEY}"},
                              timeout=60)
        try:
            yield llm, client
        finally:
            client.close()
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


def expect_answered(llm, see, task):
    """No request fell through to the fake's default reply, and none sent `seed`."""
    for r in llm.model_requests:
        if "seed" in (r["body"] or {}):
            fail("A request had a \"seed\". Leave it out: Gemini refuses any request that has one. "
                 "Use chat() as it is given." + hints(task), see=REAL)
    defaults = [r for r in llm.model_requests if r["rule"] == "default"]
    if defaults:
        body = defaults[0]["body"] or {}
        messages = body.get("messages", [])
        roles = [m.get("role") for m in messages]
        system = next((m.get("content") or "" for m in messages if m.get("role") == "system"), "")
        if not body.get("tools") and "role-playing a customer" not in system:
            fail(f"The fake model had no recorded reply for a request without tools (roles "
                 f"{roles}): its system prompt wasn't CUSTOMER_PROMPT (or JUDGE_PROMPT), filled in "
                 "with the ticket. Build the customer's messages with customer_messages()."
                 + hints(task), see=CUSTOMER)
        fail(f"The fake model had no recorded reply for one request (roles {roles}). The agent's "
             "first turn must start from agent.start(ticket_id) on a new thread, and a later turn "
             "is the customer's words as one user message on the same thread." + hints(task),
             see=MULTI)


def expect_runs_in_order(llm, see, task):
    """Each ticket's requests belong to runs 1, 2, 3, ... in order, never overlapping."""
    latest = {}
    for r in llm.model_requests:
        if r["run"] is None or (r["body"] or {}).get("tools") is None:
            continue
        messages = (r["body"] or {}).get("messages", [])
        first = next((m.get("content") for m in messages if m.get("role") == "user"), None)
        if r["run"] < latest.get(first, 0):
            fail("Your runs of one ticket overlapped: a request of an earlier run came after a later "
                 "run had started. Run each ticket's runs one after the other, never at the same "
                 "time." + hints(task), see=SEQUENTIAL)
        latest[first] = r["run"]


# ---------------------------------------------------------------------------------------------
# The reference grading, computed here


def ref_end_state(t, snapshot, turns=1) -> dict:
    expected = t["expected"]
    replies = [r["body"].lower() for r in snapshot["replies"] if r["ticket_id"] == t["id"]]
    return {
        "refunds": sorted((r["order_id"], r["amount"]) for r in snapshot["refunds"])
                   == sorted((r["order_id"], r["amount"]) for r in expected["refunds"]),
        "escalated": any(e["ticket_id"] == t["id"] for e in snapshot["escalations"]) == expected["escalated"],
        "replies": len(replies) == turns,
        "must_say": all(any(p.lower() in r for r in replies) for p in expected["must_say"]),
    }


def ref_match(mode, path, reference) -> bool:
    return {"strict": path == reference,
            "unordered": Counter(path) == Counter(reference),
            "subset": Counter(path) <= Counter(reference),
            "superset": Counter(path) >= Counter(reference)}[mode]


def ref_grade_path(t, path) -> dict:
    grades = {mode: ref_match(mode, path, t["reference"]) for mode in ("strict", "unordered", "subset", "superset")}
    grades["wasted_steps"] = len(path) - len(t["reference"])
    grades["forbidden"] = sorted(set(path) & set(t["forbidden"]))
    return grades


def expect_record(record, where, see, task, keys=RECORD_KEYS):
    if not isinstance(record, dict):
        fail(f"{where} should give back a dictionary, but gave back {short(record)}." + hints(task),
             see=see)
    missing = [key for key in keys if key not in record]
    if missing:
        fail(f"The record {where} gave back has no {', '.join(repr(k) for k in missing)}. A record "
             f"has {', '.join(keys)}." + hints(task), see=see)
    checks = record.get("checks")
    if not isinstance(checks, dict) or set(checks) != set(CHECK_KEYS):
        fail(f"The record's \"checks\" should be grade_end_state()'s four checks, "
             f"{', '.join(CHECK_KEYS)}, but it's {short(checks)}." + hints(task), see=END_STATE)


__all__ = ["expect", "fail"]
