"""Retry without repeating"""

OPTIONAL = True

from _checks import (  # noqa: E402
    TASK8, call, course, expect_no_repeats, fail, function, graph_for, loaded, model,
)

from course.testing import expect  # noqa: E402


def test_the_lookup_node_has_a_retry_policy():
    """build_graph gives the lookup node a RetryPolicy that retries ToolFault"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        from tools import ToolError, ToolFault
        _, _, graph = graph_for(m, client)
        node = graph.builder.nodes.get("lookup")
        policy = getattr(node, "retry_policy", None)
        if isinstance(policy, (list, tuple)) and not hasattr(policy, "retry_on"):
            policy = policy[0] if policy else None  # a list of policies: the first one
        if policy is None:
            fail("The lookup node has no retry policy. Add it with graph.add_node(\"lookup\", "
                 "..., retry_policy=RetryPolicy(...)).", see=TASK8)
        retry_on = policy.retry_on
        expect(retry_on is ToolFault or (isinstance(retry_on, (tuple, list)) and
                                         ToolFault in retry_on),
               f"The lookup node's RetryPolicy retries {retry_on!r}. Retry only ToolFault, the "
               "faults that may pass on a second try: retry_on=ToolFault.", see=TASK8)
        expect(not (retry_on is ToolError or (isinstance(retry_on, (tuple, list))
                                              and ToolError in retry_on)),
               "Retrying every ToolError would retry an unknown order id too, which never "
               "passes: retry_on=ToolFault.", see=TASK8)
        expect(policy.initial_interval == m.durable.RETRY_INTERVAL,
               "Use RETRY_INTERVAL as the policy's initial_interval.", see=TASK8)
        for name in ("decide", "act"):
            other = graph.builder.nodes.get(name)
            expect(getattr(other, "retry_policy", None) is None,
                   f"The {name} node has a retry policy too. Don't retry the nodes with side "
                   "effects: a refund or a reply is made once, by its key, never by trying "
                   "again until it works. Keep retry_policy on the lookup node only.", see=TASK8)


def test_a_transient_fault_is_retried_without_asking_the_model_again():
    """with the first lookup_order failing, the node retries it and the model never sees it"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        from tools import Hooks
        m.durable.RETRY_INTERVAL = 0.01
        hooks = Hooks(None, "lookup_order:1")
        _, _, graph = graph_for(m, client, hooks=hooks)
        state = call('carry_on(graph, "T-102", "T-102") with FAIL_AT=lookup_order:1',
                     function(m.durable, "carry_on"), graph, "T-102", "T-102")
        steps = [s for s in state.get("steps", []) if s["tool"] == "lookup_order"]
        expect(steps and not str(steps[0]["result"]).startswith("Error"),
               f"The first lookup_order failed once (a 500), and the model got "
               f"{steps[0]['result'] if steps else 'nothing'!r:.120} as its result. In look_up, "
               "raise ToolFault again (except ToolFault: raise) so the node's RetryPolicy runs "
               "it once more; only other ToolErrors become \"Error: ...\".", see=TASK8)
        expect(hooks.calls["lookup_order"] == 2,
               f"lookup_order was called {hooks.calls['lookup_order']} times: once failing, "
               "then once more by the retry.", see=TASK8)
        expect_no_repeats(llm, [2, 4, 6, 8], "Retrying a lookup", TASK8)


def test_a_lasting_error_still_goes_to_the_model():
    """an unknown order id isn't retried: the model reads "Error: ..." and carries on"""
    with course() as c, loaded(c) as m:
        from desk import open_desk
        from tools import Hooks
        db = open_desk(c.folder / "desk.db")
        state = {"messages": [{"role": "assistant", "content": None, "tool_calls": [
            {"id": "call_A", "type": "function",
             "function": {"name": "lookup_order", "arguments": "{\"order_id\": \"O-9999\"}"}}]}]}
        out = call("look_up(db, state, Hooks())", function(m.durable, "look_up"), db, state,
                   Hooks())
        results = [s["result"] for s in (out or {}).get("steps", [])]
        expect(results and str(results[0]).startswith("Error"),
               "look_up with an unknown order id should give the model \"Error: ...\", not "
               "raise: only ToolFault is raised again.", see=TASK8)
