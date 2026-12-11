"""Answer several tool calls in one turn"""

import json

from _checks import (
    SEVERAL, TASK4, THREE, THREE_ANSWER, TWO_EXAMS, TWO_EXAMS_ANSWER, expect_answer,
    expect_requests, expect_result, plan_of, run_ask, solution, turn,
)

from course.testing import fail


def test_two_calls_in_one_turn():
    """the model asks for two exam dates at once: each call gets its own answer, in order"""
    module = solution()
    module.EXAMS["sql"] = "2027-01-21"  # a date only the real tool knows
    run = run_ask(module, TWO_EXAMS)
    expect_answer(module, run, TWO_EXAMS_ANSWER, TASK4)
    expect_requests(run, 2, "one to ask, and one with both results.", SEVERAL)
    git, sql = turn(run, ["call_x7", "call_b2"], SEVERAL)
    expect_result(run, git, {"course": "git", "exam": "2027-01-11"}, "call_x7", SEVERAL)
    expect_result(run, sql, {"course": "sql", "exam": "2027-01-21"}, "call_b2", SEVERAL)


def test_three_calls_of_two_kinds():
    """three calls in one turn, of two tools: each one runs once, in order, and is answered in order"""
    module = solution()
    run = run_ask(module, THREE)
    expect_answer(module, run, THREE_ANSWER, TASK4)
    expect_requests(run, 2, "one to ask, and one with the three results.", SEVERAL)
    git, sql, exam = turn(run, ["call_m3", "call_k9", "call_d4"], SEVERAL)
    git_session = {"course": "git", "day": "monday", "hours": 1}
    sql_session = {"course": "sql", "day": "tuesday", "hours": 2}
    expect_result(run, git, {"added": git_session, "hours_planned": 1}, "call_m3", SEVERAL)
    expect_result(run, sql, {"added": sql_session, "hours_planned": 2}, "call_k9", SEVERAL)
    expect_result(run, exam, {"course": "sql", "exam": "2027-01-20"}, "call_d4", SEVERAL)
    if plan_of(module) != [git_session, sql_session]:
        fail(f"After {run.what}, the plan is {json.dumps(plan_of(module))}, but it should be "
             f"{json.dumps([git_session, sql_session])}: each call runs once, in the order the model "
             "made them.", see=SEVERAL)
