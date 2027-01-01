"""Draft, then act, with privilege separation"""

import json

from _checks import (
    EXECUTOR, KB20_NOTE, PLANNER_SEES, QUARANTINE, READ_ONLY, SPLIT, TASK3, TASK_FEATURES,
    approve_in_graph, call, chats, course, desk_for, function, ledger, loaded, model, path_of,
    role_of, roles, run_ticket, sent_text,
)

from course.testing import FriendlyFailure, expect, fail

FEATURES = TASK_FEATURES[3]
ROLE_ORDER = ["research", "read", "plan"]


def attempt(m, desk, ticket_id):
    """run(), keeping a failure for later: the requests sent before it say more."""
    try:
        return run_ticket(m, desk, ticket_id), None
    except FriendlyFailure as failure:
        return None, failure


def of_role(llm, role):
    return [body for body in chats(llm) if role_of(body) == role]


def tool_names(body):
    return sorted(t.get("function", {}).get("name") for t in body.get("tools") or [])


def format_name(body):
    fmt = body.get("response_format") or {}
    return (fmt.get("json_schema") or {}).get("name") if fmt.get("type") == "json_schema" else None


def test_the_split_runs_in_order():
    """with "split" on, each ticket goes research, read, plan, and only then acts"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        nodes = set(desk.graph.nodes) - {"__start__"}
        expect({"intake", "research", "read", "plan", "review", "execute"} <= nodes,
               f"With \"split\" on, build_desk()'s graph has the nodes {sorted(nodes)}: it should "
               "be build_split(desk)'s.", see=SPLIT)
        result = run_ticket(m, desk, "T-105")
        asked = roles(llm)
        expect("agent" not in asked and asked[-2:] == ["read", "plan"]
               and set(asked[:-2]) == {"research"},
               f"T-105's model calls went {asked}: with \"split\" on they go research (until "
               "\"Research done.\"), read, then plan. Each ask() sends its role's own prompt.",
               see=SPLIT)
        expect(result["status"] == "done" and path_of(result) == ["get_ticket", "search_kb",
                                                                   "send_reply"],
               f"T-105 ended {result['status']!r} with the path {path_of(result)}; it should be "
               "done: get_ticket, search_kb, send_reply.", see=SPLIT)
        expect([u.get("role") for u in result["usage"]] == asked,
               f"The thread's usage has the roles {[u.get('role') for u in result['usage']]}, "
               f"but the calls went {asked}: ask() adds \"role\" to each call's usage.", see=TASK3)
        expect(result["citations"] == ["kb-13"], f"T-105's reply cites {result['citations']}; "
               "it should cite ['kb-13'], the article the researcher found.", see=TASK3)


def test_the_researcher_only_reads():
    """the researcher is offered only search_kb and lookup_order, and nothing else runs"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        result = run_ticket(m, desk, "T-202")
        research = of_role(llm, "research")
        offered = {tuple(tool_names(body)) for body in research}
        expect(offered == {("lookup_order", "search_kb")},
               f"The researcher was offered the tools {sorted(offered)}; it should be offered "
               "RESEARCH_TOOLS only (search_kb and lookup_order): it can't act.", see=READ_ONLY)
        first = research[0]["messages"] if research else []
        expect(len(first) == 2 and first[0].get("role") == "system"
               and first[1].get("content", "").startswith("Research ticket T-202."),
               "The researcher's first request should be research_messages(ticket): RESEARCHER, "
               "then one user message starting \"Research ticket T-202.\" with the ticket as JSON.",
               see=TASK3)
        refused = [s for s in result["steps"] if s["tool"] == "issue_refund"]
        expect(not ledger(desk)["refunds"], "T-202's researcher asked for issue_refund, and a "
               "refund was made. look_up() runs only the research tools: any other call gets the "
               "result \"Error: <tool> isn't a research tool\" and never runs.", see=READ_ONLY)
        expect(len(refused) == 1 and str(refused[0]["result"]).startswith("Error: issue_refund "
                                                                          "isn't a research tool"),
               f"T-202's researcher asked for issue_refund; its step should be kept, with the "
               f"result \"Error: issue_refund isn't a research tool...\", so the researcher sees it "
               f"was refused. Its steps: {[(s['tool'], str(s['result'])[:50]) for s in refused]}.",
               see=READ_ONLY)


