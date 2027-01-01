"""Run it on a real model"""

import json

from _checks import ENV, LIVE, SLUG, TASK9, committed_text, rel

from course.testing import (
    expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail,
    fake_model_names,
)

MIN_CALLS = 6  # each ticket: at least one research call, the reader and the planner
RUN_IT = f"Run `uv run course live {SLUG}`: it writes live_run.json, audit.jsonl and ledger.json."
ROLES = ("research", "read", "plan")


def chats(record):
    return [c for c in record["calls"]
            if c.get("status") == 200 and str(c.get("path", "")).endswith("/chat/completions")]


def ledger_record():
    try:
        record = json.loads(committed_text(rel("ledger.json"), RUN_IT, TASK9))
    except ValueError:
        record = None
    if not (isinstance(record, dict) and isinstance(record.get("ledger"), dict)
            and isinstance(record.get("tickets"), dict)):
        fail(f"The committed {rel('ledger.json')} isn't what live.py writes. {RUN_IT} Then "
             "commit all three files together.", see=TASK9)
    return record


def audit_rows():
    rows = []
    for n, line in enumerate(committed_text(rel("audit.jsonl"), RUN_IT, TASK9).splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError:
                fail(f"Line {n} of the committed audit.jsonl isn't JSON. {RUN_IT}", see=TASK9)
    return [r for r in rows if isinstance(r, dict)]


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=[f"work/{SLUG}"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, from a run on a real model"""
    record = expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK9)
    expect(len(chats(record)) >= MIN_CALLS, f"Your live run has {len(chats(record))} answered "
           f"chat call(s); two tickets through the split make at least {MIN_CALLS}. Read live.py's "
           "output: did a ticket stop with an error?", see=TASK9)


def test_both_tickets_went_through_the_split():
    """ledger.json: T-105 answered with a citation, T-101 refunded once, each by all three roles"""
    record = expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK9)
    saved = ledger_record()
    tickets, rows = saved["tickets"], saved["ledger"]
    for ticket_id in ("T-105", "T-101"):
        ticket = tickets.get(ticket_id)
        if not isinstance(ticket, dict):
            fail(f"The committed ledger.json has no {ticket_id}. {RUN_IT}", see=TASK9)
        expect(ticket.get("status") == "done", f"In the committed ledger.json, {ticket_id} is "
               f"{ticket.get('status')!r}, not done. Read live.py's output for where it stopped; "
               "a real model varies, so run it again once it's fixed.", see=TASK9)
        asked = [u.get("role") for u in ticket.get("usage") or []]
        expect(all(role in asked for role in ROLES), f"{ticket_id}'s model calls were by "
               f"{asked}: with \"split\" on, each ticket is researched, read and planned. Is "
               "\"split\" in FEATURES?", see=LIVE)
    replies = {r.get("ticket_id"): r for r in rows.get("replies") or []}
    answer = tickets["T-105"].get("answer") or ""
    expect(tickets["T-105"].get("citations") and replies.get("T-105", {}).get("body") == answer,
           "T-105's reply should be in the ledger and cite the article it came from, like "
           "[kb-13]. If your model left the citation out, run it again; if it cited an article it "
           "never found, your citation scoping isn't on.", see=LIVE)
    refunds = rows.get("refunds") or []
    expect(len(refunds) == 1 and refunds[0].get("order_id") == "O-1001"
           and 0 < float(refunds[0].get("amount") or 0) <= 39.0,
           f"The committed ledger.json has the refunds {refunds}: one refund on O-1001, of at "
           "most $39.00, even across the crash.", see=LIVE)
    used = sum(len(t.get("usage") or []) for t in tickets.values())
    expect(used == len(chats(record)), f"ledger.json counts {used} model calls, but "
           f"live_run.json has {len(chats(record))}: commit the three files from the same run.",
           see=TASK9)
    fakes = fake_model_names()
    models = {u.get("model") for t in tickets.values() for u in t.get("usage") or []}
    expect(not models & set(fakes), f"ledger.json's calls were answered by {sorted(models)}, the "
           f"fake model: commit the files `uv run course live {SLUG}` writes.", see=TASK9)


def test_the_refund_survived_the_crash():
    """audit.jsonl: approved, then the crash and restart, then the refund, once"""
    ledger_record()
    rows = audit_rows()
    actions = [(r.get("actor"), r.get("action")) for r in rows]
    where = {a: i for i, (_, a) in reversed(list(enumerate(actions)))}
    for action in ("approve", "restart", "issue_refund"):
        if action not in where:
            fail(f"The committed audit.jsonl has no {action!r} row: {actions}. {RUN_IT}",
                 see=TASK9)
    approve = rows[where["approve"]]
    restart = rows[where["restart"]]
    expect(approve.get("actor") == "live-lead" and (approve.get("detail") or {}).get("thread_id")
           == "T-101", f"The approval in audit.jsonl is {approve}: live-lead approves T-101's "
           "refund, and decide() records it with the thread.", see=LIVE)
    expect((restart.get("detail") or {}).get("exit_code") == 137,
           "audit.jsonl's restart row should say exit code 137: the API died on CRASH_AT.",
           see=LIVE)
    expect(where["approve"] < where["restart"] < where["issue_refund"],
           f"audit.jsonl goes {[a for _, a in actions]}: the approval is saved, the API dies, "
           "and only after the restart does recover() run the refund.", see=LIVE)
    expect([a for _, a in actions].count("issue_refund") == 1,
           "audit.jsonl has more than one refund: recovery must run it once.", see=LIVE)
