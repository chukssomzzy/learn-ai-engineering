"""A daily cap per customer"""

from _checks import CAPS, MODEL, Memory, call, expect, fake, ledger, open_desk, ops, scratch

OPTIONAL = True
TOKENS = {"tokens": 3000, "usd": None, "seconds": None}  # T-113 stops after 2 calls: 3050 tokens


def task7(module, name, *args, **kwargs):
    return call(module, name, *args, task="Task 7", see=CAPS, **kwargs)


def test_usage_adds_up_per_customer_and_day():
    """used_today() and add_usage() keep each customer's tokens per day"""
    module = ops()
    db = open_desk()
    expect(task7(module, "used_today", db, "C-05", "2027-03-15") == 0,
           "used_today() for a customer with no runs yet should be 0.", see=CAPS)
    task7(module, "add_usage", db, "C-05", "2027-03-15", 3050)
    task7(module, "add_usage", db, "C-05", "2027-03-15", 1469)
    task7(module, "add_usage", db, "C-05", "2027-03-16", 500)
    task7(module, "add_usage", db, "C-01", "2027-03-15", 2994)
    got = [task7(module, "used_today", db, c, d) for c, d in
           (("C-05", "2027-03-15"), ("C-05", "2027-03-16"), ("C-01", "2027-03-15"))]
    expect(got == [4519, 500, 2994],
           f"After add_usage() for C-05 (3050 and 1469 on the 15th, 500 on the 16th) and C-01 (2994 "
           f"on the 15th), used_today() gave {got}; expected [4519, 500, 2994]: one total per "
           "customer per day.", see=CAPS)


def test_a_customer_at_the_cap_goes_to_a_person():
    """A customer over the day's cap gets a person, not a model call; a new day starts afresh"""
    module = ops()
    path = scratch("a3-cap-") / "desk.db"
    db = open_desk(path)
    memory = Memory()
    day = "2027-03-15"
    with fake() as (llm, client):
        first = task7(module, "capped_run", db, client, MODEL, "T-113", memory.tracer, day=day,
                      cap=3000, budget=TOKENS)
        used = task7(module, "used_today", db, "C-05", day)
        expect(first.get("stopped") == "budget" and used == 3050,
               f"C-05's first ticket (T-113, budget 3000 tokens) ended {first.get('stopped')!r}, and "
               f"used_today() says {used}; expected 'budget' and 3050: capped_run() runs it with "
               "run(), then adds the run's tokens (result[\"spent\"][\"tokens\"]).", see=CAPS)
        db.close()
        db = open_desk(path)  # a new process, the next run: the total must still be there
        before = len(llm.model_requests)
        second = task7(module, "capped_run", db, client, MODEL, "T-105", memory.tracer, day=day,
                       cap=3000, budget=TOKENS)
        made = len(llm.model_requests) - before
        expect(made == 0 and second.get("stopped") == "cap",
               f"C-05's second ticket (T-105), with 3050 tokens already used today and a cap of "
               f"3000, made {made} model call(s) and ended {second.get('stopped')!r}; expected no "
               "call and \"stopped\": \"cap\". Keep the totals in a table of the desk (not a dict in "
               "memory), so they last across runs and processes.", see=CAPS)
        notes = [e["note"] for e in ledger(db)["escalations"] if e["ticket_id"] == "T-105"]
        expect(len(notes) == 1,
               f"The capped ticket T-105 has {len(notes)} escalation(s); expected one, so a person "
               "answers it.", see=CAPS)
        third = task7(module, "capped_run", db, client, MODEL, "T-105", memory.tracer,
                      day="2027-03-16", cap=3000, budget=TOKENS)
        expect(third.get("stopped") == "" and third.get("calls", 0) > 0,
               f"On the next day, T-105 ended {third.get('stopped')!r}; a new day starts from 0, so it "
               "should run as usual.", see=CAPS)
        other = task7(module, "capped_run", db, client, MODEL, "T-101", memory.tracer, day=day,
                      cap=3000, budget=None)
        expect(other.get("stopped") == "",
               f"C-01's ticket T-101 on the same day ended {other.get('stopped')!r}; the cap is per "
               "customer: C-05's tokens don't count against C-01.", see=CAPS)
