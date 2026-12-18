"""Optional Task 5: your LangGraph agent and the hand-built one, side by side on the twelve tasks
of data/agent-tasks.jsonl, each task run RUNS times in a row.

Restart the fake model first (Ctrl+C in its terminal, then start it again), so every task's runs
start at run 1. Then:

    uv run python work/llm-agent-frameworks/compare.py
"""

import sys

from graph import ask
from handmade import run_agent
from shared import AgentError, check_run, connect, get_index, load_tasks

RUNS = 3  # runs of each task, one after the other


def evaluate(agent, client, model, tasks, runs=RUNS):
    """Run each task `runs` times in a row with agent(client, model, task_text), and score each
    run with check_run. Give back {"runs": ..., "passed": ..., "success_rate": ...,
    "mean_calls": ...}. (Task 5)"""
    raise NotImplementedError


def main():
    client, model = connect()
    tasks = load_tasks()
    print("Indexing the lessons...", file=sys.stderr, flush=True)
    get_index()
    with client:
        print("Hand-built agent:")
        hand = evaluate(run_agent, client, model, tasks)
        print("LangGraph agent:")
        graph = evaluate(ask, client, model, tasks)
    print(f"\n{'':12}{'passed':>10}{'success':>10}{'calls/run':>11}")
    for name, score in (("hand-built", hand), ("LangGraph", graph)):
        passed = f"{score['passed']}/{score['runs']}"
        print(f"{name:12}{passed:>10}{score['success_rate']:>10.0%}{score['mean_calls']:>11.2f}")


if __name__ == "__main__" and not sys.flags.interactive:
    try:
        main()
    except AgentError as err:
        sys.exit(str(err))
