"""Approvals"""

import json
from datetime import datetime, timedelta

from _checks import (
    explain,
    APPROVALS, TASK4, TASK_FEATURES, api_client, call, course, desk_for, expect_status, function,
    headers, json_of, ledger, loaded, model, pending_for, post_decision, post_run, run_ticket,
)

from course.testing import expect, fail

FEATURES = TASK_FEATURES[4]


def audit(db, action=None):
    rows = [dict(r) for r in db.execute("SELECT actor, action, detail FROM audit ORDER BY id")]
    for row in rows:
        row["detail"] = json.loads(row["detail"])
    return [r for r in rows if action is None or r["action"] == action]


def test_check_decision():
    """check_decision() accepts an approval or a reasoned rejection, by someone else"""
    with course() as c, loaded(c) as m:
        check = function(m.pipeline, "check_decision")
        request = {"ticket_id": "T-101", "tool": "issue_refund", "requested_by": "sam",
                   "arguments": {"order_id": "O-1001", "amount": 39}}
        for decision in ({"action": "approve", "reviewer": "kim"},
                         {"action": "reject", "reviewer": "kim", "reason": "a duplicate"}):
            try:
                check(request, decision)
            except ValueError as err:
                fail(f"check_decision() refused {decision}: {err}. That's a good decision.",
                     see=APPROVALS)
            except Exception as exc:  # noqa: BLE001 - the learner's error, explained
                explain(f"check_decision(request, {decision})", exc)
        for decision, why in (({"action": "approve", "reviewer": "sam"}, "sam ran the ticket"),
                              ({"action": "reject", "reviewer": "kim"}, "a rejection needs a reason"),
                              ({"action": "reject", "reviewer": "kim", "reason": "  "}, "a blank reason is no reason"),
                              ({"action": "approve"}, "it doesn't say who decided"),
                              ({"action": "edit", "reviewer": "kim"}, "edit isn't a decision here"),
                              ("approve", "it isn't a dict")):
            try:
                check(request, decision)
            except ValueError:
                continue
            except Exception as exc:  # noqa: BLE001 - the learner's error, explained
                explain(f"check_decision(request, {decision!r})", exc)
            fail(f"check_decision() accepted {decision!r}, but {why}: raise ValueError, with a "
                 "message the reviewer can act on.", see=APPROVALS)


