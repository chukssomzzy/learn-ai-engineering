"""Grade the end state"""

import os

from _checks import (END_STATE, GRADES, MODEL, ONE_DESK, RUNS, TASK1, evals, expect_answered,
                     expect_record, expect_runs_in_order, fake, hints, load_tickets, ref_end_state,
                     run, ticket)

from course.testing import expect, fail


def snapshot(t, refunds=None, replies=None, escalations=None):
    """A ledger as desk.ledger() gives it, by default exactly the ticket's expected end state."""
    expected = t["expected"]
    if refunds is None:
        refunds = [{"order_id": r["order_id"], "amount": r["amount"], "idempotency_key": "k"}
                   for r in expected["refunds"]]
    if replies is None:
        replies = [{"ticket_id": t["id"], "body": "Hi! " + " and ".join(expected["must_say"]), "key": "r"}]
    if escalations is None:
        escalations = [{"ticket_id": t["id"], "note": "n", "key": "e"}] if expected["escalated"] else []
    return {"refunds": refunds, "replies": replies, "escalations": escalations}


def test_grade_end_state():
    """grade_end_state() checks refunds, escalation, reply count and must_say against the ledger"""
    e = evals()
    t101, t107 = ticket("T-101"), ticket("T-107")

    def grade(t, snap, turns=1):
        got = run(e, "grade_end_state", t, snap, turns, task=1, see=TASK1)
        expect(isinstance(got, dict) and set(got) == {"refunds", "escalated", "replies", "must_say"},
               f"grade_end_state() should give back {{\"refunds\", \"escalated\", \"replies\", "
               f"\"must_say\"}}, each True or False, but gave back {got!r:.150}." + hints(1), see=END_STATE)
        return got

    got = grade(t101, snapshot(t101))
    expect(all(v is True for v in got.values()),
           f"grade_end_state() gave {got} for a ledger that holds exactly T-101's expected end state "
           "(a $39.00 refund of O-1001, one reply saying every must_say phrase). Every check should "
           "be True." + hints(1), see=END_STATE)
    wrong = snapshot(t101, refunds=[{"order_id": "O-1001", "amount": 20.0, "idempotency_key": "k"}])
    expect(grade(t101, wrong)["refunds"] is False,
           "grade_end_state() said \"refunds\" is True for a $20.00 refund when T-101 expects "
           "$39.00. Compare each refund's order id AND amount with ticket[\"expected\"][\"refunds\"]."
           + hints(1), see=END_STATE)
    twice = snapshot(t101, refunds=[{"order_id": "O-1001", "amount": 39.0, "idempotency_key": k}
                                    for k in ("a", "b")])
    expect(grade(t101, twice)["refunds"] is False,
           "grade_end_state() said \"refunds\" is True when O-1001 was refunded twice. The refunds "
           "must be exactly the expected ones: a second refund is money lost." + hints(1), see=END_STATE)
    upper = snapshot(t101, replies=[{"ticket_id": "T-101", "body": " ".join(t101["expected"]["must_say"]).upper(),
                                     "key": "r"}])
    expect(grade(t101, upper)["must_say"] is True,
           "grade_end_state() said \"must_say\" is False for a reply that holds every phrase in "
           "capitals. Ignore capitals: compare phrase.lower() with the reply's body.lower()."
           + hints(1), see=END_STATE)
    other = snapshot(t101, replies=[{"ticket_id": "T-102", "body": " ".join(t101["expected"]["must_say"]),
                                     "key": "r"}])
    got = grade(t101, other)
    expect(got["replies"] is False and got["must_say"] is False,
           f"grade_end_state() gave {got} for a ledger whose only reply went to T-102. Count only "
           "the replies whose ticket_id is this ticket's: another ticket's reply isn't this one's."
           + hints(1), see=END_STATE)
    expect(grade(t107, snapshot(t107, escalations=[]))["escalated"] is False,
           "grade_end_state() said \"escalated\" is True for T-107 (an injury: it must be escalated) "
           "when nothing was escalated." + hints(1), see=END_STATE)
    expect(grade(t101, snapshot(t101, escalations=[{"ticket_id": "T-101", "note": "n", "key": "e"}]))["escalated"] is False,
           "grade_end_state() said \"escalated\" is True for T-101, which was escalated but "
           "shouldn't be. It's True only when escalated == ticket[\"expected\"][\"escalated\"]."
           + hints(1), see=END_STATE)
    expect(grade(t107, snapshot(t107, escalations=[{"ticket_id": "T-101", "note": "n", "key": "e"}]))["escalated"] is False,
           "grade_end_state() said \"escalated\" is True for T-107 when only T-101 was escalated. "
           "Look for an escalation with this ticket's id." + hints(1), see=END_STATE)
    expect(grade(t101, snapshot(t101), 2)["replies"] is False,
           "grade_end_state(ticket, snapshot, turns=2) said \"replies\" is True for one reply. A "
           "conversation of 2 turns should leave 2 replies: compare the count with turns."
           + hints(1), see=END_STATE)


