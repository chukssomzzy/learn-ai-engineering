"""A budget per run"""

from _checks import (BUDGETS, LOOP_USAGE, MODEL, TASK1, WRAP_UP, Memory, call, expect, fake,
                     leashed_run, ledger, open_desk, ops, step, usage)

T113_TOOLS = ["get_ticket", "lookup_order"]  # what T-113 does in its first two calls


def test_cost_of_one_call():
    """cost() prices one model call from PRICES, and knows when it can't"""
    module = ops()
    expect(module.PRICES.get(MODEL) == (0.30, 2.50),
           f"PRICES[{MODEL!r}] is {module.PRICES.get(MODEL)!r}; keep the starter's (0.30, 2.50) "
           "for the fake model (add your own models beside it).", see=BUDGETS)
    got = call(module, "cost", usage(*LOOP_USAGE), task="Task 1", see=BUDGETS)
    want = (1500 * 0.30 + 25 * 2.50) / 1_000_000
    expect(isinstance(got, float) and abs(got - want) < 1e-12,
           f"cost() of a course-model call with 1500 prompt and 25 completion tokens gave "
           f"{got!r}; it should be {want} dollars: prompt tokens at the input price plus "
           "completion tokens at the output price, and PRICES are per MILLION tokens.", see=BUDGETS)
    unknown = call(module, "cost", usage(1500, 25, model="llama3.2:3b"), task="Task 1", see=BUDGETS)
    expect(unknown is None,
           f"cost() of a call to a model PRICES doesn't list gave {unknown!r}; give back None: a "
           "made-up 0 would let that model spend without limit under a dollar budget.", see=BUDGETS)


def test_spent_adds_up_the_run():
    """spent() adds up a run's calls, tokens and dollars from state["usage"]"""
    module = ops()
    state = {"usage": [usage(1500, 25), usage(700, 60)], "steps": [], "messages": []}
    got = call(module, "spent", state, task="Task 1", see=BUDGETS)
    want_usd = (2200 * 0.30 + 85 * 2.50) / 1_000_000
    expect(isinstance(got, dict) and got.get("calls") == 2 and got.get("tokens") == 2285,
           f"spent() of two calls (1525 and 760 tokens) gave {got!r}; expected \"calls\": 2 and "
           "\"tokens\": 2285, each call's total_tokens added up.", see=BUDGETS)
    expect(isinstance(got.get("usd"), float) and abs(got["usd"] - want_usd) < 1e-12,
           f"spent()'s \"usd\" was {got.get('usd')!r}; expected {want_usd}, the cost() of each call "
           "added up.", see=BUDGETS)
    mixed = {"usage": [usage(1500, 25), usage(700, 60, model="llama3.2:3b")]}
    got = call(module, "spent", mixed, task="Task 1", see=BUDGETS)
    expect(got.get("usd") is None and got.get("tokens") == 2285,
           f"With one call to a model that has no price, spent() gave {got!r}; \"usd\" should be "
           "None (the cost isn't known), and tokens still count.", see=BUDGETS)
    empty = call(module, "spent", {"usage": []}, task="Task 1", see=BUDGETS)
    expect(empty == {"calls": 0, "tokens": 0, "usd": 0},
           f"spent() before any call gave {empty!r}; expected {{'calls': 0, 'tokens': 0, 'usd': 0}}.",
           see=BUDGETS)


def test_over_budget_names_the_limit():
    """over_budget() says which limit a run has reached, and ignores the ones that don't apply"""
    module = ops()
    spend = {"calls": 4, "tokens": 6100, "usd": 0.00205}
    cases = [
        ({"tokens": 6100, "usd": None, "seconds": None}, 0, True, "a token budget of exactly 6100"),
        ({"tokens": 6101, "usd": None, "seconds": None}, 0, False, "a token budget of 6101"),
        ({"tokens": None, "usd": 0.002, "seconds": None}, 0, True, "a dollar budget of $0.002"),
        ({"tokens": None, "usd": 0.003, "seconds": None}, 0, False, "a dollar budget of $0.003"),
        ({"tokens": None, "usd": None, "seconds": 30}, 31.5, True, "31.5 s against 30 s"),
        ({"tokens": None, "usd": None, "seconds": 30}, 12.0, False, "12 s against 30 s"),
        ({"tokens": None, "usd": None, "seconds": None}, 999, False, "no limits at all"),
    ]
    for budget, seconds, stops, what in cases:
        got = call(module, "over_budget", spend, budget, seconds, task="Task 1", see=BUDGETS)
        if stops:
            expect(isinstance(got, str) and got.startswith("budget: "),
                   f"over_budget({spend}, {budget}, {seconds}) gave {got!r}, for {what}; it should "
                   "give a reason that starts \"budget: \" (reached counts: stop at the limit).",
                   see=BUDGETS)
        else:
            expect(got is None,
                   f"over_budget({spend}, {budget}, {seconds}) gave {got!r}, for {what}; it should "
                   "give None: the run is within every limit that applies (None means no limit).",
                   see=BUDGETS)
    unknown = call(module, "over_budget", {"calls": 4, "tokens": 6100, "usd": None},
                   {"tokens": None, "usd": 0.001, "seconds": None}, 0, task="Task 1", see=BUDGETS)
    expect(unknown is None,
           f"With the cost unknown (\"usd\": None) and only a dollar limit, over_budget() gave "
           f"{unknown!r}; it should give None: a dollar limit can't judge a cost nobody knows (that's "
           "why the budget has tokens too).", see=BUDGETS)


