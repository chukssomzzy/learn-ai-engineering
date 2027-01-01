"""Your durable layer: the support desk's agent, made to survive a crash and to wait for a person.

desk.py, tools.py and agent.py are given code (the same in every module of this track). This file
imports them and, from Task 2 on, builds the agent again from their parts, so that:

- every step is saved to a SQLite checkpointer, and a run carries on after a restart or a crash;
- each call with a side effect gets an idempotency key made from what the call IS (the thread,
  the ticket, the tool and its arguments), never the model's call id, so it happens once;
- a refund, or a reply that promises money, waits for a person, who approves, edits or rejects it.

    START -> agent --(read-only calls)------> lookup --> agent
                   --(calls with effects)---> review --> decide --> act --> agent, or END
                   --(no tool call)---------> END

Try it on the fake model (start it first: uv run course fake-llm agents-durable):

    uv run python work/agents-durable/durable.py T-102              # runs to the pause, exits
    uv run python work/agents-durable/durable.py T-102 --approve    # a new process carries on
"""

import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.errors import EmptyInputError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy, interrupt

from agent import (MAX_STEPS, TOOLS, AgentError, DeskState, arguments_of, build_agent, chat,
                   connect, outcome, read_only, replied, start)
from desk import ledger, open_desk
from tools import LEDGER_TOOLS, Hooks, ToolError, ToolFault, call_tool

HERE = Path(__file__).parent  # work/agents-durable/
DESK = Path(os.environ.get("DESK_DB") or HERE / "desk.db")
CHECKPOINTS = Path(os.environ.get("CHECKPOINTS_DB") or HERE / "checkpoints.db")

# What the model reads as a tool's result when the call didn't happen.
REJECTED = "Not done: a reviewer rejected this call. Their note: {note}"
CHANGED = ("Not done: order {order_id} was refunded by someone else while this call waited for "
           "approval.")
RETRY_INTERVAL = 0.5  # seconds before the lookup node's first retry (optional Task 8)


class DurableState(DeskState):
    """The base's state (ticket_id, messages, steps, usage, calls), plus:"""
    thread_id: str  # the run's thread: part of every idempotency key
    requested_by: str  # who started the run: they may not approve its calls (Task 5)
    pending: list  # the latest message's calls: {"call_id", "tool", "arguments", "reason", ...}


def start_durable(ticket_id, thread_id, requested_by="agent"):
    """The state a run starts from: the base's start(), plus the thread and who started it."""
    return {**start(ticket_id), "thread_id": thread_id, "requested_by": requested_by,
            "pending": []}


def config_for(thread_id):
    """The config that tells LangGraph which thread's checkpoints to use."""
    return {"configurable": {"thread_id": thread_id}}


def calls_of(state):
    """Every call in the model's latest message, as {"call_id", "tool", "arguments"}."""
    return [{"call_id": call["id"], "tool": call["function"]["name"],
             "arguments": arguments_of(call)}
            for call in state["messages"][-1].get("tool_calls") or []]


