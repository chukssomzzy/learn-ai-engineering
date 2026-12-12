"""Send failures back as error results"""

import json
from types import SimpleNamespace

from _checks import (
    BAD_ARGS, BIOLOGY, CHEMISTRY, CHEMISTRY_ANSWER, CUT, CUT_ANSWER, FAILURES, IN_A_ROW, LOTS,
    LOTS_ANSWER, MESSY, MESSY_ANSWER, RAISES, RESULT, TASK5, WEATHER, WEATHER_ANSWER,
    call_run_tool, expect_answer, expect_error_result, expect_gave_up, expect_requests,
    expect_result, expect_tool_message, plan_of, run_ask, solution, turn,
)

from course.testing import fail


def test_run_tool_answers_bad_calls_with_errors():
    """run_tool never crashes on a bad call: it answers with an error result that says what's wrong"""
    module = solution()
    cases = [
        ("a course that doesn't exist", "get_exam_date", '{"course": "chemistry"}', "chemistry", RAISES),
        ("hours that aren't a number", "add_session",
         '{"course": "sql", "day": "friday", "hours": "lots"}', "hours", BAD_ARGS),
        ("a day that isn't a day", "add_session",
         '{"course": "sql", "day": "someday", "hours": 2}', "day", BAD_ARGS),
        ("arguments that aren't JSON", "add_session", '{"course": "git", "day": "monday"', "", BAD_ARGS),
        ("a tool that doesn't exist", "get_weather", '{"day": "monday"}', "get_weather", RAISES),
        ("a name in your file that isn't a tool", "connect", '{"course": "git"}', "connect", RAISES),
    ]
    for i, (case, name, arguments, mentions, see) in enumerate(cases):
        call = {"id": f"call_bad_{i}", "type": "function",
                "function": {"name": name, "arguments": arguments}}
        what, value, error = call_run_tool(module, call)
        run = SimpleNamespace(what=f"{what} ({case})")
        if error is not None:
            fail(f"{run.what} crashed with {type(error).__name__}: {str(error)[:300]}\nA bad call "
                 "must not crash your program: the model made the mistake, so tell it. Put the "
                 "work in a try, catch ValidationError and ToolError, and answer with "
                 "{\"error\": ...}. For an unknown name: if name not in FUNCTIONS: "
                 "raise ToolError(...). Look names up only in FUNCTIONS, never with globals() "
                 "or getattr.", see=see)
        if value is None:
            fail(f"{run.what} gave back None. Every call needs its tool message, even a bad one: "
                 "return {\"role\": \"tool\", \"tool_call_id\": call[\"id\"], \"content\": "
                 "json.dumps({\"error\": ...})}.", see=FAILURES)
        got = expect_tool_message(run, value, call["id"], RESULT)
        if not (isinstance(got, dict) and "error" in got):
            fail(f"{run.what} answered {json.dumps(got)[:200]}, as if the call worked. But it's "
                 f"{case}: answer with an error result, {{\"error\": ...}}. Check every argument "
                 "with your Pydantic model BEFORE you run the tool (a day must be one of the "
                 "seven: Literal[\"monday\", ...]).", see=see)
        expect_error_result(run, got, call["id"], mentions, see)
    if plan_of(module):
        fail(f"After those bad calls, the plan is {plan_of(module)}, but none of them should have "
             "added anything. Check the arguments BEFORE you run the tool.", see=BAD_ARGS)


def test_run_tool_runs_the_checked_arguments():
    """the tool runs with the arguments your Pydantic model checked, not the raw JSON text's"""
    module = solution()
    call = {"id": "call_text_hours", "type": "function", "function": {
        "name": "add_session", "arguments": '{"course": "git", "day": "monday", "hours": "3"}'}}
    what, value, error = call_run_tool(module, call)
    if error is not None:
        fail(f"{what} crashed with {type(error).__name__}: {str(error)[:200]}\nThe model sent "
             "hours as the text \"3\". Your Pydantic model turns it into the number 3, but the "
             "tool got the raw text. Run the tool with the checked arguments: "
             "FUNCTIONS[name](**args.model_dump()), where args came from model_validate_json.",
             see=BAD_ARGS)
    got = expect_tool_message(SimpleNamespace(what=what), value, call["id"], RESULT)
    if isinstance(got, dict) and "error" in got:
        return  # refusing text where a number should be is fine too
    session = {"course": "git", "day": "monday", "hours": 3}
    if plan_of(module) != [session]:
        fail(f"{what} left the plan as {json.dumps(plan_of(module))}, but it should be "
             f"[{json.dumps(session)}], with hours as a number. Run the tool with the checked "
             "arguments, **args.model_dump(), not the JSON text's.", see=BAD_ARGS)


