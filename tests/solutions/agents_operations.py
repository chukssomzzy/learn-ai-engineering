"""Reference solution for agents-operations: the support desk on a leash, in 7 tasks (1-6
required, 7 optional). Task 6 runs it on a real model: its records are live_run.json and
traces.jsonl.

The learner fills in ops.py (budgets, loops, traces, the kill switch, the daily cap) and alerts.py
(Task 4). `ops_code(task)` and `alerts_code(task)` give each file as it is at the end of a task, so a
module test can plant one mistake in the finished code and keep everything else right.
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = "agents-operations"
MODULE = ROOT / "modules" / SLUG
STARTER = (MODULE / "starter/ops.py").read_text()
ALERTS_STARTER = (MODULE / "starter/alerts.py").read_text()
WORK = f"work/{SLUG}"


def function(text: str, name: str) -> str:
    """One top-level function's whole text (def line to the blank lines before the next one)."""
    match = re.search(rf"^def {name}\(.*?(?=\n\n\n|\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, name
    return match.group(0)


def put(text: str, name: str, code: str) -> str:
    return text.replace(function(text, name), code.strip("\n"), 1)


# ---------------------------------------------------------------------------------------------
# Task 1: a budget per run

COST = r'''
def cost(usage):
    """Task 1: what one model call cost in dollars, from its usage entry (as chat() gives it) and
    PRICES. None for a model PRICES doesn't know."""
    prices = PRICES.get(usage.get("model"))
    if prices is None:
        return None
    per_input, per_output = prices
    return (usage["prompt_tokens"] * per_input + usage["completion_tokens"] * per_output) / 1_000_000
'''

SPENT = r'''
def spent(state):
    """Task 1: what the run has used so far: {"calls", "tokens", "usd"}. "usd" is None if any
    call's model has no price."""
    usage = state.get("usage") or []
    costs = [cost(u) for u in usage]
    return {"calls": len(usage), "tokens": sum(u["total_tokens"] for u in usage),
            "usd": None if None in costs else sum(costs)}
'''

OVER_BUDGET = r'''
def over_budget(spend, budget, seconds=0.0):
    """Task 1: why the run must stop, as text starting "budget: ", or None while it's within
    every limit in the budget. A limit that is None doesn't apply; so doesn't a dollar limit
    when the cost isn't known."""
    if budget.get("tokens") is not None and spend["tokens"] >= budget["tokens"]:
        return f"budget: {spend['tokens']} tokens used, and the budget is {budget['tokens']}"
    if budget.get("usd") is not None and spend["usd"] is not None and spend["usd"] >= budget["usd"]:
        return f"budget: ${spend['usd']:.4f} spent, and the budget is ${budget['usd']:.4f}"
    if budget.get("seconds") is not None and seconds >= budget["seconds"]:
        return f"budget: {seconds:.0f} s taken, and the budget is {budget['seconds']:.0f} s"
    return None
'''

WRAP_UP = r'''
def wrap_up(leash, state, reason):
    """Task 1: end the run gracefully. Escalate the ticket to a person with a note that says
    why the run stopped and what it did, and give back the state update that ends the run: one
    assistant message, with the note as its content and no tool calls."""
    done = Counter(step["tool"] for step in state["steps"])
    summary = ", ".join(tool if n == 1 else f"{tool} x{n}" for tool, n in done.items())
    note = f"{STOPPED}{reason}. Done so far: {summary or 'nothing'}. A person takes it from here."
    call_tool(leash.db, "escalate", {"ticket_id": state["ticket_id"], "note": note},
              idempotency_key=f"wrap-up-{leash.run_id}")
    return {"messages": [{"role": "assistant", "content": note}]}
'''

AGENT_STEP_1 = r'''
def agent_step(leash, node, state):
    """Tasks 1, 2, 3 and 5: the agent node, on a leash. Before the model is called: stop
    (wrap_up) if the agent is paused, the run is over budget, or it's making no progress.
    Otherwise run the node (one model call), in a chat span."""
    reason = over_budget(spent(state), leash.budget, leash.seconds())
    if reason:
        return wrap_up(leash, state, reason)
    return node(state)
'''


# ---------------------------------------------------------------------------------------------
# Task 2: catch loops that aren't repeats


WORDS = r'''
def words(arguments):
    """Task 2: a call's arguments, normalised: the set of lowercase words and numbers in its
    values (not its keys)."""
    values = arguments.values() if isinstance(arguments, dict) else [arguments]
    return set(re.findall(r"[a-z0-9]+", " ".join(str(value) for value in values).lower()))
'''

SIMILARITY = r'''
def similarity(a, b):
    """Task 2: how alike two calls' arguments are, from 0 to 1: the words they share, over all
    the words either has. Two calls with no words at all are alike (1.0)."""
    first, second = words(a), words(b)
    if not first and not second:
        return 1.0
    return len(first & second) / len(first | second)
'''

PING_PONG = r'''
def ping_pong(steps):
    """Task 2: whether the last four steps go A, B, A, B: two different calls, each made twice,
    with the same arguments."""
    if len(steps) < 4:
        return False
    a, b, c, d = [(step["tool"], json.dumps(step["arguments"], sort_keys=True))
                  for step in steps[-4:]]
    return a == c and b == d and a != b
'''

STALE = r'''
def stale(steps, n=STALE_STEPS):
    """Task 2: whether the last n steps (or more) in a row found nothing new: no id that no
    earlier step of the run found."""
    seen, quiet = set(), 0
    for step in steps:
        new = found(step) - seen
        seen |= new
        quiet = 0 if new else quiet + 1
    return quiet >= n
'''

NO_PROGRESS = r'''
def no_progress(state):
    """Task 2: why the run is looping, as text starting "loop: ", or None. Checks, in order:
    ping-pong, a last call near-identical to NEAR_REPEATS earlier ones of the same tool, and
    STALE_STEPS steps that found nothing new."""
    steps = state["steps"]
    if not steps:
        return None
    if ping_pong(steps):
        return f"loop: {steps[-2]['tool']} and {steps[-1]['tool']}, back and forth"
    last = steps[-1]
    alike = sum(1 for step in steps[:-1] if step["tool"] == last["tool"]
                and similarity(step["arguments"], last["arguments"]) >= SIMILAR)
    if alike >= NEAR_REPEATS:
        return f"loop: {last['tool']} called {alike + 1} times with near-identical arguments"
    if stale(steps):
        return f"loop: {STALE_STEPS} steps in a row found nothing new"
    return None
'''

AGENT_STEP_2 = r'''
def agent_step(leash, node, state):
    """Tasks 1, 2, 3 and 5: the agent node, on a leash. Before the model is called: stop
    (wrap_up) if the agent is paused, the run is over budget, or it's making no progress.
    Otherwise run the node (one model call), in a chat span."""
    reason = over_budget(spent(state), leash.budget, leash.seconds()) or no_progress(state)
    if reason:
        return wrap_up(leash, state, reason)
    return node(state)
'''


# ---------------------------------------------------------------------------------------------
# Task 3: trace the agent, and a team


AGENT_STEP_3 = r'''
def agent_step(leash, node, state):
    """Tasks 1, 2, 3 and 5: the agent node, on a leash. Before the model is called: stop
    (wrap_up) if the agent is paused, the run is over budget, or it's making no progress.
    Otherwise run the node (one model call), in a chat span."""
    reason = over_budget(spent(state), leash.budget, leash.seconds()) or no_progress(state)
    if reason:
        return wrap_up(leash, state, reason)
    with leash.tracer.start_as_current_span(f"chat {leash.model}", kind=SpanKind.CLIENT) as span:
        span.set_attributes({"gen_ai.operation.name": "chat",
                             "gen_ai.provider.name": leash.provider,
                             "gen_ai.request.model": leash.model})
        update = node(state)
        span.set_attributes(usage_attributes(update["usage"]))
        span.set_attribute("gen_ai.response.model", update["usage"][0]["model"])
    return update
'''

USAGE_ATTRIBUTES = r'''
def usage_attributes(usage):
    """Task 3: the attributes for the model calls in a usage list (one entry per call):
    gen_ai.usage.input_tokens and gen_ai.usage.output_tokens, added up, and desk.cost_usd when
    every call has a price."""
    attributes = {"gen_ai.usage.input_tokens": sum(u["prompt_tokens"] for u in usage),
                  "gen_ai.usage.output_tokens": sum(u["completion_tokens"] for u in usage)}
    costs = [cost(u) for u in usage]
    if costs and None not in costs:
        attributes["desk.cost_usd"] = sum(costs)
    return attributes
'''

SPAN_RECORD = r'''
def span_record(span):
    """Task 3: one finished span as a dictionary that json.dumps can write (module 45's shape)."""
    return {"name": span.name,
            "trace_id": format(span.context.trace_id, "032x"),
            "span_id": format(span.context.span_id, "016x"),
            "parent_id": format(span.parent.span_id, "016x") if span.parent else None,
            "kind": span.kind.name,
            "start": span.start_time,
            "ms": (span.end_time - span.start_time) / 1_000_000,
            "status": span.status.status_code.name,
            "attributes": dict(span.attributes or {})}
'''

SETUP_TRACING = r'''
def setup_tracing(traces):
    """Task 3: the tracer provider your spans go through, with service.name SERVICE, writing
    each span to the traces file as it ends. Gives it back."""
    provider = TracerProvider(resource=Resource.create({"service.name": SERVICE}))
    provider.add_span_processor(SimpleSpanProcessor(JsonlExporter(traces)))
    return provider
'''

RUN = r'''
def run(db, client, model, ticket_id, tracer, budget=None, hooks=None, clock=time.monotonic,
        decide=agent.approve_all):
    """Tasks 1 and 3: run the agent on one ticket, on a leash, in an invoke_agent span. Gives
    back agent.run_ticket()'s result, plus "stopped" and "spent"."""
    budget = load_budget() if budget is None else budget
    leash = Leash(db, model, budget, tracer, hooks=hooks, provider=provider_name(client.base_url),
                  clock=clock)
    graph = agent.build_agent(db, client, model, hooks=leash.hooks, wrap=leash.wrap)
    with tracer.start_as_current_span(f"invoke_agent {AGENT_NAME}") as span:
        span.set_attributes({"gen_ai.operation.name": "invoke_agent",
                             "gen_ai.agent.name": AGENT_NAME,
                             "gen_ai.provider.name": leash.provider,
                             "gen_ai.request.model": model, "desk.ticket_id": ticket_id})
        result = agent.run_ticket(graph, ticket_id, decide=decide)
        result["stopped"] = stopped(result)
        result["spent"] = spent(result)
        span.set_attributes(usage_attributes(result["usage"]))
        span.set_attributes({"desk.calls": result["calls"], "desk.steps": len(result["steps"]),
                             "desk.stopped": result["stopped"]})
    return result
'''

TEAM_WRAP = r'''
def team_wrap(tracer, model, provider="openai_compatible"):
    """Task 3: the wrap() for build_team(): the supervisor in a chat span (with the provider
    and the model), each worker in an invoke_agent span named after it, each with its calls'
    usage_attributes()."""
    def wrap(name, node):
        if name not in ("supervisor", "researcher", "refunder"):
            return node

        def traced(state):
            if name == "supervisor":
                span_name, kind, operation = f"chat {model}", SpanKind.CLIENT, "chat"
            else:
                span_name, kind, operation = f"invoke_agent {name}", SpanKind.INTERNAL, "invoke_agent"
            with tracer.start_as_current_span(span_name, kind=kind) as span:
                span.set_attribute("gen_ai.operation.name", operation)
                if name == "supervisor":
                    span.set_attributes({"gen_ai.provider.name": provider,
                                         "gen_ai.request.model": model})
                else:
                    span.set_attribute("gen_ai.agent.name", name)
                update = node(state)
                span.set_attributes(usage_attributes(update["usage"]))
            return update
        return traced
    return wrap
'''

RUN_TEAM = r'''
def run_team(db, client, model, ticket_id, tracer, decide=agent.approve_all):
    """Task 3: run the team on one ticket in an invoke_workflow span: the team's graph, not a
    model, decides who works next. Gives back team.run_team()'s result."""
    wrap = team_wrap(tracer, model, provider_name(client.base_url))
    graph = team.build_team(db, client, model, hooks=Hooks(), wrap=wrap)
    with tracer.start_as_current_span(f"invoke_workflow {TEAM_NAME}") as span:
        span.set_attributes({"gen_ai.operation.name": "invoke_workflow",
                             "gen_ai.agent.name": TEAM_NAME, "desk.ticket_id": ticket_id})
        result = team.run_team(graph, ticket_id, decide=decide)
        span.set_attributes(usage_attributes(result["usage"]))
        span.set_attribute("desk.calls", result["calls"])
    return result
'''

RUN_CALLS_3 = r'''
def run_calls(leash, state):
    """Tasks 3 and 5: the lookup and act nodes: run each tool call in the model's last message,
    in an execute_tool span, unless the kill switch has paused its tool. One tool message and
    one step per call, in order. It takes the place of agent.py's nodes, so their CRASH_AT
    points (lookup, act) don't fire here; FAIL_AT still does."""
    messages, steps = [], []
    for call in state["messages"][-1]["tool_calls"]:
        name = call["function"]["name"]
        with leash.tracer.start_as_current_span(f"execute_tool {name}") as span:
            span.set_attributes({"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name,
                                 "gen_ai.tool.call.id": call["id"], "gen_ai.tool.type": "function"})
            message, step = agent.run_tool(leash.db, call, leash.hooks)
        messages.append(message)
        steps.append(step)
    return {"messages": messages, "steps": steps}
'''

NO_EXPORT = '''    def export(self, spans):
        raise NotImplementedError'''
EXPORT = '''    def export(self, spans):
        with open(self.path, "a", encoding="utf-8") as f:
            for span in spans:
                f.write(json.dumps(span_record(span)) + "\\n")
        return SpanExportResult.SUCCESS'''


# ---------------------------------------------------------------------------------------------
# Task 4: alerts (alerts.py)


A_RUNS = r'''
def runs(spans):
    """Task 4: one dictionary per run: each root span (no parent), as {"trace_id", "name",
    "ticket_id", "calls", "cost", "stopped", "end"}, sorted by "end", the time it ended in
    nanoseconds. "cost" is None and "stopped" is "" when the span doesn't say."""
    found = []
    for span in spans:
        if span.get("parent_id") is not None:
            continue
        attributes = span.get("attributes") or {}
        found.append({"trace_id": span["trace_id"], "name": span["name"],
                      "ticket_id": attributes.get("desk.ticket_id"),
                      "calls": attributes.get("desk.calls", 0),
                      "cost": attributes.get("desk.cost_usd"),
                      "stopped": attributes.get("desk.stopped") or "",
                      "end": span["start"] + round(span["ms"] * 1_000_000)})
    return sorted(found, key=lambda run: run["end"])
'''

A_WINDOW = r'''
def window(all_runs, now, minutes=WINDOW_MINUTES):
    """Task 4: the runs that ended in the `minutes` before `now` (nanoseconds), now included,
    and not after it."""
    start = now - minutes * 60 * 1_000_000_000
    return [run for run in all_runs if start < run["end"] <= now]
'''

A_METRICS = r'''
def metrics(recent):
    """Task 4: {"runs", "p95_calls", "cost_per_run", "loop_rate"} for a list of runs. With no
    runs, every metric is None; cost_per_run is the mean of the costs that are known (None if
    none is)."""
    if not recent:
        return {"runs": 0, "p95_calls": None, "cost_per_run": None, "loop_rate": None}
    costs = [run["cost"] for run in recent if run["cost"] is not None]
    return {"runs": len(recent),
            "p95_calls": percentile([run["calls"] for run in recent], 95),
            "cost_per_run": sum(costs) / len(costs) if costs else None,
            "loop_rate": sum(run["stopped"] == "loop" for run in recent) / len(recent)}
'''

A_FIRING = r'''
def firing(values, rules=RULES, min_runs=MIN_RUNS):
    """Task 4: the names of the rules that fire for these metrics, a set: each metric that is
    known and above its threshold, and none at all with fewer than min_runs runs."""
    if values["runs"] < min_runs:
        return set()
    return {name for name, above in rules.items()
            if values.get(name) is not None and values[name] > above}
'''

A_POST = r'''
def post(url, alert):
    """Task 4: POST one alert to the webhook as JSON; raise if it doesn't answer 2xx."""
    response = httpx.post(url, json=alert, timeout=10)
    response.raise_for_status()
'''

A_EVALUATE = r'''
def evaluate(path, url, state_path, now):
    """Task 4: one evaluation at `now` (nanoseconds): the metrics of the window, the rules that
    fire, and a POST for each rule that started firing ("firing") or stopped ("resolved") since
    the last one, never again for a rule that is still firing. Gives back the alerts sent."""
    values = metrics(window(runs(read_traces(path)), now))
    before, firing_now = load_state(state_path), firing(values)
    at = datetime.fromtimestamp(now / 1e9, timezone.utc).isoformat(timespec="seconds")
    sent = []
    for name in sorted(firing_now - before):
        sent.append({"rule": name, "status": "firing", "value": values[name],
                     "threshold": RULES[name], "runs": values["runs"], "at": at})
    for name in sorted(before - firing_now):
        sent.append({"rule": name, "status": "resolved", "value": values.get(name),
                     "threshold": RULES[name], "runs": values["runs"], "at": at})
    for alert in sent:
        post(url, alert)
    save_state(state_path, firing_now)
    return sent
'''


# ---------------------------------------------------------------------------------------------
# Task 5: a kill switch


PAUSE = r'''
def pause(db, name, reason):
    """Task 5: pause one tool (name is the tool's name) or the whole agent (name "*"), for every
    run, with a reason, and an audit row."""
    db.execute("INSERT INTO controls (name, paused, reason, updated_at) "
               "VALUES (?, 1, ?, CURRENT_TIMESTAMP) ON CONFLICT(name) DO UPDATE SET "
               "paused = 1, reason = excluded.reason, updated_at = CURRENT_TIMESTAMP",
               (name, reason))
    record(db, "operator", "pause", {"name": name, "reason": reason})
'''

RESUME = r'''
def resume(db, name):
    """Task 5: undo pause() for that name, with an audit row."""
    db.execute("UPDATE controls SET paused = 0, updated_at = CURRENT_TIMESTAMP WHERE name = ?",
               (name,))
    record(db, "operator", "resume", {"name": name})
'''

PAUSED = r'''
def paused(db, name):
    """Task 5: the reason a tool is paused right now (its own switch, or the whole agent's,
    "*"), or None if it isn't. Read from the controls table every time: never remembered."""
    row = db.execute("SELECT reason FROM controls WHERE paused = 1 AND name IN (?, '*') "
                     "ORDER BY name = '*'", (name,)).fetchone()
    if row is None:
        return None
    return row["reason"] or "no reason given"
'''

BLOCKED = r'''
def blocked(leash, state, call, why):
    """Task 5: what a paused tool call gives back instead of running: the tool message and the
    step, with a result that starts "Error: <tool> is paused". A paused refund becomes an
    escalation to a person, never a silent drop."""
    name, arguments = call["function"]["name"], agent.arguments_of(call)
    result = f"Error: {name} {PAUSED} ({why})."
    if name == "issue_refund":
        amount = arguments.get("amount") if isinstance(arguments, dict) else None
        order = arguments.get("order_id") if isinstance(arguments, dict) else None
        note = (f"Refund of ${amount} on order {order} not issued: issue_refund {PAUSED} ({why}). "
                "Please check it and refund by hand if it's right.")
        call_tool(leash.db, "escalate", {"ticket_id": state["ticket_id"], "note": note},
                  idempotency_key=f"paused-{call['id']}")
        result += " The refund was escalated to a person instead: tell the customer a person will look at it."
    return ({"role": "tool", "tool_call_id": call["id"], "content": result},
            {"tool": name, "arguments": arguments, "result": result})
'''

AGENT_STEP_5 = r'''
def agent_step(leash, node, state):
    """Tasks 1, 2, 3 and 5: the agent node, on a leash. Before the model is called: stop
    (wrap_up) if the agent is paused, the run is over budget, or it's making no progress.
    Otherwise run the node (one model call), in a chat span."""
    why = paused(leash.db, "*")
    reason = ((f"paused: {why}" if why else None)
              or over_budget(spent(state), leash.budget, leash.seconds())
              or no_progress(state))
    if reason:
        return wrap_up(leash, state, reason)
    with leash.tracer.start_as_current_span(f"chat {leash.model}", kind=SpanKind.CLIENT) as span:
        span.set_attributes({"gen_ai.operation.name": "chat",
                             "gen_ai.provider.name": leash.provider,
                             "gen_ai.request.model": leash.model})
        update = node(state)
        span.set_attributes(usage_attributes(update["usage"]))
        span.set_attribute("gen_ai.response.model", update["usage"][0]["model"])
    return update
'''

RUN_CALLS_5 = r'''
def run_calls(leash, state):
    """Tasks 3 and 5: the lookup and act nodes: run each tool call in the model's last message,
    in an execute_tool span, unless the kill switch has paused its tool. One tool message and
    one step per call, in order. It takes the place of agent.py's nodes, so their CRASH_AT
    points (lookup, act) don't fire here; FAIL_AT still does."""
    messages, steps = [], []
    for call in state["messages"][-1]["tool_calls"]:
        name = call["function"]["name"]
        with leash.tracer.start_as_current_span(f"execute_tool {name}") as span:
            span.set_attributes({"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name,
                                 "gen_ai.tool.call.id": call["id"], "gen_ai.tool.type": "function"})
            why = paused(leash.db, name)
            if why:
                span.set_attribute("desk.paused", True)
                message, step = blocked(leash, state, call, why)
            else:
                message, step = agent.run_tool(leash.db, call, leash.hooks)
        messages.append(message)
        steps.append(step)
    return {"messages": messages, "steps": steps}
'''


# ---------------------------------------------------------------------------------------------
# Task 7 (optional): a daily cap per customer


USED_TODAY = r'''
def used_today(db, customer_id, day):
    """Task 7: the tokens this customer's runs have used on this day (an ISO date), kept in a
    table of your own, so it lasts from one run (and one process) to the next."""
    db.execute("CREATE TABLE IF NOT EXISTS daily_usage (customer_id TEXT NOT NULL, day TEXT NOT NULL, "
               "tokens INTEGER NOT NULL, PRIMARY KEY (customer_id, day))")
    row = db.execute("SELECT tokens FROM daily_usage WHERE customer_id = ? AND day = ?",
                     (customer_id, day)).fetchone()
    return row["tokens"] if row else 0
'''

ADD_USAGE = r'''
def add_usage(db, customer_id, day, tokens):
    """Task 7: add a run's tokens to the customer's total for the day."""
    used_today(db, customer_id, day)  # makes the table, the first time
    db.execute("INSERT INTO daily_usage (customer_id, day, tokens) VALUES (?, ?, ?) "
               "ON CONFLICT(customer_id, day) DO UPDATE SET tokens = tokens + excluded.tokens",
               (customer_id, day, tokens))
'''

CAPPED_RUN = r'''
def capped_run(db, client, model, ticket_id, tracer, day=None, cap=DAILY_CAP_TOKENS, **options):
    """Task 7: run() with a daily cap per customer. A customer at or over the cap is escalated
    without calling the model (a result with "stopped": "cap" and no calls); otherwise the run's
    tokens are added to their total."""
    day = day or time.strftime("%Y-%m-%d")
    customer = call_tool(db, "get_ticket", {"ticket_id": ticket_id})["customer"]["id"]
    used = used_today(db, customer, day)
    if used >= cap:
        note = (f"{STOPPED}cap: customer {customer} has used {used} tokens today, and the cap is "
                f"{cap}. A person takes it from here.")
        call_tool(db, "escalate", {"ticket_id": ticket_id, "note": note},
                  idempotency_key=f"cap-{ticket_id}-{uuid.uuid4().hex[:8]}")
        return {"ticket_id": ticket_id, "answer": note, "steps": [], "usage": [], "calls": 0,
                "approvals": [], "stopped": "cap", "spent": {"calls": 0, "tokens": 0, "usd": 0.0}}
    result = run(db, client, model, ticket_id, tracer, **options)
    add_usage(db, customer, day, result["spent"]["tokens"])
    return result
'''


OPS_TASKS = {
    1: {"cost": COST, "spent": SPENT, "over_budget": OVER_BUDGET, "wrap_up": WRAP_UP,
        "agent_step": AGENT_STEP_1},
    2: {"words": WORDS, "similarity": SIMILARITY, "ping_pong": PING_PONG, "stale": STALE,
        "no_progress": NO_PROGRESS, "agent_step": AGENT_STEP_2},
    3: {"usage_attributes": USAGE_ATTRIBUTES, "span_record": SPAN_RECORD,
        "setup_tracing": SETUP_TRACING, "run_calls": RUN_CALLS_3, "run": RUN,
        "agent_step": AGENT_STEP_3, "team_wrap": TEAM_WRAP, "run_team": RUN_TEAM},
    5: {"pause": PAUSE, "resume": RESUME, "paused": PAUSED, "blocked": BLOCKED,
        "agent_step": AGENT_STEP_5, "run_calls": RUN_CALLS_5},
    7: {"used_today": USED_TODAY, "add_usage": ADD_USAGE, "capped_run": CAPPED_RUN},
}
ALERTS_TASK = {"runs": A_RUNS, "window": A_WINDOW, "metrics": A_METRICS, "firing": A_FIRING,
               "post": A_POST, "evaluate": A_EVALUATE}


def ops_code(task: int) -> str:
    """ops.py as it is at the end of `task` (0 is the starter)."""
    text = STARTER
    for n, functions in OPS_TASKS.items():
        if n <= task:
            for name, code in functions.items():
                text = put(text, name, code)
            if n == 3:
                text = text.replace(NO_EXPORT, EXPORT, 1)
    return text


def alerts_code(task: int) -> str:
    """alerts.py as it is at the end of `task`: the starter until Task 4."""
    text = ALERTS_STARTER
    if task >= 4:
        for name, code in ALERTS_TASK.items():
            text = put(text, name, code)
    return text


SOLUTION = ops_code(7)
ALERTS = alerts_code(7)


def write(learner: Path, task: int = 7, ops: str | None = None, alerts: str | None = None) -> None:
    """Write the learner's files as they are at the end of `task`, or the given text."""
    work = learner / WORK
    (work / "ops.py").write_text(ops_code(task) if ops is None else ops)
    (work / "alerts.py").write_text(alerts_code(task) if alerts is None else alerts)


# ---------------------------------------------------------------------------------------------
# Task 6: the live run's two records, as `course live` and live.py write them


LIVE_MODEL = "gemini-3.5-flash-lite"
# Per ticket, in live.py's order: (prompt, completion) per chat call, and the tools it ran.
LIVE_RUNS = [  # the token counts of a real run on gemini-3.5-flash-lite, 2027-01-01
    ("T-105", [(692, 22), (806, 21), (1099, 186)], ["get_ticket", "search_kb", "send_reply"]),
    ("T-104", [(692, 22), (817, 23), (941, 19), (1204, 128)],
     ["get_ticket", "lookup_order", "search_kb", "send_reply"]),
    ("T-101", [(692, 22)], ["get_ticket"]),
]


def live_call(prompt: int, completion: int, *, status: int = 200, model: str = LIVE_MODEL,
              preview: str = "tool call: get_ticket", message_count: int = 2) -> dict:
    usage = {"prompt_tokens": prompt, "completion_tokens": completion,
             "total_tokens": prompt + completion}
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "tool_calls" if status == 200 else None,
            "usage": usage if status == 200 else None, "reply_preview": preview, "seconds": 1.1,
            "message_count": message_count}