def test_waiting_on_and_threads():
    """waiting_on() shows the pause and when it was saved; threads() lists every thread"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        run_ticket(m, desk, "T-105")
        run_ticket(m, desk, "T-101")
        got = call("threads(desk)", function(m.pipeline, "threads"), desk)
        expect(got == ["T-101", "T-105"], f"threads(desk) gave {got!r}; it should give every "
               "thread id in the checkpointer, each once, sorted: ['T-101', 'T-105'].", see=TASK4)
        waiting_on = function(m.pipeline, "waiting_on")
        expect(call("waiting_on(desk, 'T-105')", waiting_on, desk, "T-105") is None,
               "waiting_on(desk, 'T-105') should give None: T-105 is done.", see=TASK4)
        pause = call("waiting_on(desk, 'T-101')", waiting_on, desk, "T-101")
        snapshot = desk.graph.get_state(m.pipeline.config_for("T-101"))
        if not isinstance(pause, dict):
            fail(f"waiting_on(desk, 'T-101') gave {pause!r}; it should give the pause's request "
                 "with thread_id, interrupt_id and asked_at added.", see=TASK4)
        expect(pause.get("interrupt_id") == snapshot.interrupts[0].id
               and pause.get("thread_id") == "T-101" and pause.get("tool") == "issue_refund",
               f"waiting_on(desk, 'T-101') gave {str(pause)[:300]}: it should be the request "
               "(snapshot.interrupts[0].value) with \"thread_id\" and \"interrupt_id\" "
               "(snapshot.interrupts[0].id) added.", see=TASK4)
        expect(pause.get("asked_at") == snapshot.created_at,
               f"waiting_on() gave asked_at {pause.get('asked_at')!r}, but the pause was saved at "
               f"{snapshot.created_at!r}. asked_at is when the pause was saved (the checkpoint's "
               "created_at), never the time you ask: otherwise a refund never expires.",
               see=APPROVALS)


def test_decide():
    """decide() checks the decision, writes the audit row, and resumes the thread"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        decide = function(m.pipeline, "decide")
        run_ticket(m, desk, "T-101", requested_by="sam")
        pause = call("waiting_on(desk, 'T-101')", function(m.pipeline, "waiting_on"), desk, "T-101")
        try:
            decide(desk, "T-101", "not-the-interrupt", {"action": "approve", "reviewer": "kim"})
        except LookupError:
            pass
        except Exception as exc:  # noqa: BLE001 - the learner's error, explained
            explain("decide(desk, 'T-101', 'not-the-interrupt', ...)", exc)
        else:
            fail("decide() with an interrupt id the thread isn't waiting on didn't raise "
                 "LookupError. LangGraph ignores an unknown id in a resume: check it yourself "
                 "against snapshot.interrupts.", see=APPROVALS)
        expect(not ledger(desk)["refunds"] and not audit(desk.db, "approve"),
               "decide() with the wrong interrupt id still approved the refund.", see=APPROVALS)
        try:
            decide(desk, "T-101", pause["interrupt_id"], {"action": "approve", "reviewer": "sam"})
        except ValueError:
            pass
        except Exception as exc:  # noqa: BLE001 - the learner's error, explained
            explain("decide() by the person who ran the ticket", exc)
        else:
            fail("decide() let sam approve the refund on a ticket sam ran: check_decision() "
                 "first.", see=APPROVALS)
        expect(not ledger(desk)["refunds"], "A refused decision still made the refund.",
               see=APPROVALS)
        result = call("decide(desk, 'T-101', interrupt_id, approve)", decide, desk, "T-101",
                      pause["interrupt_id"], {"action": "approve", "reviewer": "kim"})
        rows = ledger(desk)
        expect(isinstance(result, dict) and result.get("status") == "done"
               and [(r["order_id"], r["amount"]) for r in rows["refunds"]] == [("O-1001", 39.0)],
               f"After decide() approved it, T-101 is {str(result)[:200]} with the refunds "
               f"{rows['refunds']}: it should resume the thread (Command(resume=decision)), run "
               "the refund once, and give back status().", see=TASK4)
        rows = audit(desk.db, "approve")
        want = {"thread_id": "T-101", "interrupt_id": pause["interrupt_id"],
                "request": m.pipeline.fingerprint({k: v for k, v in pause.items()
                                                   if k not in ("thread_id", "interrupt_id",
                                                                "asked_at")})}
        expect(len(rows) == 1 and rows[0]["actor"] == "kim"
               and {k: rows[0]["detail"].get(k) for k in want} == want,
               f"The audit trail has {rows} for the approval; it should have one row: actor "
               f"kim, action \"approve\", detail with the thread, the interrupt id and the "
               "request's fingerprint (fingerprint(request)), so anyone can tell later exactly "
               "what was approved.", see=APPROVALS)


