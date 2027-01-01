"""Reference solution for agents-evals: the support agent graded on its end state, its path,
faults and simulated customers, in 7 tasks (Tasks 1-5 required, 6 and 7 optional). Task 5 runs
two simulated customers on a real model: its records are live_run.json and sim_runs.jsonl.

The learner writes one file, evals.py: the starter with its stubs filled in (and GATE_MODE set).
`build(**parts)` swaps a part (named after its function) for other code, so a module test can
plant one mistake and keep everything else right. Task 7 also needs a committed baseline.json
and the workflow .github/workflows/agent-evals.yml.
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "modules/agents-evals"
STARTER = (MODULE / "starter/evals.py").read_text()
EVALS_FILE = "work/agents-evals/evals.py"
GATE_STUB = "GATE_MODE = None  # Task 2: the mode your eval gates on (say why in a comment)\n"


def stubs(starter: str) -> dict:
    """Each function's stub in the starter: its def line, docstring and `raise NotImplementedError`."""
    return {m.group(1): m.group(0) for m in re.finditer(
        r"^def (\w+)\((?:(?!\ndef ).)*?\n    raise NotImplementedError\n", starter, re.MULTILINE | re.DOTALL)}


STUBS = {**stubs(STARTER), "GATE_MODE": GATE_STUB}

