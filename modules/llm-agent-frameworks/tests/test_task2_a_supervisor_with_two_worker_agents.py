"""A supervisor with two worker agents"""

from _checks import (
    HUMAN, NODES, ROUTING, SUPERVISOR, TASK2, get_function, graph_shape, last_user, model,
    reply_text, run_local, run_with, solution, system_of, tasks,
)

from course.testing import fail

END = "__end__"
NAMES = ["researcher", "writer", "done"]


def check_schema(module):
    schema = getattr(module, "ROUTE", None)
    if schema is None:
        fail("ROUTE is still None. Task 2 asks you to replace None with the JSON schema of the "
             "supervisor's decision.", see=ROUTING)
    if not isinstance(schema, dict) or schema.get("type") != "object":
        fail(f"ROUTE should be a JSON schema for an object, a dictionary that starts "
             f"{{\"type\": \"object\", ...}}, but it's {schema!r:.150}.", see=ROUTING)
    props = schema.get("properties") or {}
    if set(props) != {"next", "reason"}:
        fail(f"ROUTE's \"properties\" are {sorted(props)}, but the decision has two: \"next\" "
             "(who works next) and \"reason\" (why, in a sentence).", see=ROUTING)
    if props["next"].get("enum") is None or sorted(props["next"].get("enum")) != sorted(NAMES):
        fail(f"ROUTE's \"next\" should list the only three choices, \"enum\": {NAMES}, so the "
             "model can't make up another (where strict mode is enforced). It's "
             f"{props['next']!r:.150}.", see=ROUTING)
    if props["next"].get("type") != "string" or props["reason"].get("type") != "string":
        fail("ROUTE's \"next\" and \"reason\" are both text: {\"type\": \"string\", ...}.",
             see=ROUTING)
    if sorted(schema.get("required") or []) != ["next", "reason"]:
        fail("A strict schema lists every property in \"required\": "
             "\"required\": [\"next\", \"reason\"].", see=ROUTING)
    if schema.get("additionalProperties") is not False:
        fail("A strict schema says no other keys are allowed: \"additionalProperties\": False.",
             see=ROUTING)


def team_shape(module, client):
    build = get_function(module, "build_team")
    run = run_local("build_team(client, model)", build, client, "course-model")
    nodes, edges = graph_shape(run.value, run.what, NODES)
    missing = {"supervisor", "researcher", "writer"} - nodes
    if missing:
        fail(f"Your team's graph has the nodes {sorted(nodes)}, without {', '.join(sorted(missing))}. "
             "It needs three: \"supervisor\", \"researcher\" and \"writer\".", see=SUPERVISOR)
    if ("__start__", "supervisor", False) not in edges:
        fail("The team should start with the supervisor: graph.add_edge(START, \"supervisor\").",
             see=SUPERVISOR)
    # The conditional edge first: without its list of places, the workers' edges back to the
    # supervisor go missing from the drawing too.
    conditional = {t for s, t, c in edges if c and s == "supervisor"}
    if not conditional:
        fail("After the supervisor, a conditional edge picks the next node, and it needs the list "
             "of places pick_next can send the graph, as its third argument: "
             "graph.add_conditional_edges(\"supervisor\", pick_next, [\"researcher\", \"writer\", "
             "END]).", see=SUPERVISOR)
    if not {"researcher", "writer"} <= conditional:
        fail("After the supervisor, a conditional edge picks the next node: "
             "graph.add_conditional_edges(\"supervisor\", pick_next, [\"researcher\", \"writer\", "
             "END]).", see=SUPERVISOR)
    for worker in ("researcher", "writer"):
        if (worker, "supervisor", False) not in edges:
            fail(f"After the {worker}, the work goes back to the supervisor, who decides what's "
                 f"next: graph.add_edge(\"{worker}\", \"supervisor\").", see=SUPERVISOR)


def test_route_schema():
    """ROUTE is a strict JSON schema: next is researcher, writer or done, with a reason"""
    check_schema(solution())


