"""Add a step budget and a final report"""

import inspect

from _checks import (STOPPING, TASK7, agent, expect_requests_answered, expect_state, fake,
                     loop_requests, run, short, task)

from course.testing import expect, fail

OPTIONAL = True


def has_report(a):
    try:
        return "report" in inspect.signature(a.run_agent).parameters
    except (TypeError, ValueError):
        return False


def test_report_on_the_last_step():
    """with report=True, the last step warns the model, and its answer is a partial report (t11)"""
    a = agent()
    if not has_report(a):
        fail("run_agent() has no `report` parameter yet. Task 7 asks you to add one: "
             "def run_agent(task, max_steps=MAX_STEPS, report=False):", see=TASK7)
    with fake() as llm:
        states = [run(a, "run_agent", task("t11")["task"], report=True, task="Task 7", see=TASK7)
                  for _ in range(3)]
        expect_requests_answered(llm, TASK7)
        loop = loop_requests(llm)
    early = [r for r in loop if r["run"] in (1, 2)
             and any(m.get("content") == a.LAST_STEP for m in r["body"]["messages"])]
    expect(not early,
           "run_agent(report=True) sent LAST_STEP in a run that answered within its budget. Send "
           "it only before the LAST allowed call: when step == max_steps - 1.", see=TASK7)
    third = [r for r in loop if r["run"] == 3]
    expect(len(third) == a.MAX_STEPS,
           f"In t11's third run, run_agent(report=True) made {len(third)} tool-loop calls. The "
           f"report fits in the budget: still {a.MAX_STEPS} calls in all, the last one with LAST_STEP.",
           see=TASK7)
    last = third[-1]["body"]["messages"][-1]
    expect(last == {"role": "user", "content": a.LAST_STEP},
           f"The last call of t11's third run should end with a user message holding LAST_STEP, "
           f"but it ended with {short(last)}. Append {{\"role\": \"user\", \"content\": LAST_STEP}} "
           "just before the last chat().", see=TASK7)
    with_it = [r for r in third if any(m.get("content") == a.LAST_STEP for m in r["body"]["messages"])]
    expect(len(with_it) == 1,
           f"LAST_STEP was in {len(with_it)} of the third run's calls: send it once, before the last.",
           see=TASK7)
    state = states[2]
    expect_state(state, "for t11's third run with report=True", TASK7)
    expect(state["status"] == "partial",
           f"An answer given after LAST_STEP is a partial report: \"status\" should be \"partial\", "
           f"but it's {state['status']!r}.", see=TASK7)
    expect(isinstance(state["answer"], str) and "ran out of steps" in state["answer"],
           f"The report should be the state's answer, but it's {short(state['answer'])}.", see=TASK7)
    expect(states[0]["status"] == "done" and states[1]["status"] == "done",
           "t11's first two runs answer within the budget: their status should stay \"done\".",
           see=TASK7)


def test_report_is_off_by_default():
    """without report=True, run_agent() still gives up at the step limit"""
    a = agent()
    if not has_report(a):
        fail("run_agent() has no `report` parameter yet (default False).", see=TASK7)
    with fake() as llm:
        states = [run(a, "run_agent", task("t11")["task"], task="Task 7", see=TASK7)
                  for _ in range(3)]
        sent = any(m.get("content") == a.LAST_STEP
                   for r in llm.model_requests for m in r["body"]["messages"])
    expect(not sent and states[2]["status"] == "gave_up",
           "With report=False (the default), run_agent() should work exactly as in Task 4: no "
           "LAST_STEP, and \"gave_up\" when the steps run out.", see=STOPPING)


def test_budget_of_one_step():
    """with max_steps=1 and report=True, the only loop call is the last one"""
    a = agent()
    if not has_report(a):
        fail("run_agent() has no `report` parameter yet.", see=TASK7)
    script = {"rules": [
        {"when": {"has_response_format": True}, "reply": {"json": {"steps": ["Search.", "Answer."]}}},
        {"when": {"last_user": "one step left"},
         "reply": {"tool_calls": [{"name": "final_answer",
                                   "arguments": {"answer": "I didn't search: no steps left."}}]}}],
        "default": {"tool_calls": [{"name": "search_lessons", "arguments": {"query": "stash"}}]}}
    with fake(script) as llm:
        state = run(a, "run_agent", "How do I stash?", max_steps=1, report=True, task="Task 7",
                    see=TASK7)
        loop = loop_requests(llm)
    expect(len(loop) == 1 and loop[0]["body"]["messages"][-1].get("content") == a.LAST_STEP,
           "With max_steps=1, the first loop call is also the last: send LAST_STEP before it. Use "
           "the parameter max_steps: `step == max_steps - 1`.", see=TASK7)
    expect(state["status"] == "partial" and state["answer"] == "I didn't search: no steps left.",
           f"run_agent(max_steps=1, report=True) gave status {state['status']!r} and answer "
           f"{short(state['answer'])}: it should be \"partial\", with the model's report.", see=TASK7)
