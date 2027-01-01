"""Reference solution for agents-durable: the support desk's agent made durable and put behind a
person's approval, built in 8 tasks (Tasks 1-6 required, 7 and 8 optional). Task 6 runs it on a
real model: its records are live_run.json, history.json and audit.jsonl.

The learner writes two files, durable.py and approvals_api.py: the starters with their parts
filled in. `build(**parts)` and `build_api(**parts)` swap a part for other code, so a module test
can plant one mistake and keep everything else right. Each task's version of a part is here too,
as the lesson builds them up.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = "agents-durable"
STARTER = (ROOT / f"modules/{SLUG}/starter/durable.py").read_text()
API_STARTER = (ROOT / f"modules/{SLUG}/starter/approvals_api.py").read_text()
FILE = f"work/{SLUG}/durable.py"
API_FILE = f"work/{SLUG}/approvals_api.py"


def _stub(text: str, name: str) -> str:
    """A starter function, from its `def` line (and decorator) to the blank lines after it."""
    begin = text.index(f"def {name}(")
    decorated = text.rfind("\n@", 0, begin)
    if decorated != -1 and text[decorated + 1:begin].count("\n") == 1:
        begin = decorated + 1
    end = text.find("\n\n\n", begin)
    return text[begin:] if end == -1 else text[begin:end + 3]


# What the starters have in place of each part, word for word.
STUBS = {name: _stub(STARTER, name) for name in (
    "open_checkpointer", "carry_on", "resume", "idempotency_key", "decide", "refunded_meanwhile",
    "act", "needs_approval", "check_edit", "check_decision", "threads", "look_up", "build_graph",
    "recover")}
STUBS["durability"] = ("# Task 1: set DURABILITY to the mode that saves each step before the next "
                       "one starts, with a\n# comment above it that says why.\nDURABILITY = None\n")
API_STUBS = {name: _stub(API_STARTER, name) for name in ("waiting_on", "list_approvals", "decide")}
API_STUBS["auth"] = "# Task 5: bearer, require_reviewer and Reviewer go here.\n"

# ---------------------------------------------------------------------------------------------
# durable.py, Task 1

DURABILITY = '''# "sync" saves each step's checkpoint before the next step starts. "async", the default, saves
# it while the next step runs, so a crash can lose the last finished step.
DURABILITY = "sync"
'''

OPEN_CHECKPOINTER = '''def open_checkpointer(path=CHECKPOINTS):
    """A checkpointer that keeps every thread's checkpoints in one SQLite file."""
    return SqliteSaver(sqlite3.connect(path, check_same_thread=False))


'''

CARRY_ON = '''def carry_on(graph, ticket_id, thread_id, requested_by="agent"):
    """Carry on the thread from its last checkpoint, or start the ticket if it has none yet."""
    config = config_for(thread_id)
    try:
        return graph.invoke(None, config, durability=DURABILITY)
    except EmptyInputError:  # nothing saved on this thread: a fresh start
        return graph.invoke(start_durable(ticket_id, thread_id, requested_by), config,
                            durability=DURABILITY)


'''

RESUME_TASK1 = '''def resume(graph, thread_id, decision):
    """Give the paused thread a person's decision, and let it carry on."""
    return graph.invoke(Command(resume=decision), config_for(thread_id), durability=DURABILITY)


'''

BUILD_GRAPH_TASK1 = '''def build_graph(db, client, model, checkpointer=None, hooks=None):
    """The agent's graph, compiled with the checkpointer."""
    return build_agent(db, client, model, checkpointer=checkpointer, hooks=hooks)


