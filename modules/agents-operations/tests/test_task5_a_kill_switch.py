"""A kill switch"""

import json

from _checks import (KILL, TASK5, call, expect, fake, leashed_run, ledger, open_desk, ops, scratch,
                     short)


def task5(module, name, *args, **kwargs):
    return call(module, name, *args, task="Task 5", see=KILL, **kwargs)


def test_pause_resume_and_paused():
    """pause() and resume() flip a switch in the controls table, with an audit row each"""
    module = ops()
    db = open_desk()
    expect(task5(module, "paused", db, "issue_refund") is None,
           "paused(db, \"issue_refund\") on a new desk should be None: nothing is paused.", see=KILL)
    task5(module, "pause", db, "issue_refund", "refunds on hold")
    got = task5(module, "paused", db, "issue_refund")
    expect(got == "refunds on hold",
           f"After pause(db, \"issue_refund\", \"refunds on hold\"), paused(db, \"issue_refund\") gave "
           f"{got!r}; expected the reason, 'refunds on hold'.", see=KILL)
    other = task5(module, "paused", db, "search_kb")
    expect(other is None,
           f"With only issue_refund paused, paused(db, \"search_kb\") gave {other!r}; expected None.",
           see=KILL)
    row = db.execute("SELECT paused, reason FROM controls WHERE name = 'issue_refund'").fetchone()
    expect(row is not None and row["paused"] == 1,
           "pause() should write the switch into the desk's controls table (name, paused = 1, "
           "reason), so every run and every process sees it.", see=KILL)
    task5(module, "pause", db, "*", "incident 42")
    got = task5(module, "paused", db, "search_kb")
    expect(got == "incident 42",
           f"With the whole agent paused (\"*\"), paused(db, \"search_kb\") gave {got!r}; expected "
           "'incident 42': \"*\" pauses every tool.", see=KILL)
    task5(module, "pause", db, "*", "incident 43")
    got = task5(module, "paused", db, "*")
    expect(got == "incident 43",
           f"Pausing \"*\" a second time, with a new reason, then paused(db, \"*\") gave {got!r}; "
           "expected the new reason: update the row that's there (ON CONFLICT ... DO UPDATE).",
           see=KILL)
    task5(module, "resume", db, "*")
    task5(module, "resume", db, "issue_refund")
    left = [task5(module, "paused", db, name) for name in ("*", "issue_refund", "search_kb")]
    expect(left == [None, None, None],
           f"After resume(db, \"*\") and resume(db, \"issue_refund\"), paused() gave {left}; expected "
           "None for each.", see=KILL)
    actions = [(r["actor"], r["action"]) for r in db.execute("SELECT actor, action FROM audit ORDER BY id")]
    flips = [a for a in actions if a[1] in ("pause", "resume")]
    expect(len(flips) == 5 and all(actor == "operator" for actor, _ in flips),
           f"The audit trail has {flips}; expected 5 rows, actor \"operator\", action \"pause\" or "
           "\"resume\", one per flip of a switch: who stopped the agent, and why, is on record.",
           see=KILL)


def test_a_paused_agent_calls_no_model():
    """With the whole agent paused, a run stops before its first model call"""
    module = ops()
    db = open_desk()
    task5(module, "pause", db, "*", "incident 42")
    with fake() as (llm, client):
        result, _ = leashed_run(module, client, "T-101", budget=module.BUDGET, db=db, task="Task 5",
                                see=TASK5)
        calls = len(llm.model_requests)
    expect(calls == 0 and result.get("stopped") == "paused",
           f"With \"*\" paused, T-101 made {calls} model call(s) and ended {result['answer'][:120]!r}; "
           "it should make none: agent_step() checks paused(db, \"*\") first, and wraps up with the "
           "reason \"paused: incident 42\".", see=TASK5)
    escalations = ledger(db)["escalations"]
    expect(len(escalations) == 1 and "incident 42" in escalations[0]["note"],
           f"The paused run left {len(escalations)} escalation(s); expected one, whose note gives "
           "the reason, so the ticket isn't lost while the agent is off.", see=TASK5)


def test_a_paused_tool_fails_and_the_run_goes_on():
    """A paused search gives the model an error, and the run carries on without it"""
    module = ops()
    db = open_desk()
    task5(module, "pause", db, "search_kb", "search index rebuilding")
    with fake() as (llm, client):
        result, _ = leashed_run(module, client, "T-105", budget=module.BUDGET, db=db, task="Task 5",
                                see=TASK5)
    searches = [s for s in result["steps"] if s["tool"] == "search_kb"]
    expect(searches and all(str(s["result"]).startswith("Error: search_kb is paused") for s in searches),
           f"With search_kb paused, T-105's search gave back {short([s['result'] for s in searches])}; "
           "expected an error that starts \"Error: search_kb is paused\" (f\"Error: {name} {PAUSED} "
           "({why}).\"), from blocked(), instead of running the tool.", see=KILL)
    expect(result.get("stopped") == "" and len(ledger(db)["replies"]) == 1,
           f"T-105 ended {result['answer'][:120]!r}; a paused tool isn't a stop: the model gets the "
           "error and carries on (here, it still replies).", see=KILL)


def test_the_switch_works_mid_run():
    """Flipped while a run waits at its approval, the switch stops the refund, and it goes to a person"""
    module = ops()
    path = scratch("a3-kill-") / "desk.db"
    db = open_desk(path)
    operator = open_desk(path)  # a second connection, as an operator's terminal would have

    def decide(request):
        task5(module, "pause", operator, "issue_refund", "refunds on hold")
        return {"action": "approve"}

    with fake() as (llm, client):
        result, _ = leashed_run(module, client, "T-101", budget=module.BUDGET, db=db, decide=decide,
                                task="Task 5", see=TASK5)
    snap = ledger(db)
    expect(snap["refunds"] == [],
           f"The refund was approved, then issue_refund was paused before it ran, and the ledger "
           f"still has {snap['refunds']}. run_calls() should check paused(db, name) for every call, "
           "at the moment it runs, reading the controls table each time.", see=KILL)
    notes = [e["note"] for e in snap["escalations"]]
    expect(any("O-1001" in note and "39" in note for note in notes),
           f"The blocked refund left escalations {short(notes)}; expected one that names the order "
           "(O-1001) and the amount ($39.0), so a person can refund it by hand.", see=KILL)
    refunds = [st for st in result["steps"] if st["tool"] == "issue_refund"]
    said = str(refunds[0]["result"]) if refunds else ""
    expect(said.startswith("Error: issue_refund is paused"),
           f"The blocked refund's step gave back {said[:160]!r}; it should start \"Error: issue_refund "
           "is paused\" (f\"Error: {name} {PAUSED} ({why}).\"), from blocked().", see=KILL)
    expect("person" in said.lower(),
           f"The blocked refund's result, {said[:200]!r}, doesn't tell the model the refund went to a "
           "person, so it may tell the customer it refunded them. Add a sentence that says so, for "
           "example \"The refund was escalated to a person instead.\"", see=KILL)
    rows = [json.loads(r["detail"]) for r in db.execute("SELECT detail FROM audit WHERE action = 'pause'")]
    expect(rows and rows[-1].get("name") == "issue_refund",
           f"The audit trail's pause rows are {rows}; pause() should record the name and the reason.",
           see=KILL)
