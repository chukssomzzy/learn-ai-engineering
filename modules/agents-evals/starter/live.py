"""Task 5: two simulated customers on your real model.

Don't run this file yourself: run

    uv run course live agents-evals

That command reads the .env at the top of the course folder and runs this file with your real
model's settings, through a small recorder that writes live_run.json (no key, no prompt text).
This file runs your simulate() (evals.py) on two tickets, one conversation each, and writes
every conversation to sim_runs.jsonl, one line each, as soon as it ends (so if the second one
fails, you still have the first, and can read it). The check compares the two files: the same
model calls, in the same order, with the same models and tokens.

Both sides are real models: the agent uses LLM_MODEL, and the simulated customer uses
LLM_FALLBACK_MODEL if your .env sets one (a second model, so the customer isn't the agent
talking to itself), or LLM_MODEL again.

A free tier allows only so many requests a minute, so the conversations are kept short:
at most MAX_TURNS agent turns each, and at most MAX_CALLS agent model calls in a whole
conversation (the agent stops there, like at its own step limit). That's at most
2 x (MAX_CALLS + MAX_TURNS - 1) = 24 model calls, and usually about 14. It waits
SECONDS_BETWEEN_CALLS between two requests, so a burst doesn't hit a per-minute limit.
You don't need to change this file.
"""

import json
import os
import sys
import time
from pathlib import Path

import agent
import evals
from desk import load_tickets

HERE = Path(__file__).resolve().parent
LIVE_TICKETS = ("T-105", "T-108")  # a customer with a follow-up, and one who pushes back once
MAX_TURNS = 3  # agent turns in one conversation
MAX_CALLS = 10  # agent model calls in one conversation (agent.MAX_STEPS counts a whole thread)
SECONDS_BETWEEN_CALLS = 4.0
SIM_RUNS = HERE / "sim_runs.jsonl"


def paced(client):
    """Make the client wait SECONDS_BETWEEN_CALLS between two requests (an httpx event hook)."""
    last = [0.0]

    def wait(request):
        pause = last[0] + SECONDS_BETWEEN_CALLS - time.monotonic()
        if pause > 0:
            time.sleep(pause)
        last[0] = time.monotonic()

    client.event_hooks["request"].append(wait)
    return client


def main():
    client, model = agent.connect()
    customer_model = os.environ.get("LLM_FALLBACK_MODEL") or model
    agent.MAX_STEPS = MAX_CALLS  # the agent's step limit, for every conversation of this run
    tickets = {ticket["id"]: ticket for ticket in load_tickets()}
    print(f"Agent: {model}. Simulated customer: {customer_model}.\n")
    SIM_RUNS.write_text("")  # this run's conversations only
    written = 0
    with paced(client):
        for ticket_id in LIVE_TICKETS:
            ticket = tickets[ticket_id]
            sim = evals.simulate(client, model, ticket, customer_model=customer_model,
                                 max_turns=MAX_TURNS)
            evals.report_simulation(ticket, sim)
            print()
            line = {key: sim[key] for key in ("ticket_id", "turns", "stop", "checks", "passed",
                                              "calls", "ledger")}
            with SIM_RUNS.open("a") as f:  # each conversation as soon as it ends
                f.write(json.dumps(line) + "\n")
            written += 1
    print(f"Wrote {written} conversations to {SIM_RUNS.name}: commit it with live_run.json.")


if __name__ == "__main__" and not sys.flags.interactive:
    try:
        main()
    except agent.AgentError as err:
        sys.exit(str(err))
    except NotImplementedError:
        sys.exit("simulate() isn't written yet: finish Task 4 first.")
