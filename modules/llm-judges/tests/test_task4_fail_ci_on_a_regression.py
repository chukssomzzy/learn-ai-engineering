"""Fail CI on a regression"""

import json
import os
import re
import subprocess
import sys

import yaml
from _checks import (GATE_FILE, GATES, TASK4, WORKFLOW, close, fake, gate, judge_requests,
                     ref_scores, run, solution)

from course.testing import expect, expect_no_keys_committed, fail, git, git_ok, work_root

WORKFLOW_FILE = ".github/workflows/evals.yml"
BASELINE_FILE = "work/llm-judges/baseline.json"
FAKE_PORT = 8100  # the fake model's port, unless the workflow starts it with --port


def test_regressions():
    """regressions() names the scores that dropped by more than the threshold"""
    g = gate()
    before = {"good": 0.75, "cites": 0.5}
    cases = [
        ({"good": 0.75, "cites": 0.5}, [], "nothing changed"),
        ({"good": 1.0, "cites": 0.75}, [], "both went UP: better, not a regression"),
        ({"good": 0.5, "cites": 0.5}, ["good"], "good dropped by 0.25"),
        ({"good": 0.75, "cites": 0.25}, ["cites"], "cites dropped by 0.25"),
        ({"good": 0.25, "cites": 0.25}, ["cites", "good"], "both dropped"),
        ({"good": 0.75}, ["cites"], "cites is missing now (counts as 0)"),
    ]
    for now, want, why in cases:
        got = run(g, "regressions", now, before, 0.125, task="Task 4", see=TASK4, file=GATE_FILE)
        if sorted(got or []) == sorted(want) and got != want:
            fail(f"regressions({now}, {before}, 0.125) gave {got}: the right names, but not "
                 "sorted. Use sorted(...).", see=GATES)
        if why.startswith("both went UP") and got:
            fail(f"regressions() said {got} dropped when both scores went up ({before} to {now}). "
                 "A drop is before - now: count a score only when before[name] - now[name] > "
                 "threshold.", see=GATES)
        expect(got == want,
               f"regressions({now}, {before}, threshold=0.125) gave {got!r}, but it should be "
               f"{want!r} ({why}). For each name in before, it's a regression when "
               "before[name] - now.get(name, 0) > threshold.", see=GATES)
    got = run(g, "regressions", {"good": 0.5, "cites": 0.5}, before, 0.3, task="Task 4",
              see=TASK4, file=GATE_FILE)
    expect(got == [],
           f"regressions(now, before, 0.3) gave {got} for a drop of 0.25, less than the threshold "
           "0.3. Compare with the parameter: use the parameter threshold, not THRESHOLD (the "
           "checks pass other thresholds).", see=GATES)
    got = run(g, "regressions", {"good": 0.5, "cites": 0.5}, before, 0.25, task="Task 4",
              see=TASK4, file=GATE_FILE)
    expect(got == [],
           f"regressions() gave {got} for a drop of exactly the threshold (0.25 with threshold "
           "0.25). The gate fails only when a score drops by MORE than the threshold: use >, not >=.",
           see=GATES)
    got = run(g, "regressions", {"good": 0.5, "cites": 0.5}, before, task="Task 4", see=TASK4,
              file=GATE_FILE)
    expect(got == ["good"],
           f"regressions(now, before) with no threshold given gave {got}: it should use "
           "THRESHOLD (0.05), the parameter's default, and find that good dropped.", see=GATES)


def test_scores():
    """scores() answers the dev questions from their chunks and gives the judged and cited shares"""
    g = gate()
    s = solution()
    with fake() as llm:
        got = run(g, "scores", s.DEV, task="Task 4", see=TASK4, file=GATE_FILE)
        sent = llm.model_requests
    n = len(s.DEV)
    expect(len(sent) == 2 * n and len(judge_requests(llm)) == n,
           f"scores() sent {len(sent)} request(s) for {n} dev questions. It should send 2 per "
           "question: bot.answer(...) once, then judge() on that answer.", see=TASK4)
    want = ref_scores(s.DEV)
    expect(isinstance(got, dict) and set(got) == {"good", "cites"},
           f"scores() should give back {{\"good\": ..., \"cites\": ...}}, but gave back {got!r:.150}.",
           see=GATES)
    if close(got["cites"], 11 / 15):
        fail("scores()'s \"cites\" is 11/15: you divided by every question. Two dev questions "
             "have no lesson (and the right answer cites nothing): divide by the questions WITH "
             "a lesson, 13.", see=GATES)
    expect(close(got["good"], want["good"]),
           f"scores()'s \"good\" is {got['good']!r}, but the judge calls {want['good'] * n:.0f} of "
           f"the {n} answers good: {want['good']:.2f}.", see=GATES)
    expect(close(got["cites"], want["cites"]),
           f"scores()'s \"cites\" is {got['cites']!r}, but it should be {want['cites']:.2f}: of "
           "the questions with a lesson, the share whose reply[\"sources\"] include a chunk of "
           "that lesson (source.split(\"#\")[0]).", see=GATES)