def test_pick_next():
    """pick_next() follows the supervisor, but never ends without a draft, and stops after MAX_ROUNDS"""
    module = solution()
    pick = get_function(module, "pick_next")
    rounds = module.MAX_ROUNDS

    def state(next, draft="", decisions=1):
        return {**module.start_team("Hi"), "next": next, "draft": draft,
                "decisions": [{"next": next, "reason": "."}] * decisions}

    ends = (END, "approve")
    for case, want, when in [
        (state("researcher"), "researcher", "the supervisor chose the researcher"),
        (state("writer"), "writer", "the supervisor chose the writer"),
        (state("done", "Use git stash."), ends, "the supervisor said done, and there's a draft"),
        (state("done"), "writer", "the supervisor said done, but there's no draft yet"),
        (state("editor"), "writer", "the supervisor said 'editor', a name that isn't a worker, "
                                    "and there's no draft yet"),
        (state("editor", "Use git stash."), ends, "the supervisor said 'editor', a name that "
                                                   "isn't a worker, and there's a draft"),
        (state("researcher", "Use git stash.", rounds), ends,
         f"the supervisor has made MAX_ROUNDS ({rounds}) decisions, and there's a draft"),
        (state("researcher", "", rounds), "writer",
         f"the supervisor has made MAX_ROUNDS ({rounds}) decisions, and there's no draft"),
    ]:
        run = run_local(f"pick_next(<state>) when {when}", pick, case)
        ok = run.value in want if isinstance(want, tuple) else run.value == want
        if not ok:
            shown = "END (or \"approve\", after Task 3)" if isinstance(want, tuple) else repr(want)
            follow = (" Follow the supervisor only when it names a worker, \"researcher\" or "
                      "\"writer\": treat anything else as done." if "editor" in when else "")
            fail(f"{run.what} gave back {run.value!r}, but it should give back {shown}.{follow}",
                 see=SUPERVISOR)


def test_team_graph_shape():
    """build_team() compiles a graph: the supervisor routes to the researcher or the writer, and they report back"""
    module = solution()
    check_schema(module)
    with model() as (llm, client):
        team_shape(module, client)


def run_graph(module, task_id):
    """Run the learner's compiled team graph on a task, approving the draft if it asks (after
    Task 3). Gives back (run, final state)."""
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command
    task = tasks()[task_id]
    config = {"configurable": {"thread_id": f"check-{task_id}"}}
    resumed = []  # model calls made while resuming after the approval step

    def invoke(client, model_name):
        graph = module.build_team(client, model_name, checkpointer=InMemorySaver())
        state = graph.invoke(module.start_team(task["task"]), config)
        if "__interrupt__" in state:  # Task 3's approval step: approve it
            before = len(llm.model_requests)
            state = graph.invoke(Command(resume={"action": "approve"}), config)
            resumed.append(len(llm.model_requests) - before)
        return state

    with model() as (llm, client):
        team_shape(module, client)
        run = run_with(llm, client, f"build_team(client, model).invoke(start_team(<task {task_id}>))",
                       invoke)
    if sum(resumed):
        fail(f"Resuming the team after its approval step made {sum(resumed)} more model call(s). "
             "When a graph resumes, the node that called interrupt() runs again from its first "
             "line: your approve node (Task 3) must not call the model before interrupt(). Call "
             "interrupt() first, and keep model calls in other nodes.", see=HUMAN)
    return run, run.value


