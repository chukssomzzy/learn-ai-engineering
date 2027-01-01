# Durable agents and human approval

Every agent you've built so far lived inside one Python process. If that process
stopped half-way, whether from Ctrl+C, a crash, a deploy or a laptop lid, the run was
gone and the next try started from nothing. Start again from nothing on an agent that
has already **refunded a customer**, and you refund them twice.

This module is the first of the **Agents in production** track. Its agent works the
support desk of Brightside Home, a made-up shop for kitchen and home goods: it reads a
ticket, looks up the order and the shop's policies, refunds when the policy says so, and
replies to the customer. You'll make that agent **durable**. Every step is saved, so a
run carries on after a crash without repeating work, and without ever paying twice. Then
you'll put a **person** in front of the money. A refund waits, maybe for hours, until a
reviewer approves it, changes it or turns it down through a small web API. It waits in no
process at all, and the decision is on the record:

```
$ uv run python work/agents-durable/durable.py T-102
  get_ticket({"ticket_id": "T-102"}) -> {"id": "T-102", "customer": {"id": "C-02", "name": "Ben Okafor"}, "order_id": "O-1002", "subject": "
  lookup_order({"order_id": "O-1002"}) -> {"id": "O-1002", "customer_id": "C-02", "item": "Five-piece pan set", "amount": 89.0, "status": "del
  search_kb({"query": "missing part lid"}) -> [{"id": "kb-03", "title": "Missing parts", "score": 10.9715, "text": "If a part is missing, refund t
Waiting for a person: issue_refund({"order_id": "O-1002", "amount": 12.5})
  Why: Every refund needs a person's approval.
  Interrupt id: aa77765a9513790fad2394c6a6bf0021
$ uv run python work/agents-durable/durable.py T-102 --approve
  ...
  issue_refund({"order_id": "O-1002", "amount": 12.5}) -> {"refund_id": 1, "order_id": "O-1002", "amount": 12.5, "duplicate": false}
  send_reply({"ticket_id": "T-102", "body": "Hi Ben, sorry the lid was missing from your pan set. I've refunded $12.50, ..."}) -> {"id": 1, "ticket_id": "T-102", "duplicate": false}
Answer: Hi Ben, sorry the lid was missing from your pan set. I've refunded $12.50, the lid's listed price, ...
Model calls: 5
```

The first command ran until the refund needed a person, then **exited**. The second is a
new process: it carried on from where the first stopped, and the model wasn't asked again
for anything it had already answered. That's the trick you'll learn here.

Plan for about **five hours**, in more than one sitting if you like: about an hour and a
half to read up to *Your project*, then about half an hour for each task. The two optional
tasks take another half hour each.

Everything runs on your own computer, with the course's **fake model**: a small server
that answers like a real model API, with replies recorded in advance, so there's no key,
no internet, and the same answers every time. In the last required task you run the whole
thing, crash included, on a real model. For that you'll need the free key, or Ollama, that
you set up in the LLM track.

This module builds on *Agents from scratch* (the tool loop and its step limit), *MCP:
servers and clients* (tool annotations), *Agent frameworks and multi-agent* (LangGraph,
and its human approval step) and *Serving with FastAPI* (API keys). Start the module now,
so your files are ready while you read:

```bash
uv run course start agents-durable
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under it are what
  Python shows back. Lines starting with `...` are the rest of a block: press Enter on an
  empty `...` line to run the block.
- Commands like `uv ...` or `cp ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Why the state dies with the process

In *Agents from scratch*, the agent's whole state was one Python list, `messages`, plus
a few counters. In *Agent frameworks and multi-agent*, LangGraph kept the same things in a
**state** dictionary that each node updated. Both times the state lived in the process's
memory. When the process ends, memory is handed back to the operating system, and the
state goes with it. *Stopping* in *Agents from scratch* was about the agent deciding to
stop. This is about stopping that nobody decided:

- **A crash.** An exception nothing caught, or the machine ran out of memory and the
  system killed the process. A process killed like that gets no chance to clean up:
  no `finally` block runs and nothing is saved. Its exit code is **137** (128 plus
  signal 9, `SIGKILL`), the number you'll see in this module whenever the course crashes
  your code on purpose.
- **A restart.** A new version is deployed, a container is moved to another machine, a
  Codespace goes to sleep.
- **A wait.** The run needs a person, and the person is at lunch. No one keeps a process
  running for hours just to hold a list in memory.

Then there's the **world** the agent changed. Memory dies with the process, but the
refund it made is in the shop's database, and the customer's card. A run that starts
again from scratch has forgotten it, and does it again.

## What a checkpoint keeps

A **checkpointer** fixes the first half. After every step (a node that ran), LangGraph
hands the whole state to the checkpointer, which saves it: a **checkpoint**. Each
checkpoint belongs to a **thread**, named by the `thread_id` in the config you pass to
`invoke`, one thread per conversation, or here per ticket:

```python
config = {"configurable": {"thread_id": "T-102"}}
graph.invoke(start_state, config)
```

A checkpoint keeps:

- **`values`**: the state itself: the messages, the steps, the usage, your own keys.
- **`next`**: which nodes run next. An empty `next` means the run is finished.
- **the pending writes**: what nodes of an unfinished step already gave back.
- **`metadata`**: the step's number and where it came from, and `created_at`, when it was
  saved.
- **the interrupts**: if the run is paused for a person, what it asked.

`graph.get_state(config)` gives back the latest checkpoint of a thread, as a `StateSnapshot`:

```python
>>> snapshot = graph.get_state(config)
>>> snapshot.next
('review',)
>>> snapshot.interrupts[0].value["tool"]
'issue_refund'
```

*Agent frameworks and multi-agent* used `InMemorySaver`, which keeps checkpoints in a
dictionary: in memory again, so they die with the process. This module uses
**`SqliteSaver`**, from the separate package `langgraph-checkpoint-sqlite`, which keeps
them in a SQLite file:

```python
import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver

saver = SqliteSaver(sqlite3.connect("checkpoints.db", check_same_thread=False))
graph = builder.compile(checkpointer=saver)
```

`check_same_thread=False` lets the connection be used from LangGraph's own threads (the
saver takes a lock around every write). The saver's own docstring says it is "meant for
lightweight, synchronous use cases (demos and small projects)": one file, on one machine.
A service that runs on several machines, or that many requests use at once, uses
**`PostgresSaver`** (the package `langgraph-checkpoint-postgres`), which keeps the same
checkpoints in a Postgres database that every machine can reach. Your code doesn't change:
only the saver you pass to `compile`.

## Durability modes

*When* is a step's checkpoint written? LangGraph 1.3.4 has three **durability modes**,
given per run, to `invoke`:

```python
graph.invoke(value, config, durability="sync")
```

