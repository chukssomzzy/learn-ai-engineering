"""Approve, edit or reject a tool call"""

from _checks import (
    GATE, RULES, TASK3, TOOL_CALLS, call, course, fail, function, graph_for, loaded, model,
    run_through, tool_messages,
)

from course.testing import expect

REFUNDED = [{"tool": "issue_refund", "arguments": {"order_id": "O-1001", "amount": 39.0},
             "result": {"refund_id": 1, "order_id": "O-1001", "amount": 39.0,
                        "duplicate": False}}]
LOOKED_UP = [{"tool": "lookup_order", "arguments": {"order_id": "O-1001"},
              "result": {"id": "O-1001", "amount": 39.0}}]

# (what, tool, body or arguments, steps so far, should it pause?)
POLICY = [
    ("a refund", "issue_refund", {"order_id": "O-1001", "amount": 39.0}, [], True),
    ("a lookup", "lookup_order", {"order_id": "O-1001"}, [], False),
    ("a reply that promises nothing", "send_reply", "Hi Ada, your kettle ships on Monday.", [],
     False),
    ("a reply that names $39.00 when no refund was made", "send_reply",
     "Hi Ada, you'll get $39.00 back.", LOOKED_UP, True),
    ("a reply that confirms the $39.00 the run refunded", "send_reply",
     "Hi Ada, I've refunded $39.00 to your card.", REFUNDED, False),
    ("a reply that names $20 when the run refunded $39", "send_reply",
     "Hi Ada, I've refunded $20 to your card.", REFUNDED, True),
    ("a reply that says refund when the run made none", "send_reply",
     "Hi Ada, our team will refund it in full.", LOOKED_UP, True),
    ("a reply that names a limit (\"under $50\") beside the $39.00 refunded", "send_reply",
     "The amount is under $50, so I've refunded $39.00 to your card.", REFUNDED, False),
]


def test_needs_approval_gates_money():
    """needs_approval pauses refunds and replies that promise money no refund backs"""
    with course() as c, loaded(c) as m:
        policy = function(m.durable, "needs_approval")
        for what, tool, body, steps, pauses in POLICY:
            arguments = body if isinstance(body, dict) else {"ticket_id": "T-101", "body": body}
            why = call(f"needs_approval({tool!r}, ...)", policy, tool, arguments, steps)
            if pauses and not (isinstance(why, str) and why.strip()):
                fail(f"needs_approval gave back {why!r} for {what}, but that call must wait for "
                     "a person: give back the reason, in words a reviewer reads.", see=GATE)
            if not pauses and why is not None:
                fail(f"needs_approval paused {what} ({why!r}), but it may run. "
                     + ("A sum after \"under\", \"up to\" and the like is a limit, not a "
                        "promise: take those out with LIMIT.sub(\"\", body) first."
                        if "limit" in what else
                        "A reply pauses only when it names a sum no refund in this run paid, "
                        "or talks about a refund the run never made."), see=GATE)


def test_edits_are_checked_against_the_schema():
    """check_edit refuses arguments the tool's schema doesn't allow"""
    with course() as c, loaded(c) as m:
        check = function(m.durable, "check_edit")
        call("check_edit(\"issue_refund\", good arguments)", check, "issue_refund",
             {"order_id": "O-1002", "amount": 10.0})
        call("check_edit(\"issue_refund\", an integer amount)", check, "issue_refund",
             {"order_id": "O-1002", "amount": 10})
        for what, arguments in (("a missing amount", {"order_id": "O-1002"}),
                                ("an argument the tool doesn't have",
                                 {"order_id": "O-1002", "amount": 10.0, "note": "x"}),
                                ("an amount that's text", {"order_id": "O-1002", "amount": "10"}),
                                ("an amount that's True", {"order_id": "O-1002", "amount": True}),
                                ("a list, not an object", ["O-1002", 10.0])):
            try:
                check("issue_refund", arguments)
            except ValueError:
                continue
            except Exception as err:  # noqa: BLE001 - the learner's error, explained
                fail(f"check_edit crashed with {type(err).__name__}: {err} on {what}. Raise "
                     "ValueError for every edit that doesn't fit.", see=TOOL_CALLS)
            fail(f"check_edit let {what} through: {arguments!r}. Check the edit against the "
                 "tool's schema in TOOLS: required names, no unknown names, and each value's "
                 "type (a bool is not a number).", see=TOOL_CALLS)


