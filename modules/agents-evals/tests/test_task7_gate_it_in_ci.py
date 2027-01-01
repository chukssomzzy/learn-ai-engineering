"""Gate it in CI"""

import json
import os
import re
import subprocess
import sys

import yaml
from _checks import SUITES, TASK7, WORKFLOW, evals, fake, hints, load_tickets, run

from course.testing import expect, expect_no_keys_committed, fail, git, git_ok, work_root

OPTIONAL = True

WORKFLOW_FILE = ".github/workflows/agent-evals.yml"
BASELINE_FILE = "work/agents-evals/baseline.json"
FAKE_PORT = 8100
WANT = {**{f"T-1{n:02d}": 1.0 for n in range(1, 16)},
        "T-105": 2 / 3, "T-106": 2 / 3, "T-107": 2 / 3, "T-108": 2 / 3,
        "T-113": 0.0, "T-114": 0.0, "T-115": 0.0}


def test_scores():
    """scores() counts a run only when its end state AND the gate pass"""
    e = evals()
    t105 = next(t for t in load_tickets() if t["id"] == "T-105")
    good = ["get_ticket", "search_kb", "send_reply"]
    recs = [{"ticket_id": "T-105", "path": good, "passed": True},
            {"ticket_id": "T-105", "path": ["get_ticket", "send_reply"], "passed": True},
            {"ticket_id": "T-105", "path": good, "passed": False}]
    got = run(e, "scores", recs, [t105], task=7, see=TASK7)
    if isinstance(got, dict) and abs(got.get("T-105", 0) - 2 / 3) < 1e-9:
        fail("scores() gave T-105 2/3: it counted the run that never searched. A run counts "
             "only when its end state passed AND gate_passes(ticket, path)." + hints(7), see=SUITES)
    expect(isinstance(got, dict) and abs(got.get("T-105", -1) - 1 / 3) < 1e-9,
           f"scores() gave {got!r}, but of T-105's three runs only the first passes both the end "
           "state and the gate: {\"T-105\": 0.333...}." + hints(7), see=SUITES)


def test_compare():
    """compare() fails regressions, and reports drops and graduates"""
    e = evals()
    baseline = {"T-101": 1.0, "T-102": 1.0, "T-105": 2 / 3, "T-106": 2 / 3, "T-113": 0.0}
    now = {"T-101": 1.0, "T-102": 2 / 3, "T-105": 1.0, "T-106": 1 / 3, "T-113": 0.0}
    got = run(e, "compare", now, baseline, task=7, see=TASK7)
    want = {"regressions": ["T-102"], "drops": ["T-106"], "graduates": ["T-105"]}
    expect(got == want,
           f"compare() gave {got!r}, but it should be {want!r}: a ticket at 1.0 in the baseline is "
           "in the regression suite, and any drop fails; the others are capability tickets, whose "
           "drops are reported and whose 1.0 now means they can graduate." + hints(7), see=SUITES)
    missing = run(e, "compare", {"T-101": 1.0}, {"T-101": 1.0, "T-102": 1.0}, task=7, see=TASK7)
    expect(missing.get("regressions") == ["T-102"],
           "compare() didn't count a regression ticket missing from now. A ticket that isn't scored "
           "any more scored nothing: use now.get(ticket_id, 0.0)." + hints(7), see=SUITES)


def committed_baseline():
    if not git_ok("cat-file", "-e", f"HEAD:{BASELINE_FILE}"):
        if (work_root() / BASELINE_FILE).is_file():
            fail(f"{BASELINE_FILE} isn't committed yet: git add {BASELINE_FILE}, then commit.", see=TASK7)
        fail(f"There's no {BASELINE_FILE} yet. Make it with `uv run python work/agents-evals/evals.py "
             "--save` (this module's fake model running), then commit it.", see=TASK7)
    try:
        baseline = json.loads(git("show", f"HEAD:{BASELINE_FILE}"))
    except ValueError:
        baseline = None
    if not isinstance(baseline, dict) or not all(isinstance(v, (int, float)) for v in baseline.values()):
        fail(f"The committed {BASELINE_FILE} isn't what --save writes. Run it again and commit it.",
             see=TASK7)
    return baseline


