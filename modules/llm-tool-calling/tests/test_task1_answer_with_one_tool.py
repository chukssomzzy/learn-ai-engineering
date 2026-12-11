"""Answer with one tool"""

from _checks import (
    ENV, GIT, GIT_ANSWER, HELLO, HELLO_ANSWER, RESULT, SENDING, TASK1, check_exam_tool,
    expect_answer, expect_offered, expect_requests, expect_result, run_ask, solution, turn,
)

from course.testing import expect_env_not_tracked, expect_no_keys_committed


def test_tool_definition():
    """EXAM_DATE_TOOL describes get_exam_date, with a JSON Schema for its parameters"""
    check_exam_tool(solution())


def test_answer_without_a_tool():
    """when the model answers straight away, ask() gives back its text"""
    module = solution()
    check_exam_tool(module)
    run = run_ask(module, HELLO)
    expect_offered(module, run, "get_exam_date", SENDING)
    expect_answer(module, run, HELLO_ANSWER, TASK1)
    expect_requests(run, 1, "the model answered at once, with no tool call.", TASK1)


def test_answer_with_the_tool():
    """the model asks for get_exam_date: your code runs it, sends the result back, and returns the answer"""
    module = solution()
    check_exam_tool(module)
    module.EXAMS["git"] = "2027-01-12"  # a date only the real tool knows
    run = run_ask(module, GIT)
    expect_offered(module, run, "get_exam_date", SENDING)
    expect_answer(module, run, GIT_ANSWER, TASK1)
    expect_requests(run, 2, "one to ask, and one with the tool's result so the model can answer.",
                    TASK1)
    [result] = turn(run, ["call_git_exam"], RESULT)
    expect_result(run, result, {"course": "git", "exam": "2027-01-12"}, "call_git_exam", TASK1)


def test_env_stays_out_of_git():
    """your .env file (and any real key) stays out of Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=["work/llm-tool-calling"])
