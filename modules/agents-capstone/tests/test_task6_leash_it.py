"""Leash it"""

import json
import re

from _checks import (
    explain,
    LEASH, TASK6, TASK_FEATURES, api_client, approve_in_graph, call, chats, course, desk_for,
    expect_status, function, headers, json_of, ledger, loaded, model, post_run, roles,
    run_ticket,
)

from course.testing import expect, fail

FEATURES = TASK_FEATURES[6]


def close(a, b):
    return isinstance(a, (int, float)) and abs(a - b) < 1e-12


def test_cost_and_budget():
    """cost(), spent() and over_budget() price each call exactly, from PRICES"""
    with course() as c, loaded(c) as m:
        p = m.pipeline
        cost, spent, over = (function(p, n) for n in ("cost", "spent", "over_budget"))
        one = {"model": "course-model", "prompt_tokens": 1000, "completion_tokens": 100}
        got = call("cost(usage)", cost, one)
        expect(close(got, 0.00055), f"cost() of 1,000 input and 100 output tokens on course-model "
               f"gave {got!r}; at $0.30 and $2.50 a million tokens that's exactly 0.00055 dollars "
               "(don't round it).", see=LEASH)
        expect(call("cost(usage)", cost, {**one, "model": "mystery-model"}) is None,
               "cost() of a model with no price in PRICES should be None: a cost you can't "
               "know isn't zero.", see=LEASH)
        got = call("spent(usage)", spent, [one, {**one, "prompt_tokens": 3000}])
        expect(close(got, 0.00055 + 0.00115), f"spent() of two calls gave {got!r}; it should add "
               "up their cost(): 0.0017.", see=LEASH)
        expect(call("spent(usage)", spent, [one, {**one, "model": "mystery-model"}]) is None,
               "spent() should be None when any call has no price.", see=LEASH)
        expect(call("over_budget(usage, 0.01)", over, [one], 0.01) is None,
               "over_budget() stopped a run that spent $0.00055 of a $0.01 budget.", see=LEASH)
        got = call("over_budget(usage, 0.0017)", over, [one, {**one, "prompt_tokens": 3000}], 0.0017)
        expect(isinstance(got, str) and got.startswith("budget: "),
               f"over_budget() gave {got!r} for a run that spent its whole budget; it should "
               "give why it must stop, as text starting \"budget: \".", see=LEASH)


def test_loop_checks():
    """similarity() and no_progress() catch ping-pong and near-repeats, and nothing else"""
    with course() as c, loaded(c) as m:
        similarity = function(m.pipeline, "similarity")
        no_progress = function(m.pipeline, "no_progress")
        got = call("similarity(a, b)", similarity, {"query": "Kettle refund"},
                   {"query": "kettle refund policy"})
        expect(close(got, 2 / 3), f"similarity() of \"Kettle refund\" and \"kettle refund "
               f"policy\" gave {got!r}: they share 2 words of the 3 either has, so 2/3.", see=LEASH)
        expect(close(call("similarity(a, b)", similarity, {"order_id": "O-1013"},
                          {"order_id": "O-1013"}), 1.0), "similarity() of two identical calls "
               "should be 1.", see=LEASH)

        def step(tool, **arguments):
            return {"tool": tool, "arguments": arguments, "result": "ok"}
        pingpong = [step("get_ticket", ticket_id="T-1"), step("lookup_order", order_id="O-1"),
                    step("search_kb", query="where is my parcel"), step("lookup_order", order_id="O-1"),
                    step("search_kb", query="where is my parcel")]
        got = call("no_progress(steps)", no_progress, pingpong)
        expect(isinstance(got, str) and got.startswith("loop: "), f"no_progress() gave {got!r} "
               "for steps ending lookup_order, search_kb, lookup_order, search_kb with the same "
               "arguments: that's ping-pong, \"loop: ...\".", see=LEASH)
        near = [step("search_kb", query="blender jug dishwasher"),
                step("search_kb", query="blender jug dishwasher safe"),
                step("search_kb", query="is the blender jug dishwasher safe")]
        got = call("no_progress(steps)", no_progress, near)
        expect(isinstance(got, str) and got.startswith("loop: "), f"no_progress() gave {got!r} "
               "for three searches with nearly the same words: the last is near-identical "
               "(SIMILAR) to NEAR_REPEATS earlier calls of the same tool, a loop.", see=LEASH)
        fine = [step("get_ticket", ticket_id="T-1"), step("lookup_order", order_id="O-1011"),
                step("lookup_order", order_id="O-1012"), step("search_kb", query="damaged refund"),
                step("search_kb", query="oven gloves tracking")]
        got = call("no_progress(steps)", no_progress, fine)
        expect(got is None, f"no_progress() gave {got!r} for a normal run (two different orders, "
               "two different searches): that's progress, so None.", see=LEASH)
        expect(call("no_progress([])", no_progress, []) is None, "no_progress([]) should be None.",
               see=LEASH)


