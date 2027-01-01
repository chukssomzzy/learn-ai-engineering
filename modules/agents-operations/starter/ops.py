"""Your layer: the support agent on a leash (agent.py, desk.py, tools.py and team.py, beside this
file, are the given desk).

One run of the agent gets a budget, a loop detector, a trace and a kill switch. The lesson walks
you through it, one task at a time. Each piece you write is marked: a function with
`raise NotImplementedError` inside, or a comment that says "Task N". Keep the `def` lines as they
are.

Try it (with the fake model running, see the lesson):

    uv run python work/agents-operations/ops.py T-101          # one ticket, on a leash
    uv run python work/agents-operations/ops.py T-113          # a runaway loop
    uv run python work/agents-operations/ops.py --team         # the team, on T-101 (Task 3)
    uv run python work/agents-operations/ops.py --tree         # the traces, as trees (Task 3)
    uv run python work/agents-operations/ops.py pause issue_refund "refunds on hold"   # Task 5
    uv run python work/agents-operations/ops.py resume issue_refund                    # Task 5
"""

import json
import os
import re
import sys
import time
import uuid
from collections import Counter
from pathlib import Path

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import SpanKind

import agent  # the given desk, beside this file
import team
from desk import open_desk, record
from tools import Hooks, call_tool

HERE = Path(__file__).resolve().parent
TRACES = HERE / "traces.jsonl"  # Task 3: one JSON line per span
SERVICE = "support-desk"  # the service.name your traces carry
AGENT_NAME = "support-desk"  # gen_ai.agent.name of one run of the agent
TEAM_NAME = "support-team"  # gen_ai.agent.name of one run of the team

# Dollars per million tokens, (input, output): the paid tier's standard prices, from
# https://aistudio.google.com/docs/pricing on 2026-12-20. Add your own model if it isn't here.
PRICES = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "course-model": (0.30, 2.50),  # the fake model, priced like Gemini 3.5 Flash-Lite
}

# Task 1: one run's budget, unless RUN_BUDGET_TOKENS, RUN_BUDGET_USD or RUN_BUDGET_SECONDS say
# otherwise (see load_budget()). None means no limit of that kind.
BUDGET = {"tokens": 20_000, "usd": 0.02, "seconds": 120}
STOPPED = "Stopped: "  # how a run that was stopped early ends its report (Task 1)

# Task 2: what counts as "no progress"
SIMILAR = 0.5  # two calls' arguments at least this alike (word overlap) are near-duplicates
NEAR_REPEATS = 2  # a call near-identical to this many earlier ones of the same tool is a loop
STALE_STEPS = 4  # this many steps in a row that find nothing new is a loop

# Task 5: what a paused tool sends back to the model
PAUSED = "is paused"


# ---------------------------------------------------------------------------------------------
# Given code: one run's leash, and the budget


class Leash:
    """Given code: what one run's guards need, and the wrap() that build_agent() calls for each
    node. Build one per run: its clock starts when it's made."""

    def __init__(self, db, model, budget, tracer, hooks=None, provider="openai_compatible",
                 clock=time.monotonic):
        self.db, self.model, self.budget, self.tracer = db, model, budget, tracer
        self.hooks = hooks or Hooks()
        self.provider = provider  # gen_ai.provider.name, from provider_name()
        self.clock = clock
        self.started = clock()
        self.run_id = uuid.uuid4().hex[:8]  # makes this run's own idempotency keys unique

    def seconds(self):
        """How long this run has taken so far, in seconds."""
        return self.clock() - self.started

    def wrap(self, name, node):
        """build_agent() calls this for each node: the agent node goes through agent_step(), the
        nodes that run tool calls through run_calls(); approve stays as it is."""
        if name == "agent":
            return lambda state: agent_step(self, node, state)
        if name in ("lookup", "act"):
            return lambda state: run_calls(self, state)
        return node


