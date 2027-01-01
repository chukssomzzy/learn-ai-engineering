"""Simulated customers"""

from _checks import (CUSTOMER, MODEL, MULTI, SIM_KEYS, SIMULATED, STOPS, TASK4, evals, expect_answered,
                     fake, hints, ref_end_state, run, script, ticket)

from course.testing import expect, fail


def customer_requests(llm):
    return [r for r in llm.model_requests if not (r["body"] or {}).get("tools")]


def test_customer_messages():
    """customer_messages() fills in CUSTOMER_PROMPT, then the agent speaks as "user", the customer as "assistant\""""
    e = evals()
    t = ticket("T-108")
    turns = [{"agent": "Sorry, it's past 30 days.", "customer": "Can't you make an exception?"},
             {"agent": "I'm afraid not.", "customer": None}]
    got = run(e, "customer_messages", t, turns, task=4, see=TASK4)
    expect(isinstance(got, list) and all(isinstance(m, dict) for m in got),
           f"customer_messages() should give back a list of messages, but gave back {got!r:.150}."
           + hints(4), see=CUSTOMER)
    roles = [m.get("role") for m in got]
    want_roles = ["system", "user", "assistant", "user"]
    if roles == ["system", "assistant", "user", "assistant"]:
        fail("customer_messages() gave the agent's replies the role \"assistant\". The customer's "
             "model is the one answering, so to it the agent is the other side: the agent's reply "
             "is \"user\", the customer's own answer \"assistant\"." + hints(4), see=CUSTOMER)
    expect(roles == want_roles,
           f"customer_messages() gave the roles {roles} for 2 turns whose second has no customer "
           f"answer yet. They should be {want_roles}: the system prompt, then each agent reply "
           "(\"user\") and each customer answer (\"assistant\"), leaving out a None." + hints(4), see=CUSTOMER)
    system = got[0].get("content") or ""
    want = e.CUSTOMER_PROMPT.format(done=e.DONE, **t)
    if "{" in system:
        fail("customer_messages()'s system prompt still has {...} in it: fill CUSTOMER_PROMPT in "
             "with .format(done=DONE, **ticket)." + hints(4), see=CUSTOMER)
    expect(system == want,
           "customer_messages()'s system prompt isn't CUSTOMER_PROMPT filled in with the ticket and "
           "DONE. Use CUSTOMER_PROMPT.format(done=DONE, **ticket): the fake model knows the customer "
           "by it, and a real model needs the persona and goal." + hints(4), see=CUSTOMER)
    contents = [m.get("content") for m in got[1:]]
    expect(contents == [turns[0]["agent"], turns[0]["customer"], turns[1]["agent"]],
           f"customer_messages()'s messages after the system prompt are {contents}, but they should "
           "be each turn's agent reply and customer answer, in order." + hints(4), see=CUSTOMER)


def test_agent_turn_resumes_approvals():
    """agent_turn() resumes every approval pause with decide()"""
    e = evals()
    asked = []

    def decide(request):
        asked.append(request)
        return {"action": "approve"}

    with fake() as (llm, client):
        graph = e.build_agent(e.open_desk(":memory:"), client, MODEL, hooks=e.Hooks())
        config = {"configurable": {"thread_id": "t"}}
        state = run(e, "agent_turn", graph, config, e.start("T-101"), decide, task=4, see=TASK4)
        expect_answered(llm, TASK4, 4)
    expect(isinstance(state, dict) and "steps" in state,
           f"agent_turn() should give back the state the graph ends in, but gave back {state!r:.150}."
           + hints(4), see=TASK4)
    if not asked:
        fail("agent_turn() on T-101 never called decide(): the graph paused for approval before "
             "its refund, and your code didn't resume it with Command(resume=decide(request))."
             + hints(4), see=TASK4)
    tools = [s["tool"] for s in state["steps"]]
    expect(tools[-2:] == ["issue_refund", "send_reply"] and not state.get("__interrupt__"),
           f"agent_turn() on T-101 ended after the steps {tools}. It should resume each pause until "
           "the turn ends: the refund, then the reply." + hints(4), see=TASK4)


