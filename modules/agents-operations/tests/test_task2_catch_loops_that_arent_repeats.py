"""Catch loops that aren't repeats"""

from _checks import (LOOPS, TASK2, UNLIMITED, WRAP_UP, call, expect, fake, leashed_run, ledger, ops,
                     step)

TICKET = {"id": "T-114", "customer": "C-09", "subject": "Warranty", "body": "..."}
KB = [{"id": "kb-03", "title": "Returns"}, {"id": "kb-13", "title": "Warranty"}]
ORDER = {"id": "O-1014", "status": "delivered", "total": 49.0}


def task2(module, name, *args):
    return call(module, name, *args, task="Task 2", see=LOOPS)


def test_words_and_similarity():
    """similarity() says how alike two calls' arguments are, from their words"""
    module = ops()
    got = task2(module, "words", {"query": "Warranty claim, KETTLE O-1014!", "limit": 3})
    expect(got == {"warranty", "claim", "kettle", "o", "1014", "3"},
           f"words({{'query': 'Warranty claim, KETTLE O-1014!', 'limit': 3}}) gave {got!r}; expected "
           "the lowercase words and numbers of the VALUES (not the keys): "
           "{'warranty', 'claim', 'kettle', 'o', '1014', '3'}.", see=LOOPS)
    pairs = [
        ({"query": "kettle warranty claim"}, {"query": "Warranty claim for a kettle"}, 3 / 5),
        ({"order_id": "O-1012"}, {"order_id": "O-1013"}, 1 / 3),
        ({"query": "refund policy"}, {"query": "refund policy"}, 1.0),
        ({"query": "shipping times"}, {"query": "kettle warranty"}, 0.0),
        ({}, {}, 1.0),
    ]
    for a, b, want in pairs:
        got = task2(module, "similarity", a, b)
        expect(isinstance(got, (int, float)) and abs(got - want) < 1e-9,
               f"similarity({a}, {b}) gave {got!r}; expected {want:.3f}: the words both have, over "
               "the words either has (Jaccard), and 1.0 for two calls with no words at all.",
               see=LOOPS)


def test_ping_pong():
    """ping_pong() spots two calls taking turns: A, B, A, B"""
    module = ops()
    a = step("lookup_order", {"order_id": "O-1015"}, ORDER)
    b = step("search_kb", {"query": "late delivery"}, KB)
    b2 = step("search_kb", {"query": "delivery times"}, KB)
    cases = [
        ([a, b, a, b], True, "A, B, A, B"),
        ([step("get_ticket", {"ticket_id": "T-115"}, TICKET), a, b, a, b], True, "get_ticket, then A, B, A, B"),
        ([a, b, a], False, "only three steps"),
        ([a, a, a, a], False, "A, A, A, A (a repeat, not a ping-pong: the near-duplicate rule catches it)"),
        ([a, b, a, b2], False, "A, B, A and a DIFFERENT search"),
        ([a, b, b, a], False, "A, B, B, A"),
    ]
    for steps, want, what in cases:
        got = task2(module, "ping_pong", steps)
        expect(got is want,
               f"ping_pong() gave {got!r} for {what}; expected {want}. Compare the last four steps' "
               "tool AND arguments: the first equal to the third, the second to the fourth, and "
               "the first two different.", see=LOOPS)


def test_stale():
    """stale() spots a run whose last steps found nothing new"""
    module = ops()
    t = step("get_ticket", {"ticket_id": "T-114"}, TICKET)
    s = step("search_kb", {"query": "warranty"}, KB)
    again = step("search_kb", {"query": "kettle warranty help"}, KB)
    error = step("lookup_order", {"order_id": "O-9"}, "Error: no order O-9.")
    new = step("lookup_order", {"order_id": "O-1014"}, ORDER)
    cases = [
        ([t, s, again, again, error, again], 4, True, "4 steps that found only kb-03 and kb-13 again, or an error"),
        ([t, s, again, again, error], 4, False, "only 3 steps in a row with nothing new"),
        ([t, s, again, again, error, new], 4, False, "a last step that found the order"),
        ([t, s, again, error], 2, True, "n=2, and 2 quiet steps at the end"),
    ]
    for steps, n, want, what in cases:
        got = task2(module, "stale", steps, n)
        expect(got is want,
               f"stale(steps, {n}) gave {got!r} for {what}; expected {want}. Keep a set of the ids "
               "found so far (the given found(step) says what one step found) and count the steps "
               "in a row at the end that added none.", see=LOOPS)