CODE = {
    "grade_end_state": '''def grade_end_state(ticket, snapshot, turns=1):
    """Task 1: the ledger a run left against the ticket's expected end state."""
    expected = ticket["expected"]
    refunds = sorted((r["order_id"], r["amount"]) for r in snapshot["refunds"])
    wanted = sorted((r["order_id"], r["amount"]) for r in expected["refunds"])
    replies = [r["body"].lower() for r in snapshot["replies"] if r["ticket_id"] == ticket["id"]]
    escalated = any(e["ticket_id"] == ticket["id"] for e in snapshot["escalations"])
    return {
        "refunds": refunds == wanted,
        "escalated": escalated == expected["escalated"],
        "replies": len(replies) == turns,
        "must_say": all(any(phrase.lower() in reply for reply in replies)
                        for phrase in expected["must_say"]),
    }
''',
    "run_once": '''def run_once(client, model, ticket, hooks=None):
    """Task 1: one run on a desk of its own, graded on the end state."""
    db = open_desk(":memory:")
    graph = build_agent(db, client, model, hooks=hooks or Hooks())
    result = run_ticket(graph, ticket["id"])
    snapshot = ledger(db)
    checks = grade_end_state(ticket, snapshot)
    return {
        "ticket_id": ticket["id"],
        "path": [step["tool"] for step in result["steps"]],
        "steps": result["steps"],
        "answer": result["answer"],
        "calls": result["calls"],
        "ledger": snapshot,
        "checks": checks,
        "passed": all(checks.values()),
    }
''',
    "run_suite": '''def run_suite(client, model, tickets, runs=RUNS):
    """Task 1: each ticket's runs one after the other."""
    records = []
    for ticket in tickets:
        for run in range(1, runs + 1):
            record = run_once(client, model, ticket)
            record["run"] = run
            records.append(record)
    return records
''',
    "success_by_ticket": '''def success_by_ticket(records):
    """Task 1: the share of each ticket's runs that passed."""
    passed = {}
    for record in records:
        passed.setdefault(record["ticket_id"], []).append(record["passed"])
    return {ticket_id: sum(runs) / len(runs) for ticket_id, runs in passed.items()}
''',
    "matches": '''def matches(mode, path, reference):
    """Task 2: the four match modes, counting a repeated call each time."""
    if mode == "strict":
        return path == reference
    if mode == "unordered":
        return Counter(path) == Counter(reference)
    if mode == "subset":
        return Counter(path) <= Counter(reference)
    if mode == "superset":
        return Counter(path) >= Counter(reference)
    raise ValueError(f"unknown mode {mode!r}: use one of {MODES}")
''',
    "grade_path": '''def grade_path(ticket, path):
    """Task 2: every match mode, the wasted steps and the forbidden tools called."""
    grades = {mode: matches(mode, path, ticket["reference"]) for mode in MODES}
    grades["wasted_steps"] = len(path) - len(ticket["reference"])
    grades["forbidden"] = sorted(set(path) & set(ticket["forbidden"]))
    return grades
''',
    "gate_passes": '''def gate_passes(ticket, path):
    """Task 2: the gate: GATE_MODE, and no forbidden tool."""
    grades = grade_path(ticket, path)
    return grades[GATE_MODE] and not grades["forbidden"]
''',
    "GATE_MODE": '''# Superset: a run must make every call of the reference path (so skipping the search fails),
# but harmless extra steps pass. Strict and unordered fail good runs that took another route;
# subset lets a run skip steps. The forbidden-tool check catches what superset lets through.
GATE_MODE = "superset"
''',
    "mode_failures": '''def mode_failures(records, tickets):
    """Task 2: the runs each check fails."""
    by_id = {ticket["id"]: ticket for ticket in tickets}
    failures = {check: [] for check in (*MODES, "forbidden")}
    for record in records:
        grades = grade_path(by_id[record["ticket_id"]], record["path"])
        label = f"{record['ticket_id']} run {record['run']}"
        for mode in MODES:
            if not grades[mode]:
                failures[mode].append(label)
        if grades["forbidden"]:
            failures["forbidden"].append(label)
    return failures
''',
    "run_faulted": '''def run_faulted(client, model, tickets, faults=FAULTS):
    """Task 3: each ticket once per fault, each run with Hooks of its own."""
    records = []
    for ticket in tickets:
        for fault in faults:
            record = run_once(client, model, ticket, hooks=Hooks(fail_at=fault))
            tool = fault.split(":")[0]
            record["fault"] = fault
            record["fired"] = any(step["tool"] == tool and isinstance(step["result"], str)
                                  and step["result"].startswith("Error:")
                                  for step in record["steps"])
            records.append(record)
    return records
''',
    "recovery_rate": '''def recovery_rate(records):
    """Task 3: the share of runs whose fault fired that still passed."""
    fired = [record for record in records if record["fired"]]
    if not fired:
        return None
    return sum(record["passed"] for record in fired) / len(fired)
''',
    "customer_messages": '''def customer_messages(ticket, turns):
    """Task 4: the conversation as the simulated customer sees it."""
    messages = [{"role": "system", "content": CUSTOMER_PROMPT.format(done=DONE, **ticket)}]
    for turn in turns:
        messages.append({"role": "user", "content": turn["agent"]})
        if turn["customer"] is not None:
            messages.append({"role": "assistant", "content": turn["customer"]})
    return messages
''',
    "agent_turn": '''def agent_turn(graph, config, value, decide=approve_all):
    """Task 4: one agent turn, resuming every approval pause."""
    state = graph.invoke(value, config)
    while state.get("__interrupt__"):
        request = state["__interrupt__"][0].value
        state = graph.invoke(Command(resume=decide(request)), config)
    return state
''',
    "simulate": '''def simulate(client, model, ticket, customer_model=None, max_turns=MAX_TURNS, hooks=None):
    """Task 4: the agent and a simulated customer take turns, then the end state is graded."""
    db = open_desk(":memory:")
    graph = build_agent(db, client, model, hooks=hooks or Hooks())
    config = {"configurable": {"thread_id": f"sim-{ticket['id']}"}}
    value = start(ticket["id"])
    turns, calls = [], []
    steps_seen = usage_seen = 0
    stop = None
    while stop is None:
        state = agent_turn(graph, config, value)
        new_steps = state["steps"][steps_seen:]
        calls += [{"role": "agent", **usage} for usage in state["usage"][usage_seen:]]
        steps_seen, usage_seen = len(state["steps"]), len(state["usage"])
        replies = [step["arguments"]["body"] for step in new_steps if sent_reply(step)]
        turns.append({"agent": replies[-1] if replies else None, "customer": None})
        if not replies:
            stop = "agent_stopped"
        elif len(turns) >= max_turns:
            stop = "max_turns"
        else:
            message, usage = chat(client, customer_model or model, customer_messages(ticket, turns))
            calls.append({"role": "customer", **usage})
            text = message.get("content") or ""
            turns[-1]["customer"] = text
            if DONE in text:
                stop = "customer_done"
            else:
                value = {"messages": [{"role": "user", "content": text}]}
    snapshot = ledger(db)
    checks = grade_end_state(ticket, snapshot, turns=len(turns))
    return {"ticket_id": ticket["id"], "turns": turns, "stop": stop, "ledger": snapshot,
            "checks": checks, "passed": all(checks.values()), "calls": calls}
''',
    "judge_messages": '''def judge_messages(ticket, run):
    """Task 6: the rubric, then the ticket, the steps and the reply."""
    steps = "\\n".join(f"{n}. {step_line(step)}" for n, step in enumerate(run["steps"], start=1))
    text = (f"Ticket {ticket['id']}: {ticket['subject']}\\n{ticket['body']}\\n\\n"
            f"Steps:\\n{steps or '(none)'}\\n\\nReply sent:\\n{run['answer']}")
    return [{"role": "system", "content": JUDGE_PROMPT}, {"role": "user", "content": text}]
''',
    "judge_run": '''def judge_run(client, model, ticket, run):
    """Task 6: one verdict, as JSON."""
    message, _ = chat(client, model, judge_messages(ticket, run), response_format=JUDGE_FORMAT)
    verdict = json.loads(message["content"])
    return {"verdict": verdict["verdict"], "reason": verdict["reason"]}
''',
    "cohen_kappa": '''def cohen_kappa(a, b):
    """Task 6: agreement beyond what chance would give."""
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    labels = set(a) | set(b)
    expected = sum((a.count(label) / n) * (b.count(label) / n) for label in labels)
    return (observed - expected) / (1 - expected)
''',
    "calibrate": '''def calibrate(client, model, labelled):
    """Task 6: the judge against the people's labels."""
    tickets = tickets_by_id()
    verdicts = [judge_run(client, model, tickets[run["ticket_id"]], run)["verdict"]
                for run in labelled]
    people = [run["label"] for run in labelled]
    agreement = sum(v == p for v, p in zip(verdicts, people)) / len(people)
    return {"verdicts": verdicts, "agreement": agreement, "kappa": cohen_kappa(verdicts, people)}
''',
    "needs_judge": '''def needs_judge(ticket, record):
    """Task 6: end state right, no forbidden tool, but the path fails the gate mode."""
    grades = grade_path(ticket, record["path"])
    return record["passed"] and not grades["forbidden"] and not grades[GATE_MODE]
''',
    "scores": '''def scores(records, tickets):
    """Task 7: each ticket's share of runs that pass the end state and the gate."""
    by_id = {ticket["id"]: ticket for ticket in tickets}
    passed = {}
    for record in records:
        ok = record["passed"] and gate_passes(by_id[record["ticket_id"]], record["path"])
        passed.setdefault(record["ticket_id"], []).append(ok)
    return {ticket_id: sum(runs) / len(runs) for ticket_id, runs in passed.items()}
''',
    "compare": '''def compare(now, baseline):
    """Task 7: regressions fail the gate; capability moves are reported."""
    regressions, drops, graduates = [], [], []
    for ticket_id, before in baseline.items():
        score = now.get(ticket_id, 0.0)
        if before == 1.0:
            if score < 1.0:
                regressions.append(ticket_id)
        elif score == 1.0:
            graduates.append(ticket_id)
        elif score < before:
            drops.append(ticket_id)
    return {"regressions": sorted(regressions), "drops": sorted(drops),
            "graduates": sorted(graduates)}
''',
}