def test_decisions_are_checked_before_resuming():
    """a bad decision is refused before the run resumes, and the thread still works after"""
    request = {"tool": "issue_refund", "arguments": {"order_id": "O-1002", "amount": 12.5}}
    with course() as c, loaded(c) as m:
        check = function(m.durable, "check_decision")
        call("check_decision(request, approve)", check, request, {"action": "approve"})
        for what, decision in (("an action that isn't approve, edit or reject",
                                {"action": "yes"}),
                               ("a reject with no note", {"action": "reject", "note": " "}),
                               ("an edit whose amount is text",
                                {"action": "edit",
                                 "arguments": {"order_id": "O-1002", "amount": "ten"}})):
            try:
                check(request, decision)
            except ValueError:
                continue
            except Exception as err:  # noqa: BLE001
                fail(f"check_decision crashed with {type(err).__name__}: {err} on {what}. Raise "
                     "ValueError instead.", see=TOOL_CALLS)
            fail(f"check_decision let {what} through.", see=TOOL_CALLS)
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        _, _, graph = graph_for(m, client)
        call('carry_on(graph, "T-102", "T-102")', m.durable.carry_on, graph, "T-102", "T-102")
        bad = {"action": "edit", "arguments": {"order_id": "O-1002", "amount": "ten"}}
        try:
            m.durable.resume(graph, "T-102", bad)
        except ValueError:
            pass
        except Exception as err:  # noqa: BLE001
            fail(f"resume() with a bad edit crashed with {type(err).__name__}: {err}. Call "
                 "check_decision(request, decision) first, so a bad decision raises ValueError "
                 "and never reaches the graph.", see=RULES)
        else:
            fail("resume() took an edit whose amount is \"ten\". Check the decision with "
                 "check_decision before Command(resume=...): a resume value is saved in the "
                 "checkpoint, and a bad one is replayed on every later resume.", see=RULES)
        state = call("resume(graph, \"T-102\", approve) after a refused edit", m.durable.resume,
                     graph, "T-102", {"action": "approve", "by": "check"})
        expect(not state.get("__interrupt__") and len(c.refunds()) == 1,
               "After a refused edit, approving should carry the run on and refund once.",
               see=RULES)


def test_approve_edit_and_reject():
    """approve runs the call; edit runs it with the new arguments; reject tells the model why"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        _, _, graph = graph_for(m, client)
        note = "Send a new lid instead."
        state, asked = run_through(m, graph, "T-102", "rejected",
                                   decide=lambda r: {"action": "reject", "note": note, "by": "k"})
        expect(not c.refunds(), "A rejected refund was made anyway: act() must not run a call "
               "whose decision is reject.", see=TOOL_CALLS)
        told = [t for t in tool_messages(llm) if note in t]
        expect(told and told[-1] == m.durable.REJECTED.format(note=note),
               "After a rejection, the model should read REJECTED.format(note=...) as the "
               "call's result, so it can tell the customer.", see=TOOL_CALLS)
        expect(llm.model_requests[-1]["rule"] == "A1-T-102-rejected",
               "After the rejection the model wasn't told in the words it expects.",
               see=TOOL_CALLS)
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        _, _, graph = graph_for(m, client)
        edit = {"order_id": "O-1002", "amount": 10.0}
        run_through(m, graph, "T-102", "edited",
                    decide=lambda r: {"action": "edit", "arguments": edit, "by": "k"})
        refunds = c.refunds()
        expect([r["amount_cents"] for r in refunds] == [1000],
               f"After an edit to $10.00 the refunds were {[r['amount_cents'] for r in refunds]}"
               " cents. decide() should use the edit's arguments, and act() run with them.",
               see=TOOL_CALLS)
        expect(refunds[0]["idempotency_key"] == m.durable.idempotency_key(
            "edited", "T-102", "issue_refund", edit),
            "An edited call's key must come from the arguments it runs with, the edit's.",
            see=TOOL_CALLS)


def test_a_reply_that_promises_a_refund_pauses():
    """T-103's reply, which promises a refund this run never made, waits for a person"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        _, _, graph = graph_for(m, client)
        _, asked = run_through(m, graph, "T-103", "T-103")
        tools = [r.get("tool") for r in asked]
        expect(tools == ["send_reply"], f"T-103 paused for {tools}, but its reply promises a "
               "refund the run never made, so it should pause once, for send_reply.", see=GATE)
        expect(asked[0].get("reason"), "The pause's request should carry the reason "
               "needs_approval gave.", see=TASK3)


def test_a_call_nobody_decided_never_runs():
    """act() never runs a call that needed a person and has no decision: it fails closed"""
    with course() as c, loaded(c) as m:
        from desk import open_desk
        from tools import Hooks
        db = open_desk(c.folder / "desk.db")
        state = {"thread_id": "t1", "ticket_id": "T-102", "pending": [
            {"call_id": "call_A", "tool": "issue_refund",
             "arguments": {"order_id": "O-1002", "amount": 12.5},
             "reason": "Every refund needs a person's approval.", "key": "k-undecided"}]}
        call("act(db, state, Hooks())", function(m.durable, "act"), db, state, Hooks())
        expect(not c.refunds(), "act() refunded a call that needed a person's approval and had "
               "no decision. A missing decision must never mean approve: read it with the "
               "given decision_of(item), which makes it a reject.", see=TOOL_CALLS)