def test_team_works_on_a_task():
    """the team runs a task: the supervisor routes with structured output, the researcher searches, the writer drafts"""
    module = solution()
    check_schema(module)
    run, state = run_graph(module, "t10")
    if not run.requests:
        fail(f"{run.what} didn't call the model. The supervisor node asks the model who works "
             "next.", see=SUPERVISOR)
    first = run.bodies[0]
    if system_of(first) != module.SUPERVISOR_SYSTEM:
        fail(f"The first request of {run.what} didn't come from the supervisor (its system "
             f"prompt starts {system_of(first)[:60]!r}). The team starts with the supervisor, "
             "whose system prompt is SUPERVISOR_SYSTEM.", see=SUPERVISOR)
    supervisor = [b for b in run.bodies if system_of(b) == module.SUPERVISOR_SYSTEM]
    for body in supervisor:
        rf = body.get("response_format") or {}
        if rf.get("type") != "json_schema" or (rf.get("json_schema") or {}).get("schema") != module.ROUTE:
            fail("The supervisor asked the model without your ROUTE schema. Ask with "
                 "chat_json(client, model, messages, \"route\", ROUTE): it sends the schema as "
                 "response_format, so the decision comes back as JSON.", see=ROUTING)
        if body.get("tools"):
            fail("The supervisor's request sent tools. The supervisor only decides who works "
                 "next: send it no tools.", see=SUPERVISOR)
        if "Notes from the researcher:" not in last_user(body):
            fail("The supervisor's user message should be briefing(state): the task and the work "
                 "so far, so it can decide.", see=SUPERVISOR)
    researcher = [b for b in run.bodies if b.get("tools")]
    if not researcher:
        fail(f"In {run.what}, the researcher never searched: no request sent the tools. The "
             "researcher node runs your agent from Task 1: ask(client, model, state[\"task\"], "
             "system=RESEARCHER_SYSTEM).", see=SUPERVISOR)
    if system_of(researcher[0]) != module.RESEARCHER_SYSTEM:
        fail("The researcher ran your agent with another system prompt. Pass "
             "system=RESEARCHER_SYSTEM to ask().", see=SUPERVISOR)
    notes = state.get("notes")
    if not notes:
        fail(f"After {run.what}, the researcher ran, but the notes are still empty, so the "
             "supervisor kept sending it back. Each node must give back every key it changes: "
             "the researcher's update must include {\"notes\": [result[\"answer\"]]}.",
             see=TASK2)
    if notes != [reply_text("t10-step3")]:
        fail(f"After {run.what}, the notes are {notes!r:.200}, but the researcher wrote one note, "
             "its answer: {\"notes\": [result[\"answer\"]]}.", see=SUPERVISOR)
    writer = [b for b in run.bodies if system_of(b) == module.WRITER_SYSTEM]
    if not writer:
        fail(f"In {run.what}, the writer never wrote: no request had WRITER_SYSTEM as its system "
             "prompt.", see=SUPERVISOR)
    if writer[0].get("tools") or writer[0].get("response_format"):
        fail("The writer's request should send only messages: no tools, no schema. Use "
             "chat(client, model, messages).", see=SUPERVISOR)
    if reply_text("t10-step3") not in last_user(writer[0]):
        fail("The writer's user message doesn't hold the researcher's notes. Send it "
             "briefing(state), which lists them.", see=SUPERVISOR)
    order = [d.get("next") if isinstance(d, dict) else d for d in state.get("decisions", [])]
    if order != NAMES:
        fail(f"The supervisor's decisions were {order}, but the model decided researcher, then "
             "writer, then done. The supervisor node adds each decision: "
             "{\"decisions\": [decision], ...}.", see=SUPERVISOR)
    expected = reply_text("writer-t10")
    if state.get("draft") != expected:
        fail(f"After {run.what}, the draft is {state.get('draft')!r:.200}, but the writer wrote "
             f"{expected!r:.200}. The writer node gives back {{\"draft\": ...}}, the content of "
             "the model's message.", see=SUPERVISOR)
    tools = [s.get("tool") for s in state.get("steps", [])]
    if tools != ["search_lessons", "search_lessons"]:
        fail(f"After {run.what}, the steps are {tools}, but the researcher made two searches: "
             "the researcher node adds its run's steps, {\"steps\": result[\"steps\"]}.",
             see=SUPERVISOR)
    if state.get("calls") != len(run.requests):
        fail(f"After {run.what}, \"calls\" is {state.get('calls')!r}, but the team made "
             f"{len(run.requests)} model calls: the supervisor and the writer add 1 each, and the "
             "researcher adds its run's calls.", see=SUPERVISOR)


def test_run_team():
    """run_team() runs the team on a task and gives back its answer, notes, steps, decisions and calls"""
    module = solution()
    check_schema(module)
    run_team = get_function(module, "run_team")
    task = tasks()["t01"]
    with model() as (llm, client):
        run = run_with(llm, client, "run_team(client, model, <task t01>)", run_team, task["task"],
                       decide=module.auto_approve)
    got = run.value
    if not run.requests:
        fail(f"{run.what} didn't call the model. Build the team with build_team(client, model) "
             "and run it with graph.invoke(start_team(task)).", see=TASK2)
    if not isinstance(got, dict) or not {"answer", "notes", "steps", "decisions", "calls"} <= set(got):
        fail(f"{run.what} gave back {str(got)[:200]!r}, but it should give back a dictionary with "
             "\"answer\", \"notes\", \"steps\", \"decisions\" and \"calls\".", see=TASK2)
    expected = reply_text("writer-t01")
    if got["answer"] != expected:
        fail(f"{run.what} gave back the answer {got['answer']!r:.200}, but the writer wrote "
             f"{expected!r:.200}: give back its draft as the answer (after Task 3, "
             "state[\"answer\"], which the approve node sets: the graph must go through it).",
             see=TASK2)
    if got["notes"] != [reply_text("t01-step2")] or got["calls"] != len(run.requests):
        fail(f"{run.what} gave back the notes {got['notes']!r:.150} and {got['calls']!r} calls, "
             f"but the researcher wrote one note and the team made {len(run.requests)} calls: give "
             "back the final state's \"notes\" and \"calls\".", see=TASK2)