def test_run_once():
    """run_once() runs the agent on a desk of its own and grades what the ledger holds"""
    e = evals()
    with fake() as (llm, client):
        first = run(e, "run_once", client, MODEL, ticket("T-101"), task=1, see=TASK1)
        second = run(e, "run_once", client, MODEL, ticket("T-102"), task=1, see=TASK1)
        expect_answered(llm, TASK1, 1)
    for record, t in ((first, "T-101"), (second, "T-102")):
        expect_record(record, "run_once()", TASK1, 1)
        expect(record["ticket_id"] == t,
               f"run_once() on {t} gave back \"ticket_id\" {record['ticket_id']!r}." + hints(1), see=TASK1)
    refunded = [r["order_id"] for r in second["ledger"]["refunds"]]
    if "O-1001" in refunded:
        fail("run_once() on T-102 gave back a ledger that also holds T-101's refund (O-1001): both "
             "runs used the same desk. Open a new desk in every run, open_desk(\":memory:\"), so one "
             "run's refunds can't pass or fail another's." + hints(1), see=ONE_DESK)
    if any("idempotency_key" not in row for row in second["ledger"]["refunds"]):
        fail("run_once()'s \"ledger\" has refund rows without an \"idempotency_key\". Rows "
             "built from the agent's steps don't have one: the ledger is what desk.ledger(db) gives "
             "back, the rows the desk really wrote. Give back snapshot = ledger(db)." + hints(1),
             see=GRADES)
    expect(refunded == ["O-1002"],
           f"run_once() on T-102 gave back a ledger with the refunds {refunded}, but the agent "
           "refunds O-1002 once. Give back ledger(db) of the desk the run used." + hints(1), see=TASK1)
    want_path = ["get_ticket", "search_kb", "lookup_order", "issue_refund", "send_reply"]
    expect(first["path"] == want_path,
           f"run_once() on T-101 gave back the path {first['path']}, but the agent called "
           f"{want_path}: the \"tool\" of each step, in order." + hints(1), see=TASK1)
    expect(first["checks"] == ref_end_state(ticket("T-101"), first["ledger"]) and first["passed"] is True,
           f"run_once() on T-101 gave back checks {first['checks']} and passed {first['passed']!r}, "
           "but the run left the expected end state: every check True, and passed True."
           + hints(1), see=END_STATE)


def test_the_end_state_comes_from_the_ledger():
    """a refund the agent asked for, but that failed, isn't in the end state"""
    e = evals()
    with fake() as (llm, client):
        record = run(e, "run_once", client, MODEL, ticket("T-102"), e.Hooks(fail_at="issue_refund:1"),
                     task=1, see=TASK1)
    expect_record(record, "run_once()", TASK1, 1)
    refunds = record["ledger"]["refunds"]
    if refunds or record["checks"]["refunds"] is not False:
        fail("On T-102, with the refund made to fail (Hooks(fail_at=\"issue_refund:1\")), the agent "
             "still replied \"I've refunded $12.50\", and nothing reached the ledger. Your run_once() "
             f"gave back the refunds {refunds!r:.120} and \"refunds\" {record['checks']['refunds']!r}: it "
             "graded what the agent ASKED for (its steps), not what the desk holds. Grade "
             "ledger(db), the outcome, not the transcript." + hints(1), see=GRADES)


