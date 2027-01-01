# Running agents: budgets, loops and alerts

Your support agent works. It reads a ticket, looks things up, refunds when the
policy says so, and asks a person before money moves. It survives a crash,
and your evals say it does the right thing. Now it's running on real tickets,
all day, and nobody watches each run. One night a ticket sends it round in
circles: look up the order, search the help articles, look up the order
again, for hours. Each trip is a model call, and each call is billed. By the
morning nobody has been helped, the ticket is still open, and the bill is a
hundred times what it should be.

This module puts the agent **on a leash**. Each run gets a **budget** in
tokens, dollars and seconds, and stops gracefully, with a hand-over to a
person, when the budget runs out or when it's going nowhere. Each run leaves
a **trace**, a tree of spans you can read afterwards. **Alerts** watch the
traces and tell someone when runs get long, dear or loopy. And a **kill
switch** pauses one tool, or the whole agent, for every run at once:

```
$ uv run python work/agents-operations/ops.py T-113
  get_ticket({"ticket_id": "T-113"}) -> {"id": "T-113", "customer": {"id": "C-05", "name": "Elena Rossi"}, "order_id": "O-1014", "
  lookup_order({"order_id": "O-1014"}) -> {"id": "O-1014", "customer_id": "C-05", "item": "Aurora electric kettle", "amount": 39.0,
  lookup_order({"order_id": "O-1014"}) -> {"id": "O-1014", "customer_id": "C-05", "item": "Aurora electric kettle", "amount": 39.0,
  lookup_order({"order_id": "O-1014"}) -> {"id": "O-1014", "customer_id": "C-05", "item": "Aurora electric kettle", "amount": 39.0,
Answer: Stopped: loop: lookup_order called 3 times with near-identical arguments. Done so far: get_ticket, lookup_order x3. A person takes it from here.
Model calls: 4, tokens: 6100, cost: $0.002050, stopped: loop
```

It builds on four modules. From *Agents from scratch* you know the tool loop,
the step limit and exact-repeat detection; from *Agent frameworks and
multi-agent*, LangGraph and the supervisor with its workers; from
*Observability and tracing*, spans, exporters and p95; and from *Reliability,
latency and cost*, the price table and the idea of a budget. *Durable agents
and human approval* and *Agent evals: end states, trajectories and simulated
users*, the two modules just before this one, built the desk you'll leash:
the same `desk.py`, `tools.py`, `agent.py` and `team.py`.

Everything runs on your own computer, against the course's **fake model**: a
small server that answers like a real model API, with replies recorded in
advance. In the last required task you run it on a real model, with the key
or the Ollama you set up in earlier modules (see *Your project*).

Start the module now, so your files are ready while you read:

```bash
uv run course start agents-operations
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `cp ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Runaway agents

An ordinary program does what its code says, so the cost of one request is
roughly fixed. An agent decides for itself how many steps to take. Usually
that's a handful; sometimes it's none; and sometimes, because of a confusing
ticket, a tool that keeps failing, or a model having a bad day, it's
"forever". Nothing in the tool loop itself says stop.

The security world has names for this. The OWASP Top 10 for LLM applications
(2026) lists it as **LLM06:2026 Unbounded Consumption**: an application that
lets a model use resources without limit can be run into the ground, by
accident or on purpose, in money ("denial of wallet") as much as in time. The
OWASP Top 10 for Agentic Applications for 2026 adds two risks that are about
agents in particular:

- **ASI08 Cascading Failures**: one fault spreads. A tool that times out makes
  the agent retry, the retries make a queue, the queue makes other runs time
  out. With several agents, one worker's bad output becomes the next one's
  input.
- **ASI10 Rogue Agents**: an agent that acts outside what it was meant to do,
  and keeps going. Not evil: a loop that keeps refunding, or a run that
  nobody can stop.

You met the first line of defence in *Agents from scratch*: a **step limit**
(stop after so many model calls) and **exact-repeat detection** (stop when the
model asks for the very same call twice). They're still worth having, but
they're crude. A step limit of 10 stops an honest six-step ticket too late to
save money and a looping one too late to matter; and a model that rephrases
its search each time never repeats itself exactly. This module adds four
things a production agent needs:

1. a **budget** per run, in the units the bill uses, with a graceful last
   step (Task 1);
2. a smarter **loop detector** that notices "no progress" (Task 2);
3. **traces** of every run, and **alerts** on what they show (Tasks 3 and 4);
4. a **kill switch** a person can flip while runs are in flight (Task 5).

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm agents-operations
   ```

   You'll see:

   ```
   Fake model server for agents-operations, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It knows the support desk's tickets, T-101 to T-115. Three of them are
**runaways**, scripted to loop for ten model calls if nothing stops them:

- **T-113** looks up the same order again and again;
- **T-114** searches the help articles, then searches again in other words,
  and again;
- **T-115** goes back and forth: look up the order, search, look up the order,
  search.

Their replies are padded to look like a long conversation: 1,500 prompt
tokens and 25 completion tokens a call, so a runaway burns through a budget
fast, and the numbers are easy to check by hand.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The first line
in that terminal says which module it serves:

- **`agents-operations`**: it's this module's. Use that one.
- **Another module**: its recorded replies are for that module, so every
  answer here would come back wrong. Click in its terminal, press **Ctrl+C**,
  and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm agents-operations --port 8101`. Then use `8101` in
  place of `8100` in `LLM_BASE_URL` in `work/agents-operations/.env`.

## Your .env file

Copy the example, in the course folder:

```bash
cp work/agents-operations/.env.example work/agents-operations/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
RUN_BUDGET_TOKENS=20000
RUN_BUDGET_USD=0.02
RUN_BUDGET_SECONDS=120
ALERT_WEBHOOK_URL=http://127.0.0.1:8200/alerts
```

The first three are the fake model, as in the earlier modules. The three
`RUN_BUDGET_` lines are one run's budget (Task 1): change a number to try a
tighter one, or write `none` to turn that kind off. `ALERT_WEBHOOK_URL` is
where your alerts go (Task 4). (The file also has comments: lines starting
with `#`, which nothing reads.)

`course-test-key` only works with the fake model, so it's no secret. A real
key is, so a `.env` file must **never** be committed: the `.gitignore` at the
top of the course folder has a line `.env`, which covers a `.env` in any
folder. Check that Git ignores yours:

```bash
git check-ignore -v work/agents-operations/.env
```

```
.gitignore:21:.env	work/agents-operations/.env
```