- **`"sync"`**: each step's checkpoint is written **before** the next step starts.
- **`"async"`**: it's written **while** the next step runs, in the background. This is
  the **default** (LangGraph's source says "defaults to `"async"`"; the docs don't say).
- **`"exit"`**: written only when the run ends or pauses.

`"async"` is faster: the model call of the next step doesn't wait for the disk. But if
the process is killed in the middle of that next step, the write it was doing in the
background may not have finished, and the last finished step is lost. After a restart
that step runs again: a model call you pay for twice, or worse, a tool call made twice.
`"exit"` loses every step since the run began. For a run with side effects, you want
`"sync"`, and in Task 1 you'll write a comment above it that says why.

## Carrying on after a crash

To carry a thread on from its latest checkpoint, invoke the graph with **`None`** in place
of the start state:

```python
graph.invoke(None, config, durability="sync")
```

LangGraph loads the latest checkpoint and runs what's in `next`. A node that was
interrupted half-way (the process died inside it) runs **again, from its first line**:
LangGraph saves steps, not lines of your code. On a finished thread, `next` is empty and
nothing runs. On a **paused** thread, nothing runs either: the same interrupt comes back,
with the same id.

On a thread with **no checkpoint at all**, `invoke(None, ...)` has nothing to carry on,
and raises `EmptyInputError` ("Received no input for __start__"). So "carry on, or start"
is a `try`:

```python
from langgraph.errors import EmptyInputError

try:
    state = graph.invoke(None, config, durability="sync")
except EmptyInputError:
    state = graph.invoke(start_state, config, durability="sync")
```

One thing surprised us when we tried it. With `"sync"`, LangGraph saves a checkpoint of
the **input** before the first node runs. So a crash in the very first model call still
leaves a checkpoint behind, and `invoke(None, ...)` carries on rather than raising
`EmptyInputError`. You only reach the `except` for a thread that was never started.

**Pending writes.** When several nodes run in the same step (in parallel) and one fails,
the ones that finished have their results saved as **pending writes**. On resume,
LangGraph runs only the one that failed. Your graph in this module runs one node at a
time, but you'll meet pending writes again below: a resume value is one.

## A replayed model call answers differently

If a step is lost, or you start a thread again from scratch, the model is asked again. A
real model doesn't give the same answer twice. It may pick other tools, other arguments,
or other words. Even when it picks the same call, the **tool call id** is new: providers
make a fresh id, like `call_3f9a...`, for every call in every reply.

That matters for what the base agent does. Its act node uses the tool call's id as the
**idempotency key** of every refund (see the next section). That's safe while a run
carries on from its checkpoint, because the checkpointed message keeps its ids. It's
**not** safe when the run starts again from nothing: new reply, new ids, new keys, and a
second refund.

The course's fake model does the same on purpose. Its tickets in this module always give
the same calls (so checks can count them), but with **new ids** from a counter every time.
A key made from the id fails the checks, just as it would fail in production.

## At-least-once made effectively-once

Put the last three sections together. A step that was running when the process died runs
again. A durable agent runs each step **at least once**: sometimes twice. You can't make
a crash never happen, so make running twice **harmless**. A call is **idempotent** when
doing it twice has the same effect as doing it once.

The desk's ledger does its half. Every refund, reply and escalation is one row with an
**idempotency key**, and the table says `UNIQUE(idempotency_key)`. `issue_refund` with a key
it has seen before writes nothing, and gives back the first refund, marked
`"duplicate": True`:

```python
>>> call_tool(db, "issue_refund", {"order_id": "O-1002", "amount": 12.5}, idempotency_key="k1")
{'refund_id': 1, 'order_id': 'O-1002', 'amount': 12.5, 'duplicate': False}
>>> call_tool(db, "issue_refund", {"order_id": "O-1002", "amount": 12.5}, idempotency_key="k1")
{'refund_id': 1, 'order_id': 'O-1002', 'amount': 12.5, 'duplicate': True}
```

Your half is the **key**: it must be the same every time the **same** call comes round,
and different for any other call. So make it from what the call **is**, never from an id
the model made up:

- the **thread**, so the same refund on two separate tickets' runs isn't merged;
- the **ticket**;
- the **tool**;
- the **arguments**, all of them, turned into text in a fixed order
  (`json.dumps(arguments, sort_keys=True)`), so `{"amount": 12.5, "order_id": "O-1002"}`
  and `{"order_id": "O-1002", "amount": 12.5}` give the same key.

Hash them together (`hashlib.sha256(text.encode()).hexdigest()`) and you have a short key
of fixed length. Then make the key **before** the side effect, in a step of its own, so
it's **checkpointed** first: a "decide" node works out each call's key, and an "act" node
runs the calls with the keys decide saved. A crash in act runs act again, with the same
keys from the checkpoint, and the ledger turns the second refund into a duplicate. Payment
APIs work the same way: Stripe, for example, takes an `Idempotency-Key` header on every
request that moves money.

This is **effectively-once**: the step may run twice, but its effect happens once. It
only works for side effects that take a key. An email server that ignores your key sends
two emails, which is why real agents put a ledger like this in front of them.

## Checkpoints are not durable execution

A checkpointer saves a run. It doesn't **run** it. If your process dies at 3 a.m., the
checkpoint sits in its file until something notices, works out which threads stopped
half-way, and carries them on. That "something" is what **durable execution** engines
sell:

