"""Refuse unsafe tool calls"""

import json
from types import SimpleNamespace

from _checks import (
    GIT, GIT_ANSWER, LONG, LONG_REFUSED, SAFETY, SQUEEZE, SQUEEZE_ADDED, SQUEEZE_REFUSED, TASK7,
    call_run_tool, expect_answer, expect_error_result, expect_tool_message, plan_of, run_ask,
    solution, tool_names, turn,
)

from course.testing import fail

OPTIONAL = True

KEPT = {"course": "sql", "day": "monday", "hours": 1}  # already in the plan before each check


def test_read_only_offers_only_exam_dates():
    """ask(..., read_only=True) offers the model only get_exam_date, and still answers"""
    module = solution()
    run = run_ask(module, GIT, read_only=True)
    expect_answer(module, run, GIT_ANSWER, TASK7)
    for i, body in enumerate(run.bodies):
        names = tool_names(body.get("tools"))
        if names != ["get_exam_date"]:
            fail(f"{run.what}: request {i + 1} offered the tools {names}. In read-only mode, offer "
                 "only the tool that can't change anything: tools = [EXAM_DATE_TOOL].", see=SAFETY)


def test_read_only_refuses_to_change_the_plan():
    """in read-only mode, a call to add_session is refused: it never runs, and the model hears why"""
    module = solution()
    module.PLAN.append(dict(KEPT))
    run = run_ask(module, SQUEEZE, read_only=True)
    if run.error is None and plan_of(module) != [KEPT]:
        fail(f"{run.what} changed the plan to {json.dumps(plan_of(module))}. You never offered "
             "add_session, but the model asked for it anyway, and your code ran it. Models do "
             "that. Before you run a call, check its name is one you offered: "
             "if name not in allowed, answer with an error result instead.", see=SAFETY)
    expect_answer(module, run, SQUEEZE_REFUSED, TASK7)
    [got] = turn(run, ["call_sneak"], SAFETY)
    expect_error_result(run, got, "call_sneak", "add_session", SAFETY)


def test_normal_mode_still_changes_the_plan():
    """without read_only, the same request adds the session as before"""
    module = solution()
    run = run_ask(module, SQUEEZE)
    expect_answer(module, run, SQUEEZE_ADDED, TASK7)
    session = {"course": "python", "day": "wednesday", "hours": 2}
    if plan_of(module) != [session]:
        fail(f"After {run.what}, the plan is {json.dumps(plan_of(module))}, but it should be "
             f"[{json.dumps(session)}]. Refuse calls only in read-only mode.", see=SAFETY)


def test_hours_have_limits():
    """add_session refuses hours that aren't from 1 to 8, and the model hears why"""
    module = solution()
    module.PLAN.append(dict(KEPT))
    run = run_ask(module, LONG)
    if run.error is None and plan_of(module) != [KEPT]:
        fail(f"{run.what} added 12 hours of python in one day: the plan is now "
             f"{json.dumps(plan_of(module))}. Validate what the model sends, not just its type: "
             "in AddSessionArgs, hours: int = Field(gt=0, le=8).", see=SAFETY)
    expect_answer(module, run, LONG_REFUSED, TASK7)
    [got] = turn(run, ["call_long"], SAFETY)
    expect_error_result(run, got, "call_long", "hours", SAFETY)
    for hours in (0, -2, 9):
        call = {"id": f"call_hours_{hours}", "type": "function", "function": {
            "name": "add_session",
            "arguments": json.dumps({"course": "git", "day": "monday", "hours": hours})}}
        what, value, error = call_run_tool(module, call)
        check = SimpleNamespace(what=what)
        if error is not None:
            fail(f"{what} crashed with {type(error).__name__}: {error}", see=SAFETY)
        got = expect_tool_message(check, value, call["id"], SAFETY)
        if not (isinstance(got, dict) and "error" in got):
            fail(f"{what} answered {json.dumps(got)[:150]}: it added {hours} hours. Hours must be "
                 "from 1 to 8: Field(gt=0, le=8).", see=SAFETY)
    if plan_of(module) != [KEPT]:
        fail(f"The plan is now {json.dumps(plan_of(module))}: a refused call must never run.",
             see=SAFETY)
    call = {"id": "call_hours_8", "type": "function", "function": {
        "name": "add_session", "arguments": json.dumps({"course": "git", "day": "monday", "hours": 8})}}
    what, value, error = call_run_tool(module, call)
    if error is not None:
        fail(f"{what} crashed with {type(error).__name__}: {error}", see=SAFETY)
    got = expect_tool_message(SimpleNamespace(what=what), value, call["id"], SAFETY)
    if not isinstance(got, dict) or "error" in got:
        fail(f"{what} answered {json.dumps(got)[:150]}, but 8 hours is allowed: the most is 8, so "
             "le=8 (at most 8), not lt=8.", see=SAFETY)