def test_wrap_up_reports_what_the_run_did():
    """wrap_up() escalates with a note that says why the run stopped and what it did"""
    module = ops()
    db = open_desk()
    leash = module.Leash(db, MODEL, module.BUDGET, Memory().tracer)
    steps = [step("get_ticket", {"ticket_id": "T-114"}, {"id": "T-114"}),
             step("search_kb", {"query": "filter"}, []), step("search_kb", {"query": "filter safe"}, []),
             step("lookup_order", {"order_id": "O-1014"}, {"id": "O-1014"})]
    state = {"ticket_id": "T-114", "steps": steps, "messages": [], "usage": []}
    reason = "budget: 7000 tokens used, and the budget is 6000"
    got = call(module, "wrap_up", leash, state, reason, task="Task 1", see=WRAP_UP)
    want = (f"Stopped: {reason}. Done so far: get_ticket, search_kb x2, lookup_order. "
            "A person takes it from here.")
    expect(got == {"messages": [{"role": "assistant", "content": want}]},
           f"wrap_up() after get_ticket, search_kb twice and lookup_order gave back {got!r}; expected "
           f"{{'messages': [{{'role': 'assistant', 'content': {want!r}}}]}}: the reason, then each tool "
           "the run called, in the order it first called it, with \" xN\" when it called it N times "
           "(count the run's own steps).", see=WRAP_UP)
    notes = [e["note"] for e in ledger(db)["escalations"]]
    expect(notes == [want],
           f"After wrap_up(), the ledger's escalations are {notes}; expected one, with the same note: "
           "wrap_up() escalates the ticket so a person takes it over, never a silent stop.",
           see=WRAP_UP)
    empty = call(module, "wrap_up", module.Leash(open_desk(), MODEL, module.BUDGET, Memory().tracer),
                 dict(state, steps=[]), "paused: incident 42", task="Task 1", see=WRAP_UP)
    content = (empty.get("messages") or [{}])[0].get("content", "") if isinstance(empty, dict) else ""
    expect("Done so far: nothing." in content,
           f"wrap_up() of a run with no steps ended {content!r}; it should say \"Done so far: nothing.\"",
           see=WRAP_UP)


def check_stopped_run(result, db, requests, reason_word, see):
    calls = len(requests)
    expect(calls == 2,
           f"With that budget, T-113 should stop after 2 model calls (3050 tokens, or $0.001025, "
           f"is over it), but the fake got {calls}. agent_step() must check the budget BEFORE it "
           "calls the model: if spent(state) is over, call wrap_up() instead of node(state).", see=see)
    answer = result["answer"]
    expect(answer.startswith(f"Stopped: {reason_word}"),
           f"The stopped run's answer was {answer[:160]!r}; it should be wrap_up()'s note, which "
           f"starts \"Stopped: \" and then the reason, \"{reason_word}: ...\".", see=WRAP_UP)
    expect(result.get("stopped") == "budget",
           f"run()'s \"stopped\" was {result.get('stopped')!r}, not 'budget': the given stopped() "
           "reads it from an answer that starts \"Stopped: budget: \".", see=WRAP_UP)
    escalations = ledger(db)["escalations"]
    expect(len(escalations) == 1 and escalations[0]["note"] == answer,
           f"The ledger has {len(escalations)} escalation(s) after the stop; wrap_up() should escalate "
           "the ticket once, with the same note it ends the run with, so a person takes it over: "
           "never a silent stop.", see=WRAP_UP)
    missing = [tool for tool in T113_TOOLS if tool not in answer]
    expect(not missing,
           f"The wrap-up note doesn't say the run did {', '.join(missing)}: {answer[:160]!r}. List "
           "what it did (\"Done so far: get_ticket, lookup_order\").", see=WRAP_UP)


def test_a_token_budget_stops_the_run_with_a_wrap_up():
    """A run stops before the call that would go past its token budget, and hands over"""
    module = ops()
    with fake() as (llm, client):
        result, db = leashed_run(module, client, "T-113",
                                 budget={"tokens": 3000, "usd": None, "seconds": None})
        requests = list(llm.model_requests)
    check_stopped_run(result, db, requests, "budget", BUDGETS)
    expect(ledger(db)["replies"] == [],
           "The stopped run sent the customer a reply; a wrap-up only escalates: the person who "
           "takes it over answers.", see=WRAP_UP)


def test_a_dollar_budget_stops_the_run_too():
    """A run stops at its dollar budget, priced from each reply's usage"""
    module = ops()
    with fake() as (llm, client):
        result, db = leashed_run(module, client, "T-113",
                                 budget={"tokens": None, "usd": 0.001, "seconds": None})
        requests = list(llm.model_requests)
    check_stopped_run(result, db, requests, "budget", BUDGETS)


def test_a_run_within_its_budget_finishes():
    """A run within its budget finishes as the agent would without a leash"""
    module = ops()
    with fake() as (llm, client):
        result, db = leashed_run(module, client, "T-101", budget=module.BUDGET)
        calls = len(llm.model_requests)
    snap = ledger(db)
    expect(calls == 5 and result.get("stopped") == "" and not result["answer"].startswith("Stopped"),
           f"T-101 within the budget made {calls} model call(s) and ended {result['answer'][:120]!r}; "
           "it should finish on its own in 5 calls. Is agent_step() giving back node(state)'s update "
           "when the run is within budget?", see=TASK1)
    expect([(r["order_id"], r["amount"]) for r in snap["refunds"]] == [("O-1001", 39.0)]
           and len(snap["replies"]) == 1 and snap["escalations"] == [],
           f"T-101 within the budget left {snap['refunds']} refunds, {len(snap['replies'])} "
           f"reply(s) and {len(snap['escalations'])} escalation(s); expected the $39.00 refund and "
           "one reply, nothing escalated.", see=TASK1)