- **Temporal** runs each piece of work on workers it watches, records every step in its
  own history, and retries or moves failed work to another worker by itself. Its LangGraph
  integration (Public Preview, announced on Temporal's blog on 2026-07-16) runs a graph as
  a Temporal workflow, and a pause for a person then holds no process at all while it
  waits.
- **DBOS** is a library inside your own process, keeping its progress in Postgres: lighter
  than Temporal, with no separate server. Pydantic AI and LlamaIndex both have DBOS
  integrations.
- **Restate** is a server that sits in front of your handlers, records each step, and
  replays them after a failure.

You need one when runs are long, many, and must finish without a person restarting them.
For one agent on one machine, a checkpointer plus a **recovery step at startup** (optional
Task 7: list the threads, carry on the ones that stopped half-way) gets you most of the way,
and you'll know what the engines are doing for you.

## What to gate

Not every tool call needs a person. If every call waits, nobody will read them (see
*Expiry and the audit trail*). So write down **which** calls wait, as a **policy in
code**: a function that looks at one call and answers either "may run" or "must wait,
because...". Things worth gating:

- **Money**: refunds always, or over an amount.
- **Destructive tools**: the ones *MCP: servers and clients* marked with
  `destructiveHint`. The desk's `ANNOTATIONS` (in `tools.py`) keep the same hints as plain
  data: `read_only_hint` on the three lookups, `destructive_hint` on `issue_refund` and
  `send_reply` (an escalation only hands the ticket to a person).
- **Promises**: a reply that tells the customer they'll get money is as binding as the
  refund itself. A reply that names a sum no refund in this run paid, or talks about a
  refund the run never made, should wait.

OWASP names what happens without a gate: **Excessive Agency (LLM03 in OWASP's 2026 Top 10
for LLM Applications)**, an agent with more power than its task needs, acting on its own.

A policy in code is **blunt on purpose**. It matches words and numbers, not meaning:
"I've refunded $39.00" is fine when the run refunded $39.00, and "$20" is not. It can't
tell a limit from a promise unless you tell it, so your policy in Task 3 strips sums
after words like "under" and "up to" first. We found out the hard way: a real model
wrote "the amount is under $50, so I have issued a full refund of $39.00", and a policy
that counted every sum stopped to ask about the $50. When a rule can't be sure, it should
**err towards pausing**. A reviewer who clicks "approve" on a harmless reply costs a few
seconds. A promise nobody checked costs money. That's a rule for **writing** the policy, not
a licence to pause more than it says: your Task 3 policy pauses exactly the cases it lists
(every refund, a reply that names a sum no refund paid, a reply that talks about a refund
the run never made), and lets everything else run, so the checks can tell what it will do.

The same goes for what happens **after** the policy. A call that needed a person and has no
decision must never run: a missing decision is a reject, not an approval. Code that fails
like that is said to **fail closed**. The starter's `decision_of(item)` does it for you.

## Approve, edit or reject a tool call

In *Agent frameworks and multi-agent*, a person approved the writer's **draft**. Here, a
person approves a **tool call**: the exact tool and arguments the agent is about to run,
before they run. That's where the risk is, and a tool call is small enough to check. A
reviewer can answer three ways:

- **Approve**: run the call as it is.
- **Edit**: run it with **new arguments**, say a refund of $10.00 in place of $12.50. The
  new arguments come from a person typing into a form, so check them against the tool's
  **schema** (in `TOOLS`) before they go anywhere near the ledger: every required name
  there, no unknown names, each value of the right type. `True` is not a number, even
  though Python says `isinstance(True, int)`.
- **Reject**: don't run it, and give a **note**, in words the agent can pass on. The note
  goes back to the model **as the call's result**, a tool message like `Not done: a
  reviewer rejected this call. Their note: ...`, so the agent can tell the customer
  instead of pretending it worked.

The pause itself is LangGraph's `interrupt()`, as in *Agent frameworks and multi-agent*.
A node calls `interrupt(request)` with what the reviewer must see. The run stops, and
`invoke` gives back the state with an `"__interrupt__"` key. To go on, invoke again on the
same thread with `Command(resume=decision)`, and `interrupt()` returns the decision inside
the node:

```python
from langgraph.types import Command, interrupt

def review(state):
    ...
    decision = interrupt({"tool": "issue_refund", "arguments": {...}, "reason": "..."})
    return {"pending": [..., {**item, "decision": decision}]}

graph.invoke(Command(resume={"action": "approve"}), config, durability="sync")
```

Show the reviewer what they need to judge **this** call: the tool, the exact arguments
(not a summary), and **why** it waits, the reason your policy gave.

## The rules of interrupt

`interrupt()` works by stopping the node with a special exception, `GraphInterrupt`, and
running the node **again from its first line** when you resume. This time `interrupt()`
returns the decision instead of raising. Four rules follow from that:

1. **Nothing before `interrupt()` may have a lasting effect.** It runs twice: once before
   the pause, once on resume. A refund there is a double refund. Check first, pause,
   act in a **later** node.
2. **One interrupt per node call.** A node with two `interrupt()` calls matches the resume
   values to them by their order. Change the order, or skip one, and the values go to the
   wrong pause. The given `review` node pauses for one call at a time and loops back to
   itself for the next.
3. **No bare `except`.** `GraphInterrupt` is an `Exception`. An `except Exception:` around
   `interrupt()` catches the pause and carries on as if nothing happened.
4. **Requests and decisions must be plain JSON**: dictionaries, lists, text, numbers. They
   are saved in the checkpoint.

Two more we found by trying, on LangGraph 1.3.4:

- **A resume value is saved, and it sticks.** `Command(resume=value)` is saved as a
  pending write before the node runs. If the node then raises because the value was bad
  (an edit whose amount is `"ten"`), the bad value stays saved, and every later resume
  replays it. The thread is stuck. So **check a decision before you resume with it**. In
  Task 3, `resume()` calls `check_decision` first, and a bad decision raises `ValueError`
  without ever reaching the graph.
- **A plain decision goes to whatever pause is waiting now.** Each pause has an id
  (`Interrupt.id`), and `Command(resume={id: value})` can answer pauses by id. But
  `Command(resume=decision)`, with no id, is applied to the pause the thread is waiting on
  **now**, whichever that is: if the pause the reviewer saw was answered and the run has
  paused again since, their decision lands on the new one. And a map with an id that no
  longer waits is quietly ignored: the node doesn't run, `next` stays where it was, and
  nothing raises. LangGraph 1.3.4 can refuse unknown ids, but only through an internal
  setting ("strict resume"), not a public option. So if a decision is meant for **this**
  pause, your server compares the ids itself, and refuses the rest (Task 5).

## A pause that lasts hours

A reviewer may answer a minute later, or the next morning. In between, the world moves on.
A colleague may have refunded the order by hand, the customer may have written again, the
order may have been cancelled. The call the reviewer approved was right **when it was
asked**.

So **re-read the world before you act**. Just before a refund, the act node looks at the
ledger: if this order already has a refund under another key, someone else dealt with it.
Do nothing, and tell the model so, with a result like `Not done: order O-1002 was refunded
by someone else while this call waited for approval.` The ledger's `UNIQUE` key can't
catch this, because the other refund had another key.

A pause that lasts hours also means the paused run lives in **no process**. The agent's
process runs to the pause and exits. Later, a **different** process, a small web API,
finds the pause by reading the checkpointer (not its own memory: it has none), and resumes
the thread in its own process. The checkpoint is all they share. `saver.list(None)` gives
back every checkpoint in the file, newest first, and each one's
`config["configurable"]["thread_id"]` says whose it is, which is how the API finds the
threads to look at.

## Who may approve

An approvals API that anyone can call is a way to approve your own refunds. *Serving with
FastAPI* showed one API key for the whole app. Here each **reviewer** has a key of their
own, and a **role**:

- a **support** reviewer may decide replies;
- a **lead** may decide replies and refunds.

The API reads the key from the `Authorization: Bearer ...` header, finds the reviewer
(compare keys with `secrets.compare_digest`, as before), and answers **401** for no key or
a wrong one, and **403** for a reviewer whose role may not decide this tool.

**Four eyes.** Whoever started a run may not approve its calls: that would be one person
checking themselves. The run keeps `requested_by` in its state, the pause shows it, and
the API refuses a decision from that same person (403).

**A decision names what it decides.** A decision comes with the **interrupt id** of the
pause it answers, and the API applies it only if that is the pause the thread is waiting
on now, otherwise **409**. That stops a replayed decision (the same request sent twice)
and a decision for a pause that was already answered. The OpenAI Agents SDK's docs make
the same point about its own saved runs: `RunState.from_json()` and
`RunState.from_string()` "do not authenticate the snapshot or the person submitting it".
A saved run proves nothing about who sent the decision. So keep the paused runs on your
server, check who each reviewer is, and apply a decision only to a pause your server
stored.

## Expiry and the audit trail

**Expiry.** A refund approved three days after it was asked is approving a world that no
longer exists. Give every pause a time limit, `APPROVAL_TTL` (24 hours by default). A
decision that comes after it gets **410 Gone**, and the run is resumed with a **reject**
whose note says it expired, so the agent tells the customer a person will follow up rather
than leaving the ticket waiting for ever. The clock is a function the API calls,
`app.state.clock()`, so checks can pretend a day has passed without waiting for one.
Nothing sweeps stale pauses in the background: a pause expires when someone next tries to
decide it, because the API compares the times on each POST. A real desk would add a job
that rejects old pauses on a timer.

**The audit trail.** Every decision writes a row to the desk's `audit` table: who, when,
which pause, which action, and two **fingerprints**, a hash of the arguments the reviewer
was **shown** and of the arguments that were **executed** (the same for an approval, the
new ones for an edit, none for a reject). Write the row **before** you resume: if the
process dies during the refund, the decision is still on the record. The desk's triggers
refuse every `UPDATE` and `DELETE` on `audit`: a trail you can rewrite is no trail.

**Approval fatigue.** A reviewer who sees fifty requests an hour stops reading them and
clicks "approve". An agent that has been right a hundred times is trusted the hundred and
first, even when it was led astray by a ticket with instructions hidden in it. OWASP's Top
10 for Agentic Applications (2026 edition, announced 2025-12-09) names this **ASI09,
Human-Agent Trust Exploitation**: an agent's confident explanations talk a person into
approving what they shouldn't. The defences are the ones above: gate only what matters,
show the **exact** arguments and the agent's **reason**, and make the reviewer's answer
count.

## More you'll meet

**Time travel.** `graph.get_state_history(config)` gives back every checkpoint of a
thread, newest first, each with its `config`, `next`, `metadata["step"]` and `created_at`.
Pass an older checkpoint's config (it has a `checkpoint_id`) to `invoke(None, ...)`, and
the run **replays** from there. `update_state(config, values)` on an older checkpoint writes
a new one with some values changed, say to correct a wrong argument: a **fork**, a new
branch of the thread that the next `invoke(None, ...)` carries on. On replay, model calls and interrupts happen again, with all that the
section *A replayed model call answers differently* says. Task 6's `history.json` is a
thread's history, saved.

**Several pauses at once.** When parallel nodes each call `interrupt()`, the snapshot has
several interrupts, each with its own id, and `Command(resume={id1: decision1, id2:
decision2})` answers them in one go. A reviewer can then decide a batch. Your graph pauses
one call at a time, which is simpler to review and to audit.

**Retries per node.** `add_node("lookup", ..., retry_policy=RetryPolicy(...))` retries a
node that raised. By default it waits 0.5 s, then twice as long each time, up to 3
attempts, with random jitter, and `retry_on` says which exceptions to retry. Retry only
what may pass on a second try, a timeout or a 500 (the desk's `ToolFault`), never an
unknown order id, and never a node with side effects unless its keys make it harmless.
That's optional Task 8. `RetryPolicy` sleeps for real between attempts.

**Long-running harnesses.** Some agents work for days, over many sessions, each starting
with an empty context. Anthropic's *Effective harnesses for long-running agents*
(2025-11-26) describes what they keep between sessions: a **progress file** that says what
is done and what's next, **git commits** after each piece of work (so a bad change can be
undone), and a **clean state** at the end of every session. It's the same idea as a
checkpoint, one level up.

**The OpenAI Agents SDK's approvals.** The SDK has the same idea built in: a tool made
with `needs_approval=True` (or a function that decides per call) pauses the run, and the
result's `interruptions` list what waits. You save the paused run with
`result.to_state()` and `state.to_json()`, load it later with `RunState.from_json(...)`,
call `state.approve(...)` or `state.reject(...)` for each item, and run it again. The
course doesn't install it (it depends on OpenAI's SDK, and the course talks to models with
plain `httpx`), but the warning quoted in *Who may approve* comes from its docs.

**Why not MCP elicitation?** MCP had a way for a server to ask the user a question
mid-call, **elicitation**. The MCP specification's 2026-07-28 revision replaced it, along
with sampling, with **Multi Round-Trip Requests**: the server answers "input required",
and the client sends the request again with the answer. Tasks moved to an extension too.
The course's MCP library speaks the 2025-11-25 revision, so this track builds approvals in
its own API, and keeps MCP to what *MCP: servers and clients* taught.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting for
requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm agents-durable
   ```

   You'll see:

   ```
   Fake model server for agents-durable, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything else.

It knows the desk's tickets step by step. For each request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'T-102-step1')`: the rule is the recorded reply
it chose. It decides from the messages alone (how many there are, what they say), never
from which process sent them, so a run that carries on in a new process picks up where it
left off. Tickets T-101 to T-103 always give the same tool calls, with new ids each time
(see *A replayed model call answers differently*). To stop it, click in its terminal and
press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in another
terminal. If its first line names `agents-durable`, use that one. If it names another
module, its replies are for that module: press **Ctrl+C** in its terminal and run the
command above again. If you can't find it, run this one on another port (`--port 8101`)
and use `8101` in `LLM_BASE_URL` in `work/agents-durable/.env`.

## Your .env file

As in the LLM track, your code reads three settings from a `.env` file. Your module folder
gets its own, for the fake model. Copy the example, in the course folder:

```bash
cp work/agents-durable/.env.example work/agents-durable/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
```

Check that Git ignores it:

```bash
git check-ignore -v work/agents-durable/.env
```

```
.gitignore:21:.env	work/agents-durable/.env
```

If that prints nothing, put a line `.env` back in the `.gitignore` at the top of the
course folder. The checks fail if Git tracks a `.env` file, and if a file in
`work/agents-durable/` looks like it holds a real key. Your real model's settings stay in
the `.env` at the top of the course folder, from the LLM track (Task 6).

## The code you're given

Your starter has four files of given code, which every module of this track shares, and
three of the module's own:

- **`desk.py`**: the shop's database, one SQLite file, `work/agents-durable/desk.db`
  (Git ignores it). `open_desk(path)` creates and fills it the first time: customers,
  orders, the tickets from `data/support-tickets.jsonl`, and 20 short knowledge-base
  articles. It also holds the **ledger** (refunds, replies and escalations, each with its
  `UNIQUE` idempotency key) and the **audit** table. `ledger(db)` reads back every side
  effect, and `record(db, actor, action, detail)` adds an audit row.
- **`tools.py`**: the six tools. `get_ticket`, `search_kb` and `lookup_order` only read;
  `issue_refund`, `send_reply` and `escalate` write one ledger row each, under a key
  **you** give. `TOOLS` describes them to the model, `ANNOTATIONS` marks them read-only or
  destructive, and `LEDGER_TOOLS` lists the three that take a key.
  `call_tool(db, name, arguments, idempotency_key=None, hooks=None)` runs one call, raising
  `ToolError` when it can't be done, or `ToolFault` (a kind of `ToolError`) for a fault
  that may pass on a second try. `Hooks` are the test hooks: `CRASH_AT=<point>` kills the
  process at that point with exit code 137, and `FAIL_AT=<tool>:<n>` makes that tool's nth
  call fail.
- **`agent.py`**: the desk's agent, a LangGraph graph like the one you built in *Agent
  frameworks and multi-agent*. `connect()` reads `.env`. `build_agent(...)` builds the
  graph, and its approve node pauses before every refund (approve only). `start(ticket_id)`
  is the state a run starts from, and `outcome(state)` the answer it gave. One thing is new:
  - `message, usage = chat(client, model, messages, tools)` gives back **two** things: the
    model's message, as before, and the reply's **usage**, `{"model", "prompt_tokens",
    "completion_tokens", "total_tokens"}`. The agent node adds each usage to
    `state["usage"]`, so a run knows what it cost and how many model calls it made.
- **`team.py`**: the same desk worked by a team, as in *Agent frameworks and multi-agent*.
  This module doesn't use it; later ones do.
- **`live.py`**: what Task 6 runs on a real model.
- **`durable.py`**: **yours**. The durable agent.
- **`approvals_api.py`**: **yours**. The approvals API.

Try the base agent as it comes, with the fake model running:

```bash
uv run python work/agents-durable/agent.py T-101
```

It looks the ticket up, pauses for the refund, asks you at the keyboard, and answers. Then
look at the desk at the Python prompt:

```bash
uv run python -i work/agents-durable/durable.py
```

```python
>>> db = open_desk(DESK)
>>> [r["amount"] for r in ledger(db)["refunds"]]
[39.0]
>>> from tools import ANNOTATIONS
>>> ANNOTATIONS["issue_refund"]
{'read_only_hint': False, 'destructive_hint': True}
```

That's the refund the base agent just made. Type `exit()`, then delete the desk, so your
own runs start from a new one (`open_desk` makes it again the next time):

```bash
rm work/agents-durable/desk.db
```

## Functions

The rules from *Your first Python functions* still hold. Three things to know for this
module:

- **Keep the `def` lines as the starter has them.** The checks call, for example,
  `carry_on(graph, ticket_id, thread_id, requested_by="agent")`, `act(db, state, hooks)`
  and `needs_approval(tool, arguments, steps)`, and run your files in separate processes.
- **A node gives back a dictionary of updates**, only the keys it changed, like
  `{"pending": pending}`. It doesn't change the state it was given.
- **`return` gives a value back**; `print()` only shows it.

## Try your function

Before you ask the course to check your work, try it yourself. Make sure the fake model is
running in your second terminal, and that you've made your `.env`. Then, in your first
terminal:

```bash
uv run python work/agents-durable/durable.py T-102
uv run python work/agents-durable/durable.py T-102 --approve
```

The first runs ticket T-102 until it waits for a person; the second gives the decision.
Instead of `--approve`: `--reject "a note"`, or `--edit '{"order_id": "O-1002", "amount":
10.0}'`. `--thread NAME` picks another thread (the ticket's id is the default), and
`--as NAME` says who started the run. To crash on purpose, put `CRASH_AT=` in front:

```bash
CRASH_AT=lookup uv run python work/agents-durable/durable.py T-101
```

```
CRASH_AT=lookup:before: crashing here (exit code 137)
```

then run the same command without `CRASH_AT=` and watch it carry on. Your files are
`work/agents-durable/desk.db` and `checkpoints.db`. To start again from nothing, delete
both (`rm work/agents-durable/desk.db work/agents-durable/checkpoints.db`).

To try functions one at a time, load the file at the prompt:

```bash
uv run python -i work/agents-durable/durable.py
```

**Paste these lines every time you restart** `python -i`:

```python
client, model = connect()
saver = open_checkpointer()
graph = build_graph(open_desk(DESK), client, model, checkpointer=saver)
```

The prompt loads your file **once**, when it starts. After you edit and save, type
`exit()`, run the same command again, and paste the lines again. Don't leave test lines at
the bottom of `durable.py`: the checks load your whole file.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong, the `File`
lines above it say **where**. Many `File` lines are LangGraph's own: look for the lines in
**your** `durable.py` or `approvals_api.py`.

| Last line | What it usually means |
|---|---|
| `NotImplementedError` | Your code ran a function you haven't written yet. The lowest `File` line in your file names it. |
| `httpx.ConnectError: [Errno 111] Connection refused` | Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `AgentError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | Copy `.env.example` to `.env` in `work/agents-durable/`. |
| `AgentError: the model API answered 400: ...tool_call_id...` | After a message with tool calls, the model needs one tool message per call, each with the call's `"tool_call_id"`. Does `act` answer every call? |
| `EmptyInputError: Received no input for __start__` | `invoke(None, config)` on a thread with nothing saved. `carry_on` catches it and starts the ticket. |
| `ValueError: Nothing is waiting for a decision on thread T-102.` | You gave a decision to a thread that isn't paused: it finished, or it never started. Run the ticket first. |
| `ValueError: amount must be a number, not 'ten'.` | Your `check_decision` refused a bad edit, before it reached the graph. That's right. |
| `KeyError: 'thread_id'` (or `'pending'`, `'requested_by'`) | The run was started without `start_durable(...)`, or the graph isn't built on `DurableState`. |
| `KeyError: 'key'` | An item in `state["pending"]` has no key: `decide()` adds one to every item (`None` for a call with no side effect). |
| `GraphRecursionError: Recursion limit of ... reached` | The graph never reached `END`. After `act`, the base's `replied()` ends the run once a reply was sent: does `act` give back the steps? |
| `sqlite3.OperationalError: database is locked` | Two programs write the same SQLite file at once. Stop the other one (your API, or a `python -i`), then try again. |
| `CRASH_AT=...: crashing here (exit code 137)` | Not an error: you asked for the crash. Run it again without `CRASH_AT=`. |
| `AgentError: the model API answered 429: ...` | In Task 6: the free tier allows only so many requests a minute. Wait a minute, then run it again. |

## Your project

You'll make the desk's agent durable, in `work/agents-durable/durable.py`, and write the
approvals API in `work/agents-durable/approvals_api.py`. The starters already have:

- in `durable.py`: `DESK` and `CHECKPOINTS` (the two database files), the texts
  `REJECTED` and `CHANGED`, `DurableState` and `start_durable(...)` (the base's state, plus
  `thread_id`, `requested_by` and `pending`), `config_for(thread_id)`, `calls_of(state)`
  (the latest message's calls, as `{"call_id", "tool", "arguments"}`),
  `fingerprint(arguments)`, `MONEY` and `LIMIT` (two regular expressions for sums),
  the `review` node, `reviewed` and `decision_of`, the `think` and `look_up` nodes, `route`, and the
  command line (`show` and `main`);
- in `approvals_api.py`: `ROLES`, `TTL`, `load_reviewers`, the `lifespan` (it opens the
  desk, the checkpointer and the graph, and reads `APPROVAL_KEYS` and `APPROVAL_TTL`), the
  `Decision` model and `summary`.

You write the rest. The graph you'll end up with:

```
START -> agent --(read-only calls)------> lookup --> agent
               --(calls with effects)---> review --> decide --> act --> agent, or END
               --(no tool call)---------> END
```

**Before you start: the last required task needs a real model**, the free key or Ollama
you used in the LLM track. Task 6 says how.

**Before Task 1: a setup checklist.**

- [ ] The module is started (`uv run course start agents-durable`).
- [ ] The fake model runs in a second terminal, and its first line names
  `agents-durable` (see *Start the fake model*).
- [ ] `work/agents-durable/.env` exists, and Git ignores it (see *Your .env file*).
- [ ] `uv run python work/agents-durable/agent.py T-101` runs to its answer.
- [ ] The quiz passes (next).

**First, the quiz.** Answer the questions in `work/agents-durable/quiz.yaml`, then
check it:

```bash
uv run course check agents-durable
```

The project is only graded once the quiz passes. Wrong answers come with a link to the
section to re-read.

**How every task works.** Each piece you write is marked: `None` to replace, or a
function with `raise NotImplementedError` inside. Keep the `def` lines as they are. After
each task, **save**, **try** your code (see *Try your function*), then **check**:

```bash
uv run course check agents-durable
```

The checks don't use your fake model, your `.env` or your databases: they copy your two
files into a temporary course folder with a new desk, start their own fake model, and run
your code there, often in separate processes, crashing some on purpose. A check takes
about a minute. Each task gets a ✓ when its checks pass.

### Task 1: Survive a restart and a crash

Make the base agent durable: a checkpointer on disk, runs that carry on in a new process,
and runs that survive a crash. In `durable.py`:

1. **`DURABILITY`**: set it to the mode that saves each step before the next one starts,
   and replace the Task 1 comment above it with one of your own that says why (see
   *Durability modes*).
2. **`open_checkpointer(path=CHECKPOINTS)`**: a `SqliteSaver` on a SQLite connection to
   `path`, with `check_same_thread=False` (see *What a checkpoint keeps*).
3. **`build_graph(db, client, model, checkpointer=None, hooks=None)`**: for now, give
   back the base's graph, built with `build_agent(db, client, model,
   checkpointer=checkpointer, hooks=hooks)`. You'll build your own in Task 2.
4. **`carry_on(graph, ticket_id, thread_id, requested_by="agent")`**: carry the thread on
   with `graph.invoke(None, config, durability=DURABILITY)`. If that raises
   `EmptyInputError`, start it with `start_durable(ticket_id, thread_id, requested_by)`
   instead (see *Carrying on after a crash*). Give back what `invoke` gave back.
5. **`resume(graph, thread_id, decision)`**: invoke the graph with
   `Command(resume=decision)` on the thread's config, with `durability=DURABILITY`, and
   give back what it gave back.

Try it: run T-102 to its pause, then `--approve` it in a new process. Then try a crash:
`CRASH_AT=lookup` on T-101, and the same command again without it. In the fake model's
terminal, the rule names show that no step was asked twice.

The checks run your code in separate processes. They run T-102 to its pause, approve it
in a new process, and then run the finished thread once more: it must not start again.
They crash a run at `lookup`, after the model's first reply was saved, and check that the
restart doesn't ask the model that step again.

### Task 2: Exactly-once side effects

Build your own graph, with the key made **before** the side effect (see *At-least-once
made effectively-once*):

1. **`idempotency_key(thread_id, ticket_id, tool, arguments)`**: a sha256 hexdigest of the
   four, as JSON with `sort_keys=True`, so the same call always gets the same key.
2. **`decide(state)`**: for each item in `state["pending"]`, add a `"key"`: the
   idempotency key for a tool in `LEDGER_TOOLS`, `None` for any other. Give back
   `{"pending": [...]}`.
3. **`act(db, state, hooks)`**: for each item in `state["pending"]`, run it with
   `call_tool(db, item["tool"], item["arguments"], idempotency_key=item["key"],
   hooks=hooks)`. Just before a refund, call `hooks.crash("after_refund_key")`: that's
   where the checks (and Task 6) crash it. A `ToolError` becomes the result
   `f"Error: {err}"`, as in *Tool calling*. For each call, add a tool message
   (`{"role": "tool", "tool_call_id": item["call_id"], "content": ...}`, the content as
   text: `json.dumps` a dictionary) and a step (`{"tool", "arguments", "result"}`). Give
   back `{"messages": ..., "steps": ..., "pending": []}`.
4. **`build_graph(...)`**, your own now: `hooks = hooks or Hooks.from_env()`, then a
   `StateGraph(DurableState)` with five nodes: `"agent"` (`think(client, model, state,
   hooks)`), `"lookup"` (`look_up(db, state, hooks)`), `"review"`, `"decide"` and `"act"`
   (`act(db, state, hooks)`). The nodes that need more than the state are small lambdas,
   like `lambda state: act(db, state, hooks)`. Then the edges in the picture above: `START`
   to `"agent"`; after `"agent"`, `route` picks `"lookup"`, `"review"` or `END`; `"lookup"`
   back to `"agent"`; after `"review"`, `reviewed` picks `"review"` or `"decide"`;
   `"decide"` to `"act"`; after `"act"`, the base's `replied` picks `"agent"` or `END`.
   Compile it with the checkpointer.

The starter's `needs_approval` already pauses refunds, so the given `review` node works.
Your decide ignores the decision for now: Task 3 reads it.

The checks give `decide` two calls with different model ids and the same arguments, and
expect one key. They crash the run just before the refund (the key saved, the refund not
made) and just after it (the refund written, the step not saved), and expect one refund
each time. They run T-102 twice on one thread with the checkpoints lost in between: the
model gives new ids the second time, and the ledger must still hold one refund.

### Task 3: Approve, edit or reject a tool call

Give the reviewer all three answers (see *Approve, edit or reject a tool call*):

1. **`needs_approval(tool, arguments, steps)`**, your policy (see *What to gate*): give
   back a reason, as text, when the call must wait, and `None` when it may run.
   - A refund always waits.
   - A `send_reply` waits when its body names a sum (`MONEY.findall(...)`, after
     `LIMIT.sub("", body)` has taken out limits like "under $50") that no refund in
     `steps` paid. The refunds a run made are the steps whose tool is `issue_refund` and
     whose result is a dictionary: `step["result"]["amount"]`.
   - A `send_reply` that says "refund" also waits when the run made no refund.
   - Anything else may run.
2. **`check_edit(tool, arguments)`**: raise `ValueError` unless `arguments` is a
   dictionary that fits the tool's `parameters` schema in `TOOLS`: every `required` name,
   no name that isn't in `properties`, and each value of its `type` (`"string"` is `str`,
   `"number"` is `int` or `float`, `"integer"` is `int`, and a `bool` is never a number).
3. **`check_decision(request, decision)`**: raise `ValueError` unless `decision["action"]`
   is `"approve"`, `"edit"` (then `check_edit(request["tool"], decision["arguments"])`) or
   `"reject"` with a `"note"` that isn't empty.
4. **`resume`**: first read the pause, `graph.get_state(config_for(thread_id)).interrupts`.
   Raise `ValueError` if nothing waits, then `check_decision(waiting[0].value, decision)`,
   and only then resume (see *The rules of interrupt*: a bad resume value sticks).
5. **`decide`**: for an item whose decision is an edit, use the edit's arguments, both in
   the item and in its key. Read each item's decision with the given `decision_of(item)`:
   a call that needed no approval counts as approved, and one that needed a person but has
   no decision counts as rejected.
6. **`act`**: for a rejected item, don't run it: its result is
   `REJECTED.format(note=...)`.

Try it: `--reject "Send a new lid instead."` on T-102, and `--edit` it to $10.00. Then run
T-103: its reply promises a refund the run never made, so it waits.

The checks try your policy on eight calls, including a reply that names a limit beside the
sum it refunded. They give `check_edit` and `check_decision` bad edits and decisions, and
make sure a bad edit never reaches the graph. Then they run T-102 rejected and edited, and
T-103.

### Task 4: Decide later, from another process

Now the decision comes from a web API, in another process (see *A pause that lasts
hours*). In `durable.py`:

1. **`threads(checkpointer)`**: every thread id in the checkpointer, each once, newest
   first, from `checkpointer.list(None)`.
2. **`refunded_meanwhile(db, item)`**: `True` if `ledger(db)["refunds"]` has a refund on
   the item's `order_id` under a key that isn't the item's.
3. **`act`**: before a refund that wasn't rejected, if `refunded_meanwhile(db, item)`,
   don't run it: its result is `CHANGED.format(order_id=...)`.

In `approvals_api.py`:

4. **`waiting_on(thread_id)`**: the thread's snapshot,
   `app.state.graph.get_state(durable.config_for(thread_id))`, and its pause: `None` when
   `snapshot.interrupts` is empty, otherwise a dictionary with `"thread_id"`,
   `"interrupt_id"` (the first interrupt's `.id`), `"asked_at"` (the snapshot's
   `created_at`, which doesn't change while it waits) and everything in the interrupt's
   `.value`. Give back both: `return snapshot, pause`.
5. **`GET /approvals`**, `list_approvals()`: the pause of every thread in
   `durable.threads(app.state.checkpointer)` that has one.
6. **`POST /approvals/{thread_id}`**, `decide(thread_id, decision)`:
   - **404** if the thread has no checkpoint (its snapshot's `values` are empty);
   - **409** if nothing waits on it;
   - build the decision `{"action": ...}`, with `"arguments"` for an edit and `"note"` for
     a reject, and answer **422** if `durable.check_decision(pause, value)` raises
     `ValueError` (`raise HTTPException(status_code=422, detail=str(err))`);
   - resume with `durable.resume(app.state.graph, thread_id, value)`, and give back
     `summary(thread_id, state)`.

Try it: run T-102 to its pause with `durable.py`, then start the API, from
`work/agents-durable/` (it opens `desk.db` and `checkpoints.db` beside it):

```bash
cd work/agents-durable
APPROVAL_KEYS=lee:lead:lee-key,sam:support:sam-key uv run uvicorn approvals_api:app --port 8000 --no-access-log
```

and open `http://127.0.0.1:8000/docs`, FastAPI's page for trying an API, in your browser
(in a Codespace, the **Ports** tab gives you the address). Use **GET /approvals**, then
**POST /approvals/{thread_id}** with the interrupt id it showed. Press **Ctrl+C** in that
terminal to stop it, and `cd ../..` to go back to the course folder.

The checks run the agent to its pause in one process, and decide it through your API in
theirs (FastAPI's `TestClient`). They send a bad edit (422), the approval, the same
approval again (409), and a decision for a thread that doesn't exist (404). Then they
refund the order behind the agent's back while it waits, and approve it.

### Task 5: Only the right person, on the record

Lock the API down (see *Who may approve* and *Expiry and the audit trail*). In
`approvals_api.py`:

1. **Keys**, where the Task 5 comment is: `bearer = HTTPBearer(auto_error=False)`, and
   `require_reviewer(credentials: ...)` that gives back the reviewer (`{"name", "role"}`)
   whose key in `app.state.reviewers` matches the bearer token, compared with
   `secrets.compare_digest`, or raises **401** with the header `WWW-Authenticate: Bearer`.
   Then `Reviewer = Annotated[dict, Depends(require_reviewer)]`, as in *Serving with
   FastAPI*. Add a `reviewer: Reviewer` argument to both endpoints.
2. **In `decide`**, after the 404:
   - **409** unless the pause's `interrupt_id` is `decision.interrupt_id`;
   - **403** unless the pause's tool is in `ROLES[reviewer["role"]]`;
   - **403** if the reviewer's name is the pause's `requested_by`;
   - **expiry**: if `app.state.clock() - datetime.fromisoformat(pause["asked_at"])` is more
     than `app.state.ttl`, write an audit row (`record(app.state.db, "approvals_api",
     "expire", {...})`, with the thread and interrupt ids), resume the run with a reject
     whose note says it expired, and answer **410**;
   - put the reviewer's name in the decision, as `"by"`;
   - **the audit row**, after the 422 check and **before** you resume:
     `record(app.state.db, reviewer["name"], decision.action, {...})`, with the
     `thread_id`, `interrupt_id`, `tool`, `"shown"` (`durable.fingerprint(...)` of the
     pause's arguments), `"executed"` (the fingerprint of what will run: the pause's
     arguments for an approve, the edit's for an edit, `None` for a reject), the `note` and
     `"at"`, the clock's time.

Try it: start the API as in Task 4, and decide as `sam` (a support reviewer) first. Then
run a ticket `--as lee`, and try to approve it as `lee`.

The checks call your API with no key and a wrong one (401), decide a refund as a support
reviewer (403), approve a run as the person who started it (403), send another pause's id
(409), move the clock 25 hours on (410, an `expire` row, and the run no longer waiting),
and read the audit row of an edit.

### Task 6: Run it on a real model

The last required task: the whole thing, crash included, on a real model. Your code
doesn't change: only the settings do.

`uv run course live agents-durable` runs `work/agents-durable/live.py`, given code, on
your real model, through a small recorder on your computer. It plays ticket T-101 the way
a real desk would:

1. the agent runs in its own process until the refund waits for a person, and exits;
2. your approvals API starts with `CRASH_AT=after_refund_key`, and a scripted reviewer
   approves the refund. The API **dies** half-way, after your decide node saved the
   refund's key and before the refund was made;
3. the agent carries on in a new process, from its checkpoint, refunds **once**, and
   replies. If the reply waits for a person too, the API (started again, with no crash)
   approves it.

On the usual path that's about **5** model calls. It keeps its own desk and checkpoints in
`work/agents-durable/live/` (Git ignores them), and writes three files:

- **`live_run.json`**, written by the recorder: for each model call, the status, the
  model, the tokens used, and the first 300 characters of the reply. Never your key, or the
  prompts you sent;
- **`history.json`**: the thread's checkpoints (from `get_state_history`), the crash, and
  each model call's usage, as the thread kept it;
- **`audit.jsonl`**: the desk's audit trail, one row per line.

1. **Check your real model's settings** in the `.env` at the top of the course folder,
   next to `curriculum.toml` (not the one in `work/agents-durable/`). You made it in the
   LLM track: it holds `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` for Google Gemini,
   OpenRouter or Ollama, not `course-test-key`. If it isn't there, follow Task 4 of *Agent
   frameworks and multi-agent* to make it, and check that Git ignores it **before** your
   key goes in: `git check-ignore -v .env`.
2. **Run it**, in the course folder:

   ```bash
   uv run course live agents-durable
   ```

   You'll see the three parts as they happen, the crash included:

   ```
   The API died as planned (CRASH_AT=after_refund_key, exit code 137).
   ```

   and at the end:

   ```
   Model calls kept in the thread: 5. Refunds in the ledger: 1. Answer: Hi Ada, ...
   Wrote history.json and audit.jsonl: commit them with live_run.json.

   5 call(s) to generativelanguage.googleapis.com. Model: gemini-3.5-flash-lite. Tokens: 5057 in, 237 out.
   Saved work/agents-durable/live_run.json. Commit it: ...
   ```

   The number of model calls the thread kept matches the number the recorder saw: after
   the crash, nothing was asked twice.

   A real model doesn't answer the same way twice: yours may make more calls, or word its
   reply so your policy pauses it too. Both are fine. If it stops with a 429, wait a minute
   and run it again.
3. **Commit the three files**:

   ```bash
   git add work/agents-durable/live_run.json work/agents-durable/history.json work/agents-durable/audit.jsonl
   git commit -m "Live run of agents-durable"
   ```

The check reads what you committed. It compares `history.json` with `live_run.json`: as
many model calls in the thread as the recorder saw, the same model, the same prompt sizes,
so no step was asked twice after the crash. It reads the crash (exit code 137 at
`after_refund_key`), and the audit trail: exactly one refund, a reviewer's approval before
it, and the restart in between.

### Task 7: Recover every unfinished run at startup

*Optional.* A crashed run waits in its checkpoint until something carries it on (see
*Checkpoints are not durable execution*). Write that something:
**`recover(graph, checkpointer)`** goes through `threads(checkpointer)`, and for each:

- a snapshot with interrupts waits for a person: add it to `"paused"`;
- a snapshot with a `next` and no interrupts stopped half-way: carry it on with
  `graph.invoke(None, config_for(thread_id), durability=DURABILITY)`, and add it to
  `"resumed"`;
- a snapshot with neither is finished: leave it.

Give back `{"resumed": [...], "paused": [...]}`. Try it with
`uv run python work/agents-durable/durable.py --recover` after a `CRASH_AT=lookup` run.

The checks plant three threads, one finished, one paused and one crashed half-way, and
expect only the crashed one carried on, without asking the model again.

### Task 8: Retry without repeating

*Optional.* A lookup that times out once may work a second later (see *More you'll meet*,
retries per node):

1. **`look_up`**: catch `ToolFault` before `ToolError`, and raise it again (`except
   ToolFault: raise`), so the node fails and LangGraph can retry it. Any other `ToolError`
   still goes to the model as `"Error: ..."`.
2. **`build_graph`**: give the `"lookup"` node `retry_policy=RetryPolicy(
   initial_interval=RETRY_INTERVAL, retry_on=ToolFault)`. No retry on the act node: a
   refund is made once, by its key, not by luck.

Try it with `FAIL_AT=lookup_order:1` in front of the T-102 command: the first
`lookup_order` fails with a 500, and the run carries on as if it hadn't.

The checks read the lookup node's policy, run T-102 with its first `lookup_order` failing,
and expect two calls of the tool, no error shown to the model, and no model call asked
twice. They also check that an unknown order id still reaches the model as an error.

## What you built

A support agent that doesn't lose its place. Every step it takes is in
`checkpoints.db` before the next one starts, so a crash costs nothing but a restart:
`carry_on` picks the thread up where it stopped, and the model isn't asked again for what it
already said. Every refund is keyed by what it **is**, decided and saved before it's made, so
a step that runs twice still pays once. In front of the money stands a person, reached
through `approvals_api.py`, a process that shares nothing with the agent but a file. They can
approve, change or refuse the exact call, only if their role allows, never on their own runs,
and never after the pause has gone stale, and every decision is on a record nobody can
rewrite. In Task 6 you watched it happen on a real model: the API killed in the middle of a
refund, and the ledger still holding exactly one.

**Something to think about:** your policy pauses every refund. At ten tickets a day, the
lead reads each one. At two thousand, they approve them in their sleep, and ASI09 stops
being a name on a list. Which refunds could run without a person (under an amount? for a
customer with no refund this year? only when the reply matches a policy article?), how would
you prove that rule is safe before you switch it on, and what would you watch afterwards to
know it still is?