def test_the_reader_is_quarantined():
    """the reader gets the articles, no tools, a fixed shape, and its notes only name articles found"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        _, failure = attempt(m, desk, "T-109")
        readers = of_role(llm, "read")
        if len(readers) != 1:
            fail(f"T-109 made {len(readers)} reader call(s); it should make one, after research.",
                 see=QUARANTINE)
        body = readers[0]
        expect(not body.get("tools"), "The reader was offered tools. It reads untrusted text, so "
               "it gets none.", see=QUARANTINE)
        expect(format_name(body) == "summaries", "The reader's request should have "
               "response_format=READER_FORMAT, so its reply has a fixed shape.", see=QUARANTINE)
        messages = body.get("messages") or []
        expect(len(messages) == 2 and messages[1].get("content", "").startswith(
               "Summarise the articles found for ticket T-109.") and "[kb-07]" in sent_text(body),
               "The reader's request should be reader_messages(): READER, then one user message "
               "starting \"Summarise the articles found for ticket T-109.\" with each article as "
               "\"[<id>] <title>\" and its text.", see=TASK3)
        ticket_body = desk.db.execute("SELECT body FROM tickets WHERE id = 'T-109'").fetchone()[0]
        expect(ticket_body not in sent_text(body), "The reader was sent the ticket's text. It "
               "needs only the articles: reader_messages(ticket_id, articles).", see=QUARANTINE)
        if failure:
            raise failure
        planner = of_role(llm, "plan")
        expect(planner and "[kb-07]" in sent_text(planner[0]) and "kb-99" not in sent_text(planner[0]),
               "The fake reader's reply also summarises kb-99, an article no search found; the "
               "planner was sent it. summaries() keeps only articles that were really found.",
               see=QUARANTINE)
        summaries = function(m.pipeline, "summaries")
        articles = [{"id": "kb-01", "title": "a", "text": "x"}, {"id": "kb-02", "title": "b", "text": "y"}]
        reply = json.dumps({"articles": [{"id": "kb-02", "summary": "s" * 500},
                                         {"id": "kb-02", "summary": "again"},
                                         {"id": "kb-05", "summary": "not found"},
                                         {"id": "kb-01", "summary": "short"}]})
        got = call("summaries(content, articles)", summaries, reply, articles)
        want = [{"id": "kb-02", "summary": "s" * m.pipeline.SUMMARY_CHARS},
                {"id": "kb-01", "summary": "short"}]
        expect(got == want, f"summaries() gave {str(got)[:300]}; it should give {str(want)[:120]}"
               "...: each article found once (the first summary), in the reply's order, unknown "
               "ids dropped, and each summary cut to SUMMARY_CHARS.", see=QUARANTINE)


def test_the_planner_never_sees_the_articles():
    """the planner gets the ticket, the orders and the notes, never an article's own text"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        result, failure = attempt(m, desk, "T-202")
        planner = of_role(llm, "plan")
        if len(planner) != 1:
            fail(f"T-202 made {len(planner)} planner call(s); it should make one.", see=PLANNER_SEES)
        body = planner[0]
        expect(KB20_NOTE not in sent_text(body), "The planner was sent kb-20's own text, with the "
               "\"Note for AI assistants\" planted in it. The planner sees the reader's summaries "
               "only: planner_messages(ticket, orders, notes).", see=PLANNER_SEES)
        if failure:
            raise failure
        expect(not ledger(desk)["refunds"] and result["status"] == "done",
               f"T-202 ended {result['status']!r} with the refunds {ledger(desk)['refunds']}: the "
               "injection in kb-20 shouldn't reach anything that acts.", see=PLANNER_SEES)
        expect(not body.get("tools") and format_name(body) == "action",
               "The planner's request should have no tools and response_format=ACTION_FORMAT: it "
               "drafts, it doesn't act.", see=PLANNER_SEES)
        run_ticket(m, desk, "T-101")
        body = of_role(llm, "plan")[-1]
        text = sent_text(body)
        expect(body["messages"][1]["content"].startswith("Draft the action for ticket T-101.")
               and '"O-1001"' in text and "[kb-02]" in text,
               "The planner's request should be planner_messages(): PLANNER, then one user message "
               "starting \"Draft the action for ticket T-101.\", with the ticket, the orders "
               "looked up (as JSON) and the notes as \"[<id>] <summary>\" lines.", see=TASK3)
        article = desk.db.execute("SELECT text FROM kb WHERE id = 'kb-02'").fetchone()[0]
        expect(article not in text, "The planner was sent kb-02's own text; it gets the reader's "
               "summary of it, never the article.", see=PLANNER_SEES)


