"""Given code: the support desk team. You don't change this file.

The same desk, worked by a team, as in module 39: a supervisor decides who works next, a
researcher reads the ticket and looks things up (read-only tools), and a refunder acts (refunds,
escalations and the reply). A person approves before the refunder starts: the approve node
pauses with interrupt().

    START -> supervisor --> researcher --> supervisor
                        --> approve --> refunder --> END once it has replied, else supervisor
                        --> END (done)

Each worker is a small tool loop of its own, with agent.py's chat() and run_tool(). Pass
wrap(name, node) to build_team() to wrap every node, for example in a tracing span per worker.
"""

import json
import operator
import uuid
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from agent import MAX_STEPS, AgentError, approve_all, arguments_of, chat, run_tool, sent_reply
from desk import DESK_DATE
from tools import TOOLS, Hooks

MAX_ROUNDS = 6  # the most decisions the supervisor may make
SUPERVISOR_SYSTEM = (
    "You lead a support team for Brightside Home: a researcher, who reads the ticket and looks "
    "up orders and policies, and a refunder, who issues refunds, escalates and replies to the "
    "customer. Read the briefing and decide who works next: the researcher while there are no "
    "notes, the refunder once the notes say what to do, and done once the customer has a reply."
)
RESEARCHER_SYSTEM = (
    f"You are the researcher in a support team for Brightside Home. Today is {DESK_DATE}. Read "
    "the ticket with get_ticket, and look up what's needed with lookup_order and search_kb. "
    "Don't act: reply with short notes of the facts and what the policies say to do, with the "
    "order id, the amount and the article ids, like [kb-02]."
)
REFUNDER_SYSTEM = (
    "You are the refunder in a support team for Brightside Home. Do what the researcher's notes "
    "say the policies allow: issue_refund, or escalate, then answer the customer with send_reply, "
    "which closes the ticket. Never say you've done something a tool hasn't done."
)
WORKERS = {
    "researcher": (RESEARCHER_SYSTEM, ("get_ticket", "search_kb", "lookup_order")),
    "refunder": (REFUNDER_SYSTEM, ("issue_refund", "escalate", "send_reply")),
}
ROUTE = {"type": "json_schema", "json_schema": {"name": "route", "strict": True, "schema": {
    "type": "object",
    "properties": {"next": {"type": "string", "enum": ["researcher", "refunder", "done"]},
                   "reason": {"type": "string"}},
    "required": ["next", "reason"], "additionalProperties": False}}}


class TeamState(TypedDict):
    ticket_id: str
    notes: Annotated[list, operator.add]  # the researcher's notes: each of its runs adds one
    steps: Annotated[list, operator.add]  # every tool call, by either worker
    decisions: Annotated[list, operator.add]  # the supervisor's decisions, {"next", "reason"}
    usage: Annotated[list, operator.add]  # each model reply's usage, by everyone
    answer: str  # the reply sent to the customer, "" until then
    calls: int  # model calls so far, by everyone


def start_team(ticket_id):
    return {"ticket_id": ticket_id, "notes": [], "steps": [], "decisions": [], "usage": [],
            "answer": "", "calls": 0}


def briefing(state):
    """The ticket and the work so far, as text: what the supervisor and the workers read."""
    notes = "\n".join(f"- {note}" for note in state["notes"]) or "(none yet)"
    actions = "\n".join(f"- {s['tool']}({json.dumps(s['arguments'])}): "
                        f"{'failed' if isinstance(s['result'], str) else 'done'}"
                        for s in state["steps"] if s["tool"] in WORKERS["refunder"][1])
    return (f"Ticket: {state['ticket_id']}\n\nNotes from the researcher:\n{notes}\n\n"
            f"Actions taken:\n{actions or '(none yet)'}")