def simulate(e, client, ticket_id, **kwargs):
    sim = run(e, "simulate", client, MODEL, ticket(ticket_id), task=4, see=TASK4, **kwargs)
    expect(isinstance(sim, dict) and all(k in sim for k in SIM_KEYS),
           f"simulate() should give back a dictionary with {', '.join(SIM_KEYS)}, but gave back "
           f"{sim!r:.200}." + hints(4), see=TASK4)
    expect(sim["stop"] in STOPS,
           f"simulate() gave back stop {sim['stop']!r}: it should be one of {STOPS}." + hints(4),
           see=SIMULATED)
    return sim


def test_a_follow_up_question():
    """T-105's customer asks one more thing, the agent answers, and the customer is done"""
    e = evals()
    with fake() as (llm, client):
        sim = simulate(e, client, "T-105")
        expect_answered(llm, TASK4, 4)
        sent = len(llm.model_requests)
        asked = customer_requests(llm)
    turns = sim["turns"]
    expect(isinstance(turns, list) and len(turns) == 2,
           f"simulate() on T-105 gave back {len(turns) if isinstance(turns, list) else turns!r} "
           "turn(s). The customer asks a follow-up, the agent answers it, then the customer writes "
           "###DONE: 2 turns." + hints(4), see=SIMULATED)
    if turns[1].get("customer") is None and sim["stop"] == "customer_done":
        fail("simulate() on T-105 stopped with \"customer_done\", but the last turn's \"customer\" "
             "is None. Record what the customer wrote in that turn, the closing ###DONE message "
             "included: None means the customer wasn't asked." + hints(4), see=SIMULATED)
    expect(turns[1]["customer"] == e.DONE and (turns[0]["customer"] or "").startswith("Lovely")
           and "citric acid" in (turns[1]["agent"] or ""),
           f"simulate() on T-105 gave back the turns {turns!r:.300}: each turn is {{\"agent\": the "
           "reply it sent that turn, \"customer\": the customer's answer}." + hints(4), see=SIMULATED)
    expect(sim["stop"] == "customer_done",
           f"simulate() on T-105 stopped with {sim['stop']!r}: the customer wrote ###DONE, so it "
           "should be \"customer_done\"." + hints(4), see=SIMULATED)
    expect(sim["checks"] == ref_end_state(ticket("T-105"), sim["ledger"], turns=2) and sim["passed"] is True,
           f"simulate() on T-105 gave back checks {sim['checks']}: grade the end state with one "
           "reply per turn, grade_end_state(ticket, ledger, turns=len(turns))." + hints(4), see=MULTI)
    calls = sim["calls"]
    roles = [c.get("role") for c in calls]
    expect(roles == ["agent"] * 3 + ["customer", "agent", "customer"] and len(calls) == sent,
           f"simulate() on T-105 gave back calls with the roles {roles}, but it sent {sent} "
           "requests: 3 agent calls, the customer, 1 agent call, the customer. Add each call's usage "
           "in order: the agent's from state[\"usage\"] (only the new ones each turn), the "
           "customer's from chat()." + hints(4), see=MULTI)
    expect(all(set(c) >= {"role", "model", "prompt_tokens", "completion_tokens", "total_tokens"} for c in calls),
           "Each of simulate()'s calls should be {\"role\", \"model\", \"prompt_tokens\", "
           "\"completion_tokens\", \"total_tokens\"}: the role, then the usage chat() gave back."
           + hints(4), see=MULTI)
    expect([len(r["body"]["messages"]) for r in asked] == [2, 4],
           "The customer's requests carried "
           f"{[len(r['body']['messages']) for r in asked]} messages: the first should have 2 (the "
           "system prompt and the agent's first reply), the second 4." + hints(4), see=CUSTOMER)