def test_the_leash_stops_loops_gracefully():
    """T-113, T-114 and T-115 go round in circles: the leash stops each and hands it to a person"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        for ticket_id in ("T-113", "T-114", "T-115"):
            desk = desk_for(m, client, FEATURES)
            before = len(chats(llm))
            result = run_ticket(m, desk, ticket_id)
            asked = roles(llm)[before:]
            stopped = result["stopped"]
            if not (isinstance(stopped, str) and stopped.startswith("loop: ")):
                fail(f"{ticket_id} ended with stopped {stopped!r} after the calls {asked}. Its "
                     "researcher goes round in circles: with \"leash\" on, no_progress() should "
                     "stop it with \"loop: ...\".", see=LEASH)
            expect("plan" not in asked, f"{ticket_id} was stopped, yet the planner was still "
                   "asked: a stopped run goes to stop (wrap_up) and ends.", see=LEASH)
            rows = ledger(desk)
            done = [s["tool"] for s in result["steps"]][:-2]
            expect(len(rows["escalations"]) == 1 and len(rows["replies"]) == 1
                   and rows["replies"][0]["body"] == m.pipeline.HOLDING,
                   f"{ticket_id} was stopped with {len(rows['escalations'])} escalation(s) and the "
                   f"replies {[r['body'][:60] for r in rows['replies']]}: wrap_up() escalates the "
                   "ticket and sends the HOLDING reply, so the customer isn't left waiting.",
                   see=LEASH)
            note = rows["escalations"][0]["note"]
            expect(note.startswith(f"Stopped: {stopped}. Done so far: "), f"{ticket_id}'s "
                   f"escalation note is {note!r}; it should start \"Stopped: {stopped}. Done so "
                   "far: ...\", so the person it goes to knows why.", see=LEASH)
            for tool in dict.fromkeys(done):
                n = done.count(tool)
                shown = tool if n == 1 else f"{tool} x{n}"
                expect(re.search(rf"\b{re.escape(shown)}\b(?! ?x\d)", note),
                       f"{ticket_id}'s note says {note!r}, but the run called {tool} {n} "
                       f"time(s): the note lists what was really done, \"{shown}\".", see=LEASH)


def test_the_budget_stops_a_run():
    """a run over its budget stops before the next model call, and nothing is refunded"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        desk = desk_for(m, client, FEATURES, budget=0.001)
        result = run_ticket(m, desk, "T-101")
        spent = call("spent(usage)", function(m.pipeline, "spent"), result["usage"])
        expect(isinstance(result["stopped"], str) and result["stopped"].startswith("budget: "),
               f"T-101 with a $0.001 budget ended with stopped {result['stopped']!r} after "
               f"{len(result['usage'])} call(s): it should stop with \"budget: ...\" once it has "
               "spent the budget.", see=LEASH)
        last = call("spent(usage)", function(m.pipeline, "spent"), result["usage"][:-1])
        expect(last < 0.001 <= spent, f"T-101 spent ${last:.5f} before its last call and "
               f"${spent:.5f} after: the budget is checked before every model call, so the run "
               "stops at the first call after it's spent.", see=LEASH)
        expect(not ledger(desk)["refunds"] and result["status"] == "done",
               "A run stopped by its budget should end (done), with no refund.", see=LEASH)