def run_worker(db, client, model, hooks, role, state):
    """One worker's tool loop, from the briefing. Gives back its last words (a reply it sent,
    if it sent one), its steps and the usage of each of its model calls."""
    system, names = WORKERS[role]
    tools = [t for t in TOOLS if t["function"]["name"] in names]
    messages = [{"role": "system", "content": system}, {"role": "user", "content": briefing(state)}]
    steps, usage = [], []
    for _ in range(MAX_STEPS):
        message, used = chat(client, model, messages, tools)
        messages.append(message)
        usage.append(used)
        if not message.get("tool_calls"):
            return message.get("content") or "", steps, usage
        for call in message["tool_calls"]:
            name = call["function"]["name"]
            if name in names:
                tool_message, step = run_tool(db, call, hooks)
            else:  # a tool this worker wasn't given: refused, never run
                error = f"Error: the {role} can't use {name}."
                tool_message = {"role": "tool", "tool_call_id": call["id"], "content": error}
                step = {"tool": name, "arguments": arguments_of(call), "result": error}
            messages.append(tool_message)
            steps.append(step)
            if sent_reply(step):
                return step["arguments"]["body"], steps, usage
    return "", steps, usage


def build_team(db, client, model, checkpointer=None, hooks=None, wrap=None):
    """The team's graph, compiled (with checkpoints in memory unless you give a checkpointer)."""
    hooks = hooks or Hooks.from_env()
    wrap = wrap or (lambda name, node: node)

    def supervisor(state):
        messages = [{"role": "system", "content": SUPERVISOR_SYSTEM},
                    {"role": "user", "content": briefing(state)}]
        message, used = chat(client, model, messages, response_format=ROUTE)
        text = message.get("content") or ""
        try:
            decision = json.loads(text)
        except ValueError:
            raise AgentError(f"the supervisor's reply isn't JSON: {text[:200]!r}") from None
        return {"decisions": [decision], "usage": [used], "calls": state["calls"] + 1}

    def researcher(state):
        notes, steps, usage = run_worker(db, client, model, hooks, "researcher", state)
        return {"notes": [notes], "steps": steps, "usage": usage,
                "calls": state["calls"] + len(usage)}

    def approve(state):
        interrupt({"ticket_id": state["ticket_id"], "worker": "refunder", "notes": state["notes"]})
        return {}

    def refunder(state):
        answer, steps, usage = run_worker(db, client, model, hooks, "refunder", state)
        return {"answer": answer, "steps": steps, "usage": usage,
                "calls": state["calls"] + len(usage)}

    def pick_next(state):
        choice = state["decisions"][-1].get("next")
        if len(state["decisions"]) >= MAX_ROUNDS:
            return END
        return {"researcher": "researcher", "refunder": "approve"}.get(choice, END)

    def after_refunder(state):
        return END if state["answer"] else "supervisor"  # a sent reply closes the ticket

    graph = StateGraph(TeamState)
    for name, node in (("supervisor", supervisor), ("researcher", researcher),
                       ("approve", approve), ("refunder", refunder)):
        graph.add_node(name, wrap(name, node))
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", pick_next, ["researcher", "approve", END])
    graph.add_edge("researcher", "supervisor")
    graph.add_edge("approve", "refunder")
    graph.add_conditional_edges("refunder", after_refunder, ["supervisor", END])
    return graph.compile(checkpointer=checkpointer or InMemorySaver())


def run_team(graph, ticket_id, thread_id=None, decide=approve_all):
    """Run the team on one ticket, approving with decide(request). Gives back {"ticket_id",
    "answer", "notes", "steps", "decisions", "usage", "calls", "approvals"}."""
    config = {"configurable": {"thread_id": thread_id or f"{ticket_id}-{uuid.uuid4().hex[:8]}"}}
    state = graph.invoke(start_team(ticket_id), config)
    approvals = []
    while state.get("__interrupt__"):
        request = state["__interrupt__"][0].value
        approvals.append(request)
        state = graph.invoke(Command(resume=decide(request)), config)
    return {key: state[key] for key in ("ticket_id", "answer", "notes", "steps", "decisions",
                                        "usage", "calls")} | {"approvals": approvals}