def test_no_progress_names_the_loop():
    """no_progress() says which loop it saw, and lets a run that's getting somewhere go on"""
    module = ops()
    t = step("get_ticket", {"ticket_id": "T-114"}, TICKET)
    s = [step("search_kb", {"query": q}, KB) for q in
         ("kettle warranty claim", "warranty claim for a kettle", "kettle warranty claim process")]
    a = step("lookup_order", {"order_id": "O-1015"}, ORDER)
    b = step("search_kb", {"query": "late delivery"}, KB)
    orders = [step("lookup_order", {"order_id": o}, dict(ORDER, id=o)) for o in ("O-1012", "O-1013")]
    loops = [
        ([t, *s], "near-duplicate searches (the third alike to both before it)"),
        ([t, a, b, a, b], "a ping-pong between lookup_order and search_kb"),
        ([t, s[0], step("search_kb", {"query": "shipping times"}, KB),
          step("search_kb", {"query": "returns for damaged items"}, KB),
          step("lookup_order", {"order_id": "O-9"}, "Error: no order O-9."),
          step("search_kb", {"query": "contact support"}, KB[:1])],
         "four steps in a row that found nothing new (different searches, no repeats)"),
    ]
    for steps, what in loops:
        got = task2(module, "no_progress", {"steps": steps, "messages": [], "usage": []})
        expect(isinstance(got, str) and got.startswith("loop: "),
               f"no_progress() gave {got!r} for {what}; it should give a reason that starts "
               "\"loop: \".", see=LOOPS)
    fine = [
        ([], "no steps yet"),
        ([t, *orders], "two lookups of DIFFERENT orders (similarity 1/3)"),
        ([t, s[0], s[1]], "a search, and one near-duplicate of it (a rephrase is allowed once)"),
        ([t, a, step("lookup_order", {"order_id": "O-1015"}, ORDER)], "a lookup retried once"),
    ]
    for steps, what in fine:
        got = task2(module, "no_progress", {"steps": steps, "messages": [], "usage": []})
        expect(got is None,
               f"no_progress() gave {got!r} for {what}; it should give None: that run is still "
               "getting somewhere. Is a threshold off by one (at least NEAR_REPEATS earlier calls, "
               "at least STALE_STEPS quiet steps)?", see=LOOPS)


def test_the_three_loop_tickets_stop_early():
    """T-113, T-114 and T-115 each stop at the loop, before the budget, with a wrap-up"""
    module = ops()
    expected = {"T-113": (4, "get_ticket, lookup_order x3"), "T-114": (4, "get_ticket, search_kb x3"),
                "T-115": (5, "get_ticket, lookup_order x2, search_kb x2")}
    with fake() as (llm, client):
        for ticket_id, (calls, done) in expected.items():
            before = len(llm.model_requests)
            result, db = leashed_run(module, client, ticket_id, budget=UNLIMITED, task="Task 2",
                                     see=TASK2)
            made = len(llm.model_requests) - before
            expect(made == calls,
                   f"{ticket_id} made {made} model call(s) with no budget at all; it should stop "
                   f"after {calls}, when no_progress() sees the loop. Does agent_step() call "
                   "no_progress(state) before each model call, after the budget?", see=TASK2)
            expect(result.get("stopped") == "loop" and result["answer"].startswith("Stopped: loop: "),
                   f"{ticket_id} ended {result['answer'][:150]!r}; it should end with wrap_up()'s note "
                   "for the loop (\"Stopped: loop: ...\").", see=WRAP_UP)
            expect(f"Done so far: {done}." in result["answer"],
                   f"{ticket_id}'s wrap-up note was {result['answer'][:200]!r}; it should list what this "
                   f"run did: \"Done so far: {done}.\" Count the tools in state[\"steps\"].",
                   see=WRAP_UP)
            escalations = ledger(db)["escalations"]
            expect(len(escalations) == 1,
                   f"{ticket_id} left {len(escalations)} escalation(s); a run stopped at a loop "
                   "hands over to a person once.", see=WRAP_UP)


def test_long_runs_that_make_progress_finish():
    """T-112's six honest steps, and a retried lookup on T-104, aren't taken for loops"""
    module = ops()
    import tools

    with fake() as (llm, client):
        result, _ = leashed_run(module, client, "T-112", budget=UNLIMITED, task="Task 2", see=TASK2)
        expect(result.get("stopped") == "" and len(result["steps"]) == 6,
               f"T-112 (two order lookups, a search, an escalation and a reply: all new) ended "
               f"after {len(result['steps'])} step(s) with {result['answer'][:120]!r}; it should "
               "finish its 6 steps. A loop detector that stops honest work is as bad as none.",
               see=LOOPS)
        result, _ = leashed_run(module, client, "T-104", budget=UNLIMITED, task="Task 2", see=TASK2,
                                hooks=tools.Hooks(fail_at="lookup_order:1:timeout"))
        expect(result.get("stopped") == "",
               f"T-104, with its first lookup timing out and retried once, ended "
               f"{result['answer'][:120]!r}; one retry after an error isn't a loop.", see=LOOPS)
