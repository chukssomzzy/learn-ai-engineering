"""Recover from faults"""

from _checks import (FAULTS, MODEL, TASK3, evals, expect_answered, expect_record, fake, hints, run,
                     ticket)

from course.testing import expect, fail


def test_run_faulted():
    """run_faulted() runs each ticket once per fault, each run with Hooks of its own"""
    e = evals()
    tickets = [ticket("T-104"), ticket("T-110")]
    with fake() as (llm, client):
        records = run(e, "run_faulted", client, MODEL, tickets, task=3, see=TASK3)
        expect_answered(llm, TASK3, 3)
    expect(isinstance(records, list) and len(records) == 4,
           f"run_faulted() on T-104 and T-110 with the two FAULTS gave back "
           f"{len(records) if isinstance(records, list) else records!r} record(s): it should be 4, "
           "each ticket once per fault." + hints(3), see=TASK3)
    order = [(r.get("ticket_id"), r.get("fault")) for r in records]
    want = [(t["id"], f) for t in tickets for f in e.FAULTS]
    expect(order == want,
           f"run_faulted()'s records are {order}, but they should be {want}: for each ticket, a run "
           "with each fault, and a \"fault\" key saying which." + hints(3), see=TASK3)
    for record in records:
        expect_record(record, "run_faulted()", TASK3, 3, keys=("ticket_id", "fault", "fired", "path", "steps", "passed", "checks"))
    fired = [r["fired"] for r in records]
    seen = set()
    reused = False
    for record in records:
        if not record["fired"] and record["fault"] in seen:
            reused = True
        seen.add(record["fault"])
    if reused or fired[1:2] == [False]:
        fail("A fault fired in one run but not when the same fault ran again. FAIL_AT counts a tool's calls per Hooks object, "
             "so a Hooks used again has already counted its first lookup: give each run its own, "
             "Hooks(fail_at=fault)." + hints(3), see=TASK3)
    expect(fired == [True] * 4,
           f"run_faulted()'s \"fired\" values are {fired}, but every fault fired: each run's "
           "first lookup_order failed. A fault fired when a step of that tool has a result that is a "
           "string starting \"Error:\"." + hints(3), see=TASK3)
    passed = [r["passed"] for r in records]
    expect(passed == [True, True, False, False],
           f"run_faulted()'s \"passed\" values are {passed}, but on the fake model T-104 recovers "
           "(it looks the order up again) and T-110 gives up (it escalates instead of refunding): "
           "[True, True, False, False]. Grade each run with run_once()'s checks." + hints(3), see=TASK3)
    rate = run(e, "recovery_rate", records, task=3, see=TASK3)
    expect(rate == 0.5,
           f"recovery_rate() of these runs gave {rate!r}, but 2 of the 4 runs whose fault fired "
           "passed: 0.5." + hints(3), see=TASK3)


def test_a_fault_that_never_fires():
    """a fault whose tool call never comes doesn't count as fired"""
    e = evals()
    with fake() as (llm, client):
        records = run(e, "run_faulted", client, MODEL, [ticket("T-104")], faults=("search_kb:2:timeout",),
                      task=3, see=TASK3)
    expect(len(records) == 1 and records[0].get("fired") is False,
           f"run_faulted() with faults=(\"search_kb:2:timeout\",) on T-104 said fired is "
           f"{records[0].get('fired')!r}. T-104 searches once, so the second search never comes and "
           "nothing failed: fired should be False. Use the faults parameter, and look at the steps "
           "of THAT tool." + hints(3), see=TASK3)


def test_fired_looks_at_the_faults_tool():
    """a failure of another tool doesn't make the fault's tool fired"""
    e = evals()
    fault = "lookup_order:2:timeout,search_kb:1:timeout"
    with fake() as (llm, client):
        records = run(e, "run_faulted", client, MODEL, [ticket("T-104")], faults=(fault,),
                      task=3, see=TASK3)
    failed = [s["tool"] for s in records[0]["steps"]
              if isinstance(s["result"], str) and s["result"].startswith("Error:")]
    expect(failed == ["search_kb"] and records[0].get("fired") is False,
           f"run_faulted() with faults=({fault!r},) on T-104 said fired is "
           f"{records[0].get('fired')!r}. The fault's tool is lookup_order (the part before the "
           "first colon), and T-104 looks its order up only once, so the second lookup never "
           "fails. Another tool failed (search_kb), but that isn't this fault's tool: look only at "
           "the steps of the fault's tool." + hints(3), see=TASK3)


def test_recovery_rate():
    """recovery_rate() counts only the runs whose fault fired"""
    e = evals()
    recs = [{"fired": True, "passed": True}, {"fired": False, "passed": True},
            {"fired": True, "passed": False}, {"fired": False, "passed": False},
            {"fired": True, "passed": True}]
    got = run(e, "recovery_rate", recs, task=3, see=FAULTS)
    if got == 0.6:
        fail("recovery_rate() gave 0.6: the share of ALL runs that passed. A run whose fault never "
             "fired tells you nothing about recovery: count only the runs with fired True."
             + hints(3), see=FAULTS)
    if isinstance(got, float) and got != 2 / 3 and abs(got - 2 / 3) < 0.01:
        fail(f"recovery_rate() gave {got!r}: that's 2 / 3 rounded. Give back the share exactly, "
             "and leave the rounding to the report." + hints(3), see=FAULTS)
    expect(got is not None and abs(got - 2 / 3) < 1e-9,
           f"recovery_rate() gave {got!r}, but 2 of the 3 runs whose fault fired passed: 0.667."
           + hints(3), see=FAULTS)
    none = run(e, "recovery_rate", [{"fired": False, "passed": True}], task=3, see=FAULTS)
    expect(none is None,
           f"recovery_rate() of runs where no fault fired gave {none!r}: it should be None, since "
           "there's nothing to measure (and no division by zero)." + hints(3), see=FAULTS)
