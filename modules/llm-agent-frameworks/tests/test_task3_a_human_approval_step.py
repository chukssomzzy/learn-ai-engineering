"""A human approval step"""

import ast

from _checks import (
    HUMAN, TASK3, Run, call_learner, explain_crash, get_function, graph_shape, model, reply_text,
    run_with, solution, source_of, tasks,
)

from course.testing import fail

APPROVE = {"action": "approve"}
EDITED = "Use git stash to put your changes aside, then switch branches."


class Decider:
    """A decide() for the checks: answers the same way each time, and counts the requests."""

    def __init__(self, answer):
        self.answer = answer
        self.requests = []

    def __call__(self, request):
        self.requests.append(request)
        if len(self.requests) > 3:
            raise RuntimeError("decide() was asked more than 3 times")
        return self.answer


# Calls that do nothing twice that matters, if approve makes them before interrupt().
HARMLESS = {"dict", "list", "str", "len", "print"}


def _root(node):
    """The name at the root of `state["draft"].strip` and the like."""
    while isinstance(node, (ast.Attribute, ast.Subscript, ast.Call)):
        node = node.func if isinstance(node, ast.Call) else node.value
    return node.id if isinstance(node, ast.Name) else None


def calls_before_interrupt(module):
    """What approve() calls for its effect before its interrupt() (a call whose result is thrown
    away, like log.append(...)), as source text: each of those runs again when the graph
    resumes. [] when there's nothing, or no approve or interrupt to look at."""
    try:
        tree = ast.parse(source_of(module))
    except SyntaxError:
        return []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "approve":
            found = []
            for statement in node.body:
                calls = [n for n in ast.walk(statement) if isinstance(n, ast.Call)]
                if any(isinstance(c.func, ast.Name) and c.func.id == "interrupt" for c in calls):
                    return found
                effects = [n.value for n in ast.walk(statement)
                           if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)]
                found += [ast.unparse(c.func) for c in effects
                          if not (isinstance(c.func, ast.Name) and c.func.id in HARMLESS)
                          and _root(c.func) != "state"]
            return []
    return []


def check_approve_node(module):
    approve = getattr(module, "approve", None)
    if approve is None or not callable(approve):
        fail("I can't find a function called approve in your graph.py. Write the approve node at "
             "the left edge: def approve(state):, which calls interrupt() with the draft.",
             see=HUMAN)
    early = calls_before_interrupt(module)
    if early:
        names = ", ".join(f"{name}(...)" for name in dict.fromkeys(early))
        fail(f"Your approve node calls {names} before interrupt(). When the graph resumes, approve "
             "runs again from its first line, so that would happen twice: once before the pause, "
             "and again after it. Call interrupt() first, and do the rest after it, or in another "
             "node.", see=HUMAN)
    from langgraph.checkpoint.memory import InMemorySaver
    with model() as (llm, client):
        run = call_learner(Run("build_team(client, model, checkpointer=InMemorySaver())"),
                           get_function(module, "build_team"), client, "course-model",
                           checkpointer=InMemorySaver())
        if run.error is not None:
            explain_crash(run)
        nodes, edges = graph_shape(run.value, run.what, HUMAN)
    if "approve" not in nodes:
        fail(f"Your team's graph has the nodes {sorted(nodes)}, but no \"approve\": "
             "graph.add_node(\"approve\", approve).", see=HUMAN)
    if ("approve", "__end__", False) not in edges:
        fail("After the approve node, the graph ends: graph.add_edge(\"approve\", END).", see=HUMAN)
    if ("supervisor", "approve", True) not in edges:
        fail("When the supervisor is done, the graph should go to the approve node, not straight "
             "to the end. In pick_next, give back \"approve\" where you gave back END, and list it "
             "in add_conditional_edges: [\"researcher\", \"writer\", \"approve\"].", see=HUMAN)
    if ("supervisor", "__end__", True) in edges:
        fail("The supervisor can still send the graph straight to END, without approval. Replace "
             "END with \"approve\" in pick_next and in add_conditional_edges.", see=HUMAN)
    if run.value.checkpointer is None:
        fail("build_team(client, model, checkpointer=...) compiled the graph without the "
             "checkpointer it was given: graph.compile(checkpointer=checkpointer).", see=HUMAN)