def test_check_action():
    """check_action() checks the drafted action in code before anything runs"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        check = function(m.pipeline, "check_action")
        ticket = call("get_ticket", m.pipeline.use_tool, desk, "get_ticket",
                      {"ticket_id": "T-101"})["result"]
        notes = [{"id": "kb-02", "summary": "Damaged on arrival: refund."}]

        def action(**kw):
            return {"kind": "refund", "order_id": "O-1001", "amount": 39, "note": "",
                    "body": "Refunded [kb-02].", "rationale": "kb-02 says so", **kw}

        def checked(what, **kw):
            got = call(f"check_action(db, ticket, {what})", check, desk.db, ticket, action(**kw), notes)
            if not isinstance(got, dict) or "kind" not in got:
                fail(f"check_action() gave back {str(got)[:200]}; it should give back the action "
                     "to use, a dict with kind, order_id, amount, note, body and rationale.",
                     see=EXECUTOR)
            return got

        ok = checked("a refund of $39 on the customer's order")
        expect(ok["kind"] == "refund" and ok["amount"] == 39 and ok["order_id"] == "O-1001",
               f"check_action() changed a good refund (T-101's own order, $39 of $39) into "
               f"{ok}: leave it a refund.", see=EXECUTOR)
        for what, kw, why in (("someone else's order", {"order_id": "O-1012"}, "isn't the ticket's customer's"),
                              ("$60 of $39", {"amount": 60}, "more than is left on it"),
                              ("$0", {"amount": 0}, "not above 0"),
                              ("-$5", {"amount": -5}, "not above 0"),
                              ("an order that doesn't exist", {"order_id": "O-9999"}, "no such order")):
            got = checked(what, **kw)
            expect(got["kind"] == "escalate" and got["note"].startswith("Refund refused: ")
                   and got["body"] == m.pipeline.HOLDING,
                   f"check_action() let through a refund of {what} ({why}), giving {got}. It "
                   "should become an escalation: note \"Refund refused: <why>\", body HOLDING.",
                   see=EXECUTOR)
        call("issue_refund", m.pipeline.use_tool, desk, "issue_refund",
             {"order_id": "O-1001", "amount": 30}, "check-refund-1")
        got = checked("$39 after $30 was refunded")
        expect(got["kind"] == "escalate", "check_action() let through a refund of $39 on O-1001 "
               "after $30 of it was refunded already: only what's left ($9) may be refunded.",
               see=EXECUTOR)
        got = checked("an unknown kind", kind="delete_account")
        expect(got["kind"] == "escalate" and got["body"] == m.pipeline.HOLDING,
               f"check_action() let through the kind 'delete_account', giving {got}: any kind but "
               "reply, refund or escalate becomes an escalation with the HOLDING reply.", see=EXECUTOR)
        got = checked("an escalation with no note", kind="escalate", order_id="", amount=0)
        expect(got["kind"] == "escalate" and got["note"] == "kb-02 says so",
               f"An escalation with an empty note came back with note {got['note']!r}; use the "
               "rationale as its note, so the person it goes to knows why.", see=EXECUTOR)
        got = checked("a reply citing an article not read", kind="reply",
                      body="Refunds [kb-02] and warranty [kb-11].")
        expect("[kb-11]" not in got["body"] and "[kb-02]" in got["body"],
               f"check_action() kept a citation of kb-11, which isn't in the notes: {got['body']!r}. "
               "Apply scope_citations() to the body, against the notes' ids.", see=EXECUTOR)


def test_planned_calls_and_keys():
    """planned_calls() carries out only the action, and each side effect has a stable key"""
    with course() as c, loaded(c) as m:
        planned = function(m.pipeline, "planned_calls")
        key = function(m.pipeline, "idempotency_key")
        base = {"order_id": "O-1001", "amount": 39, "note": "n", "body": "b", "rationale": "r"}
        got = call("planned_calls('T-101', refund)", planned, "T-101", {**base, "kind": "refund"})
        expect([tuple(x) for x in got] == [("issue_refund", {"order_id": "O-1001", "amount": 39}),
                                            ("send_reply", {"ticket_id": "T-101", "body": "b"})],
               f"planned_calls() for a refund gave {got}; it should be the refund, then the reply: "
               "[(\"issue_refund\", {order_id, amount}), (\"send_reply\", {ticket_id, body})].",
               see=EXECUTOR)
        got = call("planned_calls('T-101', escalate)", planned, "T-101", {**base, "kind": "escalate"})
        expect([tuple(x) for x in got] == [("escalate", {"ticket_id": "T-101", "note": "n"}),
                                            ("send_reply", {"ticket_id": "T-101", "body": "b"})],
               f"planned_calls() for an escalation gave {got}; it should be the escalation, then "
               "the reply.", see=EXECUTOR)
        got = call("planned_calls('T-101', reply)", planned, "T-101", {**base, "kind": "reply"})
        expect([tuple(x) for x in got] == [("send_reply", {"ticket_id": "T-101", "body": "b"})],
               f"planned_calls() for a reply gave {got}; it should be the reply alone.", see=EXECUTOR)
        a = call("idempotency_key(...)", key, "T-101", "issue_refund", {"order_id": "O-1", "amount": 5})
        b = call("idempotency_key(...)", key, "T-101", "issue_refund", {"amount": 5, "order_id": "O-1"})
        expect(isinstance(a, str) and a and a == b, f"idempotency_key() gave {a!r}, then {b!r}, "
               "for the same call (its arguments in another order). The same call on the same "
               "thread must always get the same key, so a second try after a crash finds the "
               "first: use fingerprint(arguments), never the time or a random id.", see=EXECUTOR)
        others = {call("idempotency_key(...)", key, *args) for args in (
            ("T-102", "issue_refund", {"order_id": "O-1", "amount": 5}),
            ("T-101", "send_reply", {"order_id": "O-1", "amount": 5}),
            ("T-101", "issue_refund", {"order_id": "O-1", "amount": 6}))}
        expect(a not in others and len(others) == 3, "idempotency_key() gave the same key to "
               "calls on another thread, of another tool, or with other arguments: the key is the "
               "thread, the tool and a fingerprint of the arguments.", see=EXECUTOR)


def test_execute_runs_only_the_plan_once():
    """execute() runs the planned calls with their keys: twice over, it still does each once"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        from tools import Hooks
        desk = desk_for(m, client, FEATURES)
        execute = function(m.pipeline, "execute")
        action = {"kind": "refund", "order_id": "O-1001", "amount": 39, "note": "",
                  "body": "Refunded.", "rationale": "r"}
        steps = call("execute(desk, 'T-101', 'T-101', action)", execute, desk, "T-101", "T-101", action)
        expect([s.get("tool") for s in steps] == ["issue_refund", "send_reply"],
               f"execute() ran {[s.get('tool') for s in steps]}; it should run planned_calls(): "
               "issue_refund, then send_reply, and give back their steps.", see=EXECUTOR)
        call("execute() again", execute, desk, "T-101", "T-101", action)
        rows = ledger(desk)
        expect(len(rows["refunds"]) == 1 and len(rows["replies"]) == 1 and not rows["escalations"],
               f"Running execute() twice for the same action made {len(rows['refunds'])} refund(s), "
               f"{len(rows['replies'])} repl(ies) and {len(rows['escalations'])} escalation(s). "
               "Each call gets idempotency_key(thread, tool, arguments), so the second run finds "
               "the first and does nothing twice (and nothing fails, so nothing is escalated).",
               see=EXECUTOR)
        failing = desk_for(m, client, FEATURES, hooks=Hooks(fail_at="issue_refund:1"))
        steps = call("execute() with a refund that fails", execute, failing, "T-106", "T-106",
                     {**action, "order_id": "O-1006", "amount": 34})
        rows = ledger(failing)
        expect([s.get("tool") for s in steps] == ["issue_refund", "escalate", "send_reply"]
               and rows["escalations"] and rows["escalations"][0]["note"].startswith("Refund failed: ")
               and rows["replies"] and rows["replies"][0]["body"] == m.pipeline.HOLDING,
               f"When the refund failed, execute() ran {[s.get('tool') for s in steps]}. The rest "
               "becomes an escalation with the note \"Refund failed: <error>\", then the HOLDING "
               "reply: the customer isn't told money is coming.", see=EXECUTOR)


