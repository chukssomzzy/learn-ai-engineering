"""In LangGraph"""

import json

from _checks import (
    LOOP, NODES, STATE, TASK1, get_function, graph_shape, model, reply_text, run_local, run_with,
    solution, tasks, uses_add, reducer_of,
)

from course.testing import expect_env_not_tracked, fail

END = "__end__"


def check_state(module):
    state = getattr(module, "AgentState", None)
    if state is None:
        fail("I can't find AgentState in your graph.py. Keep `class AgentState(TypedDict):` from "
             "the starter, at the left edge, and give it its three keys.", see=STATE)
    keys = getattr(state, "__annotations__", {})
    missing = [key for key in ("messages", "steps", "calls") if key not in keys]
    if missing:
        fail(f"AgentState has no {', '.join(missing)}. It needs three keys: "
             "messages: Annotated[list, operator.add], steps: Annotated[list, operator.add] and "
             "calls: int.", see=STATE)
    for key in ("messages", "steps"):
        reducer = reducer_of(state, key)
        if "add_messages" in getattr(reducer, "__qualname__", "") + getattr(reducer, "__name__", ""):
            fail(f"AgentState's {key!r} uses add_messages. That reducer turns your message "
                 "dictionaries into LangChain objects, which the model API can't read: use "
                 f"{key}: Annotated[list, operator.add].", see=STATE)
        if not uses_add(state, key):
            fail(f"AgentState's {key!r} has no reducer, so each node's update would REPLACE the "
                 f"list instead of adding to it. Write {key}: Annotated[list, operator.add].",
                 see=STATE)
    if reducer_of(state, "calls") is not None:
        fail("AgentState's \"calls\" should be a plain int, with no reducer: the agent node "
             "gives back the new total, state[\"calls\"] + 1.", see=STATE)
    return state


def check_shape(module, client=None):
    build = get_function(module, "build_agent")
    run = run_local("build_agent(client, model)", build, client, "course-model")
    nodes, edges = graph_shape(run.value, run.what, NODES)
    if nodes != {"agent", "tools"}:
        fail(f"Your agent's graph has the nodes {sorted(nodes)}, but it should have two: "
             "\"agent\" (calls the model) and \"tools\" (runs the tools it asked for). Add them "
             "with graph.add_node(\"agent\", agent) and graph.add_node(\"tools\", run_tools).",
             see=NODES)
    if ("__start__", "agent", False) not in edges:
        fail("Your agent's graph doesn't start at the agent node: graph.add_edge(START, \"agent\").",
             see=NODES)
    # The conditional edge first: without its list of places, LangGraph can't draw where route
    # may go, and the tools -> agent edge goes missing from the drawing too.
    conditional = {(s, t) for s, t, c in edges if c}
    if not any(s == "agent" for s, _ in conditional):
        fail("After the agent node, the graph should choose: the tools node, or the end. That's a "
             "conditional edge, and it needs the list of places route can send the graph, as its "
             "third argument: graph.add_conditional_edges(\"agent\", route, [\"tools\", END]).",
             see=NODES)
    if not {("agent", "tools"), ("agent", END)} <= conditional:
        fail("After the agent node, the graph should choose: the tools node, or the end. That's a "
             "conditional edge: graph.add_conditional_edges(\"agent\", route, [\"tools\", END]).",
             see=LOOP)
    if ("tools", "agent", False) not in edges:
        fail("After the tools node, the graph should go back to the agent, so the model reads the "
             "results: graph.add_edge(\"tools\", \"agent\").", see=LOOP)


def test_env_stays_out_of_git():
    """no .env file is tracked by Git"""
    expect_env_not_tracked(see="lesson.md#your-env-file")


def test_agent_state():
    """AgentState has messages and steps that add up (operator.add), and calls"""
    check_state(solution())