'''

# ---------------------------------------------------------------------------------------------
# Task 2

IDEMPOTENCY_KEY = '''def idempotency_key(thread_id, ticket_id, tool, arguments):
    """The same call on the same thread always gets the same key, whatever ids the model sent."""
    text = json.dumps([thread_id, ticket_id, tool, arguments], sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


'''

DECIDE_TASK2 = '''def decide(state):
    """Fix what each call will run with (the arguments, or a reviewer's edit) and its key."""
    pending = []
    for item in state["pending"]:
        key = None
        if item["tool"] in LEDGER_TOOLS:
            key = idempotency_key(state["thread_id"], state["ticket_id"], item["tool"],
                                  item["arguments"])
        pending.append({**item, "key": key})
    return {"pending": pending}


'''

_ACT_HEAD = '''def act(db, state, hooks):
    """Run each call of the latest message with the key decide() saved, or say why it didn't
    run. The pending list is done with: empty it."""
    messages, steps = [], []
    for item in state["pending"]:
'''
_RUN = '''            if item["tool"] == "issue_refund":
                hooks.crash("after_refund_key")  # the key is saved; the refund isn't made yet
            try:
                result = call_tool(db, item["tool"], item["arguments"],
                                   idempotency_key=item["key"], hooks=hooks)
            except ToolError as err:
                result = f"Error: {err}"
'''
_ACT_TAIL = '''        content = result if isinstance(result, str) else json.dumps(result)
        messages.append({"role": "tool", "tool_call_id": item["call_id"], "content": content})
        steps.append({"tool": item["tool"], "arguments": item["arguments"], "result": result})
    return {"messages": messages, "steps": steps, "pending": []}


'''

ACT_TASK2 = (_ACT_HEAD + '''        if item["tool"] == "issue_refund":
            hooks.crash("after_refund_key")  # the key is saved; the refund isn't made yet
        try:
            result = call_tool(db, item["tool"], item["arguments"], idempotency_key=item["key"],
                               hooks=hooks)
        except ToolError as err:
            result = f"Error: {err}"
''' + _ACT_TAIL)

BUILD_GRAPH_TASK2 = '''def build_graph(db, client, model, checkpointer=None, hooks=None):
    """The durable agent's graph, compiled with the checkpointer."""
    hooks = hooks or Hooks.from_env()
    graph = StateGraph(DurableState)
    graph.add_node("agent", lambda state: think(client, model, state, hooks))
    graph.add_node("lookup", lambda state: look_up(db, state, hooks))
    graph.add_node("review", review)
    graph.add_node("decide", decide)
    graph.add_node("act", lambda state: act(db, state, hooks))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route, ["lookup", "review", END])
    graph.add_edge("lookup", "agent")
    graph.add_conditional_edges("review", reviewed, ["review", "decide"])
    graph.add_edge("decide", "act")
    graph.add_conditional_edges("act", replied, ["agent", END])
    return graph.compile(checkpointer=checkpointer)


'''

# ---------------------------------------------------------------------------------------------
# Task 3

NEEDS_APPROVAL = '''def needs_approval(tool, arguments, steps):
    """Why a person must see this call first, or None when it may run. Refunds always; a reply
    when it names a sum no refund in this run paid (limits like "under $50" aside), or talks
    about a refund when the run made none; anything else never."""
    if tool == "issue_refund":
        return "Every refund needs a person's approval."
    if tool == "send_reply":
        body = str(arguments.get("body", ""))
        refunded = [step["result"]["amount"] for step in steps
                    if step["tool"] == "issue_refund" and isinstance(step["result"], dict)]
        named = [float(amount) for amount in MONEY.findall(LIMIT.sub("", body))]
        if [amount for amount in named if amount not in refunded]:
            return "The reply names a sum that no refund in this run paid."
        if "refund" in body.lower() and not refunded:
            return "The reply talks about a refund, but this run made none."
    return None


'''

CHECK_EDIT = '''def check_edit(tool, arguments):
    """Raise ValueError unless the arguments fit the tool's schema in TOOLS."""
    schema = next(t["function"]["parameters"] for t in TOOLS if t["function"]["name"] == tool)
    if not isinstance(arguments, dict):
        raise ValueError("The new arguments must be a JSON object.")
    missing = [name for name in schema["required"] if name not in arguments]
    if missing:
        raise ValueError(f"The new arguments for {tool} lack {', '.join(missing)}.")
    kinds = {"string": str, "number": (int, float), "integer": int}
    for name, value in arguments.items():
        if name not in schema["properties"]:
            raise ValueError(f"{tool} has no argument called {name!r}.")
        kind = schema["properties"][name]["type"]
        if isinstance(value, bool) or not isinstance(value, kinds[kind]):
            raise ValueError(f"{name} must be a {kind}, not {value!r}.")


'''

CHECK_DECISION = '''def check_decision(request, decision):
    """Raise ValueError unless the decision is one a person may give this request."""
    if not isinstance(decision, dict) or decision.get("action") not in ("approve", "edit", "reject"):
        raise ValueError('A decision is {"action": "approve"}, "edit" (with "arguments") or '
                         '"reject" (with a "note").')
    if decision["action"] == "edit":
        check_edit(request["tool"], decision.get("arguments"))
    if decision["action"] == "reject" and not str(decision.get("note") or "").strip():
        raise ValueError("A rejection needs a note: the agent tells the customer why.")