def committed_baseline():
    if not git_ok("cat-file", "-e", f"HEAD:{BASELINE_FILE}"):
        if (work_root() / BASELINE_FILE).is_file():
            fail(f"{BASELINE_FILE} isn't committed yet. The gate in CI compares with the "
                 f"committed one: git add {BASELINE_FILE}, then commit.", see=TASK4)
        fail(f"There's no {BASELINE_FILE} yet. Make it with "
             "`uv run python work/llm-judges/gate.py --save` (fake model running), then commit "
             "it.", see=TASK4)
    try:
        baseline = json.loads(git("show", f"HEAD:{BASELINE_FILE}"))
    except ValueError:
        baseline = None
    if not isinstance(baseline, dict) or not all(isinstance(v, (int, float)) for v in baseline.values()):
        fail(f"The committed {BASELINE_FILE} isn't the scores --save writes. Run "
             "`uv run python work/llm-judges/gate.py --save` again and commit it.", see=TASK4)
    return baseline


def test_baseline_is_committed():
    """baseline.json is committed, with the dev set's scores"""
    s = solution()
    baseline = committed_baseline()
    want = ref_scores(s.DEV)
    expect(set(baseline) == set(want),
           f"The committed {BASELINE_FILE} has the scores {sorted(baseline)}, but scores() gives "
           f"{sorted(want)}. Run `uv run python work/llm-judges/gate.py --save` and commit it.",
           see=TASK4)
    for name in want:
        expect(abs(baseline[name] - want[name]) < 0.005,
               f"The committed {BASELINE_FILE} says {name} is {baseline[name]:.2f}, but the bot "
               f"scores {want[name]:.2f} on the fake model. Save it again with the fake model of "
               "THIS module running (`uv run course fake-llm llm-judges`), then commit it.",
               see=TASK4)