def test_run_tools():
    """run_tools() runs each tool call in the last message and gives back the tool messages and steps"""
    module = solution()
    check_state(module)
    run_tools = get_function(module, "run_tools")
    calls = [{"id": "call_1", "type": "function",
              "function": {"name": "search_lessons", "arguments": json.dumps({"query": "git stash"})}},
             {"id": "call_2", "type": "function",
              "function": {"name": "read_lesson", "arguments": json.dumps({"lesson": "git-undo"})}}]
    state = {"messages": [{"role": "user", "content": "Hi"},
                          {"role": "assistant", "content": None, "tool_calls": calls}],
             "steps": [], "calls": 1}
    run = run_local("run_tools(<a state whose last message asks for two tools>)", run_tools, state)
    got = run.value
    if not isinstance(got, dict):
        fail(f"{run.what} gave back {str(got)[:150]!r}, but a node gives back a dictionary of "
             "updates: {\"messages\": [...], \"steps\": [...]}.", see=NODES)
    messages, steps = got.get("messages"), got.get("steps")
    if not isinstance(messages, list) or not isinstance(steps, list):
        fail(f"{run.what} gave back {str(got)[:200]}, but it should give back a LIST of tool "
             "messages as \"messages\" and a list of steps as \"steps\".", see=NODES)
    if any(not isinstance(m, dict) or m.get("role") != "tool" for m in messages):
        fail(f"{run.what} should give back only the NEW messages, the tool results: the reducer "
             "adds them to the ones already in the state.", see=STATE)
    if len(messages) != 2 or len(steps) != 2:
        fail(f"{run.what} gave back {len(messages)} message(s) and {len(steps)} step(s), but the "
             "last message asks for 2 tools: run every one, with a loop over "
             "state[\"messages\"][-1][\"tool_calls\"].", see=LOOP)
    if [m.get("tool_call_id") for m in messages] != ["call_1", "call_2"]:
        fail(f"{run.what} gave back tool messages that don't answer call_1 and call_2 in order. "
             "Use run_tool(call) for each call: it gives back (message, step).", see=LOOP)
    if [s.get("tool") for s in steps] != ["search_lessons", "read_lesson"]:
        fail(f"{run.what} gave back the steps {steps!r:.200}: give back the step run_tool() "
             "gives for each call.", see=LOOP)


def test_route():
    """route() goes to the tools while the model asks for them, and to END when it answers or runs out of steps"""
    module = solution()
    route = get_function(module, "route")
    asks = {"role": "assistant", "content": None,
            "tool_calls": [{"id": "c", "type": "function",
                            "function": {"name": "search_lessons", "arguments": "{}"}}]}
    answers = {"role": "assistant", "content": "Use git stash."}
    limit = module.MAX_STEPS
    cases = [(asks, 1, "tools", "the last message asks for a tool, after 1 model call"),
             (answers, 1, END, "the last message is an answer, with no tool calls"),
             ({"role": "assistant", "content": "Done.", "tool_calls": []}, 2, END,
              "the last message has an empty tool_calls list"),
             (asks, limit, END, f"the last message asks for a tool, but MAX_STEPS ({limit}) model "
                                "calls have been made")]
    for last, calls, want, when in cases:
        state = {"messages": [{"role": "user", "content": "Hi"}, last], "steps": [], "calls": calls}
        run = run_local(f"route(<state>) when {when}", route, state)
        if run.value != want:
            shown = "END" if want == END else repr(want)
            fail(f"{run.what} gave back {run.value!r}, but it should give back {shown}.",
                 see=LOOP)


def test_graph_shape():
    """build_agent() compiles a graph: an agent node, a tools node, and a conditional edge between them"""
    module = solution()
    check_state(module)
    with model() as (llm, client):
        check_shape(module, client)


