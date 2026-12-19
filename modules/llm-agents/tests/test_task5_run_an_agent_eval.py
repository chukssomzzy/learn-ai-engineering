"""Run an agent eval"""

from _checks import (EVALS_FILE, EVALUATING, RECORD_KEYS, RUNS, TASK5, evals, expect_requests_answered,
                     expect_runs_in_order, fake, load_tasks, ref_outcome, ref_right_tools, run, short)

from course.testing import expect, fail

CASE = {"id": "t99", "task": "How do I stash and get it back?", "must_say": ["git stash", "pop"],
        "lessons": ["git-branches", "git-undo"], "tools": ["search_lessons", "read_lesson"]}


def state(answer, tools_used=("search_lessons", "read_lesson"), lessons=("git-branches", "git-undo")):
    return {"task": CASE["task"], "plan": [], "steps": [], "notes": [], "tools_used": list(tools_used),
            "lessons": list(lessons), "answer": answer, "status": "done", "model_calls": 3}


def test_outcome_ok():
    """outcome_ok() checks every must_say phrase is in the answer, ignoring capitals"""
    e = evals()
    for answer, want, what in (
        ("Run `git stash`, then `git stash pop`.", True, "an answer with both phrases"),
        ("Run GIT STASH, then Git Stash Pop.", True, "both phrases in other capitals"),
        ("Run `git stash`.", False, "an answer with only one of the two phrases"),
        (None, False, "no answer at all (None: the agent gave up)"),
    ):
        try:
            got = e.outcome_ok(CASE, state(answer))
        except NotImplementedError:
            fail("outcome_ok() isn't written yet. Task 5 asks you to write it.", see=TASK5)
        except (AttributeError, TypeError) as err:
            fail(f"outcome_ok() crashed with {type(err).__name__}: {err}, for {what}. When the agent "
                 "gave up, its answer is None: use (state[\"answer\"] or \"\") so a None counts as "
                 "an empty answer.", see=EVALUATING)
        if what == "both phrases in other capitals" and got is False:
            fail("outcome_ok() says \"Run GIT STASH, then Git Stash Pop.\" doesn't contain "
                 "\"git stash\" and \"pop\". Compare in lower case, on both sides.", see=EVALUATING)
        if what.startswith("an answer with only one") and got is True:
            fail("outcome_ok() passed an answer with only ONE of the must_say phrases. It needs "
                 "every one: all(...), not any(...).", see=EVALUATING)
        expect(got is want, f"outcome_ok() gave {got!r} for {what}, but it should be {want}.",
               see=EVALUATING)


def test_right_tools_ok():
    """right_tools_ok() checks every tool ran and the searches found every lesson"""
    e = evals()
    for st, want, what in (
        (state("x"), True, "every tool and every lesson"),
        (state("x", tools_used=["search_lessons"]), False, "read_lesson never called"),
        (state("x", lessons=["git-branches"]), False, "no chunk of git-undo found"),
        (state("x", tools_used=["search_lessons", "read_lesson", "final"],
               lessons=["git-undo", "python-dicts", "git-branches"]), True,
         "extra tools and lessons (they don't hurt)"),
    ):
        got = run(e, "right_tools_ok", CASE, st, task="Task 5", see=TASK5, file=EVALS_FILE)
        expect(got is want,
               f"right_tools_ok() gave {got!r} for {what}, but it should be {want}. Every tool in "
               "case[\"tools\"] must be in state[\"tools_used\"], AND every lesson in "
               "case[\"lessons\"] in state[\"lessons\"].", see=EVALUATING)


def test_success_rate_and_mean_model_calls():
    """success_rate() and mean_model_calls() average over the runs"""
    e = evals()
    records = [{"id": "t01", "run": n, "passed": ok, "model_calls": calls}
               for n, (ok, calls) in enumerate([(True, 3), (False, 7), (True, 2), (True, 4)], start=1)]
    got = run(e, "success_rate", records, task="Task 5", see=TASK5, file=EVALS_FILE)
    expect(got == 0.75,
           f"success_rate() of 3 passed runs out of 4 gave {got!r}, but it should be 0.75: the "
           "passed runs divided by ALL the runs.", see=EVALUATING)
    got = run(e, "mean_model_calls", records, task="Task 5", see=TASK5, file=EVALS_FILE)
    expect(got == 4.0,
           f"mean_model_calls() of runs with 3, 7, 2 and 4 model calls gave {got!r}, but it should "
           "be 4.0: their sum divided by the number of runs.", see=EVALUATING)


def test_run_eval_runs_every_task_three_times():
    """run_eval() runs each task 3 times in a row and grades every run"""
    e = evals()
    cases = load_tasks()
    with fake() as llm:
        records = run(e, "run_eval", cases, task="Task 5", see=TASK5, file=EVALS_FILE)
        expect_requests_answered(llm, EVALUATING)
        expect_runs_in_order(llm, RUNS)
        runs = {r["run"] for r in llm.model_requests}
    if not isinstance(records, list):
        fail(f"run_eval() should give back a list of records, one per run, but gave back "
             f"{short(records)}.", see=TASK5)
    expect(len(records) == 3 * len(cases),
           f"run_eval() gave back {len(records)} records for {len(cases)} tasks. Run each task "
           f"RUNS (3) times: {3 * len(cases)} records, one per run.", see=RUNS)
    expect(runs == {1, 2, 3},
           f"The fake model saw runs {sorted(r for r in runs if r)} of the tasks. Call "
           "agent.run_agent(case[\"task\"]) runs times for each task, one run after the other.",
           see=RUNS)
    for record in records:
        missing = [key for key in RECORD_KEYS if key not in record]
        if missing:
            fail(f"A record from run_eval() has no {', '.join(repr(k) for k in missing)}. Each "
                 f"record has {', '.join(RECORD_KEYS)}.", see=TASK5)
    order = [(record["id"], record["run"]) for record in records]
    want = [(case["id"], n) for case in cases for n in (1, 2, 3)]
    expect(order == want,
           f"run_eval()'s records start {order[:4]}, but they should go task by task, each task's "
           f"3 runs in a row: {want[:4]}... (\"run\" counts from 1).", see=RUNS)
    by_id = {case["id"]: case for case in cases}
    for record in records:
        case, st = by_id[record["id"]], record["state"]
        where = f"{record['id']} run {record['run']}"
        expect(record["outcome"] == ref_outcome(case, st),
               f"The record for {where} says outcome {record['outcome']!r}, but its answer "
               f"{short(st.get('answer'))} gives {ref_outcome(case, st)!r}. Use outcome_ok(case, state).",
               see=EVALUATING)
        expect(record["right_tools"] == ref_right_tools(case, st),
               f"The record for {where} says right_tools {record['right_tools']!r}, but its state "
               f"gives {ref_right_tools(case, st)!r}. Use right_tools_ok(case, state).", see=EVALUATING)
        expect(record["passed"] == (record["outcome"] and record["right_tools"]),
               f"The record for {where} says passed {record['passed']!r}. A run passes when BOTH "
               "checks pass: outcome and right_tools.", see=EVALUATING)
        expect(record["status"] == st["status"] and record["model_calls"] == st["model_calls"],
               f"The record for {where} should copy \"status\" and \"model_calls\" from the state.",
               see=TASK5)
    passed = sum(record["passed"] for record in records)
    expect(passed == 30,
           f"{passed} of the 36 runs passed, but on the fake model 30 should (6 runs fail on "
           "purpose). Your agent from Tasks 1 to 4 passes its own checks, so look at your grading: "
           "run `uv run python work/llm-agents/evals.py --failed` and read the failed runs.",
           see=EVALUATING)
