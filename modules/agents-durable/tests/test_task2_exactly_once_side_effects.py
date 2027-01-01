"""Exactly-once side effects"""

from _checks import (
    ONCE, TASK2, call, course, crash, drive_ok, expect_no_repeats, fail, function,
    graph_for, loaded, model, run_through,
)

from course.testing import expect

REFUND = {"order_id": "O-1002", "amount": 12.5}


def test_the_key_is_what_the_call_is():
    """idempotency_key gives the same key for the same call, and a new one for any other"""
    with course() as c, loaded(c) as m:
        key = function(m.durable, "idempotency_key")
        k = call('idempotency_key("t1", "T-102", "issue_refund", {...})', key, "t1", "T-102",
                 "issue_refund", REFUND)
        expect(isinstance(k, str) and len(k) >= 16,
               f"idempotency_key(...) gave back {k!r}: give back a text key, like a sha256 "
               "hexdigest.", see=ONCE)
        same = key("t1", "T-102", "issue_refund", {"amount": 12.5, "order_id": "O-1002"})
        expect(same == k, "The same arguments in another order gave another key. Turn them into "
               "text with json.dumps(..., sort_keys=True) before you hash them.", see=ONCE)
        for what, other in (("thread", ("t2", "T-102", "issue_refund", REFUND)),
                            ("ticket", ("t1", "T-101", "issue_refund", REFUND)),
                            ("tool", ("t1", "T-102", "send_reply", REFUND)),
                            ("arguments", ("t1", "T-102", "issue_refund",
                                           {**REFUND, "amount": 10.0}))):
            expect(key(*other) != k, f"Two calls that differ only in their {what} got the same "
                   "key: put the thread, the ticket, the tool and the arguments into it.", see=ONCE)


def test_decide_keys_calls_by_what_they_are():
    """decide() gives two calls with different model ids but the same arguments the same key"""
    with course() as c, loaded(c) as m:
        decide = function(m.durable, "decide")
        items = [{"call_id": cid, "tool": "issue_refund", "arguments": REFUND, "reason": "r",
                  "decision": {"action": "approve"}} for cid in ("call_A", "call_B")]
        state = {"thread_id": "t1", "ticket_id": "T-102", "pending": items}
        out = call("decide(state)", decide, state)
        pending = out.get("pending") if isinstance(out, dict) else None
        if not isinstance(pending, list) or len(pending) != 2:
            fail(f"decide(state) gave back {out!r:.200}. It gives back {{\"pending\": [...]}}: "
                 "each item as it came, plus its \"key\".", see=TASK2)
        keys = [item.get("key") for item in pending]
        expect(keys[0] and keys[0] == keys[1],
               f"Two calls with the same arguments but model ids call_A and call_B got the keys "
               f"{keys}. The model's call id changes when the model is asked again: make the "
               "key with idempotency_key(thread_id, ticket_id, tool, arguments).", see=ONCE)
        expect(keys[0] == m.durable.idempotency_key("t1", "T-102", "issue_refund", REFUND),
               "decide() should key each call with idempotency_key(state[\"thread_id\"], "
               "state[\"ticket_id\"], tool, arguments).", see=TASK2)
        lookup = call("decide(state)", decide, {**state, "pending": [
            {"call_id": "c", "tool": "send_reply", "arguments": {"ticket_id": "T-102",
                                                                 "body": "Hi"}, "reason": None}]})
        expect(lookup["pending"][0].get("key"), "decide() gave a send_reply call no key: every "
               "tool in LEDGER_TOOLS needs one.", see=TASK2)


def test_act_uses_the_saved_key():
    """act() runs the call with the key decide() saved, and empties the pending list"""
    with course() as c, loaded(c) as m:
        from desk import ledger, open_desk
        from tools import Hooks
        db = open_desk(c.folder / "desk.db")
        state = {"thread_id": "t1", "ticket_id": "T-102", "pending": [
            {"call_id": "call_A", "tool": "issue_refund", "arguments": REFUND, "reason": "r",
             "decision": {"action": "approve"}, "key": "the-saved-key"}]}
        out = call("act(db, state, Hooks())", function(m.durable, "act"), db, state, Hooks())
        refunds = ledger(db)["refunds"]
        expect(len(refunds) == 1 and refunds[0]["idempotency_key"] == "the-saved-key",
               f"act() made the refunds {refunds}, but it should make one, with the key decide() "
               "saved in the item (item[\"key\"]), never the model's call id.", see=ONCE)
        expect(isinstance(out, dict) and out.get("pending") == [],
               "act() should give back \"pending\": [] with its messages and steps: the calls "
               "are done with.", see=TASK2)
        messages = out.get("messages") or []
        expect(len(messages) == 1 and messages[0].get("tool_call_id") == "call_A",
               "act() should give back one tool message per call, with \"tool_call_id\" set to "
               "the call's id, so the model can match each result to its call.", see=TASK2)


def test_a_crash_before_the_refund_refunds_once():
    """killed with the key saved but the refund not made, the run refunds exactly once"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102")
        crash(c, llm, "approve", "T-102", "after_refund_key")
        report = drive_ok(c, llm, "run", "T-102", what="carry_on after the crash")
        refunds = c.refunds()
        expect(len(refunds) == 1, f"After the crash and the restart, the ledger has "
               f"{len(refunds)} refunds for T-102, but it should have exactly one.", see=ONCE)
        expect(not report["next"], f"After the restart the run stopped at {report['next']}.",
               see=TASK2)
        expect_no_repeats(llm, [2, 4, 6, 8, 10], "Refunding after a crash", ONCE)


def test_a_crash_after_the_refund_refunds_once():
    """killed just after the refund was written, the act node runs again and refunds nothing new"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102")
        crash(c, llm, "approve", "T-102", "issue_refund:after")
        expect(len(c.refunds()) == 1, "The crash came after the refund was written, so the "
               "ledger should hold it.", see=ONCE)
        report = drive_ok(c, llm, "run", "T-102", what="carry_on after the crash")
        refunds = c.refunds()
        expect(len(refunds) == 1, f"LangGraph ran the act node again after the crash, and the "
               f"ledger now has {len(refunds)} refunds for T-102. A node that crashed runs again "
               "from its first line: with the key decide() saved, the second refund is a "
               "duplicate of the first, and the ledger refuses it.", see=ONCE)
        expect(not report["next"], f"After the restart the run stopped at {report['next']}.",
               see=TASK2)


def test_a_rerun_from_scratch_refunds_once():
    """with the checkpoints lost, running the ticket again on its thread doesn't refund twice"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        from desk import ledger
        db, _, graph = graph_for(m, client)
        run_through(m, graph, "T-102", "T-102")
        llm.clear()
        _, _, again = graph_for(m, client, path=c.folder / "lost.db")
        state, _ = run_through(m, again, "T-102", "T-102")
        refunds = ledger(db)["refunds"]
        results = [s["result"] for s in state.get("steps", []) if s["tool"] == "issue_refund"]
        expect(len(refunds) == 1, f"Run twice on the same thread, T-102 got {len(refunds)} "
               "refunds. The model gave its calls new ids the second time, so a key made from "
               "the call id is new too: make it from the thread, the ticket, the tool and the "
               "arguments.", see=ONCE)
        expect(results and isinstance(results[-1], dict) and results[-1].get("duplicate"),
               "The second run's refund should come back as a duplicate of the first.", see=ONCE)