'''

RESUME = '''def resume(graph, thread_id, decision):
    """Give the paused thread a person's decision, and let it carry on."""
    config = config_for(thread_id)
    waiting = graph.get_state(config).interrupts
    if not waiting:
        raise ValueError(f"Nothing is waiting for a decision on thread {thread_id}.")
    check_decision(waiting[0].value, decision)  # before resuming: a resume value is saved
    return graph.invoke(Command(resume=decision), config, durability=DURABILITY)


'''

DECIDE = '''def decide(state):
    """Fix what each call will run with (the arguments, or a reviewer's edit) and its key."""
    pending = []
    for item in state["pending"]:
        decision = decision_of(item)
        arguments = decision["arguments"] if decision["action"] == "edit" else item["arguments"]
        key = None
        if item["tool"] in LEDGER_TOOLS:
            key = idempotency_key(state["thread_id"], state["ticket_id"], item["tool"], arguments)
        pending.append({**item, "arguments": arguments, "key": key})
    return {"pending": pending}


'''

ACT_TASK3 = (_ACT_HEAD + '''        decision = decision_of(item)
        if decision["action"] == "reject":
            result = REJECTED.format(note=decision.get("note") or "(none)")
        else:
''' + _RUN + _ACT_TAIL)

# ---------------------------------------------------------------------------------------------
# Task 4

THREADS = '''def threads(checkpointer):
    """Every thread id the checkpointer holds, each once, newest first."""
    found = []
    for saved in checkpointer.list(None):
        thread_id = saved.config["configurable"]["thread_id"]
        if thread_id not in found:
            found.append(thread_id)
    return found


'''

REFUNDED_MEANWHILE = '''def refunded_meanwhile(db, item):
    """Whether someone else has refunded this call's order: a refund under another key."""
    order_id = item["arguments"].get("order_id")
    return any(refund["order_id"] == order_id and refund["idempotency_key"] != item["key"]
               for refund in ledger(db)["refunds"])


'''

ACT = (_ACT_HEAD + '''        decision = decision_of(item)
        if decision["action"] == "reject":
            result = REJECTED.format(note=decision.get("note") or "(none)")
        elif item["tool"] == "issue_refund" and refunded_meanwhile(db, item):
            result = CHANGED.format(order_id=item["arguments"].get("order_id"))
        else:
''' + _RUN + _ACT_TAIL)

WAITING_ON = '''def waiting_on(thread_id):
    """Two things, (snapshot, pause): the thread's latest checkpoint, and its pause as
    {"thread_id", "interrupt_id", "asked_at", ...the request}, or None when nothing waits."""
    snapshot = app.state.graph.get_state(durable.config_for(thread_id))
    if not snapshot.interrupts:
        return snapshot, None
    pause = snapshot.interrupts[0]
    return snapshot, {"thread_id": thread_id, "interrupt_id": pause.id,
                      "asked_at": snapshot.created_at, **pause.value}


'''

LIST_TASK4 = '''@app.get("/approvals")
def list_approvals():
    """Every call that waits for a person, read from the checkpointer."""
    found = []
    for thread_id in durable.threads(app.state.checkpointer):
        _, pause = waiting_on(thread_id)
        if pause:
            found.append(pause)
    return found


'''

DECIDE_API_TASK4 = '''@app.post("/approvals/{thread_id}")
def decide(thread_id: str, decision: Decision):
    """Apply a person's decision to the call waiting on the thread, and carry the run on."""
    snapshot, pause = waiting_on(thread_id)
    if not snapshot.values:
        raise HTTPException(status_code=404, detail=f"There's no thread called {thread_id!r}.")
    if pause is None:
        raise HTTPException(status_code=409, detail="Nothing waits for a decision on this thread.")
    value = {"action": decision.action}
    if decision.action == "edit":
        value["arguments"] = decision.arguments
    if decision.action == "reject":
        value["note"] = decision.note
    try:
        durable.check_decision(pause, value)
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err)) from None
    state = durable.resume(app.state.graph, thread_id, value)
    return summary(thread_id, state)


'''

# ---------------------------------------------------------------------------------------------
# Task 5

AUTH = '''bearer = HTTPBearer(auto_error=False)