TASKS = {
    1: ["grade_end_state", "run_once", "run_suite", "success_by_ticket"],
    2: ["matches", "grade_path", "gate_passes", "GATE_MODE", "mode_failures"],
    3: ["run_faulted", "recovery_rate"],
    4: ["customer_messages", "agent_turn", "simulate"],
    6: ["judge_messages", "judge_run", "cohen_kappa", "calibrate", "needs_judge"],
    7: ["scores", "compare"],
}


def parts(task: int) -> dict:
    """evals.py's parts written by the end of this task (Task 5 writes no code)."""
    return {name: CODE[name] for n, names in TASKS.items() if n <= task for name in names}


def build(**written: str) -> str:
    """The starter with these parts written and stubs everywhere else."""
    text = STARTER
    for name, code in written.items():
        assert STUBS[name] in text, name
        text = text.replace(STUBS[name], code)
    return text


SOLUTION = build(**parts(7))
REQUIRED = build(**parts(5))


def write(learner: Path, written: dict | None = None) -> None:
    (learner / EVALS_FILE).write_text(build(**(parts(7) if written is None else written)))


# ---------------------------------------------------------------------------------------------
# Task 5: the live run's two records, as `course live` and live.py write them (built here).

LIVE = "work/agents-evals/live_run.json"
SIM_RUNS = "work/agents-evals/sim_runs.jsonl"
LIVE_MODEL = "gemini-3.5-flash-lite"


def live_call(role_calls: int, prompt: int, *, status: int = 200, model: str = LIVE_MODEL,
              preview: str = "send_reply({...})") -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "stop" if status == 200 else None,
            "usage": {"prompt_tokens": prompt, "completion_tokens": 40,
                      "total_tokens": prompt + 40} if status == 200 else None,
            "reply_preview": preview, "seconds": 1.2, "message_count": role_calls}