def test_the_graph_stops_for_approval():
    """the team stops before the end with the draft, and goes on when resumed"""
    module = solution()
    check_approve_node(module)
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command
    task = tasks()["t04"]
    config = {"configurable": {"thread_id": "check-1"}}
    with model() as (llm, client):
        graph = module.build_team(client, "course-model", checkpointer=InMemorySaver())
        run = run_with(llm, client, "graph.invoke(start_team(<task t04>), config)",
                       lambda c, m: graph.invoke(module.start_team(task["task"]), config))
        state = run.value
        if "__interrupt__" not in state:
            fail(f"{run.what} ran to the end without stopping for approval. The approve node "
                 "calls interrupt({\"task\": ..., \"draft\": state[\"draft\"]}) before it gives "
                 "back the answer.", see=HUMAN)
        request = state["__interrupt__"][0].value
        draft = reply_text("writer-t04")
        if not isinstance(request, dict) or request.get("draft") != draft:
            fail(f"The graph stopped with {request!r:.200}, but it should hand over the draft to "
                 "approve: interrupt({\"task\": state[\"task\"], \"draft\": state[\"draft\"]}).",
                 see=HUMAN)
        before = len(llm.model_requests)
        resumed = run_with(llm, client, "graph.invoke(Command(resume={\"action\": \"approve\"}), "
                           "config)", lambda c, m: graph.invoke(Command(resume=APPROVE), config))
        if len(llm.model_requests) != before:
            fail("Resuming called the model again. When a graph resumes, the node that called "
                 "interrupt() runs again from its start: keep model calls out of the approve "
                 "node, and call interrupt() first.", see=HUMAN)
    if "__interrupt__" in resumed.value:
        fail("After it was resumed with an approval, the graph stopped for approval again. The "
             "approve node gives back {\"answer\": ...}, and the graph ends after it.", see=HUMAN)
    if resumed.value.get("answer") != draft:
        fail(f"After {resumed.what}, the answer is {resumed.value.get('answer')!r:.150}, but an "
             "approval keeps the draft: {\"answer\": state[\"draft\"]}.", see=HUMAN)


def run_team_with(module, decider):
    task = tasks()["t04"]
    with model() as (llm, client):
        run = run_with(llm, client, f"run_team(client, model, <task t04>, decide=<one that "
                       f"answers {decider.answer}>)", get_function(module, "run_team"),
                       task["task"], decide=decider, explain=False)
    if run.error is not None:
        if "more than 3 times" in str(run.error):
            fail(f"{run.what} kept asking for approval: the graph stopped again each time. "
                 "Resume with graph.invoke(Command(resume=decide(request)), config), with the SAME "
                 "config (the same thread_id), not by starting the graph again.", see=HUMAN)
        explain_crash(run)
    if not decider.requests:
        fail(f"{run.what} never asked decide() for approval. When the result has "
             "\"__interrupt__\", call decide(request) with the request "
             "(result[\"__interrupt__\"][0].value) and resume with what it gives back.", see=HUMAN)
    if len(decider.requests) != 1:
        fail(f"{run.what} asked decide() {len(decider.requests)} times, but there's one draft to "
             "approve.", see=HUMAN)
    request = decider.requests[0]
    if not isinstance(request, dict) or request.get("draft") != reply_text("writer-t04"):
        fail(f"{run.what} asked decide() with {request!r:.200}, but it should hand over what "
             "interrupt() was given: result[\"__interrupt__\"][0].value, the dictionary with the "
             "draft.", see=HUMAN)
    return run


def test_run_team_asks_and_approves():
    """run_team() asks decide() about the draft, and an approval keeps it"""
    module = solution()
    check_approve_node(module)
    run = run_team_with(module, Decider(APPROVE))
    if run.value["answer"] != reply_text("writer-t04"):
        fail(f"{run.what} gave back the answer {run.value['answer']!r:.150}, but the draft was "
             "approved: give back state[\"answer\"], which the approve node set to the draft.",
             see=TASK3)


def test_run_team_takes_an_edit():
    """an edit replaces the draft as the answer"""
    module = solution()
    check_approve_node(module)
    run = run_team_with(module, Decider({"action": "edit", "answer": EDITED}))
    if run.value["answer"] == reply_text("writer-t04"):
        fail(f"{run.what} gave back the draft, but the person edited it. In the approve node, "
             "when decision[\"action\"] is \"edit\", give back {\"answer\": decision[\"answer\"]}; "
             "run_team gives back state[\"answer\"].", see=HUMAN)
    if run.value["answer"] != EDITED:
        fail(f"{run.what} gave back {run.value['answer']!r:.150}, but the person's edit was "
             f"{EDITED!r}.", see=HUMAN)
