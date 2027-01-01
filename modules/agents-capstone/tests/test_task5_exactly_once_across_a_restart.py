"""Exactly once, across a restart"""

from _checks import (
    ONCE, TASK5, TASK_FEATURES, call, chats, course, desk_for, drive, function, hint_for,
    last_lines, ledger, loaded, model, run_ticket,
)

from course.testing import expect, fail

FEATURES = TASK_FEATURES[5]


def waiting_on_file(m, client, c, ticket_id):
    """Run the ticket in this process on the copy's desk and checkpoint files, up to its pause."""
    saver = call("open_checkpointer(path)", function(m.pipeline, "open_checkpointer"),
                 str(c.folder / "checkpoints.db"))
    desk = desk_for(m, client, FEATURES, path=c.folder / "desk.db", checkpointer=saver)
    result = run_ticket(m, desk, ticket_id)
    if result["status"] != "waiting":
        fail(f"{ticket_id} gave status {result['status']!r}; its refund should wait for "
             "approval (Task 3).", see=TASK5)
    desk.db.close()
    saver.conn.close()


def crash_while_approving(c, llm, ticket_id, crash_at):
    code, _, stderr = drive(c, llm, "approve", ticket_id, CRASH_AT=crash_at)
    if code != 137:
        fail(f"Approving {ticket_id} through your API with CRASH_AT={crash_at} exited with {code}, "
             f"not 137 (the crash). {hint_for(stderr)}\nIt printed:\n{last_lines(stderr)}",
             see=TASK5)


def restart(c, llm, ticket_id):
    code, report, stderr = drive(c, llm, "state", ticket_id)
    if code != 0 or report is None:
        fail(f"Starting your API again after the crash failed (exit code {code}). "
             f"{hint_for(stderr)}\nIt printed:\n{last_lines(stderr)}", see=TASK5)
    return report


def audit_actions(c):
    return [r["action"] for r in c.rows("audit")]


def test_a_crash_after_the_decision_is_recovered_once():
    """the API dies after the approval is saved; the next start recovers it, once"""
    with course() as c, model() as (llm, client):
        with loaded(c, llm) as m:
            waiting_on_file(m, client, c, "T-101")
        crash_while_approving(c, llm, "T-101", "execute")
        expect("approve" in audit_actions(c) and not c.rows("refunds"),
               "After the crash, the approval should be in the audit trail and no refund made: "
               "CRASH_AT=execute dies as execute starts.", see=ONCE)
        asked = len(chats(llm))
        report = restart(c, llm, "T-101")
        expect(report["recovered"] == ["T-101"],
               f"After the restart, app.state.recovered is {report['recovered']!r}; it should be "
               "['T-101']: the lifespan calls recover(), which carries on every thread a crash "
               "left half-way.", see=TASK5)
        ticket = report["ticket"]
        refunds = c.rows("refunds")
        expect(ticket.get("status") == "done" and len(refunds) == 1,
               f"After the restart, T-101 is {ticket.get('status')!r} with {len(refunds)} "
               "refund(s): recover() carries the thread on from its checkpoint "
               "(graph.invoke(None, config)), and the refund runs once.", see=ONCE)
        expect(len(chats(llm)) == asked, f"Recovering T-101 asked the model "
               f"{len(chats(llm)) - asked} more time(s). Its plan and its approval are saved: "
               "carry on from the checkpoint, don't start the ticket again.", see=ONCE)
        again = restart(c, llm, "T-101")
        expect(again["recovered"] == [] and len(c.rows("refunds")) == 1,
               f"A second restart recovered {again['recovered']!r} and left "
               f"{len(c.rows('refunds'))} refund(s): a thread that is done is left alone.",
               see=ONCE)


def test_a_crash_after_the_refund_doesnt_refund_twice():
    """the API dies after the refund but before its checkpoint; recovery finds the first refund"""
    # T-102 is a partial refund ($12.50 of $89.00): a second one would go through, so only the
    # idempotency key stops it. (On T-101, a full refund, issue_refund itself refuses a second.)
    with course() as c, model() as (llm, client):
        with loaded(c, llm) as m:
            waiting_on_file(m, client, c, "T-102")
        crash_while_approving(c, llm, "T-102", "issue_refund:after")
        expect(len(c.rows("refunds")) == 1, "CRASH_AT=issue_refund:after dies right after the "
               "refund is written.", see=ONCE)
        first = c.rows("refunds")[0]["idempotency_key"]
        report = restart(c, llm, "T-102")
        refunds, replies = c.rows("refunds"), c.rows("replies")
        expect(report["ticket"].get("status") == "done" and len(refunds) == 1 and len(replies) == 1,
               f"After the crash and the restart, T-102 is {report['ticket'].get('status')!r} "
               f"with {len(refunds)} refund(s) and {len(replies)} repl(ies). The execute node ran "
               "again, in a new process, so the refund's idempotency key must be the same as the "
               "first time: then issue_refund finds the first one instead of refunding twice. "
               "Never put the time, a random id or hash() in the key: Python salts hash() afresh "
               "in each process.", see=ONCE)
        with loaded(c, llm) as m:
            arguments = {"order_id": "O-1002", "amount": 12.5}
            wanted = call("idempotency_key('T-102', 'issue_refund', ...)",
                          function(m.pipeline, "idempotency_key"), "T-102", "issue_refund",
                          arguments)
        expect(first == wanted, f"The refund the API made for T-102 has the key {first!r}, but "
               f"idempotency_key('T-102', 'issue_refund', {arguments}) gives {wanted!r} in "
               "another process. The same call must get the same key in every process: build it "
               "from the thread, the tool and fingerprint(arguments), never hash() (salted afresh "
               "in each process), the time or a random id.", see=ONCE)
        escalations = c.rows("escalations")
        expect(not escalations and replies[0]["body"] != m.pipeline.HOLDING,
               f"After the restart, T-102 got {len(escalations)} escalation(s) and the reply "
               f"{replies[0]['body'][:120]!r}. An approved refund that ran once ends with the "
               "planner's reply about the refund, not an escalation and the holding reply: did "
               "the second run of execute see the refund fail?", see=ONCE)


def test_recover_leaves_waiting_and_done_threads_alone():
    """recover() carries on only threads a crash stopped, never one waiting for a person"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        run_ticket(m, desk, "T-105")
        run_ticket(m, desk, "T-102")
        asked = len(chats(llm))
        got = call("recover(desk)", function(m.pipeline, "recover"), desk)
        expect(got == [], f"recover() gave {got!r} with T-105 done and T-102 waiting for "
               "approval: it should carry on neither, and give back [].", see=TASK5)
        expect(len(chats(llm)) == asked and call("status(desk, 'T-102')", function(m.pipeline, "status"), desk, "T-102")["status"] == "waiting"
               and not ledger(desk)["refunds"],
               "recover() touched a thread that was done or waiting: it should leave them as "
               "they are (a waiting thread waits for a person, not a restart).", see=TASK5)