def load_budget(environ=None):
    """Given code: BUDGET, with RUN_BUDGET_TOKENS, RUN_BUDGET_USD and RUN_BUDGET_SECONDS from the
    environment (or your .env) in place of its numbers. "none" turns one kind off."""
    environ = os.environ if environ is None else environ
    budget = dict(BUDGET)
    for kind, kind_type in (("tokens", int), ("usd", float), ("seconds", float)):
        text = (environ.get(f"RUN_BUDGET_{kind.upper()}") or "").strip()
        if text:
            budget[kind] = None if text.lower() == "none" else kind_type(text)
    return budget


def provider_name(base_url):
    """Given code: gen_ai.provider.name, a best guess from LLM_BASE_URL (as in module 45's
    tracing): one of the conventions' well-known names, or a name of our own."""
    url = str(base_url)
    if "generativelanguage.googleapis.com" in url or "/v1beta/openai" in url:
        return "gcp.gemini"
    if "openrouter.ai" in url:
        return "openrouter"
    if ":11434" in url:
        return "ollama"
    return "openai_compatible"


# ---------------------------------------------------------------------------------------------
# Task 1: a budget per run


def cost(usage):
    """Task 1: what one model call cost in dollars, from its usage entry (as chat() gives it) and
    PRICES. None for a model PRICES doesn't know."""
    raise NotImplementedError


def spent(state):
    """Task 1: what the run has used so far: {"calls", "tokens", "usd"}. "usd" is None if any
    call's model has no price."""
    raise NotImplementedError


def over_budget(spend, budget, seconds=0.0):
    """Task 1: why the run must stop, as text starting "budget: ", or None while it's within
    every limit in the budget. A limit that is None doesn't apply; so doesn't a dollar limit
    when the cost isn't known."""
    raise NotImplementedError


def wrap_up(leash, state, reason):
    """Task 1: end the run gracefully. Escalate the ticket to a person with a note that says
    why the run stopped and what it did, and give back the state update that ends the run: one
    assistant message, with the note as its content and no tool calls."""
    raise NotImplementedError


def agent_step(leash, node, state):
    """Tasks 1, 2, 3 and 5: the agent node, on a leash. Before the model is called: stop
    (wrap_up) if the agent is paused, the run is over budget, or it's making no progress.
    Otherwise run the node (one model call), in a chat span. Given code until then: it runs
    the node, as agent.py does."""
    # Task 1: stop with wrap_up() if the run is over budget. Task 2: or making no progress.
    # Task 3: run the node in a chat span. Task 5: stop first if the whole agent is paused.
    return node(state)


# ---------------------------------------------------------------------------------------------
# Task 2: catch loops that aren't repeats


def words(arguments):
    """Task 2: a call's arguments, normalised: the set of lowercase words and numbers in its
    values (not its keys)."""
    raise NotImplementedError


def similarity(a, b):
    """Task 2: how alike two calls' arguments are, from 0 to 1: the words they share, over all
    the words either has. Two calls with no words at all are alike (1.0)."""
    raise NotImplementedError


def ping_pong(steps):
    """Task 2: whether the last four steps go A, B, A, B: two different calls, each made twice,
    with the same arguments."""
    raise NotImplementedError


def found(step):
    """Given code: what a step found, as a set of ids: the ticket, the order, the articles a
    search gave back, or the ledger row a side effect wrote. A failed call finds nothing."""
    result = step["result"]
    if isinstance(result, str):  # "Error: ..."
        return set()
    if step["tool"] == "search_kb":
        return {article["id"] for article in result}
    if step["tool"] in ("get_ticket", "lookup_order"):
        return {result["id"]}
    if result.get("duplicate"):
        return set()
    return {f"{step['tool']}:{result.get('refund_id', result.get('id'))}"}


def stale(steps, n=STALE_STEPS):
    """Task 2: whether the last n steps (or more) in a row found nothing new: no id that no
    earlier step of the run found."""
    raise NotImplementedError


