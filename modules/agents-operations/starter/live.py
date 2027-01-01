"""Task 6: run your leashed agent on a real model.

Don't run this file yourself: run

    uv run course live agents-operations

That command reads the .env in the course folder, runs this file with your real model, and
records each call (no key, no prompt text) in live_run.json. This file runs three tickets on a
new desk, each with your run() and traced with your setup_tracing(), into a fresh traces.jsonl:

- T-105 and T-104, with the LIVE_BUDGET: about 3 and 4 model calls;
- T-101, with TINY_BUDGET: any model's first call uses more tokens than that, so your
  agent_step() must stop the run before the second one, with a wrap-up.

About 8 model calls in all. Commit live_run.json and traces.jsonl together. You don't need to
change this file.
"""

import sys

import httpx

import ops
from agent import AgentError, connect
from desk import ledger, open_desk

TICKETS = [("T-105", "LIVE_BUDGET"), ("T-104", "LIVE_BUDGET"), ("T-101", "TINY_BUDGET")]
LIVE_BUDGET = {"tokens": 30_000, "usd": None, "seconds": 300}  # a cap: a real model may wander
TINY_BUDGET = {"tokens": 100, "usd": None, "seconds": None}  # less than any first call uses


def main():
    client, model = connect()
    ops.TRACES.unlink(missing_ok=True)  # the file holds this run's traces only
    provider = ops.setup_tracing(ops.TRACES)
    tracer = provider.get_tracer("live")
    db = open_desk(":memory:")  # a new desk: no kill switch left on, no refund already made
    print(f"Model: {model}")
    try:
        with client:
            for ticket_id, budget_name in TICKETS:
                budget = {"LIVE_BUDGET": LIVE_BUDGET, "TINY_BUDGET": TINY_BUDGET}[budget_name]
                result = ops.run(db, client, model, ticket_id, tracer, budget=budget)
                spend = result["spent"]
                print(f"\n{ticket_id} ({budget_name}): {spend['calls']} model call(s), "
                      f"{spend['tokens']} tokens" + (f", stopped: {result['stopped']}"
                                                     if result["stopped"] else ""))
                print(f"  tools: {', '.join(step['tool'] for step in result['steps']) or 'none'}")
                print(f"  answer: {result['answer'][:200]}")
    except (AgentError, httpx.HTTPError) as err:
        print(f"{type(err).__name__}: {str(err)[:300]}")
        if "429" in str(err)[:60]:
            print("429 is the free tier's rate limit: wait a minute, then run it again.")
        return 1
    finally:
        provider.shutdown()
    side_effects = ledger(db)
    print(f"\nLedger: {len(side_effects['refunds'])} refund(s), {len(side_effects['replies'])} "
          f"reply(s), {len(side_effects['escalations'])} escalation(s)")
    print(f"Traces: {ops.TRACES}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AgentError as err:
        sys.exit(str(err))