def test_ask_runs_one_task():
    """ask() runs the graph on one task: it searches, then answers"""
    module = solution()
    check_state(module)
    task = tasks()["t01"]
    with model() as (llm, client):
        check_shape(module, client)
        run = run_with(llm, client, "ask(client, model, <task t01>)", get_function(module, "ask"),
                       task["task"])
    got = run.value
    if not run.requests:
        fail(f"{run.what} didn't call the model. ask() builds the graph with "
             "build_agent(client, model) and runs it with graph.invoke(start).", see=TASK1)
    first = run.bodies[0]
    sent = first.get("messages") or []
    roles = [m.get("role") for m in sent if isinstance(m, dict)]
    if roles != ["system", "user"]:
        fail(f"The first request of {run.what} sent messages with the roles {roles}, but a run "
             "starts with two: the system prompt, then the task as the user's message.", see=TASK1)
    if sent[1].get("content") != task["task"]:
        fail(f"The first request of {run.what} sent the user message {sent[1].get('content')!r:.150}, "
             "but it should be the task itself.", see=TASK1)
    if [t.get("function", {}).get("name") for t in first.get("tools") or []] != ["search_lessons", "read_lesson"]:
        fail(f"The first request of {run.what} didn't send the two tools. The agent node calls "
             "chat(client, model, state[\"messages\"], TOOLS).", see=NODES)
    if len(run.requests) != 2:
        fail(f"{run.what} made {len(run.requests)} model call(s), but this task takes 2: one that "
             "asks for search_lessons, then one that answers from its results. After the tools "
             "node, go back to the agent: graph.add_edge(\"tools\", \"agent\").", see=LOOP)
    second = [m.get("role") for m in run.bodies[1].get("messages") or [] if isinstance(m, dict)]
    if second != ["system", "user", "assistant", "tool"]:
        fail(f"The second request of {run.what} sent the roles {second}, but it should send the "
             "whole conversation: system, user, the assistant's tool call, and the tool's result. "
             "Use Annotated[list, operator.add] for \"messages\", and give back only the new "
             "messages from each node.", see=STATE)
    if not isinstance(got, dict) or not {"answer", "steps", "calls"} <= set(got):
        fail(f"{run.what} gave back {str(got)[:200]!r}, but it should give back a dictionary: "
             "{\"answer\": ..., \"steps\": ..., \"calls\": ...}.", see=TASK1)
    expected = reply_text("t01-step2")
    if got["answer"] != expected:
        fail(f"{run.what} gave back the answer {got['answer']!r:.200}, but the model answered "
             f"{expected!r:.200}. The answer is the content of the LAST message in the state.",
             see=TASK1)
    if [s.get("tool") for s in got["steps"]] != ["search_lessons"]:
        fail(f"{run.what} gave back the steps {[s.get('tool') for s in got['steps']]}, but the run "
             "made one search_lessons call: give back state[\"steps\"].", see=TASK1)
    if got["calls"] != 2:
        fail(f"{run.what} gave back \"calls\": {got['calls']!r}, but it made 2 model calls. The "
             "agent node adds 1 each time: {\"calls\": state[\"calls\"] + 1}.", see=STATE)


def test_ask_loops_and_stops():
    """the agent loops through several tools, and gives up at MAX_STEPS model calls"""
    module = solution()
    check_state(module)
    ask = get_function(module, "ask")
    task = tasks()["t09"]
    with model() as (llm, client):
        runs = [run_with(llm, client, f"ask(client, model, <task t09>), run {n}", ask, task["task"])
                for n in (1, 2, 3)]
    first, third = runs[0], runs[2]
    tools = [s.get("tool") for s in first.value["steps"]]
    if tools != ["search_lessons", "read_lesson"] or len(first.requests) != 3:
        fail(f"{first.what} made {len(first.requests)} model call(s) and ran the tools {tools}, but "
             "the model asks for search_lessons, then read_lesson, then answers: 3 calls. Keep "
             "looping between the agent and the tools until the model stops asking.", see=LOOP)
    if first.value["answer"] != reply_text("t09-step3"):
        fail(f"{first.what} gave back {first.value['answer']!r:.150}, not the model's last "
             "answer.", see=TASK1)
    limit = module.MAX_STEPS
    if len(third.requests) != limit:
        fail(f"In {third.what}, the model asks for the same search again and again. Your agent "
             f"made {len(third.requests)} model calls, but it should stop at MAX_STEPS ({limit}): "
             "route() gives back END once state[\"calls\"] reaches MAX_STEPS.", see=LOOP)
    if third.value["answer"] != module.GAVE_UP:
        fail(f"{third.what} stopped at the step limit, and gave back the answer "
             f"{third.value['answer']!r:.100}. When the last message still asks for tools, the "
             "agent gave up: give back GAVE_UP as the answer.", see=TASK1)