def test_a_tool_that_raises():
    """get_exam_date raises ToolError for chemistry: the error goes back to the model, which answers"""
    module = solution()
    run = run_ask(module, CHEMISTRY)
    expect_answer(module, run, CHEMISTRY_ANSWER, TASK5)
    [got] = turn(run, ["call_chem"], RAISES)
    expect_error_result(run, got, "call_chem", "chemistry", RAISES)


def test_bad_arguments():
    """hours="lots" fails validation: the model hears why, and tries again with hours=2"""
    module = solution()
    run = run_ask(module, LOTS)
    expect_answer(module, run, LOTS_ANSWER, TASK5)
    expect_requests(run, 3, "the bad call, the model's second try, and its answer.", BAD_ARGS)
    [bad] = turn(run, ["call_lots"], BAD_ARGS)
    expect_error_result(run, bad, "call_lots", "hours", BAD_ARGS)
    [good] = turn(run, ["call_lots_retry"], BAD_ARGS)
    session = {"course": "sql", "day": "saturday", "hours": 2}
    expect_result(run, good, {"added": session, "hours_planned": 2}, "call_lots_retry", BAD_ARGS)
    if plan_of(module) != [session]:
        fail(f"After {run.what}, the plan is {json.dumps(plan_of(module))}, but it should be only "
             f"[{json.dumps(session)}]: a call that fails validation must never run.", see=BAD_ARGS)


def test_broken_json():
    """arguments that aren't valid JSON become an error result too"""
    module = solution()
    run = run_ask(module, CUT)
    expect_answer(module, run, CUT_ANSWER, TASK5)
    [bad] = turn(run, ["call_cut"], BAD_ARGS)
    expect_error_result(run, bad, "call_cut", "", BAD_ARGS)
    [good] = turn(run, ["call_cut_retry"], BAD_ARGS)
    session = {"course": "git", "day": "sunday", "hours": 2}
    expect_result(run, good, {"added": session, "hours_planned": 2}, "call_cut_retry", BAD_ARGS)


def test_a_tool_that_doesnt_exist():
    """the model asks for get_weather, which isn't a tool: it hears so, and answers"""
    module = solution()
    run = run_ask(module, WEATHER)
    expect_answer(module, run, WEATHER_ANSWER, TASK5)
    [got] = turn(run, ["call_weather"], RAISES)
    expect_error_result(run, got, "call_weather", "get_weather", RAISES)


def test_gives_up_after_failures_in_a_row():
    """a model that keeps failing: ask() raises PlannerError after max_failures failed calls in a row"""
    module = solution()
    for n, nth in ((3, "3rd"), (2, "2nd")):
        run = run_ask(module, BIOLOGY, max_failures=n)
        expect_gave_up(module, run, n,
                       f"every call fails, so after the {nth} failure in a row (max_failures={n}), "
                       "stop without asking the model again, and raise PlannerError. Count the "
                       "failures as you answer each call, and check after answering them all.",
                       IN_A_ROW)
        [got] = turn(run, ["call_bio"], IN_A_ROW)
        expect_error_result(run, got, "call_bio", "biology", IN_A_ROW)


def test_only_failures_in_a_row_count():
    """two failures, a success, two more failures: that's never 3 in a row, so the loop carries on"""
    module = solution()
    run = run_ask(module, MESSY)
    if run.error is not None and isinstance(run.error, module.PlannerError) and \
            "answered" not in str(run.error):
        fail(f"{run.what} gave up with PlannerError({str(run.error)!r}) after "
             f"{len(run.requests)} requests. The calls went fail, fail, success, fail, fail: four "
             "failures, but never 3 IN A ROW. A call that works sets the count back to 0: "
             "failures = 0.", see=IN_A_ROW)
    expect_answer(module, run, MESSY_ANSWER, TASK5)
    expect_requests(run, 6, "five tool calls, one at a time, then the answer.", IN_A_ROW)