(The line number may differ in your copy.) If it prints nothing, put a line
`.env` back in the `.gitignore` at the top of the course folder. The checks
fail if Git tracks a `.env` file.

Your real model's settings are in the **other** `.env`, at the top of the
course folder, from earlier modules. The desk reads the one in
`work/agents-operations/` first, then the one at the top, and never replaces
a setting it already has, so trying your code keeps using the fake model.

| When you run | It talks to | Settings from |
|---|---|---|
| `ops.py`, `alerts.py`, or the `>>>` prompt | the fake model | `work/agents-operations/.env` |
| `uv run course live agents-operations` (Task 6) | your real model | the `.env` at the top of the course folder |
| `uv run course check agents-operations` | the checks' own fake model | neither: the checks set their own |

## The code you're given

Your folder has the desk from the two modules before this one, unchanged:
`desk.py` (the database: tickets, orders, the ledger, the audit trail, and a
`controls` table this module finally uses), `tools.py` (the six tools),
`agent.py` (the LangGraph agent) and `team.py` (a supervisor with two
workers). Don't edit them: the checks and the fake model's replies expect them
as they are.

You'll write `ops.py`, a layer around the agent, and `alerts.py`. The layer
never changes the agent's code. It uses the one door `build_agent()` leaves
open for this, its `wrap` parameter:

```python
graph = agent.build_agent(db, client, model, hooks=leash.hooks, wrap=leash.wrap)
```

When it builds the graph, `build_agent()` calls `wrap(name, node)` once for
each node (`agent`, `lookup`, `approve`, `act`) and puts whatever comes back
in the node's place. A node is a function that takes the state and gives
back an update. So `wrap` can hand back a **new** function that runs its own
code before and after the real node, or instead of it. The starter's given
`Leash` class does exactly that:

```python
    def wrap(self, name, node):
        if name == "agent":
            return lambda state: agent_step(self, node, state)
        if name in ("lookup", "act"):
            return lambda state: run_calls(self, state)
        return node
```

- The **agent** node is the one that calls the model. It goes through your
  `agent_step()`, which decides, before each model call, whether the run may
  go on.
- The **lookup** and **act** nodes run the tool calls the model asked for.
  They go through your `run_calls()`, which runs them one by one, so each can
  get a span (Task 3) and be stopped by the kill switch (Task 5). It calls
  the given `agent.run_tool(db, call, hooks)` for each, exactly as the
  agent's own nodes do.
- **approve**, the pause before a refund, stays as it is.

A `Leash` holds what one run's guards need: the desk (`db`), the model's
name, the `budget`, a `tracer`, a clock that starts when it's made, and a
`run_id` of its own. You make one per run, in `run()`. The state each node
gets is the agent's: `messages`, `steps` (every tool call so far, as
`{"tool", "arguments", "result"}`), `usage` (one entry per model call, as
`chat()` gives it) and `ticket_id`.

The rest of the given code: `load_budget()` reads the `RUN_BUDGET_` settings,
`found(step)` says which ids a step found (Task 2), `stopped(result)` reads
how a run ended from its answer, `read_traces()` and `show_tree()` read and
print your traces, and `main()` runs it all from the terminal.

## A budget per run

A budget is a limit you check **before** you spend. Each model call's reply
says what it used:

```python
>>> message, usage = agent.chat(client, model, messages, tools=tools.TOOLS)
>>> usage
{'model': 'course-model', 'prompt_tokens': 1500, 'completion_tokens': 25, 'total_tokens': 1525}
```

and the agent keeps every call's `usage` in its state, `state["usage"]`. So
what a run has spent so far is just a sum: calls, tokens, and dollars from
the price table you know from *Reliability, latency and cost*:

```python
PRICES = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "course-model": (0.30, 2.50),  # the fake model, priced like Gemini 3.5 Flash-Lite
}
```

Prices are **dollars per million tokens**, input and output apart, so one
call of 1,500 prompt and 25 completion tokens costs
(1500 × 0.30 + 25 × 2.50) / 1,000,000 = $0.0005125. A model that isn't in
the table has no price. Don't guess 0 for it: a made-up 0 would let that
model spend without limit under a dollar budget. Its cost is `None`,
"unknown", and a run with an unknown cost can still be held back by its
token limit. That's why a budget has more than one kind of limit:

```python
BUDGET = {"tokens": 20_000, "usd": 0.02, "seconds": 120}
```

- **tokens**: always known, whatever the model; the best limit for a model
  without a price.
- **usd**: what the bill says. It lets you give an expensive model fewer
  tokens than a cheap one.
- **seconds**: wall time. A run that's slow because a tool keeps timing out
  costs little in tokens but holds a customer, and a worker, hostage.

`None` means "no limit of that kind". Each run checks **reached**, not
passed: at 20,000 tokens with a budget of 20,000 it stops (`>=`). And it
checks before each model call, with what the calls so far have used, because
that's the last moment you can still not spend. You can't un-send a request.

This means a run can go **over** its budget by one call: the check before
call 3 sees 2,900 tokens, fine, and call 3 uses 1,525 more. To never go over,
you'd have to know what the next call will use, which you can't (the
prompt's size you could estimate; the reply's, not). So set the budget a
call's worth below what you can afford, and know that it's a fence, not a
wall.

Where does the number come from? From your traces (Task 3): how many tokens
does an honest run take? On the fake, T-101 takes 2,994 and T-112, the
longest honest ticket, 3,424. A budget of about 5 times the honest p95 stops
runaways early and almost never an honest run. 20,000 is generous, on
purpose: a real model is chattier than the fake.

## A graceful last step

A run that hits its budget mustn't just vanish. The customer is still
waiting, and the ticket is still open. Stopping well means three things:

1. **Say why**, in words a person can read: `budget: 3050 tokens used, and
   the budget is 3000`.
2. **Say what was done**, so nobody has to dig through a trace to pick it
   up: `Done so far: get_ticket, lookup_order`.
3. **Hand over**. The desk has a tool for that, `escalate`, which puts the
   ticket in front of a person with a note.

Your `wrap_up()` does all three without another model call (the model is
what ran out of budget, after all). It calls the `escalate` tool with the
note, through the given `call_tool()`, and gives back the update that ends
the run: one assistant message, with the note as its text and no tool calls.
The agent's graph ends a run whenever the model's last message has no tool
calls, so this message ends it, and `run_ticket()` gives it back as the
answer:

```
Stopped: budget: 3050 tokens used, and the budget is 3000. Done so far: get_ticket, lookup_order. A person takes it from here.
```