def fingerprint(arguments):
    """A stable hash of a call's arguments: the same arguments always give the same one, in any
    key order. The audit trail keeps these (Task 5)."""
    text = json.dumps(arguments, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------
# Task 1: survive a restart and a crash

# Task 1: set DURABILITY to the mode that saves each step before the next one starts, with a
# comment above it that says why.
DURABILITY = None


def open_checkpointer(path=CHECKPOINTS):
    """A checkpointer that keeps every thread's checkpoints in one SQLite file."""
    raise NotImplementedError  # Task 1


def carry_on(graph, ticket_id, thread_id, requested_by="agent"):
    """Carry on the thread from its last checkpoint, or start the ticket if it has none yet."""
    raise NotImplementedError  # Task 1


def resume(graph, thread_id, decision):
    """Give the paused thread a person's decision, and let it carry on."""
    raise NotImplementedError  # Task 1


# ---------------------------------------------------------------------------------------------
# Task 2: exactly-once side effects


def idempotency_key(thread_id, ticket_id, tool, arguments):
    """The same call on the same thread always gets the same key, whatever ids the model sent."""
    raise NotImplementedError  # Task 2


def decide(state):
    """Fix what each call will run with (the arguments, or a reviewer's edit) and its key."""
    raise NotImplementedError  # Task 2


def refunded_meanwhile(db, item):
    """Whether someone else has refunded this call's order: a refund under another key."""
    raise NotImplementedError  # Task 4


def act(db, state, hooks):
    """Run each call of the latest message with the key decide() saved, or say why it didn't
    run. The pending list is done with: empty it."""
    raise NotImplementedError  # Task 2


# ---------------------------------------------------------------------------------------------
# Task 3: approve, edit or reject a tool call

MONEY = re.compile(r"\$\s?(\d+(?:\.\d+)?)")  # "$12.50", "$ 39"
# A sum that is a limit, not a promise: "under $50", "up to $100". Remove these before looking
# for promised sums: LIMIT.sub("", body).
LIMIT = re.compile(r"\b(?:under|over|below|above|up to|less than|more than|at most|at least)\s+"
                   r"\$\s?\d+(?:\.\d+)?", re.IGNORECASE)


def needs_approval(tool, arguments, steps):
    """Why a person must see this call first, or None when it may run."""
    # Task 3: replace this line with your policy. Until then, only refunds wait for a person.
    return "Every refund needs a person's approval." if tool == "issue_refund" else None


def check_edit(tool, arguments):
    """Raise ValueError unless the arguments fit the tool's schema in TOOLS."""
    raise NotImplementedError  # Task 3


def check_decision(request, decision):
    """Raise ValueError unless the decision is one a person may give this request."""
    raise NotImplementedError  # Task 3


def review(state):
    """Given code: pause for a person before each call that needs approval, one at a time.

    On resume, this node runs again from its first line, so everything before interrupt() must
    give the same answer every time, and do nothing that lasts."""
    pending = state["pending"] or [
        {**item, "reason": needs_approval(item["tool"], item["arguments"], state["steps"])}
        for item in calls_of(state)]
    for n, item in enumerate(pending):
        if item["reason"] and "decision" not in item:
            decision = interrupt({"ticket_id": state["ticket_id"], "tool": item["tool"],
                                  "arguments": item["arguments"], "reason": item["reason"],
                                  "call_id": item["call_id"],
                                  "requested_by": state["requested_by"]})
            return {"pending": [*pending[:n], {**item, "decision": decision}, *pending[n + 1:]]}
    return {"pending": pending}


def reviewed(state):
    """Given code: after review, back to review while a call still waits for a decision, else
    on to decide."""
    waiting = [item for item in state["pending"] if item["reason"] and "decision" not in item]
    return "review" if waiting else "decide"


def decision_of(item):
    """Given code: the decision a pending call runs under. A call that needed no approval runs;
    a call that needed one and has no decision never does: a missing decision is a reject,
    never an approval (it fails closed)."""
    if "decision" in item:
        return item["decision"]
    if not item.get("reason"):
        return {"action": "approve"}
    return {"action": "reject", "note": "No person decided this call."}


# ---------------------------------------------------------------------------------------------
# Task 4: decide later, from another process


def threads(checkpointer):
    """Every thread id the checkpointer holds, each once, newest first."""
    raise NotImplementedError  # Task 4


# ---------------------------------------------------------------------------------------------
# The graph: given nodes, then build_graph, which you write


def think(client, model, state, hooks):
    """Given code: the agent node. One model call; its reply and usage go into the state."""
    hooks.crash("agent")
    message, usage = chat(client, model, state["messages"], TOOLS)
    hooks.crash("agent", "after")
    return {"messages": [message], "usage": [usage], "calls": state["calls"] + 1}


def look_up(db, state, hooks):
    """The lookup node: run the read-only calls. A call that fails goes back to the model as
    "Error: ..." (optional Task 8 changes that for faults that may pass on a second try)."""
    hooks.crash("lookup")
    messages, steps = [], []
    for item in calls_of(state):
        try:
            result = call_tool(db, item["tool"], item["arguments"], hooks=hooks)
        except ToolError as err:
            result = f"Error: {err}"
        content = result if isinstance(result, str) else json.dumps(result)
        messages.append({"role": "tool", "tool_call_id": item["call_id"], "content": content})
        steps.append({"tool": item["tool"], "arguments": item["arguments"], "result": result})
    hooks.crash("lookup", "after")
    return {"messages": messages, "steps": steps}


def route(state):
    """Given code: after the agent node, which node runs the calls in its message, or END."""
    calls = state["messages"][-1].get("tool_calls") or []
    if not calls or state["calls"] >= MAX_STEPS:
        return END
    return "lookup" if all(read_only(call) for call in calls) else "review"


def build_graph(db, client, model, checkpointer=None, hooks=None):
    """The agent's graph, compiled with the checkpointer."""
    raise NotImplementedError  # Task 1


# ---------------------------------------------------------------------------------------------
# Optional Task 7: recover every unfinished run at startup


def recover(graph, checkpointer):
    """Carry on every thread that stopped half-way (a crash), and list the ones that wait for a
    person. Finished threads are left alone."""
    raise NotImplementedError  # Optional Task 7


# ---------------------------------------------------------------------------------------------
# From the command line (given code)


def show(graph, thread_id, state):
    """Print the run: its steps, and what it waits for or how it ended."""
    for step in state.get("steps", []):
        shown = step["result"] if isinstance(step["result"], str) else json.dumps(step["result"])
        print(f"  {step['tool']}({json.dumps(step['arguments'])}) -> {shown[:100]}")
    waiting = graph.get_state(config_for(thread_id)).interrupts
    if waiting:
        request = waiting[0].value
        print(f"Waiting for a person: {request['tool']}({json.dumps(request['arguments'])})\n"
              f"  Why: {request.get('reason')}\n  Interrupt id: {waiting[0].id}")
    elif state.get("messages"):
        print(f"Answer: {outcome(state)['answer']}\nModel calls: {state['calls']}")


def main(args):
    words = list(args)
    if "--recover" in words:
        client, model = connect()
        saver = open_checkpointer()
        with client:
            print(recover(build_graph(open_desk(DESK), client, model, checkpointer=saver), saver))
        return
    options = {}
    for flag in ("--thread", "--as", "--reject", "--edit", "--by"):
        if flag in words:
            at = words.index(flag)
            if at + 1 >= len(words):
                sys.exit(f"{flag} needs a value after it.")
            options[flag] = words.pop(at + 1)
            words.pop(at)
    approve = "--approve" in words
    words = [word for word in words if word != "--approve"]
    if len(words) != 1:
        sys.exit("Give a ticket's id: uv run python work/agents-durable/durable.py T-102 "
                 "[--approve | --reject NOTE | --edit JSON] [--thread ID] [--as NAME]")
    ticket_id = words[0]
    thread_id = options.get("--thread", ticket_id)
    client, model = connect()
    with client:
        graph = build_graph(open_desk(DESK), client, model, checkpointer=open_checkpointer())
        decision = None
        if approve:
            decision = {"action": "approve"}
        elif "--reject" in options:
            decision = {"action": "reject", "note": options["--reject"]}
        elif "--edit" in options:
            decision = {"action": "edit", "arguments": json.loads(options["--edit"])}
        if decision:
            decision["by"] = options.get("--by", "you")
            state = resume(graph, thread_id, decision)
        else:
            state = carry_on(graph, ticket_id, thread_id, options.get("--as", "agent"))
        show(graph, thread_id, state)


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    try:
        main(sys.argv[1:])
    except (AgentError, ValueError) as err:
        sys.exit(str(err))