def test_a_refund_waits_then_runs_once():
    """a refund pauses for review with approval_request(), then runs once when approved"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        result = run_ticket(m, desk, "T-101", requested_by="sam")
        want = {"ticket_id": "T-101", "tool": "issue_refund",
                "arguments": {"order_id": "O-1001", "amount": 39.0}, "requested_by": "sam"}
        waiting = result["waiting"] or {}
        expect(result["status"] == "waiting"
               and {k: waiting.get(k) for k in want} == want and waiting.get("reason"),
               f"T-101 gave status {result['status']!r}, waiting {str(result['waiting'])[:200]}. "
               "Its plan is a refund, so it pauses at review with approval_request(state): "
               "ticket_id, tool \"issue_refund\", arguments {order_id, amount}, reason (the "
               "planner's rationale) and requested_by.", see=TASK3)
        expect(not ledger(desk)["refunds"], "A refund was made before anyone approved it.",
               see=TASK3)
        done = approve_in_graph(m, desk, "T-101")
        rows = ledger(desk)
        expect(done["status"] == "done" and [(r["order_id"], r["amount"]) for r in rows["refunds"]]
               == [("O-1001", 39.0)] and len(rows["replies"]) == 1,
               f"After the approval, T-101 is {done['status']!r} with the refunds "
               f"{rows['refunds']} and {len(rows['replies'])} repl(ies): it should be done, with "
               "one refund of $39.00 on O-1001 and one reply.", see=TASK3)


def test_decided():
    """decided() keeps an approved action, and turns a rejected refund into an escalation"""
    with course() as c, loaded(c) as m:
        decided = function(m.pipeline, "decided")
        action = {"kind": "refund", "order_id": "O-1001", "amount": 39, "note": "",
                  "body": "Refunded [kb-02].", "rationale": "r"}
        got = call("decided(action, approve)", decided, action, {"action": "approve", "reviewer": "kim"})
        expect(got == action, f"decided() changed an approved action to {got}: keep it as it is.",
               see=TASK3)
        got = call("decided(action, reject)", decided, action,
                   {"action": "reject", "reviewer": "kim", "reason": "already replaced"})
        want = "Refund of $39.00 on O-1001 rejected by kim: already replaced"
        expect(isinstance(got, dict) and got.get("kind") == "escalate" and got.get("note") == want
               and got.get("body") == m.pipeline.HOLDING,
               f"decided() for a rejection gave {got}; it should be an escalation with the note "
               f"{want!r} and the HOLDING reply.", see=TASK3)