def live_calls(runs=None) -> list:
    return [live_call(p, c) for _, chats, _ in (LIVE_RUNS if runs is None else runs) for p, c in chats]


def live_spans(runs=None, model: str = LIVE_MODEL, stopped=("", "", "budget")) -> list:
    """traces.jsonl from the same run: one invoke_agent tree per ticket, as span_record() writes
    them (children first: a span is written when it ends)."""
    spans = []
    for n, (ticket, chats, tools) in enumerate(LIVE_RUNS if runs is None else runs):
        trace_id, root = f"{n + 1:032x}", f"{100 + n:016x}"
        start = 1805101200_000_000_000 + n * 20_000_000_000
        base = {"trace_id": trace_id, "parent_id": root, "status": "UNSET"}
        for i, (prompt, completion) in enumerate(chats):
            spans.append({**base, "name": f"chat {model}", "span_id": f"{1000 + 10 * n + i:016x}",
                          "kind": "CLIENT", "start": start + i * 2_000_000_000, "ms": 1100.0,
                          "attributes": {"gen_ai.operation.name": "chat",
                                         "gen_ai.provider.name": "gcp.gemini",
                                         "gen_ai.request.model": model, "gen_ai.response.model": model,
                                         "gen_ai.usage.input_tokens": prompt,
                                         "gen_ai.usage.output_tokens": completion,
                                         "desk.cost_usd": (prompt * 0.30 + completion * 2.50) / 1e6}})
            if i < len(tools):
                spans.append({**base, "name": f"execute_tool {tools[i]}",
                              "span_id": f"{2000 + 10 * n + i:016x}", "kind": "INTERNAL",
                              "start": start + i * 2_000_000_000 + 1_200_000_000, "ms": 3.0,
                              "attributes": {"gen_ai.operation.name": "execute_tool",
                                             "gen_ai.tool.name": tools[i],
                                             "gen_ai.tool.call.id": f"call_{n}_{i}",
                                             "gen_ai.tool.type": "function"}})
        prompt = sum(p for p, _ in chats)
        completion = sum(c for _, c in chats)
        spans.append({**base, "name": "invoke_agent support-desk", "span_id": root, "parent_id": None,
                      "kind": "INTERNAL", "start": start, "ms": 2000.0 * len(chats),
                      "attributes": {"gen_ai.operation.name": "invoke_agent",
                                     "gen_ai.agent.name": "support-desk",
                                     "gen_ai.provider.name": "gcp.gemini",
                                     "gen_ai.request.model": model, "desk.ticket_id": ticket,
                                     "gen_ai.usage.input_tokens": prompt,
                                     "gen_ai.usage.output_tokens": completion,
                                     "desk.cost_usd": (prompt * 0.30 + completion * 2.50) / 1e6,
                                     "desk.calls": len(chats), "desk.steps": len(tools),
                                     "desk.stopped": stopped[n]}})
    return spans


def _git(learner: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                   cwd=learner, check=True, capture_output=True)


def write_live_run(learner: Path, calls: list | None = None, spans: list | None = None,
                   commit: bool = True, **top) -> None:
    """Write live_run.json (as `course live` would) and traces.jsonl, and commit both."""
    record = {"slug": SLUG, "when": "2027-03-15T09:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": live_calls() if calls is None else calls, **top}
    (learner / WORK / "live_run.json").write_text(json.dumps(record, indent=2) + "\n")
    lines = live_spans() if spans is None else spans
    (learner / WORK / "traces.jsonl").write_text("".join(json.dumps(s) + "\n" for s in lines))
    if commit:
        _git(learner, "add", f"{WORK}/live_run.json", f"{WORK}/traces.jsonl")
        _git(learner, "commit", "-q", "-m", "Live run")


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner, 7)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-6: Task 7 isn't done."""
    write(learner, 6)
    write_live_run(learner)
