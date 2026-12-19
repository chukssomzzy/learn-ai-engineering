"""Compare it with your hand-built agent"""

OPTIONAL = True

from collections import Counter  # noqa: E402

from _checks import (  # noqa: E402
    TASK5, compare_solution, get_function, given, model, run_with, tasks,
)

from course.testing import fail  # noqa: E402

# What the fake model's planned failures give, over 12 tasks x 3 runs: 4 runs fail (t03, t06,
# t09 and t11 each fail once), for both agents. The hand-built agent makes a plan call each run,
# and stops a loop when a tool call repeats; the LangGraph agent goes on to MAX_STEPS.
EXPECTED = {
    "hand-built": {"runs": 36, "passed": 32, "mean_calls": 117 / 36},
    "LangGraph": {"runs": 36, "passed": 32, "mean_calls": 85 / 36},
}


def check(name, agent, compare):
    evaluate = get_function(compare, "evaluate")
    every = list(tasks().values())
    with model(limit=500) as (llm, client):
        run = run_with(llm, client, f"evaluate(<the {name} agent>, client, model, <the 12 tasks>)",
                       lambda c, m: evaluate(agent, c, m, every))
        requests = list(llm.model_requests)
    got = run.value
    want = EXPECTED[name]
    if not isinstance(got, dict) or not {"runs", "passed", "success_rate", "mean_calls"} <= set(got):
        fail(f"{run.what} gave back {str(got)[:200]!r}, but it should give back a dictionary: "
             "{\"runs\": ..., \"passed\": ..., \"success_rate\": ..., \"mean_calls\": ...}.",
             see=TASK5)
    runs = Counter(r["run"] for r in requests if r.get("run"))
    started = max(runs) if runs else 0
    if got["runs"] != want["runs"] or started != 3:
        fail(f"{run.what} counted {got['runs']!r} runs, and ran each task up to {started} times, "
             "but it should run each of the 12 tasks RUNS (3) times: 36 runs. Loop over the tasks, "
             "and for each one, `for _ in range(runs):`.", see=TASK5)
    if got["passed"] != want["passed"]:
        fail(f"{run.what} counted {got['passed']!r} runs as passed, but {want['passed']} passed. "
             "Score each run with check_run(task, result), and count it only when "
             "score[\"passed\"] is True: the outcome AND the right tools.", see=TASK5)
    if abs(got["success_rate"] - want["passed"] / want["runs"]) > 0.001:
        fail(f"{run.what} gave a success_rate of {got['success_rate']!r}, but it's passed / runs, "
             f"{want['passed']}/{want['runs']}: a number between 0 and 1.", see=TASK5)
    if abs(got["mean_calls"] - want["mean_calls"]) > 0.01:
        fail(f"{run.what} gave a mean_calls of {got['mean_calls']!r}, but the runs made "
             f"{want['mean_calls']:.2f} model calls each, on average: add up each run's "
             "result[\"calls\"] and divide by the number of runs.", see=TASK5)


def test_evaluate_the_hand_built_agent():
    """evaluate() runs each task 3 times with the hand-built agent, and scores the runs"""
    compare = compare_solution()
    check("hand-built", given()["handmade"].run_agent, compare)


def test_evaluate_your_langgraph_agent():
    """evaluate() gives your LangGraph agent's numbers on the same tasks"""
    compare = compare_solution()
    check("LangGraph", compare.ask, compare)
