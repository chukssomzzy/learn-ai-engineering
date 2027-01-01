"""Only the right person, on the record"""

import json
from datetime import datetime, timedelta, timezone

from _checks import (
    EXPIRY, TASK5, WHO, api_client, course, drive_ok, expect_status, fail, loaded, model,
    pending_for, post,
)

from course.testing import expect


def audit(c):
    rows = []
    for row in c.rows("audit"):
        try:
            rows.append({**row, "detail": json.loads(row["detail"])})
        except ValueError:
            rows.append({**row, "detail": {}})
    return rows


def test_a_reviewer_key_is_needed():
    """with no key, or a wrong one, the API answers 401 and lists nothing"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102")
        with loaded(c, llm) as m, api_client(m) as (_, _, client):
            for what, headers in (("no key", {}),
                                  ("a wrong key", {"Authorization": "Bearer not-a-key"})):
                listed = client.get("/approvals", headers=headers)
                expect_status(listed, 401, f"GET /approvals with {what}", TASK5)
                expect("bearer" in listed.headers.get("www-authenticate", "").lower(),
                       "A 401 should say how to sign in: the header WWW-Authenticate: Bearer.",
                       see=WHO)
                item = pending_for(client, "T-102")[0]
                decided = client.post("/approvals/T-102", headers=headers,
                                      json={"interrupt_id": item["interrupt_id"],
                                            "action": "approve"})
                expect_status(decided, 401, f"POST /approvals/T-102 with {what}", TASK5)
            expect(not c.refunds(), "A decision with no valid key made the refund.", see=WHO)


def test_only_a_lead_may_decide_a_refund():
    """a support reviewer may not decide a refund; a lead may"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102")
        with loaded(c, llm) as m, api_client(m) as (_, _, client):
            item = pending_for(client, "T-102")[0]
            expect_status(post(client, "T-102", item["interrupt_id"], who="sam"), 403,
                          "sam (role support) approving a refund", WHO)
            expect(not c.refunds(), "sam (support) approved a refund, and it was made.", see=WHO)
            expect_status(post(client, "T-102", item["interrupt_id"], who="lee"), 200,
                          "lee (role lead) approving the refund", WHO)


def test_nobody_approves_their_own_run():
    """the reviewer who started a run may not decide its calls: four eyes"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102", REQUESTED_BY="kim")
        with loaded(c, llm) as m, api_client(m) as (_, _, client):
            item = pending_for(client, "T-102")[0]
            expect(item.get("requested_by") == "kim",
                   "The pause should carry requested_by, who started the run.", see=WHO)
            expect_status(post(client, "T-102", item["interrupt_id"], who="kim"), 403,
                          "kim approving a refund in the run kim started", WHO)
            expect(not c.refunds(), "kim approved the refund in kim's own run, and it was made.",
                   see=WHO)
            expect_status(post(client, "T-102", item["interrupt_id"], who="lee"), 200,
                          "lee approving a refund in kim's run", WHO)


def test_a_decision_names_the_pause_it_decides():
    """a decision with another pause's interrupt id is refused with 409"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102")
        with loaded(c, llm) as m, api_client(m) as (_, _, client):
            expect_status(post(client, "T-102", "0" * 32), 409,
                          "Approving T-102 with an interrupt id that isn't its pause's", TASK5)
            expect(not c.refunds(), "A decision for another pause made the refund: compare "
                   "decision.interrupt_id with the pause's id. A plain decision goes to "
                   "whatever pause waits now.", see=WHO)


def test_a_stale_pause_expires():
    """a pause older than the API's TTL is rejected and answered 410, on the record"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102")
        with loaded(c, llm) as m, api_client(m) as (_, app, client):
            item = pending_for(client, "T-102")[0]
            later = datetime.now(timezone.utc) + timedelta(hours=25)
            app.state.clock = lambda: later
            expect_status(post(client, "T-102", item["interrupt_id"]), 410,
                          "Approving a pause that waited 25 hours (the TTL is 24)", EXPIRY)
            expect(not c.refunds(), "An expired approval made the refund.", see=EXPIRY)
            expect(not pending_for(client, "T-102"), "After it expired, T-102 still waits: "
                   "resume it with a reject whose note says it expired.", see=EXPIRY)
            rows = [r for r in audit(c) if r["action"] == "expire"]
            expect(rows and rows[-1]["detail"].get("interrupt_id") == item["interrupt_id"],
                   "An expiry goes on the record too: an audit row with action \"expire\" and "
                   "the pause's interrupt_id.", see=EXPIRY)


def test_every_decision_is_on_the_record():
    """each decision writes an audit row, with fingerprints of what was shown and what ran,
    before the run resumes"""
    with course() as c, model() as (llm, _):
        drive_ok(c, llm, "run", "T-102")
        with loaded(c, llm) as m, api_client(m) as (_, _, client):
            item = pending_for(client, "T-102")[0]
            edit = {"order_id": "O-1002", "amount": 10.0}
            expect_status(post(client, "T-102", item["interrupt_id"], "edit", who="lee",
                               arguments=edit), 200, "lee editing the refund to $10.00", TASK5)
            rows = audit(c)
            decisions = [r for r in rows if r["actor"] == "lee"]
            if not decisions:
                fail("lee's decision isn't in the audit trail. Before durable.resume(...), "
                     "record(db, reviewer's name, action, detail).", see=EXPIRY)
            row = decisions[0]
            detail = row["detail"]
            expect(row["action"] == "edit", f"lee's row has the action {row['action']!r}, but "
                   "lee edited.", see=EXPIRY)
            fingerprint = m.durable.fingerprint
            expect(detail.get("interrupt_id") == item["interrupt_id"] and
                   detail.get("tool") == "issue_refund",
                   "The row's detail should name the interrupt_id and the tool.", see=EXPIRY)
            expect(detail.get("shown") == fingerprint(item["arguments"]),
                   "detail[\"shown\"] should be fingerprint(...) of the arguments the reviewer "
                   "saw.", see=EXPIRY)
            expect(detail.get("executed") == fingerprint(edit),
                   "detail[\"executed\"] should be fingerprint(...) of the arguments that run: "
                   "for an edit, the new ones.", see=EXPIRY)
            refund = [r for r in rows if r["action"] == "issue_refund"]
            expect(refund and refund[0]["id"] > row["id"],
                   "The decision's row must be written before the run resumes, so a crash "
                   "during the refund still leaves the decision on the record.", see=EXPIRY)
        drive_ok(c, llm, "run", "T-101")
        with loaded(c, llm) as m, api_client(m) as (_, _, client):
            item = pending_for(client, "T-101")[0]
            expect_status(post(client, "T-101", item["interrupt_id"], who="lee"), 200,
                          "lee approving T-101's refund", TASK5)
            approvals = [r for r in audit(c) if r["actor"] == "lee" and r["action"] == "approve"]
            if not approvals:
                fail("lee's approval isn't in the audit trail: every decision gets a row, an "
                     "approval too.", see=EXPIRY)
            shown = m.durable.fingerprint(item["arguments"])
            detail = approvals[0]["detail"]
            expect(detail.get("shown") == shown and detail.get("executed") == shown,
                   f"For an approval, detail[\"executed\"] is {detail.get('executed')!r}, but "
                   "what runs is exactly what the reviewer was shown: both fingerprints should be "
                   "fingerprint(...) of the pause's arguments. (Only a reject runs nothing.)",
                   see=EXPIRY)