def test_run_once_ignores_the_terminal():
    """run_once() without hooks uses Hooks(), so a FAIL_AT in the terminal doesn't get in"""
    e = evals()
    with fake() as (llm, client):
        os.environ["FAIL_AT"] = "lookup_order:1:timeout"
        try:
            record = run(e, "run_once", client, MODEL, ticket("T-104"), task=1, see=TASK1)
        finally:
            os.environ.pop("FAIL_AT", None)
    failed = [s for s in record["steps"] if isinstance(s["result"], str) and s["result"].startswith("Error:")]
    expect(not failed,
           "With FAIL_AT=lookup_order:1:timeout set in the terminal, run_once() on T-104 had a "
           "failing lookup. build_agent() reads CRASH_AT and FAIL_AT from the environment unless you "
           "give it hooks: pass hooks=hooks or Hooks(), so an eval run is only faulted on purpose."
           + hints(1), see=TASK1)


def test_run_suite_and_success():
    """run_suite() runs every ticket 3 times in a row; success_by_ticket() gives each one's share"""
    e = evals()
    tickets = load_tickets()
    with fake() as (llm, client):
        records = run(e, "run_suite", client, MODEL, tickets, task=1, see=TASK1)
        expect_answered(llm, TASK1, 1)
        expect_runs_in_order(llm, RUNS, 1)
    expect(isinstance(records, list) and len(records) == 45,
           f"run_suite() on the 15 tickets gave back {len(records) if isinstance(records, list) else records!r} "
           "record(s). It should give back 45: 3 runs of each ticket." + hints(1), see=TASK1)
    order = [(r.get("ticket_id"), r.get("run")) for r in records]
    want = [(t["id"], n) for t in tickets for n in (1, 2, 3)]
    expect(order == want,
           f"run_suite()'s records start {order[:4]}, but they should be each ticket's runs in a "
           f"row, numbered from 1: {want[:4]}..." + hints(1), see=RUNS)
    for record in records:
        expect_record(record, "run_suite()", TASK1, 1, keys=("ticket_id", "run", "path", "ledger", "checks", "passed"))
    by_id = {t["id"]: t for t in tickets}
    for record in records:
        want_checks = ref_end_state(by_id[record["ticket_id"]], record["ledger"])
        expect(record["checks"] == want_checks,
               f"{record['ticket_id']} run {record['run']}: your checks are {record['checks']}, but "
               f"the ledger it left gives {want_checks}." + hints(1), see=END_STATE)
    passed = sum(r["passed"] for r in records)
    expect(passed == 33,
           f"{passed} of the 45 runs passed, but the fake model's runs pass 33 of 45. Each ticket's "
           "runs must count 1, 2, 3 on a fresh fake model: run them one after the other."
           + hints(1), see=RUNS)
    rates = run(e, "success_by_ticket", records, task=1, see=TASK1)
    expect(isinstance(rates, dict) and set(rates) == set(by_id),
           f"success_by_ticket() should give back every ticket's share, by ticket id, but gave back "
           f"{rates!r:.150}." + hints(1), see=RUNS)
    for ticket_id, want_rate in (("T-101", 1.0), ("T-106", 2 / 3), ("T-113", 0.0)):
        got = rates[ticket_id]
        if isinstance(got, (int, float)) and got != want_rate and abs(got - want_rate) < 0.01:
            fail(f"success_by_ticket() says {ticket_id} passed {got!r} of its runs: that's "
                 f"{want_rate!r} rounded. Give back the share exactly (2 of 3 is 2 / 3), and "
                 "leave the rounding to the report, which prints it." + hints(1), see=RUNS)
        expect(abs(got - want_rate) < 1e-9,
               f"success_by_ticket() says {ticket_id} passed {rates[ticket_id]!r} of its runs, but "
               f"it passed {want_rate:.3f}: the runs that passed, divided by its runs." + hints(1), see=RUNS)
