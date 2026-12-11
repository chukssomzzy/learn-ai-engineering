"""Let the model pick between two tools"""

import json
from types import SimpleNamespace

from _checks import (
    ADD_SQL, ADD_SQL_ANSWER, CHOOSING, PYTHON, PYTHON_ANSWER, RESULT, RUNNING, SENDING, TASK2,
    call_run_tool, check_exam_tool, check_session_tool, expect_answer, expect_offered,
    expect_result, expect_tool_message, get_value, plan_of, run_ask, solution, tool_names, turn,
)

from course.testing import fail


def tools_and_functions(module):
    """TOOLS and FUNCTIONS, checked."""
    check_exam_tool(module)
    check_session_tool(module)
    tools = get_value(module, "TOOLS")
    if not isinstance(tools, list):
        fail(f"TOOLS should be a list of the two definitions, [EXAM_DATE_TOOL, ADD_SESSION_TOOL], "
             f"but it's {tools!r:.120}.", see=CHOOSING)
    if sorted(map(str, tool_names(tools))) != ["add_session", "get_exam_date"] or len(tools) != 2:
        fail(f"TOOLS should hold both definitions, [EXAM_DATE_TOOL, ADD_SESSION_TOOL]. It has the "
             f"tools {tool_names(tools)}.", see=CHOOSING)
    functions = get_value(module, "FUNCTIONS")
    if not isinstance(functions, dict):
        fail(f"FUNCTIONS should be a dictionary from each tool's name to its Python function: "
             "{\"get_exam_date\": get_exam_date, \"add_session\": add_session}.", see=RUNNING)
    for name in ("get_exam_date", "add_session"):
        func = functions.get(name)
        if func is None:
            fail(f"FUNCTIONS has no {name!r}. It maps each tool's name to its function: "
                 "{\"get_exam_date\": get_exam_date, \"add_session\": add_session}.", see=RUNNING)
        if func is not getattr(module, name):
            how = "a string" if isinstance(func, str) else repr(func)[:60]
            fail(f"FUNCTIONS[{name!r}] is {how}, but it should be the function itself, {name}, "
                 "with no quotes and no brackets.", see=RUNNING)


def test_add_session_definition():
    """ADD_SESSION_TOOL describes add_session: a course, a day of the week and whole hours"""
    check_session_tool(solution())


def test_tools_and_functions():
    """TOOLS lists both definitions, and FUNCTIONS maps each name to its function"""
    tools_and_functions(solution())


def test_run_tool():
    """run_tool(call) runs the tool the call names, and gives back the tool message that answers it"""
    module = solution()
    tools_and_functions(module)
    cases = [
        ({"id": "call_check_1", "type": "function",
          "function": {"name": "get_exam_date", "arguments": "{\"course\": \"sql\"}"}},
         {"course": "sql", "exam": "2027-01-20"}),
        ({"id": "call_check_2", "type": "function",
          "function": {"name": "add_session",
                       "arguments": "{\"course\": \"git\", \"day\": \"monday\", \"hours\": 2}"}},
         {"added": {"course": "git", "day": "monday", "hours": 2}, "hours_planned": 2}),
    ]
    for call, want in cases:
        what, value, error = call_run_tool(module, call)
        if error is not None:
            fail(f"{what} crashed with {type(error).__name__}: {error}\nTake the name and the "
                 "arguments out of the call: name = call[\"function\"][\"name\"] and "
                 "args = json.loads(call[\"function\"][\"arguments\"]). Then "
                 "result = FUNCTIONS[name](**args).", see=RUNNING)
        if value is None:
            fail(f"{what} gave back None. Return the tool message: {{\"role\": \"tool\", "
                 "\"tool_call_id\": call[\"id\"], \"content\": json.dumps(result)}.", see=RESULT)
        run = SimpleNamespace(what=what)
        got = expect_tool_message(run, value, call["id"], RESULT)
        expect_result(run, got, want, call["id"], RUNNING)
    if plan_of(module) != [{"course": "git", "day": "monday", "hours": 2}]:
        fail(f"After run_tool ran add_session once, the plan is {plan_of(module)}. Run each call "
             "once, through FUNCTIONS.", see=RUNNING)


def test_model_picks_the_tool():
    """the model gets both tools, and the one it picks is the one that runs"""
    module = solution()
    tools_and_functions(module)
    module.EXAMS["python"] = "2027-01-16"  # a date only the real tool knows
    run = run_ask(module, PYTHON)
    expect_offered(module, run, "add_session", SENDING)
    expect_answer(module, run, PYTHON_ANSWER, TASK2)
    [result] = turn(run, ["call_python_exam"], RESULT)
    expect_result(run, result, {"course": "python", "exam": "2027-01-16"}, "call_python_exam",
                  RUNNING)
    if plan_of(module):
        fail(f"{run.what} changed the plan: {plan_of(module)}. The model asked for get_exam_date, "
             "so only get_exam_date should run.", see=RUNNING)

    run = run_ask(module, ADD_SQL)
    expect_offered(module, run, "add_session", SENDING)
    expect_answer(module, run, ADD_SQL_ANSWER, TASK2)
    [result] = turn(run, ["call_add_sql"], RESULT)
    session = {"course": "sql", "day": "friday", "hours": 2}
    expect_result(run, result, {"added": session, "hours_planned": 2}, "call_add_sql", RUNNING)
    if plan_of(module) != [session]:
        fail(f"After {run.what}, the plan is {json.dumps(plan_of(module))}, but it should be "
             f"[{json.dumps(session)}]: the model asked for add_session once.", see=RUNNING)
