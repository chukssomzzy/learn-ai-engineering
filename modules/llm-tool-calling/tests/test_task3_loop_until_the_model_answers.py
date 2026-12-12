"""Loop until the model answers"""

import json

from _checks import (
    AGAIN, DAY_BEFORE, DAY_BEFORE_ANSWER, GIT, GIT_ANSWER, LOOP, RESULT, RUNNING, TASK3,
    expect_answer, expect_gave_up, expect_offered, expect_requests, expect_result, plan_of,
    run_ask, solution, turn,
)

from course.testing import fail


def test_several_steps():
    """the model looks up the exam date, then books the day before: the loop runs both tools, then returns the answer"""
    module = solution()
    run = run_ask(module, DAY_BEFORE)
    expect_offered(module, run, "add_session", LOOP)
    if run.error is None and run.value is None and len(run.requests) == 2:
        fail(f"{run.what} gave back None after 2 requests, but the model wasn't done: its second "
             "reply asked for another tool. Loop: call the model, run the tool it asks for, and go "
             "round again, until a reply has no tool_calls. Then return its content.", see=LOOP)
    expect_answer(module, run, DAY_BEFORE_ANSWER, TASK3)
    expect_requests(run, 3, "ask, run get_exam_date, ask again, run add_session, ask again.", LOOP)
    [date] = turn(run, ["call_date_py"], RESULT)
    expect_result(run, date, {"course": "python", "exam": "2027-01-15"}, "call_date_py", RUNNING)
    [booked] = turn(run, ["call_book_py"], RESULT)
    session = {"course": "python", "day": "thursday", "hours": 3}
    expect_result(run, booked, {"added": session, "hours_planned": 3}, "call_book_py", RUNNING)
    if plan_of(module) != [session]:
        fail(f"After {run.what}, the plan is {json.dumps(plan_of(module))}, but it should be "
             f"[{json.dumps(session)}].", see=RUNNING)
    roles = [m.get("role") for m in run.last_messages if isinstance(m, dict)]
    if roles[-4:] != ["assistant", "tool", "assistant", "tool"]:
        fail(f"{run.what}: the last request's conversation had the roles {roles}. It should keep "
             "everything: your question, then for each step the model's message and the tool "
             "message that answers it.", see=LOOP)


def test_one_step_still_works():
    """a question that needs one tool still gets its answer"""
    module = solution()
    run = run_ask(module, GIT)
    expect_answer(module, run, GIT_ANSWER, TASK3)
    expect_requests(run, 2, "one to ask, and one with the tool's result.", LOOP)


def test_stops_after_max_steps():
    """a model that never stops asking for tools: ask() raises PlannerError after max_steps model calls"""
    module = solution()
    why = ("the model asks for a tool every time, so after max_steps={n} model calls, stop and "
           "raise PlannerError. Use the max_steps parameter, not a number of your own.")
    for n in (3, 2):
        run = run_ask(module, AGAIN, max_steps=n)
        if run.error is None and run.value is None:
            fail(f"{run.what} gave back None. When the loop runs out of steps, raise an error after "
                 "it, lined up with `for`: raise PlannerError(f\"no answer after {max_steps} model "
                 "calls\").", see=LOOP)
        expect_gave_up(module, run, n, why.format(n=n), LOOP)