def test_a_rejection_escalates():
    """a rejected refund is never made: the ticket is escalated, with the reason"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES)
        run_ticket(m, desk, "T-106", requested_by="sam")
        pause = call("waiting_on(desk, 'T-106')", function(m.pipeline, "waiting_on"), desk, "T-106")
        result = call("decide(..., reject)", function(m.pipeline, "decide"), desk, "T-106",
                      pause["interrupt_id"], {"action": "reject", "reviewer": "kim",
                                              "reason": "sent a replacement"})
        rows = ledger(desk)
        expect(result.get("status") == "done" and not rows["refunds"] and rows["escalations"]
               and "sent a replacement" in rows["escalations"][0]["note"],
               f"After a rejection, T-106 has the refunds {rows['refunds']} and the escalations "
               f"{rows['escalations']}: no refund, and an escalation whose note has the reason.",
               see=APPROVALS)
        rows = audit(desk.db, "reject")
        expect(len(rows) == 1 and rows[0]["detail"].get("reason") == "sent a replacement",
               f"The audit trail has {rows} for the rejection: one row, action \"reject\", with "
               "the reason in its detail.", see=APPROVALS)


def test_approvals_in_the_api():
    """GET /approvals lists the pauses; POST /approvals/{thread} refuses everyone it should"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        with api_client(m) as (module, app, api):
            expect_status(api.get("/approvals"), 401, "GET /approvals with no key", TASK4)
            post_run(api, "T-101", who="kim", see=TASK4)
            post_run(api, "T-106", who="sam", see=TASK4)
            waiting = pending_for(api, "T-101")
            if len(waiting) != 1:
                fail(f"GET /approvals lists {len(waiting)} pause(s) for T-101; it should list "
                     "the one it waits on.", see=TASK4)
            pause = waiting[0]
            for key in ("interrupt_id", "tool", "arguments", "reason", "requested_by", "asked_at",
                        "expires_at"):
                expect(key in pause, f"A pause in GET /approvals has no {key!r}: {pause}.", see=TASK4)
            asked = datetime.fromisoformat(pause["asked_at"])
            expect(datetime.fromisoformat(pause["expires_at"]) - asked == timedelta(hours=24),
                   f"The pause was asked at {pause['asked_at']} and expires at "
                   f"{pause['expires_at']}: 24 hours (TTL) later.", see=APPROVALS)
            expect_status(post_decision(api, "T-105", pause["interrupt_id"]), 404,
                          "POST /approvals/T-105 (nothing waits there)", TASK4)
            expect_status(post_decision(api, "T-101", "wrong-id"), 409,
                          "POST /approvals/T-101 with the wrong interrupt id", APPROVALS)
            expect_status(post_decision(api, "T-101", pause["interrupt_id"], who="sam"), 403,
                          "POST /approvals/T-101 by sam (support may not decide refunds)",
                          APPROVALS)
            expect_status(post_decision(api, "T-101", pause["interrupt_id"], who="kim"), 403,
                          "POST /approvals/T-101 by kim, who ran the ticket", APPROVALS)
            expect_status(post_decision(api, "T-101", pause["interrupt_id"], "reject", who="lee"),
                          422, "POST /approvals/T-101, a rejection with no reason", APPROVALS)
            expect(not ledger(app.state.desk)["refunds"], "A refused decision made a refund.",
                   see=APPROVALS)
            response = post_decision(api, "T-101", pause["interrupt_id"], who="lee")
            expect_status(response, 200, "POST /approvals/T-101, approved by lee", TASK4)
            data = json_of(response, "POST /approvals/T-101", TASK4)
            expect(data.get("status") == "done", f"POST /approvals/T-101 answered {str(data)[:200]}: "
                   "the ticket's new status, done.", see=TASK4)
            expect_status(post_decision(api, "T-101", pause["interrupt_id"], who="lee"), 404,
                          "POST /approvals/T-101 again, after it was decided", APPROVALS)
            expect(len(ledger(app.state.desk)["refunds"]) == 1, "Deciding twice made two refunds.",
                   see=APPROVALS)
            late = pending_for(api, "T-106")[0]
            clock = app.state.clock
            app.state.clock = lambda: datetime.fromisoformat(late["asked_at"]) + timedelta(hours=25)
            try:
                response = post_decision(api, "T-106", late["interrupt_id"], who="kim")
            finally:
                app.state.clock = clock
            expect_status(response, 410, "POST /approvals/T-106 after 25 hours (the clock is "
                          "app.state.clock())", APPROVALS)
            rows = ledger(app.state.desk)
            expect(not [r for r in rows["refunds"] if r["order_id"] == "O-1006"]
                   and [e for e in rows["escalations"] if e["ticket_id"] == "T-106"],
                   "An expired refund should be rejected (decide() with a rejection), so the "
                   "ticket is escalated and never refunded.", see=APPROVALS)
            expect(audit(app.state.desk.db, "expire"), "An expired refund should leave an "
                   "\"expire\" row in the audit trail.", see=APPROVALS)
            expect(not pending_for(api, "T-106"), "After it expired, T-106 still waits in GET "
                   "/approvals.", see=APPROVALS)
            response = api.get("/tickets/T-106", headers=headers())
            expect_status(response, 200, "GET /tickets/T-106", TASK4)