def test_the_kill_switch():
    """pause() and resume() switch a tool off and on, read fresh each time, with audit rows"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        p = m.pipeline
        desk = desk_for(m, client, FEATURES)
        pause, resume, paused = (function(p, n) for n in ("pause", "resume", "paused"))
        expect(call("paused(db, 'issue_refund')", paused, desk.db, "issue_refund") is None,
               "paused() should be None while nothing is paused.", see=LEASH)
        call("pause(db, 'issue_refund', ...)", pause, desk.db, "issue_refund", "refund bug",
             who="kim")
        expect(call("paused(...)", paused, desk.db, "issue_refund") == "refund bug"
               and call("paused(...)", paused, desk.db, "send_reply") is None,
               "After pause(db, 'issue_refund', 'refund bug'), paused() should give 'refund bug' "
               "for issue_refund and None for send_reply.", see=LEASH)
        call("resume(db, 'issue_refund')", resume, desk.db, "issue_refund", who="kim")
        expect(call("paused(...)", paused, desk.db, "issue_refund") is None,
               "After resume(db, 'issue_refund'), paused() should be None.", see=LEASH)
        desk.db.execute("INSERT INTO controls (name, paused, reason, updated_at) VALUES "
                        "('*', 1, 'incident', CURRENT_TIMESTAMP)")
        expect(call("paused(...)", paused, desk.db, "send_reply") == "incident",
               "With \"*\" paused in the controls table, paused(db, 'send_reply') should give its "
               "reason: \"*\" pauses everything, and paused() reads the table every time.",
               see=LEASH)
        actions = [(r["actor"], r["action"]) for r in desk.db.execute(
            "SELECT actor, action FROM audit ORDER BY id")]
        expect(actions == [("kim", "pause"), ("kim", "resume")], f"The audit trail has {actions}; "
               "pause() and resume() each add a row, with who did it.", see=LEASH)
        asked = len(chats(llm))
        try:
            p.run(desk, "T-105")
        except p.DeskPaused:
            pass
        except Exception as exc:  # noqa: BLE001 - the learner's error, explained
            explain("run(desk, 'T-105') with \"*\" paused", exc)
        else:
            fail("run() went ahead with \"*\" paused: raise DeskPaused before anything runs.",
                 see=LEASH)
        expect(len(chats(llm)) == asked, "run() asked the model with everything paused: check "
               "paused(db, \"*\") first, and raise DeskPaused before anything runs.", see=LEASH)


def test_a_paused_refund_waits_for_the_switch():
    """an approved refund doesn't run while issue_refund is paused, and runs once after"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        p = m.pipeline
        desk = desk_for(m, client, FEATURES)
        run_ticket(m, desk, "T-101")
        call("pause(db, 'issue_refund', ...)", function(p, "pause"), desk.db, "issue_refund", "refund bug")
        try:
            approve_in_graph(m, desk, "T-101")
        except Exception:  # noqa: BLE001 - DeskPaused, however the check's call reports it
            pass
        expect(not ledger(desk)["refunds"] and not ledger(desk)["replies"],
               "An approved refund ran while issue_refund was paused: execute() checks "
               "paused(db, tool) before each call, and raises DeskPaused.", see=LEASH)
        call("resume(db, 'issue_refund')", function(p, "resume"), desk.db, "issue_refund")
        result = run_ticket(m, desk, "T-101")
        rows = ledger(desk)
        expect(result["status"] == "done" and len(rows["refunds"]) == 1,
               f"After resume(), running T-101 again gave {result['status']!r} with "
               f"{len(rows['refunds'])} refund(s): it should carry on and refund once.", see=LEASH)


def test_the_kill_switch_in_the_api():
    """PUT /controls/{name}: leads only, with a reason; a paused desk answers 503"""
    with course() as c, model() as (llm, client), loaded(c, llm) as m:
        with api_client(m) as (module, app, api):
            def put(name, who, **body):
                return api.put(f"/controls/{name}", headers=headers(who), json=body)
            expect_status(put("*", "sam", paused=True, reason="x"), 403,
                          "PUT /controls/* by sam (support)", TASK6)
            expect_status(put("*", "kim", paused=True), 422,
                          "PUT /controls/* with no reason", TASK6)
            response = put("*", "kim", paused=True, reason="incident")
            expect_status(response, 200, "PUT /controls/* by kim, with a reason", TASK6)
            data = json_of(response, "PUT /controls/*", TASK6)
            expect(data == {"name": "*", "paused": True, "reason": "incident"},
                   f"PUT /controls/* answered {data}; it should give "
                   "{\"name\": \"*\", \"paused\": true, \"reason\": \"incident\"}.", see=TASK6)
            response = api.post("/tickets/T-105/run", headers=headers())
            expect_status(response, 503, "POST /tickets/T-105/run with everything paused", TASK6)
            expect_status(put("*", "kim", paused=False), 200, "PUT /controls/* to resume", TASK6)
            done = post_run(api, "T-105", see=TASK6)
            expect(done["status"] == "done", "After resuming, T-105 should run.", see=TASK6)
            rows = [json.loads(r["detail"]) for r in app.state.desk.db.execute(
                "SELECT detail FROM audit WHERE action = 'pause'")]
            expect(rows and rows[0].get("name") == "*", "PUT /controls/* should pause through "
                   "pipeline.pause(), which writes the audit row.", see=TASK6)
