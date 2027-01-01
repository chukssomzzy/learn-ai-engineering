"""Decide later, from another process"""

from _checks import (
    LATER, TASK4, api_client, call, course, drive_ok, expect_status, fail, function, json_of,
    loaded, model, pending_for, post, tool_messages,
)

from course.testing import expect


def test_threads_lists_each_thread_once():
    """threads() gives every thread in the checkpointer, each once"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102", "thread-a")
        drive_ok(c, llm, "run", "T-101", "thread-b")
        with loaded(c, llm) as m:
            saver = call("open_checkpointer()", function(m.durable, "open_checkpointer"),
                         c.folder / "checkpoints.db")
            found = call("threads(checkpointer)", function(m.durable, "threads"), saver)
    if not isinstance(found, list) or sorted(found) != ["thread-a", "thread-b"]:
        fail(f"threads(checkpointer) gave back {found!r:.200}, but the checkpointer holds the "
             "threads thread-a and thread-b (each has many checkpoints). Read the thread id from "
             "each saved checkpoint's config, checkpointer.list(None), and keep each once.",
             see=LATER)


def test_the_api_decides_a_pause_another_process_made():
    """the agent pauses in one process; the API lists the pause and resumes it in another"""
    with course() as c, model() as (llm, _):
        paused = drive_ok(c, llm, "run", "T-102")
        with loaded(c, llm) as m, api_client(m) as (_, _, client):
            waiting = pending_for(client, "T-102")
            if not waiting:
                fail("GET /approvals didn't list T-102's pause, though the agent paused there "
                     "in another process. Read the pauses from the checkpointer: for each of "
                     "durable.threads(...), waiting_on(thread_id).", see=TASK4)
            item = waiting[0]
            for key in ("interrupt_id", "tool", "arguments", "reason", "asked_at"):
                expect(key in item, f"A listed pause has no {key!r}: it should carry the "
                       "thread_id, the interrupt_id, asked_at and the request itself.", see=TASK4)
            expect(item["asked_at"] == paused["created_at"],
                   f"The listed pause's asked_at is {item['asked_at']!r}, but the pause was "
                   f"saved at {paused['created_at']!r}. Use the snapshot's created_at: it stays "
                   "the same while the pause waits. The time now changes on every request, so a "
                   "pause would never expire.", see=TASK4)
            expect(item["interrupt_id"] == paused["waiting"][0]["id"],
                   "The listed interrupt_id isn't the pause's id: use the Interrupt's .id from "
                   "get_state(config).interrupts.", see=TASK4)
            expect(item["tool"] == "issue_refund" and item["arguments"].get("order_id") == "O-1002",
                   "The listed pause should show the call it waits on: issue_refund on O-1002.",
                   see=TASK4)
            bad = post(client, "T-102", item["interrupt_id"], "edit",
                       arguments={"order_id": "O-1002", "amount": "ten"})
            expect_status(bad, 422, "POST /approvals/T-102 with an edit whose amount is text",
                          TASK4)
            expect(pending_for(client, "T-102"), "After a refused edit, T-102 should still "
                   "wait for a decision.", see=TASK4)
            done = post(client, "T-102", item["interrupt_id"])
            expect_status(done, 200, "POST /approvals/T-102 approving the refund", TASK4)
            body = json_of(done, "POST /approvals/T-102", TASK4)
            expect(isinstance(body, dict) and body.get("status") == "done",
                   f"After the approval the answer was {body!r:.200}: give back "
                   "summary(thread_id, state).", see=TASK4)
            expect(len(c.refunds()) == 1, "After the approval, the ledger should hold one "
                   "refund for T-102.", see=TASK4)
            again = post(client, "T-102", item["interrupt_id"])
            expect_status(again, 409, "Deciding the same pause a second time", TASK4)
            unknown = post(client, "T-999", item["interrupt_id"])
            expect_status(unknown, 404, "POST /approvals/T-999, a thread that doesn't exist",
                          TASK4)


def test_a_refund_made_meanwhile_isnt_made_again():
    """if someone refunded the order while the call waited, approving it doesn't refund twice"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102")
        with loaded(c, llm) as m, api_client(m) as (_, _, client):
            from desk import open_desk
            from tools import call_tool
            db = open_desk(c.folder / "desk.db")
            call_tool(db, "issue_refund", {"order_id": "O-1002", "amount": 12.5},
                      idempotency_key="a-colleague-did-it")
            item = pending_for(client, "T-102")[0]
            done = post(client, "T-102", item["interrupt_id"])
            expect_status(done, 200, "POST /approvals/T-102 approving the refund", TASK4)
            keys = [r["idempotency_key"] for r in c.refunds()]
            expect(keys == ["a-colleague-did-it"],
                   f"The order was refunded by someone else while the call waited, but approving "
                   f"it made another refund (the ledger has {len(keys)}). Before a refund, act() "
                   "checks refunded_meanwhile(db, item) and, if so, tells the model CHANGED "
                   "instead.", see=LATER)
            told = [t for t in tool_messages(llm) if "refunded by someone else" in t]
            expect(told and told[-1] == m.durable.CHANGED.format(order_id="O-1002"),
                   "The model should read CHANGED.format(order_id=...) as the refund's result.",
                   see=LATER)