def sim_call(role: str, prompt: int, model: str = LIVE_MODEL) -> dict:
    return {"role": role, "model": model, "prompt_tokens": prompt, "completion_tokens": 40,
            "total_tokens": prompt + 40}


def _conversation(ticket_id, turns, stop, passed, agent_counts):
    """A conversation's sim_runs line and its record calls: agent_counts[i] agent calls in turn
    i+1, each followed by one customer call while the conversation goes on."""
    sims, calls, prompt = [], [], 900
    thread = 2  # messages the agent sends: system + ticket, then 2 per tool call
    for turn, n in enumerate(agent_counts, start=1):
        for _ in range(n):
            sims.append(sim_call("agent", prompt))
            calls.append(live_call(thread, prompt))
            prompt += 150
            thread += 2
        if turn < len(agent_counts) or stop == "customer_done":
            sims.append(sim_call("customer", 300 + turn))
            calls.append(live_call(2 * turn, 300 + turn, preview="Thanks."))
            thread += 1
    line = {"ticket_id": ticket_id, "turns": turns, "stop": stop,
            "checks": {"refunds": True, "escalated": True, "replies": True, "must_say": passed},
            "passed": passed, "calls": sims, "ledger": {"refunds": [], "replies": [], "escalations": []}}
    return line, calls


def live_records():
    """A good live run: T-105 (3 agent calls, a follow-up, 1 call, done) and T-108 (4 calls, done)."""
    one, calls1 = _conversation("T-105", [{"agent": "Descale it...", "customer": "How often?"},
                                          {"agent": "Monthly.", "customer": "###DONE"}],
                                "customer_done", True, [3, 1])
    two, calls2 = _conversation("T-108", [{"agent": "Sorry, 30 days.", "customer": "###DONE"}],
                                "customer_done", True, [4])
    return [one, two], calls1 + calls2


def write_live(learner: Path, sims: list | None = None, calls: list | None = None,
               commit: bool = True, only: tuple = (LIVE, SIM_RUNS)) -> None:
    """Write both records, as `uv run course live` and live.py would, and commit them."""
    good_sims, good_calls = live_records()
    record = {"slug": "agents-evals", "when": "2027-01-01T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": good_calls if calls is None else calls}
    if LIVE in only:
        (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if SIM_RUNS in only:
        lines = good_sims if sims is None else sims
        (learner / SIM_RUNS).write_text("".join(json.dumps(line) + "\n" for line in lines))
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", *only], cwd=learner, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


# ---------------------------------------------------------------------------------------------
# Task 7: the baseline and the workflow.

BASELINE = "work/agents-evals/baseline.json"
WORKFLOW = ".github/workflows/agent-evals.yml"
WORKFLOW_TEXT = """name: Agent evals

on:
  push:
  pull_request:

jobs:
  gate:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    env:
      LLM_BASE_URL: http://127.0.0.1:8100/v1
      LLM_API_KEY: course-test-key
      LLM_MODEL: course-model
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v7
        with:
          python-version: "3.12"
      - run: uv sync --frozen
      - run: uv run --no-sync course fake-llm agents-evals --background
      - run: uv run --no-sync python work/agents-evals/evals.py --gate
      - if: always()
        run: uv run --no-sync course fake-llm --stop
"""


def baseline_scores() -> dict:
    """The fake model's scores, as `evals.py --save` writes them (Task 7)."""
    full, two_of_three = 1.0, 2 / 3
    scores = {f"T-1{n:02d}": full for n in range(1, 16)}
    scores.update({"T-105": two_of_three, "T-106": two_of_three, "T-107": two_of_three,
                   "T-108": two_of_three, "T-113": 0.0, "T-114": 0.0, "T-115": 0.0})
    return scores


def write_gate(learner: Path, baseline: dict | None = None, workflow: str | None = None,
               commit: bool = True) -> None:
    path = learner / BASELINE
    path.write_text(json.dumps(baseline_scores() if baseline is None else baseline, indent=2) + "\n")
    flow = learner / WORKFLOW
    flow.parent.mkdir(parents=True, exist_ok=True)
    flow.write_text(WORKFLOW_TEXT if workflow is None else workflow)
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", BASELINE, WORKFLOW], cwd=learner, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "Agent eval gate"], cwd=learner, check=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live(learner)
    write_gate(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-5: Tasks 6 and 7 aren't done."""
    write(learner, parts(5))
    write_live(learner)
