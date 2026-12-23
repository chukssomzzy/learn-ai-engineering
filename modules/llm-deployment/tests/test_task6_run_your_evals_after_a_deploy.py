"""Run your evals after a deploy"""

from _checks import (SMOKE, TASK6, WORKFLOW_FILE, StandIn, call_learner, first_line, get_function,
                     load, read_workflow, run_lines, settings_env)

from course.testing import expect, fail

OPTIONAL = True
KEY = "smoke-key"


def answers(module, wrong=()):
    """A reply per eval question: citing its own lesson, or another one for those in `wrong`."""
    out = {}
    for n, (question, lesson) in enumerate(module.EVALS):
        cited = "python-basics#3" if n in wrong else f"{lesson}#2"
        out[question] = (200, {"answer": f"An answer [{cited}].", "citations": [cited],
                               "model": "course-model", "usage": None})
    return out


def test_run_evals():
    """run_evals() asks each eval question and scores the citations"""
    with settings_env(None):
        module = load("smoke.py")
    func = get_function(module, "run_evals", "smoke.py")
    cases = len(module.EVALS)
    for wrong, want in (((), 1.0), ((2,), (cases - 1) / cases)):
        with StandIn(answers=answers(module, wrong)) as standin:
            svc = module.Service(standin.url, KEY, timeout=5)
            got, err, printed = call_learner("run_evals(service)", func, svc)
            if err:
                fail(f"run_evals() failed when {cases - len(wrong)} of {cases} answers cite the "
                     f"right lesson: {first_line(err)}. A case passes when a citation's lesson "
                     "(the part before #, so git-undo for \"git-undo#8\") is the case's lesson: "
                     "the share that passed is passed / len(cases).", see=SMOKE)
            asked = [body.get("question") for method, _, body, auth in standin.seen
                     if method == "POST" and isinstance(body, dict)]
            expect(sorted(asked) == sorted(q for q, _ in module.EVALS),
                   f"run_evals() asked {len(asked)} question(s); it should ask each of the "
                   f"{cases} in EVALS once (that's {cases} model calls, no more).", see=SMOKE)
            expect(all(auth == f"Bearer {KEY}" for method, _, _, auth in standin.seen
                       if method == "POST"),
                   "run_evals() asked without the key: service.call(\"POST\", \"/ask\", "
                   "auth=True, body=...).", see=SMOKE)
            expect(isinstance(got, (int, float)) and abs(got - want) < 0.001,
                   f"With {cases - len(wrong)} of {cases} cases citing their lesson, run_evals() "
                   f"gave back {got!r}; it should give back the share that passed, {want}. A case "
                   "passes when a citation's lesson (the part before #) is the case's lesson.",
                   see=SMOKE)
            expect(len([line for line in printed.splitlines() if line.strip()]) >= cases,
                   "run_evals() should print a line per case, so a failed run says which.",
                   see=SMOKE)
    with StandIn(answers=answers(module, wrong=(0, 1, 2))) as standin:
        svc = module.Service(standin.url, KEY, timeout=5)
        _, err, _ = call_learner("run_evals(service)", func, svc)
        expect(isinstance(err, module.SmokeError),
               f"With 2 of {cases} cases passing, under EVAL_THRESHOLD, run_evals() should raise "
               "SmokeError, so the workflow fails; it "
               f"{'raised ' + first_line(err) if err else 'passed'}.", see=SMOKE)


def test_the_workflow_runs_the_evals():
    """your workflow runs the evals after the deploy"""
    _, data = read_workflow()
    lines = [line for job in (data.get("jobs") or {}).values() if isinstance(job, dict)
             for step in job.get("steps") or [] if isinstance(step, dict)
             for line in run_lines(step) if "smoke.py" in line]
    deployed = [line for line in lines if "127.0.0.1" not in line and "localhost" not in line]
    expect(deployed and all("--evals" in line for line in deployed),
           f"{WORKFLOW_FILE}'s smoke test against Render doesn't run the evals. Add --evals to "
           "it: ... smoke.py \"$SERVICE_URL\" --evals", see=TASK6)