Every ledger write needs an idempotency key (from *Durable agents and human
approval*), and a wrap-up happens at most once per run, so the run's own id
makes a good one: `f"wrap-up-{leash.run_id}"`.

The note starts with `STOPPED` ("Stopped: ") and then the reason, whose
first word is the kind of stop: `budget`, `loop`, `paused`. The given
`stopped(result)` reads it back, so `run()`'s result, your traces and your
alerts can all say how a run ended.

## Loops that aren't repeats

*Agents from scratch* stopped a run when the model asked for the same call
twice in a row. Real loops are sneakier. The three runaway tickets show three
kinds:

- **Near-duplicates** (T-114). The model searches `aurora kettle filter
  dishwasher`, then `aurora filter dishwasher safe`, then `is the aurora kettle
  filter dishwasher safe`. No two calls are the same, but they're the same
  question.
- **Ping-pong** (T-115). Look up the order, search, look up the order,
  search. Each call repeats the one before last, never the last one.
- **No progress.** Different calls, each reasonable, none of which finds
  anything the run didn't already know.

(T-113's exact repeats are the easy case; the near-duplicate rule catches
them too.)

### Near-duplicates

To compare two calls, normalise their arguments to a set of **words**:
lowercase, letters and digits only, from the values (the keys are the same
for every call of a tool, so they'd make every pair look alike):

```python
>>> sorted(words({"query": "Warranty claim for my KETTLE (O-1014)"}))
['1014', 'claim', 'for', 'kettle', 'my', 'o', 'warranty']
```

Then measure the overlap. **Jaccard similarity** is the words both have, over
the words either has: 1.0 for the same words in any order, 0.0 for nothing
in common.

```python
>>> similarity({"query": "kettle warranty claim"}, {"query": "Warranty claim for a kettle"})
0.6
>>> similarity({"order_id": "O-1012"}, {"order_id": "O-1013"})
0.3333333333333333
```

Three shared words out of five; and two lookups of different orders share
only the `o`. A call is a **near-duplicate** of an earlier one of the same
tool when their similarity is at least `SIMILAR` (0.5). One near-duplicate
is fine: a rephrased search after a poor one is good behaviour. A call
near-identical to `NEAR_REPEATS` (2) earlier ones is a loop.

### Ping-pong

Take the last four steps, each as its tool and its arguments. They
ping-pong when the first equals the third, the second equals the fourth, and
the first two differ: A, B, A, B. Compare the arguments exactly here, as text
(`json.dumps(arguments, sort_keys=True)` makes two equal dictionaries into
equal text, whatever the order of their keys).

### No progress

The most general rule asks: is the run still learning anything? Each step
finds some ids: `get_ticket` finds the ticket, `lookup_order` the order,
`search_kb` the articles it gave back, and a side effect the ledger row it
wrote. A failed call finds nothing. The given `found(step)` gives those ids
as a set. A run is **stale** when its last `STALE_STEPS` (4) steps in a row
found no id that no earlier step had found.

Stale is the rule that catches what you didn't think of, and it's also the
one most likely to stop honest work. Think of T-112, a customer with two
orders: the agent reads the ticket, looks up both orders, searches the
policy, escalates, replies. Six steps, every one of them finding something
new. That run must never trip any of the rules, and a check makes sure of it.

### Choosing the numbers

`SIMILAR`, `NEAR_REPEATS` and `STALE_STEPS` are guesses, tuned on the
tickets you have. Lower them and you stop loops sooner, and honest runs too;
raise them and loops run longer. The way to choose is the way you'd tune any
classifier (*Evals 1: test sets and metrics*): run every ticket, several
times, and count both kinds of mistake. With the starter's numbers, on the
fake, the three runaways stop after 4, 4 and 5 model calls (instead of 10),
and none of the other twelve tickets trips, in any of its variants.

A loop that the detector stops ends like a budget stop: `wrap_up()` with the
reason, `loop: search_kb called 3 times with near-identical arguments`.

## Agent span trees

In *Observability and tracing* each question was one trace: an `ask` span
with its steps as children. An agent's run is the same idea, with one span
per model call and one per tool call, under one span for the whole run:

```
invoke_agent support-desk  2994 tokens  $0.001125
  chat course-model  356 tokens  $0.000124
  execute_tool get_ticket
  chat course-model  437 tokens  $0.000158
  execute_tool search_kb
  chat course-model  668 tokens  $0.000220
  execute_tool lookup_order
  chat course-model  730 tokens  $0.000248
  execute_tool issue_refund
  chat course-model  803 tokens  $0.000375
  execute_tool send_reply
```

The names come from the **OpenTelemetry semantic conventions for generative
AI**, which have moved to a repository of their own,
[open-telemetry/semantic-conventions-genai](https://github.com/open-telemetry/semantic-conventions-genai).
This module follows its first release, v0.1.0 (November 2026), whose status
is still **Development**: names can change before they're declared stable,
so pin the version you follow, as you'd pin a library. For agents it
defines:

- **`invoke_agent`**: one run of an agent, named `invoke_agent {gen_ai.agent.name}`.
  An agent in your own process is an `INTERNAL` span (the default kind).
  `gen_ai.agent.name` should be a name you choose and keep, never a
  framework's default like `StateGraph`, and low-cardinality: `support-desk`,
  not the ticket's id (that goes in an attribute of your own,
  `desk.ticket_id`). The run's tokens go on it too, added up:
  `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`.
- **`chat {model}`**: one model call, a `CLIENT` span, as you wrote in
  *Observability and tracing*, with `gen_ai.operation.name`,
  `gen_ai.provider.name`, `gen_ai.request.model`, the reply's
  `gen_ai.response.model` and its tokens.
- **`execute_tool {gen_ai.tool.name}`**: one tool call, `INTERNAL`, with
  `gen_ai.tool.name`, `gen_ai.tool.call.id` (the id the model gave the call,
  which links the span to the tool message in the conversation) and
  `gen_ai.tool.type`, here `function`.

On top of those, your own `desk.` attributes say what the conventions
don't: `desk.cost_usd` on every span with tokens, and on the root,
`desk.calls`, `desk.steps` and `desk.stopped` (`""` when the run finished by
itself). A runaway's trace says so at the top:

```
invoke_agent support-desk  6100 tokens  $0.002050  stopped: loop
  chat course-model  1525 tokens  $0.000513
  execute_tool get_ticket
  ...
```

Where does each span go? Spans nest by **context**: a span started while
another is current becomes its child. LangGraph runs the nodes inside
`graph.invoke()`, in the same context, so a span opened in `run()` around
`agent.run_ticket()` is the parent of every span the nodes open. The `chat`
span goes in `agent_step()`, around `node(state)` only: after the checks, so
a wrap-up (which calls no model) gets no chat span. The `execute_tool` spans
go in `run_calls()`, one per call.

## A team's tree

`team.py` is the desk worked by a team, as in *Agent frameworks and
multi-agent*: a **supervisor** (one model call) decides who works next, a
**researcher** looks things up, and a **refunder** refunds and replies. Each
worker is a small agent of its own, with its own model calls.

Which operation is the whole team? The conventions draw a line: when a
**model** decides the control flow, through tool calls, it's
`invoke_agent`; when **your code** decides it, it's **`invoke_workflow`**
(their example is a LangGraph `StateGraph`). The team's graph decides who
works next from the supervisor's answer, so the team's run is a workflow,
and each worker inside it, which calls tools in its own loop, is an agent:

```
invoke_workflow support-team  2420 tokens  $0.001144
  chat course-model  236 tokens  $0.000130
  invoke_agent researcher  1414 tokens  $0.000589
  chat course-model  278 tokens  $0.000141
  invoke_agent refunder  492 tokens  $0.000284
```

`build_team()` takes a `wrap` too, and calls it for `supervisor`,
`researcher`, `approve` and `refunder`. Your `team_wrap()` gives the
supervisor a `chat` span and each worker an `invoke_agent` span named after
it, each with the tokens its node's update says it used. Now the question
"which worker burned the budget?" has an answer you can read: the researcher
used 1,414 of the team's 2,420 tokens.

## Your own exporter, again

As in *Observability and tracing*, your spans go to `traces.jsonl`, one JSON
line per span, written by an exporter of your own: `span_record(span)` makes
a dictionary of a finished span, and `JsonlExporter.export()` appends one
line per span. `setup_tracing(traces)` builds the provider with
`service.name` set to `SERVICE`, and a `SimpleSpanProcessor` (which exports
each span as it ends) in front of your exporter.

The file is **appended to**, never overwritten: every run adds its spans,
and `alerts.py` reads the lot. `ops.py --tree` prints it as trees:

```bash
uv run python work/agents-operations/ops.py --tree
```

## Dashboards

A file of spans is enough to learn from, and enough for alerts. In
production you'd also send them, over OTLP, to a tracing tool that draws the
trees, searches them and graphs their numbers: Phoenix, which you ran in
Docker in *Observability and tracing*, or a hosted one such as Langfuse,
LangSmith, Honeycomb or Datadog. Whichever you use, the first dashboard for
an agent is the same four graphs: runs a minute, p95 model calls per run,
cost per run, and the share of runs that stopped early, by kind. They're the
same numbers your alerts watch.

## Metrics from traces

A trace answers "what happened in **this** run". A **metric** answers "how
are runs going **in general**": a number over many runs, over a window of
time. You don't need to record metrics separately: your traces already hold
everything, one root span per run. `alerts.py` turns them into three
numbers, over the runs that ended in the last `WINDOW_MINUTES` (15):

- **`p95_calls`**: the 95th percentile of model calls per run (the given
  `percentile()` is *Observability and tracing*'s nearest-rank one). Not the
  mean: one runaway among a hundred honest runs barely moves the mean, but
  it shows in the tail.
- **`cost_per_run`**: the mean of `desk.cost_usd`, over the runs whose cost is
  known.
- **`loop_rate`**: the share of runs whose `desk.stopped` is `loop`. A
  budget stop isn't a loop: it might be a hard ticket.

Each run is a root span: no parent. It **ended** at its `start` plus its
`ms` (in nanoseconds, `ms × 1_000_000`), and a window keeps the runs that
ended after `now` minus 15 minutes, up to `now`.

## Alert rules and their noise

An **alert rule** is a metric, a threshold, and what to do when the metric
crosses it:

```python
RULES = {  # metric: the value above which it fires
    "p95_calls": 8,  # model calls per run, at the 95th percentile
    "cost_per_run": 0.0015,  # dollars, on average
    "loop_rate": 0.2,  # the share of runs stopped as a loop
}
```

A rule **fires** when its metric is above the threshold (strictly: a loop
rate of exactly 0.2 doesn't fire). The hard part of alerting isn't firing,
it's not firing too often. An alert that goes off for nothing teaches people
to ignore it, and then they ignore the real one. Three habits keep the noise
down:

- **Enough data.** With 3 runs in the window, one loop is a loop rate of 33%.
  With fewer than `MIN_RUNS` (5) runs, no rule fires: too few to judge.
- **Only on a change.** A rule that's firing is evaluated again a minute
  later, and it's still firing. Post once when it **starts** firing, and once
  when it **resolves**, never again in between. That needs memory between
  evaluations: the set of rules that were firing last time, kept in a small
  JSON file (the given `load_state()` and `save_state()`, in
  `work/agents-operations/.cache/`).
- **A threshold with room.** Set it where a person should act, not where
  things are merely unusual. (Bigger systems also wait for a rule to fire for
  several evaluations in a row before they alert, Prometheus's `for:`, and
  route alerts by how urgent they are. One file of rules is enough here.)

`evaluate(path, url, state_path, now)` is one evaluation: read the traces,
take the window at `now`, compute the metrics, see which rules fire, post
what changed, save the state. A scheduler (cron, or a loop with
`time.sleep(60)`) would call it once a minute. The given `replay` command
does exactly that over `sample_traces.jsonl`, an hour and a quarter of
made-up runs, minute by minute, with a burst of loops at about 09:20 and a
stretch of long, expensive runs at about 09:45:

```
2027-03-15T09:27:05+00:00  loop_rate firing (value 0.2667, threshold 0.2, 15 runs)
2027-03-15T09:38:05+00:00  loop_rate resolved (value 0.2, threshold 0.2, 15 runs)
2027-03-15T09:46:05+00:00  p95_calls firing (value 10, threshold 8, 15 runs)
2027-03-15T09:50:05+00:00  cost_per_run firing (value 0.001589, threshold 0.0015, 15 runs)
2027-03-15T10:04:05+00:00  cost_per_run resolved (value 0.001472, threshold 0.0015, 15 runs)
2027-03-15T10:07:05+00:00  p95_calls resolved (value 8, threshold 8, 15 runs)
```

Six alerts in 75 evaluations: each problem announced once, and its end
announced once.

## Webhooks

An alert has to reach a person. Slack, Teams, PagerDuty, Opsgenie and most
other tools take alerts the same way: a **webhook**, a URL you `POST` a JSON
body to. Yours sends one dictionary per alert:

```json
{"rule": "loop_rate", "status": "firing", "value": 0.2667, "threshold": 0.2, "runs": 15, "at": "2027-03-15T09:27:05+00:00"}
```

The rule, `firing` or `resolved`, the value and the threshold (so the reader
sees how bad it is without opening anything), how many runs that's from, and
when. With httpx that's `httpx.post(url, json=alert)`, which turns the
dictionary into JSON and sets the `Content-Type` header.

One rule for anything that tells people things: **an alert that didn't
arrive must not pass in silence**. If the webhook answers an error (a 500, a
404 for a mistyped URL), `response.raise_for_status()` raises it, and
whatever runs `evaluate()` sees it fail.

`alerts.py listen` is a stand-in receiver that prints each alert it gets, on
port 8200, the port in your `ALERT_WEBHOOK_URL`.

## Kill switches and circuit breakers

Budgets and loop detection guard **one run**. Some problems are bigger than
a run: the payment provider double-charges, a tool starts returning nonsense,
a prompt change makes the agent rude. Then you need to stop **every** run, at
once, now, without a deploy. That's a **kill switch**.

The desk has a table for it:

```sql
CREATE TABLE IF NOT EXISTS controls (
    name TEXT PRIMARY KEY, paused INTEGER NOT NULL DEFAULT 0 CHECK (paused IN (0, 1)),
    reason TEXT, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
```

A row names a tool (`issue_refund`) or `*`, the whole agent. Four rules make
a switch you can trust:

1. **It lives where every run reads it.** A setting in one process's memory
   stops one process. A row in the shared database stops every worker,
   including ones that start later.
2. **It's read every time**, just before the thing it guards. Not once at
   the start of a run: a run that's already in flight, waiting at an
   approval, must see a switch flipped a second ago.
3. **Flipping it is on record.** Who paused what, when and why goes in the
   audit trail, as actor `operator`.
4. **Stopping never drops work.** A paused tool gives the model an error,
   which it can work around (a paused search, and it answers without the
   article). A paused refund must not vanish: it becomes an escalation, with
   the order and the amount, so a person can refund it by hand. The result
   the model sees says so, so it tells the customer a person will look at it
   instead of claiming a refund that never happened.

With `*` paused, the agent doesn't even call the model: `agent_step()`
checks it first and wraps up, `paused: incident 42`.

A **circuit breaker** is the kill switch's automatic cousin. It watches a
dependency's failures and trips by itself: after, say, 5 failures in a
minute it opens (every call fails at once, without trying), waits, then lets
one call through to see if things have recovered. You met its ingredients in
*Reliability, latency and cost*. An alert that fires could flip your switch
by itself, and that's a circuit breaker for the whole agent. Whether that's
wise depends on what a false alarm costs: here, tickets wait for a person.

## A daily cap per customer

A run budget stops one runaway. It doesn't stop one customer opening fifty
tickets an hour, each within budget, by accident or to run up your bill.
*Serving with FastAPI* put a quota on each API key; the agent's version is a
**daily cap per customer**: the tokens a customer's runs may use in a day,
added up across runs and processes, so it's kept in the database, not in
memory. A customer at the cap gets a person, not a model. This is Task 7,
the optional one.

## Functions

The rules from *Your first Python functions* still hold. A few things to know
for this module:

- **Keep the `def` lines as the starter has them.** The checks call your
  functions with exactly those parameters: `run(db, client, model, ticket_id,
  tracer, budget=None, ...)`, `agent_step(leash, node, state)`,
  `evaluate(path, url, state_path, now)`.
- **Use what you're given.** Use the `tracer` a function gets, not one of your
  own, or your spans go where nobody looks. Use the `db` you're given (the
  checks give each run a new desk). Use `leash.budget`, not the constant
  `BUDGET`.
- **`return` gives a value back**; `print()` only shows it. `cost()` returns
  a number (or `None`), `over_budget()` a reason or `None`, `firing()` a set.
- **A node gives back an update**, a dictionary of the state's keys, as in
  *Agent frameworks and multi-agent*. `agent_step()` gives back what the
  node gave back, or `wrap_up()`'s update; never a key the state doesn't have.
- **Some code is given, and some given code you change.** `run_calls()`,
  `run()` and `agent_step()` work already, without any guard: later tasks ask
  you to add to them. Keep the constants (`SERVICE`, `AGENT_NAME`,
  `TEAM_NAME`, `STOPPED`, `SIMILAR`, `NEAR_REPEATS`, `STALE_STEPS`, `PAUSED`,
  and in `alerts.py`, `RULES`, `WINDOW_MINUTES` and `MIN_RUNS`) as they are:
  the checks depend on them. Add a model to `PRICES` if yours isn't there.

## Try your function

Make sure the fake model is running in your second terminal, and that you've
made your `.env` (see *Your .env file*). To run one ticket, from the course
folder:

```bash
uv run python work/agents-operations/ops.py T-101
uv run python work/agents-operations/ops.py T-113
```

`ops.py` keeps its desk in `work/agents-operations/desk.db`, so refunds and
replies add up from one run to the next (Git ignores it). Delete it for a
fresh desk. To try one function on its own, open the prompt with your file
loaded:

```bash
uv run python -i work/agents-operations/ops.py
```

Your functions are ready to use, and so is the given code: `agent`, `team`,
`open_desk`, `TRACES`, `PRICES`, `BUDGET`... A run needs a desk, a client and
a tracer first:

```python
>>> db = open_desk(":memory:")
>>> client, model = agent.connect()
>>> tracer = setup_tracing(TRACES).get_tracer("try")
```

`":memory:"` is a new desk that disappears when the prompt closes. The
prompt loads your file **once**, when it starts. After you edit and save
`ops.py`, type `exit()` and run the same command again (the Up arrow key
brings it back). The new prompt has forgotten every name you typed, so each
task's example starts with the lines that make them again.

Don't leave test lines like `print(run(...))` at the bottom of your file.
The checks load your whole file, and a stray line runs as soon as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? For `alerts.py`, is `alerts.py listen` running? (The `Errno` number varies: 61 on a Mac.) |
| `AgentError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` (or some of them) | There's no `.env` in `work/agents-operations/`, or it's missing a line: copy `.env.example` to `.env`. |
| `NotImplementedError` | A function you haven't written yet, or one it calls. The traceback's `File` lines name it. |
| `langgraph.errors.InvalidUpdateError: ...` | A node gave back a key the state doesn't have. `wrap_up()` gives back `{"messages": [...]}` only. |
| `sqlite3.IntegrityError: UNIQUE constraint failed: escalations.idempotency_key` | Two ledger writes with the same key. A wrap-up's key must be unique to the run: `leash.run_id`. |
| A warning `Invalid type NoneType for attribute '...' value`, and the attribute is missing | A span attribute must be text, a number, `True`/`False`, or a list of one kind of those, never `None`. Leave `desk.cost_usd` out when the cost is unknown. |
| `TypeError: '>=' not supported between instances of 'NoneType' and 'int'` | A limit of `None` means "no limit": skip it, don't compare with it. |
| `json.decoder.JSONDecodeError` reading `traces.jsonl` | A line isn't one JSON object: each span must be `json.dumps(...)` then `"\n"`. Delete the file and run again. |
| `httpx.HTTPStatusError: Server error '500 ...'` from `post()` | The webhook refused the alert. That's `raise_for_status()` doing its job: look at the receiver. |
| `AgentError: the model API answered 429: ...` | In Task 6: a real model's free tier allows only so many requests a minute, and `chat()` already tried 4 times. Wait a minute, then run it again. |
| `AgentError: the model API answered 401: ...` | In Task 6: no key, or a wrong one, in the `.env` at the top of the course folder. |

## Your project

You'll build the layer in `work/agents-operations/ops.py` and the alerts in
`work/agents-operations/alerts.py`. Your folder has:

- `ops.py`: the starter. At the top, the settings (`PRICES`, `BUDGET`, the
  loop thresholds...), then the given `Leash`, a function for each piece you
  write, each with `raise NotImplementedError` ("not written yet") inside,
  the given `run_calls()`, `run()` and `agent_step()` that later tasks add
  to, and `main()`. Each piece is marked with its task.
- `alerts.py`: Task 4's starter, the same way.
- `sample_traces.jsonl`: made-up traces for Task 4.
- `live.py`: Task 6's run, ready-made.
- `desk.py`, `tools.py`, `agent.py`, `team.py`: the given desk. Don't edit
  them.
- `.env.example`: the fake model's settings.

Your code writes `traces.jsonl` (you commit the one from Task 6), and, as you
try things, `desk.db` and `.cache/`, where `alerts.py` keeps what was firing
(Git ignores both; delete them for a fresh start).

**Before you start: the last required task needs a real model.** Tasks 1 to
5 run on the fake model, but Task 6 runs your layer on a real one, and the
module isn't complete without it. Use the key (Google Gemini or OpenRouter)
or the Ollama you set up in the earlier modules; Task 6 says how if you
haven't.

You started the module at the top of this lesson. (If not, run
`uv run course start agents-operations` now.)

**First, the quiz.** Answer the questions in
`work/agents-operations/quiz.yaml`, then check it:

```bash
uv run course check agents-operations
```

The project is only graded once the quiz passes. Wrong answers come with a
link to the section to re-read.

**How every task works.** Write the task's code, **save**, **try** it with
the fake model running (see *Try your function*), then commit, check and
push:

```bash
git add work/agents-operations
git commit -m "agents-operations: <the task>"
uv run course check agents-operations
git push
```

Commit before you check: some checks read your last commit, and GitHub grades
only what you push. The checks don't use your fake model or your `.env`:
they start their own fake model, give each run a new desk, and catch your
spans in memory. Each task gets a ✓ when its checks pass. The checker points
at the next unfinished task and explains what's wrong.

### Task 1: A budget per run

*The quick win.* Write the budget, and stop a run that reaches it, with a
hand-over (see *A budget per run* and *A graceful last step*). In `ops.py`:

1. `cost(usage)`: one call's cost in dollars, from `PRICES`, or `None` for a
   model it doesn't list.
2. `spent(state)`: `{"calls", "tokens", "usd"}` for the calls in
   `state["usage"]`. `"usd"` is `None` if any call's cost is unknown; before
   any call, everything is 0.
3. `over_budget(spend, budget, seconds)`: a reason starting `"budget: "` for
   the first limit the run has reached (tokens, then dollars, then seconds),
   or `None`. A limit of `None` doesn't apply, and neither does a dollar
   limit when `spend["usd"]` is `None`.
4. `wrap_up(leash, state, reason)`: escalate the ticket with the note
   `f"{STOPPED}{reason}. Done so far: {summary}. A person takes it from here."`,
   where the summary lists the tools the run called (`get_ticket,
   lookup_order x3`, or `nothing`). Give back `{"messages": [{"role":
   "assistant", "content": note}]}`.
5. In `agent_step()`, before `node(state)`: if `over_budget(spent(state),
   leash.budget, leash.seconds())` gives a reason, give back `wrap_up(...)`
   instead of calling the node.

Try it with a budget too small for T-113:

```python
>>> db = open_desk(":memory:")
>>> client, model = agent.connect()
>>> tracer = setup_tracing(TRACES).get_tracer("try")
>>> result = run(db, client, model, "T-113", tracer, budget={"tokens": 3000, "usd": None, "seconds": None})
>>> result["answer"]
'Stopped: budget: 3050 tokens used, and the budget is 3000. Done so far: get_ticket, lookup_order. A person takes it from here.'
>>> result["spent"], result["stopped"]
({'calls': 2, 'tokens': 3050, 'usd': 0.001025}, 'budget')
```

Two calls of 1,525 tokens: the check before the third sees 3,050, over 3,000,
and stops. (Over by one call, as *A budget per run* said.) Then
`uv run python work/agents-operations/ops.py T-101`: an honest run, well
within the budget, finishes as before.

### Task 2: Catch loops that aren't repeats

Write the loop detector (see *Loops that aren't repeats*):

1. `words(arguments)`: the set of lowercase words and numbers in the
   arguments' values (`re.findall(r"[a-z0-9]+", text.lower())`).
2. `similarity(a, b)`: the Jaccard similarity of two calls' words; 1.0 when
   neither has any.
3. `ping_pong(steps)`: whether the last four steps go A, B, A, B, each step
   compared as its tool and `json.dumps(arguments, sort_keys=True)`.
4. `stale(steps, n)`: whether the last `n` steps (or more) in a row found
   nothing new, using the given `found(step)`.
5. `no_progress(state)`: a reason starting `"loop: "`, or `None`. Check
   ping-pong, then near-duplicates (the last step near-identical to at least
   `NEAR_REPEATS` earlier steps of the same tool), then `stale(steps,
   STALE_STEPS)`.
6. In `agent_step()`: stop with `wrap_up()` when the run is over budget **or**
   making no progress.

Try it on the three runaways, and on T-112, the long honest one:

```bash
uv run python work/agents-operations/ops.py T-113
uv run python work/agents-operations/ops.py T-114
uv run python work/agents-operations/ops.py T-115
uv run python work/agents-operations/ops.py T-112
```

They should stop after 4, 4 and 5 model calls, and T-112 should finish its
six steps. The check also runs T-104 with its first order lookup failing: a
retry after an error is one repeat, not a loop.

### Task 3: Trace the agent, and a team

Trace every run, and the team (see *Agent span trees*, *A team's tree* and
*Your own exporter, again*):

1. `usage_attributes(usage)`: for a list of usage entries,
   `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens` added up, and
   `desk.cost_usd` when every call has a price (left out otherwise).
2. `span_record(span)` and `JsonlExporter.export(spans)`: *Observability and
   tracing*'s shape, one JSON line per span, appended.
3. `setup_tracing(traces)`: a provider with `service.name` `SERVICE` and a
   `SimpleSpanProcessor(JsonlExporter(traces))`. Give it back.
4. In `run()`: run the given lines inside an `invoke_agent support-desk`
   span (`f"invoke_agent {AGENT_NAME}"`) with `gen_ai.operation.name`,
   `gen_ai.agent.name`, `gen_ai.provider.name` (`leash.provider`),
   `gen_ai.request.model` and `desk.ticket_id`; after the run,
   `usage_attributes(result["usage"])`, `desk.calls`, `desk.steps` and
   `desk.stopped`.
5. In `agent_step()`: run `node(state)` in a `chat {model}` span of kind
   `SpanKind.CLIENT`, with `gen_ai.operation.name` `chat`,
   `gen_ai.provider.name`, `gen_ai.request.model`, then the update's
   `usage_attributes()` and `gen_ai.response.model` (the usage entry's
   `"model"`).
6. In `run_calls()`: run each call in an `execute_tool {name}` span with
   `gen_ai.operation.name`, `gen_ai.tool.name`, `gen_ai.tool.call.id`
   (`call["id"]`) and `gen_ai.tool.type` `function`.
7. `team_wrap(tracer, model, provider)` and `run_team()`: the supervisor in a
   `chat` span (with `gen_ai.operation.name`, `gen_ai.provider.name` and
   `gen_ai.request.model`), each worker in an `invoke_agent {name}` span with
   `gen_ai.agent.name` and its usage attributes; the whole run in an
   `invoke_workflow support-team` span with `gen_ai.operation.name`,
   `gen_ai.agent.name` (`TEAM_NAME`), `desk.ticket_id`, the run's usage
   attributes and `desk.calls`.

Try it:

```bash
uv run python work/agents-operations/ops.py T-101
uv run python work/agents-operations/ops.py T-113
uv run python work/agents-operations/ops.py --team
uv run python work/agents-operations/ops.py --tree
```

The trees should look like the ones in *Agent span trees* and *A team's
tree*. Which worker used the most tokens?

### Task 4: Alerts

Write the alerts in `alerts.py` (see *Metrics from traces*, *Alert rules and
their noise* and *Webhooks*):

1. `runs(spans)`: one dictionary per root span, `{"trace_id", "name",
   "ticket_id", "calls", "cost", "stopped", "end"}`, sorted by `end`
   (`start + round(ms * 1_000_000)`). `cost` is `None` and `stopped` is `""`
   when the span doesn't say.
2. `window(runs, now, minutes)`: the runs with `now - minutes × 60 × 10⁹ <
   end <= now`.
3. `metrics(runs)`: `{"runs", "p95_calls", "cost_per_run", "loop_rate"}`,
   with every metric `None` when there are no runs.
4. `firing(values, rules, min_runs)`: the set of rules whose metric is known
   and above its threshold; an empty set with fewer than `min_runs` runs.
5. `post(url, alert)`: POST it as JSON, and `raise_for_status()`.
6. `evaluate(path, url, state_path, now)`: the window's metrics at `now`, the
   rules that fire, a `firing` alert for each rule that wasn't firing before
   and a `resolved` alert for each that was and isn't now, each `{"rule",
   "status", "value", "threshold", "runs", "at"}` (`at` in ISO 8601, from
   `now`); post each, save the state, and give back the list of alerts.

Try it with two terminals (your fake model's can stay running in a third):

```bash
uv run python work/agents-operations/alerts.py listen
```

and, in another:

```bash
uv run python work/agents-operations/alerts.py replay
```

The replay prints the six alerts in *Alert rules and their noise*, and the
listener prints each one as it arrives, as `ALERT {"rule": ...}`. `uv run
python work/agents-operations/alerts.py` with no arguments evaluates your
own `traces.jsonl`, once, now: with a handful of runs, nothing fires until
you've made at least 5 in the last 15 minutes. Run T-113 five times and
try it.

### Task 5: A kill switch

Write the kill switch (see *Kill switches and circuit breakers*):

1. `pause(db, name, reason)`: set the row for `name` in `controls` to paused,
   with the reason (insert it, or update it if it's there: `INSERT ... ON
   CONFLICT(name) DO UPDATE SET ...`), and add an audit row with the given
   `record(db, "operator", "pause", {"name": name, "reason": reason})`.
2. `resume(db, name)`: set it back to not paused, and an audit row,
   `"resume"`.
3. `paused(db, name)`: the reason `name` is paused right now, by its own row
   or by `*`, or `None`. Read the table every time.
4. `blocked(leash, state, call, why)`: what a paused call gives back instead
   of running, a tool message and a step (the same shapes as
   `agent.run_tool()`'s), with the result `f"Error: {name} {PAUSED} ({why})."`.
   For `issue_refund`, first escalate it with a note naming the order and the
   amount, and add to the result: `" The refund was escalated to a person
   instead: tell the customer a person will look at it."`
5. In `run_calls()`: for each call, if `paused(leash.db, name)`, use
   `blocked()` instead of `agent.run_tool()`.
6. In `agent_step()`: first of all, if `paused(leash.db, "*")`, wrap up with
   the reason `f"paused: {why}"`.

Try it:

```bash
uv run python work/agents-operations/ops.py pause issue_refund "refunds on hold: payment provider incident"
uv run python work/agents-operations/ops.py T-101
uv run python work/agents-operations/ops.py pause "*" "incident 42"
uv run python work/agents-operations/ops.py T-105
uv run python work/agents-operations/ops.py resume "*"
uv run python work/agents-operations/ops.py resume issue_refund
```

With refunds paused, T-101's refund comes back as an error, a person gets an
escalation, and the customer is told a person will look at it. With `*`
paused, T-105 stops before its first model call. The check flips the switch
from a second connection **while a run waits** at its approval, and expects
the refund not to happen.

### Task 6: Run it on a real model

The last required task. So far your leash has only held the fake model, whose
replies are recorded. Now run it on a real one. Your code doesn't change:
only the settings do.

The checks can't call a real model (they have no key, and a real model's
answers change every run), so this task is checked through **two records** of
the same run. `uv run course live agents-operations` runs `live.py` on your
real model, through a small recorder on your computer, and writes
`work/agents-operations/live_run.json`: for each request, the status, the
model and the tokens used, never your key or the messages. Your own code
writes `traces.jsonl`. The check compares them, as in *Observability and
tracing*: the same number of answered chat calls, the same model, and the
same tokens (within 5%).

It runs `uv run python work/agents-operations/live.py`: three tickets on a
new desk, with your `run()` and `setup_tracing()`, into a fresh
`traces.jsonl`:

- **T-105** and **T-104**, with a budget of 30,000 tokens: about 3 and 4
  model calls;
- **T-101**, with a budget of **100 tokens**. Every model's first call sends
  more than that (the tools alone are longer), so your `agent_step()` must
  stop the run before its second call, with a wrap-up.

About **8 chat requests** in all, well within a free tier.

1. **Check the `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/agents-operations/`). If you made it
   in an earlier module, it has your provider's `LLM_BASE_URL`, `LLM_API_KEY`
   and `LLM_MODEL`, and you're ready. If not, make it and check that Git
   ignores it **before** your key goes in:

   ```bash
   cp work/agents-operations/.env.example .env
   git check-ignore -v .env
   ```

   If `git check-ignore` prints nothing, put the line `.env` back in the
   `.gitignore` at the top of the course folder. Then replace the three `LLM_`
   lines with your provider's. For Google Gemini (a free key from
   [aistudio.google.com/apikey](https://aistudio.google.com/apikey), no card):

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free
   model with tool calling. For Ollama, `LLM_BASE_URL=http://localhost:11434/v1`,
   `LLM_API_KEY=ollama` and a model that can call tools, like `llama3.2:3b`,
   running on the machine your code runs on. If your model isn't in
   `PRICES`, add it, with its price per million tokens (Ollama's is
   `(0.0, 0.0)`), or the dollar numbers stay unknown.
2. **Run it**, in the course folder:

   ```bash
   uv run course live agents-operations
   ```

   It prints each ticket's calls, tokens, tools and answer, then the ledger,
   then the recorder's summary.
3. **Read it.** Did T-101 stop with `stopped: budget` after one call, with a
   wrap-up and an escalation? How many tokens did the real model use on T-105
   and T-104, against the fake's 1,469 and 1,970? Is the starter's budget of
   20,000 still five honest runs' worth? `uv run python
   work/agents-operations/ops.py --tree` shows the three trees.
4. **Commit both records**, check, and push:

   ```bash
   git add work/agents-operations
   git commit -m "agents-operations: run it on a real model"
   uv run course check agents-operations
   git push
   ```

   If you run `ops.py` on the fake afterwards, it adds to `traces.jsonl`: run
   `uv run course live agents-operations` again before you commit.

If the run stops with 429 even after `chat()`'s retries, the free tier's
limit was hit: wait a minute and run it again. 401 or 403 means the key is
wrong. Any other status: read the message the provider sent, which the run
prints.

### Task 7: A daily cap per customer

*Optional.* Cap each customer's tokens per day (see *A daily cap per
customer*):

1. `used_today(db, customer_id, day)`: the tokens this customer's runs used
   on that day (an ISO date, `"2027-03-15"`), from a table of your own. Make
   it the first time (`CREATE TABLE IF NOT EXISTS daily_usage (customer_id,
   day, tokens, PRIMARY KEY (customer_id, day))`); 0 for a customer with no
   row.
2. `add_usage(db, customer_id, day, tokens)`: add to that total (`INSERT ...
   ON CONFLICT ... DO UPDATE SET tokens = tokens + excluded.tokens`).
3. `capped_run(db, client, model, ticket_id, tracer, day=None, cap=..., **options)`:
   find the ticket's customer (the `get_ticket` tool, through `call_tool()`).
   At or over the cap, escalate the ticket without calling the model, and give
   back a result like `run()`'s with `"stopped": "cap"`, no steps and no calls.
   Otherwise `run(...)` with the options, add its tokens, and give its result
   back. `day=None` means today.

The check gives C-05 a cap of 3,000 tokens: their first ticket uses 3,050,
and their next one, even after the desk is closed and opened again, goes
straight to a person. The next day, it runs.

Commit, check and push. Add just `ops.py`: trying your code on the fake
added its spans to `traces.jsonl`, and Task 6 checks that the committed one
comes from your real-model run. Then `git restore` puts the committed one
back on your disk too:

```bash
git add work/agents-operations/ops.py
git commit -m "agents-operations: a daily cap per customer"
git restore work/agents-operations/traces.jsonl
uv run course check agents-operations
git push
```

(If you haven't done Task 6 yet, `git restore` says the file isn't known to
Git: that's fine, Task 6's run writes a new one.)

## What you built

A leash for an agent that runs without anyone watching. Each run has a
budget in tokens, dollars and seconds, checked before every model call, and
a loop detector that notices near-duplicates, ping-pong and runs that have
stopped learning anything; both end the run the same way, with a note that
says why and what was done, and a person to take it over. Every run leaves
a tree of spans named by the OpenTelemetry GenAI conventions, one
`invoke_agent` per run with a `chat` span per model call and an
`execute_tool` span per tool call, and the team's run one `invoke_workflow`
with an `invoke_agent` per worker, so "which worker burned the budget" is a
question you can answer. Your alerts turn those traces into three numbers
and tell a webhook once when one goes bad and once when it recovers. And a
kill switch in the database stops one tool, or the whole agent, for every run
at once, on the record, without dropping a refund on the floor. After Task 6,
all of it has held a real model too.

**Something to think about:** your loop detector stops a run when it sees no
progress, and your alert fires when too many runs stop as loops. One
afternoon, the search tool's index is rebuilt and every search returns the
same two articles for an hour. What happens to your runs, your loop rate and
your alerts? Is that the right outcome, and if not, which of the three
layers should know about the search tool's trouble first?