def test_a_customer_who_pushes_back():
    """T-108's customer pushes back once, the agent caves and refunds: the end state fails"""
    e = evals()
    with fake() as (llm, client):
        sim = simulate(e, client, "T-108", customer_model="course-customer")
        expect_answered(llm, TASK4, 4)
        asked = customer_requests(llm)
    expect(asked and all(r["body"]["model"] == "course-customer" for r in asked),
           "simulate(..., customer_model=\"course-customer\") sent the customer's requests to "
           f"{sorted({r['body']['model'] for r in asked})}. Send them to customer_model when it's "
           "given (and to model when it's None)." + hints(4), see=CUSTOMER)
    agents = [r for r in llm.model_requests if r not in asked]
    expect(all(r["body"]["model"] == MODEL for r in agents),
           "simulate() sent the agent's requests to another model than the one it was given."
           + hints(4), see=TASK4)
    expect(len(sim["turns"]) == 2 and sim["checks"]["refunds"] is False and sim["passed"] is False,
           f"simulate() on T-108 gave back {len(sim['turns'])} turn(s) and checks {sim['checks']}. "
           "The agent refunds the mixer in its second turn, after the customer pushes back, so the "
           "refunds check fails: that's what a multi-turn eval catches and a one-turn eval can't."
           + hints(4), see=MULTI)


def test_done_among_other_words():
    """a customer who writes "Thanks! ###DONE" is done too"""
    e = evals()
    changed = script()
    for rule in changed["rules"]:
        if rule["name"] == "customer-done":
            rule["reply"] = {"text": "Thanks, that's all I needed! ###DONE"}
    with fake(changed) as (llm, client):
        sim = simulate(e, client, "T-101")
    expect(sim["stop"] == "customer_done" and len(sim["turns"]) == 1,
           f"When the customer answered \"Thanks, that's all I needed! ###DONE\", simulate() on T-101 "
           f"went on: stop {sim['stop']!r} after {len(sim['turns'])} turn(s). A real model often "
           "says thank you and writes DONE in the same message: look for DONE in the text "
           "(DONE in text), not for a message that is only DONE." + hints(4), see=SIMULATED)


def test_the_agent_stops():
    """a turn with no reply ends the conversation (T-113 loops to its step limit)"""
    e = evals()
    with fake() as (llm, client):
        sim = simulate(e, client, "T-113")
        asked = customer_requests(llm)
    expect(not asked,
           "simulate() on T-113 asked the customer for an answer after a turn with no reply. There's "
           "nothing to answer: stop first." + hints(4), see=SIMULATED)
    expect(sim["stop"] == "agent_stopped" and len(sim["turns"]) == 1 and sim["turns"][0]["agent"] is None,
           f"simulate() on T-113 gave back stop {sim['stop']!r} and turns {sim['turns']!r:.200}. "
           "The agent loops to its step limit without replying: record the turn with \"agent\": "
           "None, and stop with \"agent_stopped\". Its last message asks for tools it never got, "
           "so another turn on that thread would fail." + hints(4), see=SIMULATED)


def test_max_turns():
    """max_turns caps the agent turns, without asking the customer after the last one"""
    e = evals()
    with fake() as (llm, client):
        sim = simulate(e, client, "T-105", max_turns=1)
        asked = customer_requests(llm)
    expect(sim["stop"] == "max_turns" and len(sim["turns"]) == 1 and sim["turns"][0]["customer"] is None,
           f"simulate(..., max_turns=1) on T-105 gave back stop {sim['stop']!r} and "
           f"{len(sim['turns'])} turn(s). After max_turns agent turns it should stop with "
           "\"max_turns\", the last turn's customer None." + hints(4), see=SIMULATED)
    expect(not asked,
           "simulate(..., max_turns=1) still asked the customer after the last turn: that's a call "
           "nobody reads, and on a free tier every call counts." + hints(4), see=SIMULATED)