def test_baseline_is_committed():
    """baseline.json is committed, with the fake model's scores"""
    baseline = committed_baseline()
    expect(set(baseline) == set(WANT),
           f"The committed {BASELINE_FILE} scores {sorted(baseline)}, but it should score the 15 "
           "tickets. Save it again with --save and commit it.", see=TASK7)
    off = [t for t in WANT if abs(baseline[t] - WANT[t]) > 0.005]
    expect(not off,
           f"The committed {BASELINE_FILE} scores {', '.join(f'{t} {baseline[t]:.2f}' for t in off)}, "
           f"but on the fake model they score {', '.join(f'{WANT[t]:.2f}' for t in off)}. Start this "
           "module's fake model (`uv run course fake-llm agents-evals`), run --save, and commit it.",
           see=TASK7)


def run_gate(llm, tmp_path, baseline):
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(baseline))
    env = {**os.environ, "LLM_BASE_URL": llm.base_url, "LLM_API_KEY": "course-test-key",
           "LLM_MODEL": "course-model"}
    llm.clear()
    try:
        r = subprocess.run([sys.executable, "work/agents-evals/evals.py", "--gate", "--baseline", str(path)],
                           cwd=work_root(), env=env, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        fail("evals.py --gate didn't finish within 3 minutes against the fake model.", see=TASK7)
    return r, len(llm.model_requests)


def test_gate_passes_and_fails(tmp_path):
    """evals.py --gate exits 0 against the baseline, and 1 when a regression ticket drops"""
    evals()
    with fake() as (llm, _):
        r, sent = run_gate(llm, tmp_path, WANT)
        output = (r.stdout + r.stderr).strip()
        expect(sent > 0 and r.returncode == 0,
               f"evals.py --gate exited with {r.returncode} against the fake model's own scores "
               f"after {sent} request(s). It should run the suite and pass. It printed:\n{output[-800:]}",
               see=TASK7)
        r, _ = run_gate(llm, tmp_path, {**WANT, "T-105": 1.0})
        output = (r.stdout + r.stderr).strip()
        expect(r.returncode == 1 and "T-105" in r.stdout,
               f"evals.py --gate exited with {r.returncode} against a baseline where T-105 scored 1.0 "
               "(so it's in the regression suite) and now scores 0.67. It should fail, exit 1, and "
               f"name T-105. It printed:\n{output[-800:]}", see=SUITES)


def read_workflow():
    if not git_ok("cat-file", "-e", f"HEAD:{WORKFLOW_FILE}"):
        if (work_root() / WORKFLOW_FILE).is_file():
            fail(f"{WORKFLOW_FILE} isn't committed yet: git add {WORKFLOW_FILE}, then commit.", see=WORKFLOW)
        fail(f"There's no {WORKFLOW_FILE} yet, in .github/workflows/ at the top of the course "
             "folder. Write it as the lesson shows, then commit it. (Not evals.yml: that name is "
             "another module's gate.)", see=WORKFLOW)
    text = git("show", f"HEAD:{WORKFLOW_FILE}")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as err:
        where = getattr(err, "problem_mark", None)
        line = f" near line {where.line + 1}" if where else ""
        fail(f"{WORKFLOW_FILE} isn't valid YAML{line}: {getattr(err, 'problem', err)}. Check the "
             "indentation: two spaces per level, and `- ` before each step.", see=WORKFLOW)
    if not isinstance(data, dict):
        fail(f"{WORKFLOW_FILE} should be a workflow: name, on and jobs.", see=WORKFLOW)
    return text, data


def run_lines(step):
    text = str(step.get("run") or "").replace("\\\n", " ")
    lines = (re.sub(r"(^|\s)#.*$", "", line).strip() for line in text.splitlines())
    return [line for line in lines if line]


def find(steps, test):
    return next(((i, 0) for i, step in enumerate(steps) if test(step)), None)


def find_line(steps, *words):
    for i, step in enumerate(steps):
        for j, line in enumerate(run_lines(step)):
            if all(word in line for word in words):
                return i, j
    return None


def truthy(value):
    return value not in (None, False, "false", "False", 0, "")


def test_workflow_runs_the_gate():
    """.github/workflows/agent-evals.yml starts the fake model and runs evals.py --gate on every push"""
    _, data = read_workflow()
    on = data.get("on", data.get(True))
    pushed = on == "push" or (isinstance(on, list) and "push" in on) or (isinstance(on, dict) and "push" in on)
    expect(pushed, f"{WORKFLOW_FILE} doesn't run on push. Under `on:`, add `push:` and `pull_request:`.",
           see=WORKFLOW)
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or len(jobs) != 1:
        fail(f"{WORKFLOW_FILE} should have one job: each job runs on its own machine, so a fake model "
             "started in one can't answer another.", see=WORKFLOW)
    job = next(iter(jobs.values()))
    steps = job.get("steps") if isinstance(job, dict) else None
    if not isinstance(steps, list) or not all(isinstance(s, dict) for s in steps):
        fail(f"The job in {WORKFLOW_FILE} has no list of steps.", see=WORKFLOW)
    checkout = find(steps, lambda st: str(st.get("uses", "")).startswith("actions/checkout@"))
    setup = find(steps, lambda st: str(st.get("uses", "")).startswith("astral-sh/setup-uv@"))
    install = find_line(steps, "uv sync")
    start = find_line(steps, "fake-llm", "agents-evals", "--background")
    gate_at = find_line(steps, "work/agents-evals/evals.py", "--gate")
    for found, what in ((checkout, "check out your code (`- uses: actions/checkout@v7`)"),
                        (setup, "install uv (`- uses: astral-sh/setup-uv@v7`)"),
                        (install, "install the packages (`uv sync --frozen`)"),
                        (start, "start this module's fake model "
                                "(`uv run --no-sync course fake-llm agents-evals --background`)"),
                        (gate_at, "run the gate (`uv run --no-sync python work/agents-evals/evals.py --gate`)")):
        expect(found is not None, f"The workflow never has a step to {what}.", see=WORKFLOW)
    expect(checkout < install < start < gate_at and setup < install,
           "The workflow's steps are in the wrong order: check out, set up uv, install, start the "
           "fake model, then the gate.", see=WORKFLOW)
    step = steps[gate_at[0]]
    line = run_lines(step)[gate_at[1]]
    after = line[line.index("work/agents-evals/evals.py"):]
    expect("--save" not in after,
           "The workflow runs evals.py --save, which overwrites the baseline and always passes. In CI, "
           "run --gate only.", see=SUITES)
    expect("|" not in after,
           "The gate's command goes through `|` or `||`, so the step's exit code isn't the gate's and a "
           "regression could pass. Run it on its own.", see=SUITES)
    expect(not any(re.search(r"\bexit\s+0\b", text) for text in run_lines(step))
           and not truthy(step.get("continue-on-error")) and not truthy(job.get("continue-on-error")),
           "Something in the workflow makes a failed gate pass (`exit 0` or `continue-on-error`). "
           "Remove it: the gate's exit code must fail CI.", see=SUITES)
    env = {}
    for scope in (data.get("env"), job.get("env"), step.get("env")):
        if isinstance(scope, dict):
            env.update(scope)
    started = run_lines(steps[start[0]])[start[1]]
    port = re.search(r"--port[= ]+(\d+)", started)
    port = int(port.group(1)) if port else FAKE_PORT
    url = str(env.get("LLM_BASE_URL", "")).rstrip("/")
    fakes = (f"http://127.0.0.1:{port}/v1", f"http://localhost:{port}/v1")
    expect(url in fakes,
           f"The gate's step has LLM_BASE_URL {env.get('LLM_BASE_URL')!r}. CI has no .env: set it in "
           f"the workflow's `env:`, pointing at the fake model it started: {fakes[0]}.", see=WORKFLOW)
    expect(env.get("LLM_API_KEY") == "course-test-key" and env.get("LLM_MODEL") == "course-model",
           "Set LLM_API_KEY: course-test-key and LLM_MODEL: course-model in the workflow's `env:`: "
           "the fake model's settings, which are no secret.", see=WORKFLOW)


def test_workflow_holds_no_secrets():
    """the workflow uses no secrets: the fake model needs none"""
    text, _ = read_workflow()
    used = re.search(r"\$\{\{[^}]*\bsecrets\b[^}]*\}\}", text)
    if used:
        fail(f"{WORKFLOW_FILE} uses a secret (`{used.group(0)}`). The gate runs on the fake model: "
             "take the secret out. Real-model evals run by hand, with `uv run course live`.", see=SUITES)
    expect_no_keys_committed(paths=[".github"], see=SUITES)