def run_gate(llm, *args, tmp_path, baseline):
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(baseline))
    env = {**os.environ, "LLM_BASE_URL": llm.base_url, "LLM_API_KEY": "course-test-key",
           "LLM_MODEL": "course-model"}
    llm.clear()
    try:
        r = subprocess.run([sys.executable, f"work/llm-judges/{GATE_FILE}", "--baseline", str(path), *args],
                           cwd=work_root(), env=env, capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        fail("gate.py didn't finish within 2 minutes against the fake model.", see=TASK4)
    return r, len(llm.model_requests)


def test_gate_passes_and_fails(tmp_path):
    """gate.py exits 0 against your baseline, and 1 when a score dropped"""
    gate()
    baseline = committed_baseline()
    with fake() as llm:
        r, sent = run_gate(llm, tmp_path=tmp_path, baseline=baseline)
        output = (r.stdout + r.stderr).strip()
        expect(sent > 0,
               f"gate.py exited with {r.returncode} without asking the model anything. It must "
               f"score the bot every time it runs: main() calls scores(DEV). It printed:\n{output[-600:]}",
               see=TASK4)
        expect(r.returncode == 0,
               f"gate.py exited with {r.returncode} against your own committed baseline, on the "
               f"fake model. It should pass (exit 0) when nothing changed. It printed:\n{output[-800:]}",
               see=TASK4)
        worse = {**baseline, "good": baseline["good"] + 0.2}
        r, sent = run_gate(llm, tmp_path=tmp_path, baseline=worse)
        output = (r.stdout + r.stderr).strip()
        expect(r.returncode == 1 and sent > 0,
               f"gate.py exited with {r.returncode} against a baseline whose \"good\" is 0.2 higher "
               "than the bot scores now. That's a drop of 0.2, more than THRESHOLD: it should exit "
               f"1, so CI fails. It printed:\n{output[-800:]}", see=GATES)
        expect("good" in r.stdout,
               f"gate.py failed, but didn't say which score dropped. It printed:\n{output[-600:]}",
               see=GATES)


def read_workflow():
    if not git_ok("cat-file", "-e", f"HEAD:{WORKFLOW_FILE}"):
        if (work_root() / WORKFLOW_FILE).is_file():
            fail(f"{WORKFLOW_FILE} isn't committed yet. GitHub only runs workflows you commit and "
                 f"push: git add {WORKFLOW_FILE}, then commit.", see=WORKFLOW)
        fail(f"There's no {WORKFLOW_FILE} yet, at the top of the course folder (next to "
             "check.yml in .github/workflows/). Write it as the lesson shows, then commit it.",
             see=WORKFLOW)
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


def steps_of(data):
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        fail(f"{WORKFLOW_FILE} has no jobs. Under `jobs:`, add one job (like `gate:`) with "
             "`runs-on: ubuntu-latest` and its `steps:`.", see=WORKFLOW)
    if len(jobs) != 1:
        fail(f"{WORKFLOW_FILE} has {len(jobs)} jobs. Keep one job: each job runs on its own "
             "machine, so a fake model started in one job can't answer another.", see=WORKFLOW)
    job = next(iter(jobs.values()))
    steps = job.get("steps") if isinstance(job, dict) else None
    if not isinstance(steps, list) or not all(isinstance(step, dict) for step in steps):
        fail(f"The job in {WORKFLOW_FILE} has no list of steps. Each step starts with `- ` under "
             "`steps:`.", see=WORKFLOW)
    return job, steps


def run_lines(step):
    """The lines of a step's `run:`, with comments, blank lines and backslash line breaks taken out."""
    text = str(step.get("run") or "").replace("\\\n", " ")
    lines = (re.sub(r"(^|\s)#.*$", "", line).strip() for line in text.splitlines())
    return [line for line in lines if line]


def find(steps, test):
    """Where the first step that passes test is: (step, 0), so it sorts with find_line's."""
    return next(((i, 0) for i, step in enumerate(steps) if test(step)), None)


def find_line(steps, *words):
    """Where the first `run:` line holding all these words is: (step, line), or None."""
    for i, step in enumerate(steps):
        for j, line in enumerate(run_lines(step)):
            if all(word in line for word in words):
                return i, j
    return None


def truthy(value):
    return value not in (None, False, "false", "False", 0, "")


def test_workflow_runs_the_gate():
    """.github/workflows/evals.yml starts the fake model and runs gate.py on every push"""
    _, data = read_workflow()
    on = data.get("on", data.get(True))  # YAML 1.1 reads a bare `on` as True
    pushed = on == "push" or (isinstance(on, list) and "push" in on) or (isinstance(on, dict) and "push" in on)
    expect(pushed,
           f"{WORKFLOW_FILE} doesn't run on push. Start it with `on:` and, under it, `push:` and "
           "`pull_request:`, so every push runs the gate.", see=WORKFLOW)
    job, steps = steps_of(data)
    checkout = find(steps, lambda st: str(st.get("uses", "")).startswith("actions/checkout@"))
    expect(checkout is not None,
           "The workflow's job never checks out your code. Its first step: "
           "`- uses: actions/checkout@v7`.", see=WORKFLOW)
    setup = find(steps, lambda st: str(st.get("uses", "")).startswith("astral-sh/setup-uv@"))
    expect(setup is not None,
           "The workflow never installs uv. Add the step `- uses: astral-sh/setup-uv@v7`, with "
           "`python-version: \"3.12\"`, as in your check.yml.", see=WORKFLOW)
    install = find_line(steps, "uv sync")
    expect(install is not None,
           "The workflow never installs the course's packages. Add a step that runs "
           "`uv sync --frozen`.", see=WORKFLOW)
    start = find_line(steps, "fake-llm", "llm-judges", "--background")
    if start is None and find_line(steps, "fake-llm", "llm-judges") is not None:
        fail("The workflow starts the fake model without --background, so that step would wait "
             "forever for Ctrl+C. Run `uv run --no-sync course fake-llm llm-judges --background`.",
             see=WORKFLOW)
    expect(start is not None,
           "The workflow never starts the fake model. Add a step that runs "
           "`uv run --no-sync course fake-llm llm-judges --background` before the gate.",
           see=WORKFLOW)
    gate_at = find_line(steps, "work/llm-judges/gate.py")
    expect(gate_at is not None,
           "The workflow never runs the gate. Add a step that runs "
           "`uv run --no-sync python work/llm-judges/gate.py`.", see=WORKFLOW)
    expect(checkout < install < start < gate_at and setup < install,
           "The workflow's steps are in the wrong order. Steps run top to bottom: check out "
           "(actions/checkout), set up uv (astral-sh/setup-uv), install (`uv sync --frozen`), "
           "start the fake model, then the gate. Starting the fake model and running the gate in "
           "one `run:` is fine too, with the fake-llm line first.", see=WORKFLOW)
    step = steps[gate_at[0]]
    line = run_lines(step)[gate_at[1]]
    after = line[line.index("work/llm-judges/gate.py"):]
    expect("--save" not in after,
           "The workflow runs gate.py --save, which overwrites the baseline and always passes. "
           "In CI, run plain `gate.py`: it compares with the committed baseline.", see=GATES)
    expect("||" not in after,
           "The gate's step ignores its failure: `||` after gate.py runs the command after it "
           "whenever the gate fails, and the step passes. A regression would never fail CI. "
           "Remove it: the step's exit code IS the gate.", see=GATES)
    expect("|" not in after,
           "The gate's output goes through a pipe (`gate.py | ...`). The step's exit code is then "
           "the last command's in the pipe, not the gate's, so a regression could pass. Run "
           "gate.py on its own line.", see=GATES)
    expect(not any(re.search(r"\bexit\s+0\b", text) for text in run_lines(step)),
           "The gate's step runs `exit 0`, which says \"passed\" whatever the gate found. Remove "
           "it: the step's exit code must be the gate's.", see=GATES)
    expect(not truthy(step.get("continue-on-error")),
           "The gate's step has `continue-on-error`, so GitHub marks the run green even when the "
           "gate fails. Remove that line: the step's exit code IS the gate.", see=GATES)
    expect(not truthy(job.get("continue-on-error")),
           "The workflow's job has `continue-on-error`, so a failed gate never fails the run. "
           "Remove that line: the gate's exit code must fail CI.", see=GATES)
    expect(step.get("if") in (None, "success()"),
           "The gate's step has an `if:`. Leave it out, so the gate runs on every push.",
           see=WORKFLOW)
    env = {}
    for scope in (data.get("env"), job.get("env"), step.get("env")):
        if isinstance(scope, dict):
            env.update(scope)
    url = str(env.get("LLM_BASE_URL", "")).rstrip("/")
    started = run_lines(steps[start[0]])[start[1]]
    port = re.search(r"--port[= ]+(\d+)", started)
    port = int(port.group(1)) if port else FAKE_PORT
    fakes = (f"http://127.0.0.1:{port}/v1", f"http://localhost:{port}/v1")
    other = re.fullmatch(r"http://(127\.0\.0\.1|localhost):(\d+)/v1", url)
    if other and int(other.group(2)) != port:
        fail(f"The workflow starts the fake model on port {port}, but LLM_BASE_URL is {url}, "
             f"port {other.group(2)}: the gate would ask a port where nothing is listening. Use "
             f"LLM_BASE_URL: http://127.0.0.1:{port}/v1 (or leave --port out, and use 8100 in "
             "both).", see=WORKFLOW)
    expect(url in fakes,
           f"The gate's step has LLM_BASE_URL {env.get('LLM_BASE_URL')!r}. In CI there's no .env "
           "(Git ignores it), so set the three settings in the workflow's `env:`, pointing at the "
           f"fake model it started: LLM_BASE_URL: {fakes[0]}.", see=WORKFLOW)
    expect(env.get("LLM_API_KEY") == "course-test-key" and env.get("LLM_MODEL") == "course-model",
           "Set LLM_API_KEY: course-test-key and LLM_MODEL: course-model in the workflow's `env:`, "
           "next to LLM_BASE_URL: the fake model's settings, which are no secret.", see=WORKFLOW)


def test_workflow_holds_no_secrets():
    """the workflow uses no secrets: the fake model needs none"""
    text, _ = read_workflow()
    # Only a ${{ ... secrets ... }} expression uses one: the word in a comment is harmless.
    used = re.search(r"\$\{\{[^}]*\bsecrets\b[^}]*\}\}", text)
    if used:
        fail(f"{WORKFLOW_FILE} uses a secret (`{used.group(0)}`). The gate runs on the fake model, "
             "which needs no key: take the secret out. Real-model evals run by hand (`uv run "
             "course live`), never in this gate.", see=GATES)
    expect_no_keys_committed(paths=[".github"], see=GATES)
