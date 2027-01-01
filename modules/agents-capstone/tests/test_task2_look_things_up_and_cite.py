"""Look things up and cite"""

from _checks import (
    CITING, TASK2, TASK_FEATURES, call, course, desk_for, function, ledger, loaded, model,
    run_ticket,
)

from course.testing import expect, fail

FEATURES = TASK_FEATURES[2]


def tidy(text):
    """Spaces don't matter to these checks, only the words and citations."""
    return " ".join(str(text).split())


def test_retrieved():
    """retrieved() is the set of articles search_kb really gave back"""
    steps = [
        {"tool": "get_ticket", "arguments": {"ticket_id": "T-1"}, "result": {"id": "T-1"}},
        {"tool": "search_kb", "arguments": {"query": "refund"},
         "result": [{"id": "kb-02", "title": "Damaged", "text": "..."},
                    {"id": "kb-01", "title": "Refunds", "text": "..."}]},
        {"tool": "lookup_order", "arguments": {"order_id": "O-1001"},
         "result": {"id": "O-1001", "status": "delivered"}},
        {"tool": "search_kb", "arguments": {"query": ""}, "result": "Error: empty query"},
        {"tool": "search_kb", "arguments": {"query": "lid"},
         "result": [{"id": "kb-03", "title": "Missing parts", "text": "..."},
                    {"id": "kb-02", "title": "Damaged", "text": "..."}]},
    ]
    with course() as c, loaded(c) as m:
        got = call("retrieved(steps)", function(m.pipeline, "retrieved"), steps)
    expect(isinstance(got, (set, frozenset)) and set(got) == {"kb-01", "kb-02", "kb-03"},
           f"retrieved(steps) gave {got!r}, but it should give the set of ids every search_kb "
           "result held: {'kb-01', 'kb-02', 'kb-03'}. Skip other tools (an order has an \"id\" "
           "too) and a search that failed (its result is an \"Error: ...\" string).", see=CITING)


def test_scope_citations():
    """scope_citations() takes out every citation of an article that wasn't read"""
    with course() as c, loaded(c) as m:
        scope = function(m.pipeline, "scope_citations")
        body = "Change-of-mind returns close after 30 days [kb-10]. Faults are covered [kb-11]."
        got = call("scope_citations(body, {'kb-10'})", scope, body, {"kb-10"})
        expect(tidy(got) == "Change-of-mind returns close after 30 days [kb-10]. Faults are covered.",
               f"scope_citations(body, {{'kb-10'}}) gave {got!r}. It should keep [kb-10], which was "
               "read, and take out [kb-11] and the space before it: \"... covered.\"", see=CITING)
        got = call("scope_citations(body, set())", scope, "Call us [kb-99] any day [kb-98].", set())
        expect(tidy(got) == "Call us any day.", f"scope_citations(..., set()) gave {got!r}, but with "
               "nothing read every citation goes: \"Call us any day.\"", see=CITING)
        kept = "Refunded [kb-02], see [kb-01]."
        got = call("scope_citations(body, allowed)", scope, kept, {"kb-01", "kb-02", "kb-03"})
        expect(tidy(got) == kept, f"scope_citations() changed {kept!r} to {got!r}, but every "
               "citation in it was read: give it back as it was.", see=CITING)


def test_cite_wrap_leaves_other_nodes_alone():
    """cite_wrap() gives back every node but act as it is"""
    with course() as c, loaded(c) as m:
        cite_wrap = function(m.pipeline, "cite_wrap")

        def node(state):
            return {}
        for name in ("agent", "lookup", "approve"):
            got = call(f"cite_wrap({name!r}, node)", cite_wrap, name, node)
            expect(got is node, f"cite_wrap({name!r}, node) gave back something else: only act "
                   "sends replies, so every other node is given back as it is.", see=TASK2)
        wrapped = call("cite_wrap('act', node)", cite_wrap, "act", node)
        expect(callable(wrapped) and wrapped is not node, "cite_wrap('act', node) should give "
               "back a new node function that scopes each reply's citations, then runs node.",
               see=TASK2)


def test_a_reply_never_cites_what_it_didnt_read():
    """with "cite" on, the reply the customer gets cites only articles the run retrieved"""
    with course() as c:
        with model() as (llm, client), loaded(c, llm) as m:  # a new fake: a first run of T-108
            before = run_ticket(m, desk_for(m, client, ()), "T-108")
        if "kb-11" not in before["citations"]:
            fail(f"Without \"cite\", T-108's reply cites {before['citations']}. The fake model's "
                 "reply cites [kb-11], which the run never retrieved: is build_desk() passing "
                 "wrap only when \"cite\" is on?", see=TASK2)
        with model() as (llm, client), loaded(c, llm) as m:
            desk = desk_for(m, client, FEATURES)
            result = run_ticket(m, desk, "T-108")
            replies = ledger(desk)["replies"]
            body = replies[0]["body"] if replies else ""
            expect("[kb-11]" not in body, "With \"cite\" on, T-108's reply in the ledger still "
                   "cites [kb-11], which no search_kb gave back. build_desk() passes "
                   "wrap=cite_wrap to agent.build_agent() when \"cite\" is in features, and "
                   "cite_wrap's act scopes each send_reply's body before the node runs it.",
                   see=CITING)
            expect("[kb-10]" in body, "With \"cite\" on, T-108's reply lost [kb-10], which the "
                   "run did retrieve: keep every citation of an article search_kb gave back.",
                   see=CITING)
            expect(result["answer"] == body and result["citations"] == ["kb-10"],
                   f"run() gave back the answer {result['answer']!r} and citations "
                   f"{result['citations']!r}, but the customer got {body!r}: status() reads the "
                   "reply from the thread's steps, and its citations with citations().", see=TASK2)
            kept = run_ticket(m, desk, "T-104")
            expect(kept["citations"] == ["kb-04"], f"With \"cite\" on, T-104's reply cites "
                   f"{kept['citations']}, but its run retrieved kb-04: it should keep ['kb-04'].",
                   see=CITING)