def no_progress(state):
    """Task 2: why the run is looping, as text starting "loop: ", or None. Checks, in order:
    ping-pong, a last call near-identical to NEAR_REPEATS earlier ones of the same tool, and
    STALE_STEPS steps that found nothing new."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 3: trace the agent, and a team


def usage_attributes(usage):
    """Task 3: the attributes for the model calls in a usage list (one entry per call):
    gen_ai.usage.input_tokens and gen_ai.usage.output_tokens, added up, and desk.cost_usd when
    every call has a price."""
    raise NotImplementedError


def span_record(span):
    """Task 3: one finished span as a dictionary that json.dumps can write (module 45's shape)."""
    raise NotImplementedError


class JsonlExporter(SpanExporter):
    """Task 3: an exporter of your own. It adds one JSON line per span to a file."""

    def __init__(self, path):
        self.path = Path(path)

    def export(self, spans):
        raise NotImplementedError

    def shutdown(self):
        pass  # nothing to close: export() opens and closes the file each time


def setup_tracing(traces):
    """Task 3: the tracer provider your spans go through, with service.name SERVICE, writing
    each span to the traces file as it ends. Gives it back."""
    return TracerProvider()  # Task 3: replace this line


def run_calls(leash, state):
    """Tasks 3 and 5: the lookup and act nodes: run each tool call in the model's last message,
    in an execute_tool span, unless the kill switch has paused its tool. One tool message and
    one step per call, in order. It takes the place of agent.py's nodes, so their CRASH_AT
    points (lookup, act) don't fire here; FAIL_AT still does. Given code until then: it runs
    every call with agent.run_tool(), as agent.py's nodes do."""
    messages, steps = [], []
    for call in state["messages"][-1]["tool_calls"]:
        # Task 3: an execute_tool span around each call. Task 5: blocked() if its tool is paused.
        message, step = agent.run_tool(leash.db, call, leash.hooks)
        messages.append(message)
        steps.append(step)
    return {"messages": messages, "steps": steps}


def stopped(result):
    """Given code: how a run ended early, from its answer: "budget", "loop", "paused", ...; or
    "" when it finished by itself."""
    answer = result.get("answer") or ""
    return answer[len(STOPPED):].split(":")[0] if answer.startswith(STOPPED) else ""


def run(db, client, model, ticket_id, tracer, budget=None, hooks=None, clock=time.monotonic,
        decide=agent.approve_all):
    """Tasks 1 and 3: run the agent on one ticket, on a leash, in an invoke_agent span. Gives
    back agent.run_ticket()'s result, plus "stopped" and "spent". Given code until Task 3."""
    budget = load_budget() if budget is None else budget
    leash = Leash(db, model, budget, tracer, hooks=hooks, provider=provider_name(client.base_url),
                  clock=clock)
    graph = agent.build_agent(db, client, model, hooks=leash.hooks, wrap=leash.wrap)
    # Task 3: run these lines inside an invoke_agent span, and give it the run's attributes.
    result = agent.run_ticket(graph, ticket_id, decide=decide)
    result["stopped"] = stopped(result)
    result["spent"] = spent(result)
    return result


def team_wrap(tracer, model, provider="openai_compatible"):
    """Task 3: the wrap() for build_team(): the supervisor in a chat span (with the provider
    and the model), each worker in an invoke_agent span named after it, each with its calls'
    usage_attributes()."""
    raise NotImplementedError


def run_team(db, client, model, ticket_id, tracer, decide=agent.approve_all):
    """Task 3: run the team on one ticket in an invoke_workflow span: the team's graph, not a
    model, decides who works next. Gives back team.run_team()'s result."""
    raise NotImplementedError


def read_traces(path):
    """Given code: the spans in a traces.jsonl file, as dictionaries, in the order they ended."""
    path = Path(path)
    if not path.is_file():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def show_tree(spans):
    """Given code: print each trace as a tree, children under their parent, in the order they
    started, with each span's tokens and cost."""
    children = {}
    for span in spans:
        children.setdefault(span.get("parent_id"), []).append(span)

    def show(span, depth):
        attributes = span.get("attributes") or {}
        tokens = attributes.get("gen_ai.usage.input_tokens", 0) + attributes.get("gen_ai.usage.output_tokens", 0)
        money = attributes.get("desk.cost_usd")
        extra = f"  {tokens} tokens" if tokens else ""
        extra += f"  ${money:.6f}" if money is not None else ""
        extra += f"  stopped: {attributes['desk.stopped']}" if attributes.get("desk.stopped") else ""
        print(f"{'  ' * depth}{span['name']}{extra}")
        for child in sorted(children.get(span["span_id"], []), key=lambda s: s["start"]):
            show(child, depth + 1)

    for root in sorted(children.get(None, []), key=lambda s: s["start"]):
        show(root, 0)


# ---------------------------------------------------------------------------------------------
# Task 5: a kill switch


def pause(db, name, reason):
    """Task 5: pause one tool (name is the tool's name) or the whole agent (name "*"), for every
    run, with a reason, and an audit row."""
    raise NotImplementedError


def resume(db, name):
    """Task 5: undo pause() for that name, with an audit row."""
    raise NotImplementedError


def paused(db, name):
    """Task 5: the reason a tool is paused right now (its own switch, or the whole agent's,
    "*"), or None if it isn't. Read from the controls table every time: never remembered."""
    raise NotImplementedError


def blocked(leash, state, call, why):
    """Task 5: what a paused tool call gives back instead of running: the tool message and the
    step, with a result that starts "Error: <tool> is paused". A paused refund becomes an
    escalation to a person, never a silent drop."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 7 (optional): a daily cap per customer


DAILY_CAP_TOKENS = 30_000  # the most tokens one customer's runs may use in a day


def used_today(db, customer_id, day):
    """Task 7: the tokens this customer's runs have used on this day (an ISO date), kept in a
    table of your own, so it lasts from one run (and one process) to the next."""
    raise NotImplementedError


def add_usage(db, customer_id, day, tokens):
    """Task 7: add a run's tokens to the customer's total for the day."""
    raise NotImplementedError


def capped_run(db, client, model, ticket_id, tracer, day=None, cap=DAILY_CAP_TOKENS, **options):
    """Task 7: run() with a daily cap per customer. A customer at or over the cap is escalated
    without calling the model (a result with "stopped": "cap" and no calls); otherwise the run's
    tokens are added to their total."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# From the command line


def main(args):
    """Given code: run one ticket on a leash, or the team (--team), or print the traces as trees
    (--tree), or pause and resume the kill switch."""
    if args == ["--tree"]:
        show_tree(read_traces(TRACES))
        return
    db = open_desk(HERE / "desk.db")
    if args[:1] == ["pause"] and len(args) == 3:
        pause(db, args[1], args[2])
        print(f"Paused {args[1]}: {args[2]}")
        return
    if args[:1] == ["resume"] and len(args) == 2:
        resume(db, args[1])
        print(f"Resumed {args[1]}")
        return
    if len(args) != 1:
        sys.exit("Give a ticket's id (uv run python work/agents-operations/ops.py T-101), or --team, "
                 "--tree, pause <tool or *> <reason>, resume <tool or *>.")
    client, model = agent.connect()
    provider = setup_tracing(TRACES)
    tracer = provider.get_tracer("ops")
    try:
        with client:
            if args == ["--team"]:
                result = run_team(db, client, model, "T-101", tracer)
                print(f"Answer: {result['answer']}\nModel calls: {result['calls']}")
                return
            result = run(db, client, model, args[0], tracer)
    finally:
        provider.shutdown()
    for step in result["steps"]:
        shown = step["result"] if isinstance(step["result"], str) else json.dumps(step["result"])
        print(f"  {step['tool']}({json.dumps(step['arguments'])}) -> {shown[:90]}")
    spend = result["spent"]
    money = "unknown" if spend["usd"] is None else f"${spend['usd']:.6f}"
    print(f"Answer: {result['answer']}")
    print(f"Model calls: {spend['calls']}, tokens: {spend['tokens']}, cost: {money}"
          + (f", stopped: {result['stopped']}" if result["stopped"] else ""))


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    try:
        main(sys.argv[1:])
    except agent.AgentError as err:
        sys.exit(str(err))