def require_reviewer(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    """The reviewer whose key this is, {"name", "role"}; otherwise a 401."""
    given = credentials.credentials if credentials else ""
    for key, reviewer in app.state.reviewers.items():
        if secrets.compare_digest(given.encode(), key.encode()):
            return reviewer
    raise HTTPException(status_code=401, detail="Missing or invalid reviewer key.",
                        headers={"WWW-Authenticate": "Bearer"})


Reviewer = Annotated[dict, Depends(require_reviewer)]
'''

LIST = LIST_TASK4.replace("def list_approvals():", "def list_approvals(reviewer: Reviewer):")

DECIDE_API = '''@app.post("/approvals/{thread_id}")
def decide(thread_id: str, decision: Decision, reviewer: Reviewer):
    """Apply a person's decision to the call waiting on the thread, and carry the run on."""
    snapshot, pause = waiting_on(thread_id)
    if not snapshot.values:
        raise HTTPException(status_code=404, detail=f"There's no thread called {thread_id!r}.")
    if pause is None or pause["interrupt_id"] != decision.interrupt_id:
        raise HTTPException(status_code=409, detail="Nothing with that interrupt id waits on "
                            "this thread: it was decided already, or never asked.")
    if pause["tool"] not in ROLES[reviewer["role"]]:
        raise HTTPException(status_code=403, detail=f"A {reviewer['role']} may not decide "
                            f"{pause['tool']} calls.")
    if reviewer["name"] == pause.get("requested_by"):
        raise HTTPException(status_code=403, detail="You started this run: someone else must "
                            "decide its calls.")
    now = app.state.clock()
    shown = pause["arguments"]
    if now - datetime.fromisoformat(pause["asked_at"]) > app.state.ttl:
        record(app.state.db, "approvals_api", "expire", {
            "thread_id": thread_id, "interrupt_id": pause["interrupt_id"], "tool": pause["tool"],
            "shown": durable.fingerprint(shown), "executed": None, "tried_by": reviewer["name"],
            "at": now.isoformat()})
        durable.resume(app.state.graph, thread_id, {
            "action": "reject", "by": "approvals_api",
            "note": "Nobody approved it in time, so it expired. Tell the customer a person will "
                    "follow up."})
        raise HTTPException(status_code=410, detail="This approval expired: it waited longer "
                            "than APPROVAL_TTL, so it was rejected.")
    value = {"action": decision.action, "by": reviewer["name"]}
    if decision.action == "edit":
        value["arguments"] = decision.arguments
    if decision.action == "reject":
        value["note"] = decision.note
    try:
        durable.check_decision(pause, value)
    except ValueError as err:
        raise HTTPException(status_code=422, detail=str(err)) from None
    executed = {"approve": shown, "edit": decision.arguments, "reject": None}[decision.action]
    record(app.state.db, reviewer["name"], decision.action, {
        "thread_id": thread_id, "interrupt_id": pause["interrupt_id"], "tool": pause["tool"],
        "shown": durable.fingerprint(shown),
        "executed": None if executed is None else durable.fingerprint(executed),
        "note": decision.note, "at": now.isoformat()})
    state = durable.resume(app.state.graph, thread_id, value)
    return summary(thread_id, state)


'''

# ---------------------------------------------------------------------------------------------
# Optional Tasks 7 and 8

RECOVER = '''def recover(graph, checkpointer):
    """Carry on every thread that stopped half-way (a crash), and list the ones that wait for a
    person. Finished threads are left alone."""
    resumed, paused = [], []
    for thread_id in threads(checkpointer):
        snapshot = graph.get_state(config_for(thread_id))
        if snapshot.interrupts:
            paused.append(thread_id)
        elif snapshot.next:
            graph.invoke(None, config_for(thread_id), durability=DURABILITY)
            resumed.append(thread_id)
    return {"resumed": resumed, "paused": paused}


'''

LOOK_UP = '''def look_up(db, state, hooks):
    """The lookup node: run the read-only calls. A transient fault (ToolFault) is raised again,
    so the node's RetryPolicy tries it once more; any other failure goes back to the model as
    "Error: ..."."""
    hooks.crash("lookup")
    messages, steps = [], []
    for item in calls_of(state):
        try:
            result = call_tool(db, item["tool"], item["arguments"], hooks=hooks)
        except ToolFault:
            raise
        except ToolError as err:
            result = f"Error: {err}"
        content = result if isinstance(result, str) else json.dumps(result)
        messages.append({"role": "tool", "tool_call_id": item["call_id"], "content": content})
        steps.append({"tool": item["tool"], "arguments": item["arguments"], "result": result})
    hooks.crash("lookup", "after")
    return {"messages": messages, "steps": steps}


'''

BUILD_GRAPH = BUILD_GRAPH_TASK2.replace(
    '''    graph = StateGraph(DurableState)
''', '''    retry = RetryPolicy(initial_interval=RETRY_INTERVAL, retry_on=ToolFault)
    graph = StateGraph(DurableState)
''').replace(
    '''graph.add_node("lookup", lambda state: look_up(db, state, hooks))''',
    '''graph.add_node("lookup", lambda state: look_up(db, state, hooks), retry_policy=retry)''')

# ---------------------------------------------------------------------------------------------
# Each task's parts, as the lesson builds them up

TASK1 = {"durability": DURABILITY, "open_checkpointer": OPEN_CHECKPOINTER, "carry_on": CARRY_ON,
         "resume": RESUME_TASK1, "build_graph": BUILD_GRAPH_TASK1}
TASK2 = {**TASK1, "idempotency_key": IDEMPOTENCY_KEY, "decide": DECIDE_TASK2, "act": ACT_TASK2,
         "build_graph": BUILD_GRAPH_TASK2}
TASK3 = {**TASK2, "needs_approval": NEEDS_APPROVAL, "check_edit": CHECK_EDIT,
         "check_decision": CHECK_DECISION, "resume": RESUME, "decide": DECIDE, "act": ACT_TASK3}
TASK4 = {**TASK3, "threads": THREADS, "refunded_meanwhile": REFUNDED_MEANWHILE, "act": ACT}
API_TASK4 = {"waiting_on": WAITING_ON, "list_approvals": LIST_TASK4, "decide": DECIDE_API_TASK4}
API_TASK5 = {**API_TASK4, "auth": AUTH, "list_approvals": LIST, "decide": DECIDE_API}
TASK7 = {**TASK4, "recover": RECOVER}
PARTS = {**TASK7, "look_up": LOOK_UP, "build_graph": BUILD_GRAPH}  # every task, 8 included
API_PARTS = API_TASK5


def _fill(text: str, stubs: dict, parts: dict) -> str:
    for name, code in parts.items():
        assert text.count(stubs[name]) == 1, name
        text = text.replace(stubs[name], code)
    return text.rstrip("\n") + "\n"


def build(**parts: str) -> str:
    """durable.py: the starter with these parts filled in (the rest stay stubs)."""
    return _fill(STARTER, STUBS, parts)


def build_api(**parts: str) -> str:
    """approvals_api.py: the starter with these parts filled in."""
    return _fill(API_STARTER, API_STUBS, parts)


def write(learner: Path, **parts: str) -> None:
    """durable.py: the full solution, with some parts replaced."""
    (learner / FILE).write_text(build(**{**PARTS, **parts}))


def write_api(learner: Path, **parts: str) -> None:
    """approvals_api.py: the full solution, with some parts replaced."""
    (learner / API_FILE).write_text(build_api(**{**API_PARTS, **parts}))


def write_only(learner: Path, durable_parts: dict, api_parts: dict | None = None) -> None:
    """Both files with only these parts filled in: the rest stay the starters' stubs."""
    (learner / FILE).write_text(build(**durable_parts))
    (learner / API_FILE).write_text(build_api(**(api_parts or {})))


# ---------------------------------------------------------------------------------------------
# Task 6: the live run's three records, as `uv run course live` and live.py write them

LIVE = f"work/{SLUG}/live_run.json"
HISTORY = f"work/{SLUG}/history.json"
AUDIT = f"work/{SLUG}/audit.jsonl"
MODEL = "gemini-3.5-flash-lite"
PROMPTS = [692, 830, 1248, 1324]  # prompt tokens of each model call, as the provider counted them


def live_call(preview: str, prompt: int, *, status: int = 200, model: str = MODEL,
              messages: int = 2, finish: str = "tool_calls") -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": f"resp-{prompt}", "finish_reason": finish if status == 200 else None,
            "usage": {"prompt_tokens": prompt, "completion_tokens": 20,
                      "total_tokens": prompt + 20},
            "reply_preview": preview, "seconds": 1.2, "message_count": messages}


# The real run's shape (2027-01-01, Gemini): get_ticket, then two lookups in one message, the
# refund (it paused; the API died after the key was saved), then the reply (it paused too).
LIVE_CALLS = [
    live_call('get_ticket({"ticket_id":"T-101"})', PROMPTS[0]),
    live_call('lookup_order({"order_id":"O-1001"}) search_kb({"query":"damaged item refund"})',
              PROMPTS[1], messages=4),
    live_call('issue_refund({"order_id":"O-1001","amount":39})', PROMPTS[2], messages=7),
    live_call('send_reply({"ticket_id":"T-101","body":"Hi Ada, I\'ve refunded $39.00..."})',
              PROMPTS[3], messages=9),
]


# The real run's checkpoints (step, next node, model calls so far, pauses waiting): a pause for
# the refund at step 5, one for the reply at step 9, the end at step 12.
STEPS = [(-1, ["__start__"], None, 0), (0, ["agent"], 0, 0), (1, ["lookup"], 1, 0),
         (2, ["agent"], 1, 0), (3, ["lookup"], 2, 0), (4, ["agent"], 2, 0),
         (5, ["review"], 3, 1), (6, ["decide"], 3, 0), (7, ["act"], 3, 0), (8, ["agent"], 3, 0),
         (9, ["review"], 4, 1), (10, ["decide"], 4, 0), (11, ["act"], 4, 0), (12, [], 4, 0)]
ANSWER = ("Hi Ada, the order arrived within our 14-day window and the amount is under $50, so I "
          "have issued a full refund of $39.00 to your original payment method [kb-02].")


def history(calls=None, **top) -> dict:
    """history.json as live.py writes it, matching the calls."""
    calls = LIVE_CALLS if calls is None else calls
    usage = [{"model": c["model"], "prompt_tokens": c["usage"]["prompt_tokens"],
              "completion_tokens": c["usage"]["completion_tokens"],
              "total_tokens": c["usage"]["total_tokens"]} for c in calls if c["status"] == 200]
    checkpoints = [{"checkpoint_id": f"1f20595d-{n:04x}", "created_at":
                    f"2027-01-01T03:45:{50 + n // 2:02d}.{n:06d}+00:00", "step": step,
                    "source": "input" if step < 0 else "loop", "next": nxt, "calls": so_far,
                    "waiting": waiting}
                   for n, (step, nxt, so_far, waiting) in enumerate(STEPS)]
    return {"ticket_id": "T-101", "thread_id": "live-T-101",
            "crash": {"at": "after_refund_key", "exit_code": 137}, "finished": True,
            "answer": ANSWER, "usage": usage, "checkpoints": checkpoints, **top}


def _decision(n, interrupt_id, tool, at):
    return {"id": n, "at": at[:19].replace("T", " "), "actor": "live-reviewer",
            "action": "approve",
            "detail": {"thread_id": "live-T-101", "interrupt_id": interrupt_id, "tool": tool,
                       "shown": tool[0] * 64, "executed": tool[0] * 64, "note": "", "at": at}}


def audit_rows() -> list:
    """audit.jsonl as live.py writes it, in the real run's order: the refund's approval, the
    restart after the crash, the refund, the reply's approval, the reply."""
    return [
        _decision(1, "ab2f6548cb8b9efc1abf950fd58ed778", "issue_refund",
                  "2027-01-01T03:45:56.947328+00:00"),
        {"id": 2, "at": "2027-01-01 03:45:56", "actor": "live.py", "action": "restart",
         "detail": {"thread_id": "live-T-101", "crash_at": "after_refund_key", "exit_code": 137}},
        {"id": 3, "at": "2027-01-01 03:45:57", "actor": "agent", "action": "issue_refund",
         "detail": {"order_id": "O-1001", "amount": 39.0, "idempotency_key": "b" * 64}},
        _decision(4, "5c0e8f1d2a3b4c5d6e7f8091a2b3c4d5", "send_reply",
                  "2027-01-01T03:46:00.132798+00:00"),
        {"id": 5, "at": "2027-01-01 03:46:00", "actor": "agent", "action": "send_reply",
         "detail": {"ticket_id": "T-101", "body": ANSWER, "idempotency_key": "c" * 64}},
    ]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True,
                   history_record: dict | None = None, audit: list | None = None,
                   files=("live", "history", "audit")) -> None:
    """Write the three records as a live run would, and commit them."""
    record = {"slug": SLUG, "when": "2027-01-01T03:46:01+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls}
    written = []
    if "live" in files:
        (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
        written.append(LIVE)
    if "history" in files:
        (learner / HISTORY).write_text(json.dumps(history_record or history(calls), indent=2) + "\n")
        written.append(HISTORY)
    if "audit" in files:
        rows = audit_rows() if audit is None else audit
        (learner / AUDIT).write_text("".join(json.dumps(r) + "\n" for r in rows))
        written.append(AUDIT)
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", *written], cwd=learner, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_api(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-6, as the lesson leaves them: Tasks 7 and 8 aren't done."""
    write_only(learner, TASK4, API_TASK5)
    write_live_run(learner)
