"""Evaluate the research agent: run every task in the agent eval set 3 times, check each run's
outcome and the tools it used, and report the success rate and the model calls per run.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-agents

Then, in your first terminal, run the eval:

    uv run python work/llm-agents/evals.py

Add --failed to see the trace of every run that failed. Task 6 runs two tasks on your real
model instead, with `uv run course live llm-agents`.
"""

import json
import math
import sys
from pathlib import Path

import agent  # your research agent: agent.run_agent(), agent.show_trace()

HERE = Path(__file__).parent  # work/llm-agents/
TASKS = HERE.parent.parent / "data" / "agent-tasks.jsonl"  # the agent eval set, in the course folder
RUNS = 3  # Task 5: how many times each task runs, one run after the other
LIVE_TASKS = ("t01", "t11")  # Task 6: the tasks the live run gives your real model, once each


def load_tasks(path=TASKS):
    """The agent eval set: one dictionary per task, with "id", "task", "must_say", "lessons"
    and "tools". Given, ready to use."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def outcome_ok(case, state):
    """Task 5: True if the agent's answer contains every phrase in case["must_say"], ignoring
    capitals."""
    raise NotImplementedError


def right_tools_ok(case, state):
    """Task 5: True if the agent called every tool in case["tools"], and its searches found a
    chunk of every lesson in case["lessons"]."""
    raise NotImplementedError


def run_eval(cases, runs=RUNS):
    """Task 5: run the agent on each task `runs` times in a row, and grade every run. Give back
    one record per run: {"id", "run", "status", "outcome", "right_tools", "passed",
    "model_calls", "state"}."""
    raise NotImplementedError


def success_rate(records):
    """Task 5: the share of the runs that passed."""
    raise NotImplementedError


def mean_model_calls(records):
    """Task 5: the average number of model calls per run."""
    raise NotImplementedError


def pass_hat_k(records, k):
    """Task 8 (optional): pass^k, the chance that k runs of a task ALL pass, averaged over the
    tasks."""
    raise NotImplementedError


def pass_at_k(records, k):
    """Task 8 (optional): pass@k, the chance that at least one of k runs of a task passes,
    averaged over the tasks."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# The report: ready-made


def report(cases, records):
    print(f"{len(cases)} tasks, {len(records) // len(cases)} runs each: {len(records)} runs")
    print()
    print("task  passed  outcome  right tools  model calls")
    for case in cases:
        mine = [record for record in records if record["id"] == case["id"]]
        outcome = sum(record["outcome"] for record in mine)
        tools_ok = sum(record["right_tools"] for record in mine)
        passed = sum(record["passed"] for record in mine)
        print(f"{case['id']:<6}{passed} of {len(mine)}  {outcome} of {len(mine)}   "
              f"{tools_ok} of {len(mine)}       {mean_model_calls(mine):.1f}")
    passed = sum(record["passed"] for record in records)
    print()
    print(f"Success rate: {success_rate(records):.2f} ({passed} of {len(records)} runs)")
    print(f"Model calls per run: {mean_model_calls(records):.2f} on average")
    failed = [f"{record['id']} run {record['run']} ({record['status']})"
              for record in records if not record["passed"]]
    print(f"Failed: {', '.join(failed) or 'none'}")
    try:
        hat = "  ".join(f"pass^{k} {pass_hat_k(records, k):.2f}" for k in (1, 2, 3))
        at = "  ".join(f"pass@{k} {pass_at_k(records, k):.2f}" for k in (1, 2, 3))
    except NotImplementedError:
        return  # Task 8 (optional) isn't written
    print(hat)
    print(at)


def live(cases):
    """Task 6: run each of LIVE_TASKS once, and print its trace and its checks."""
    for case in cases:
        if case["id"] not in LIVE_TASKS:
            continue
        print(f"--- {case['id']}")
        state = agent.run_agent(case["task"])
        agent.show_trace(state)
        outcome = "pass" if outcome_ok(case, state) else "FAIL"
        tools_ok = "pass" if right_tools_ok(case, state) else "FAIL"
        print(f"Checks: outcome {outcome}, right tools {tools_ok}")
        print()
    return 0


def main(args):
    cases = load_tasks()
    try:
        if "--live" in args:
            return live(cases)
        print(f"Running {len(cases)} tasks, {RUNS} times each...", flush=True)
        records = run_eval(cases)
        report(cases, records)
    except NotImplementedError:
        print("Task 5 isn't written yet: write outcome_ok(), right_tools_ok(), run_eval(), "
              "success_rate() and mean_model_calls().")
        return 1
    if "--failed" in args:
        for record in records:
            if not record["passed"]:
                print()
                print(f"--- {record['id']} run {record['run']}")
                agent.show_trace(record["state"])
    return 0


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    sys.exit(main(sys.argv[1:]))
