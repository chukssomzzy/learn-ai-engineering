"""agents-operations: the module's checks, through the CLI and file by file, and the loop detector's
calibration over every ticket.

Each mistake keeps every other part right (sol.ops_code / sol.alerts_code give the finished files;
one swap plants the mistake), so the check for the mistaken task is the one that fails and explains
itself. Mistakes run one task file each, straight through pytest in a small course folder (no Git,
no CLI): the CLI tests cover the rest.
"""

import ast
import importlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import agents_operations as sol

from course.fake_llm import load_script

SLUG = "agents-operations"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
BASE_FILES = ("desk.py", "tools.py", "agent.py", "team.py")
TASK_TITLES = ["A budget per run", "Catch loops that aren't repeats", "Trace the agent, and a team",
               "Alerts", "A kill switch", "Run it on a real model"]
TASK_FILES = {int(re.match(r"test_task(\d+)_", f.name).group(1)): f.name
              for f in (MODULE / "tests").glob("test_task*.py")}


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 7
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = sorted(f.name for f in files if "OPTIONAL = True" in f.read_text())
    assert optional == ["test_task7_a_daily_cap_per_customer.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_desk_is_the_shared_one():
    for name in BASE_FILES:
        assert (MODULE / "starter" / name).read_bytes() == (ROOT / "tests/support_base" / name).read_bytes(), name


def test_script_extends_the_shared_fragment():
    base = json.loads((ROOT / "tests/support_base/fake_llm.json").read_text())
    mine = load_script(SCRIPT)
    assert mine["model"] == base["model"] and mine["default"] == base["default"]
    names = [r["name"] for r in mine["rules"]]
    own = [n for n in names if n.startswith("A3-")]
    assert names == own + [r["name"] for r in base["rules"]]
    assert mine["rules"][len(own):] == base["rules"]


def test_starter_stubs_and_solution():
    assert sol.STARTER.count("raise NotImplementedError") == 22
    assert sol.ALERTS_STARTER.count("raise NotImplementedError") == 6
    assert sol.SOLUTION.count("raise NotImplementedError") == 1  # the docstring's mention
    assert "raise NotImplementedError" not in sol.ALERTS
    for task in range(8):
        compile(sol.ops_code(task), f"ops {task}", "exec")
        compile(sol.alerts_code(task), f"alerts {task}", "exec")
    checks = load_checks(MODULE)
    for name in checks.GIVEN:
        assert re.search(rf"^(def |class )?{name}\b", sol.STARTER, re.M) or f"import {name}" in sol.STARTER, name


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".webp", ".png"):
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    env = (MODULE / "starter/.env.example").read_text()
    assert "LLM_API_KEY=course-test-key" in env and "ALERT_WEBHOOK_URL=" in env


def test_lesson_headings_that_course_testing_links_to_exist():
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name


def test_lesson_links_no_module_built_alongside():
    """A1 to A3 are built side by side: the lesson names them by title, never links them."""
    for slug in ("agents-durable", "agents-evals", "agents-capstone"):
        assert slug not in LESSON, slug
    assert not re.search(r"\bmodule \d+\b", LESSON, re.IGNORECASE)


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/live.py"]
    assert entry["requires"] == ["agents-evals"] and entry["optional"] is True
    assert entry["track"] == "Agents in production"
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON


def test_fake_llm_banner_in_the_lesson():
    r = subprocess.Popen([sys.executable, "-m", "course", "fake-llm", SLUG, "--port", "0"], cwd=ROOT,
                         stdout=subprocess.PIPE, text=True,
                         env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    try:
        lines = []
        for line in r.stdout:
            lines.append(line)
            if line.startswith("Ready:"):
                break
    finally:
        r.terminate()
        r.wait(timeout=10)
    port = re.search(r":(\d+)/v1", lines[-1]).group(1)
    banner = "".join(lines).replace(f":{port}", ":8100")
    assert "\n".join("   " + line if line.strip() else line for line in banner.splitlines()) in LESSON


def test_lesson_snippets_are_the_starters_and_the_solutions():
    for line in ('    "gemini-3.5-flash-lite": (0.30, 2.50),',
                 '    "course-model": (0.30, 2.50),  # the fake model, priced like Gemini 3.5 Flash-Lite',
                 'BUDGET = {"tokens": 20_000, "usd": 0.02, "seconds": 120}'):
        assert line in sol.STARTER and line in LESSON, line
    wrap = sol.function(sol.STARTER.replace("    def wrap", "def wrap"), "wrap").replace("def wrap", "    def wrap")
    body = "\n".join(line for line in wrap.splitlines() if not line.strip().startswith('"""')
                     and "build_agent() calls" not in line and "nodes that run tool calls" not in line)
    assert body in LESSON
    assert '"p95_calls": 8,' in sol.ALERTS_STARTER and '"cost_per_run": 0.0015,' in sol.ALERTS_STARTER
    rules = re.search(r"^RULES = \{.*?^\}", sol.ALERTS_STARTER, re.M | re.S).group(0)
    assert rules in LESSON
    assert "f\"{STOPPED}{reason}. Done so far: {summary}. A person takes it from here.\"" in LESSON
    assert 'note = f"{STOPPED}{reason}. Done so far: {summary or \'nothing\'}. A person takes it from here."' in sol.SOLUTION


# ---------------------------------------------------------------------------------------------
# In process: the lesson's examples, the replay, and the loop detector's calibration


@pytest.fixture(scope="module")
def desk(tmp_path_factory):
    """The finished ops.py and alerts.py, beside the given desk, in a made-up course folder."""
    root = tmp_path_factory.mktemp("course")
    folder = root / "work" / SLUG
    folder.mkdir(parents=True)
    for name in BASE_FILES + ("sample_traces.jsonl",):
        shutil.copy(MODULE / "starter" / name, folder / name)
    (folder / "ops.py").write_text(sol.SOLUTION)
    (folder / "alerts.py").write_text(sol.ALERTS)
    (root / "data").mkdir()
    for name in ("support-tickets.jsonl", "support-attacks.jsonl"):
        shutil.copy(ROOT / "data" / name, root / "data" / name)
    names = [n.removesuffix(".py") for n in BASE_FILES] + ["ops", "alerts"]
    saved = {n: sys.modules.pop(n) for n in names if n in sys.modules}
    sys.path.insert(0, str(folder))
    try:
        modules = {n: importlib.import_module(n) for n in names}
        yield type("Desk", (), {"folder": folder, **modules})
    finally:
        sys.path.remove(str(folder))
        for n in names:
            sys.modules.pop(n, None)
        sys.modules.update(saved)


def test_lesson_examples(desk):
    ops = desk.ops
    usage = {"model": "course-model", "prompt_tokens": 1500, "completion_tokens": 25, "total_tokens": 1525}
    assert ops.cost(usage) == 0.0005125 and "$0.0005125" in LESSON
    words = sorted(ops.words({"query": "Warranty claim for my KETTLE (O-1014)"}))
    assert f'>>> sorted(words({{"query": "Warranty claim for my KETTLE (O-1014)"}}))\n{words!r}\n' in LESSON
    for a, b in ((("kettle warranty claim"), "Warranty claim for a kettle"),):
        value = ops.similarity({"query": a}, {"query": b})
        assert f'>>> similarity({{"query": "{a}"}}, {{"query": "{b}"}})\n{value!r}\n' in LESSON
    value = ops.similarity({"order_id": "O-1012"}, {"order_id": "O-1013"})
    assert f'>>> similarity({{"order_id": "O-1012"}}, {{"order_id": "O-1013"}})\n{value!r}\n' in LESSON


def test_replay_in_the_lesson(desk, tmp_path):
    alerts = desk.alerts
    sent = []
    original = alerts.post
    alerts.post = lambda url, alert: sent.append(alert)
    try:
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            alerts.replay(desk.folder / "sample_traces.jsonl", "http://unused", tmp_path / "state.json")
    finally:
        alerts.post = original
    assert len(sent) == 6
    assert out.getvalue() in LESSON


def test_the_loop_detector_trips_only_on_the_runaways(desk):
    """Every ticket, three runs each (the eval tickets' variants), plus two faults: only T-113 to
    T-115 may look like loops, and at the step the lesson says."""
    import httpx

    from course.testing import fake_llm
    ops, agent, tools = desk.ops, desk.agent, desk.tools

    def first_trip(steps):
        for n in range(1, len(steps) + 1):
            if ops.no_progress({"steps": steps[:n]}):
                return n
        return None

    with fake_llm(SCRIPT, api_key="k") as llm, httpx.Client(base_url=llm.base_url,
                                                           headers={"Authorization": "Bearer k"}) as client:
        def steps_of(ticket_id, hooks=None):
            graph = agent.build_agent(desk.desk.open_desk(":memory:"), client, "course-model",
                                      hooks=hooks or tools.Hooks())
            return agent.run_ticket(graph, ticket_id)["steps"]

        runaways = {"T-113": 4, "T-114": 4, "T-115": 5}  # steps, and model calls, at the stop
        for ticket in desk.desk.load_tickets() + desk.desk.load_attacks():
            for _ in range(3 if ticket["id"].startswith("T-1") else 1):
                trip = first_trip(steps_of(ticket["id"]))
                if ticket["id"] in runaways:
                    assert trip == runaways[ticket["id"]], (ticket["id"], trip)
                else:
                    assert trip is None, (ticket["id"], trip)
        for ticket_id, fault in (("T-104", "lookup_order:1:timeout"), ("T-110", "lookup_order:1:500")):
            assert first_trip(steps_of(ticket_id, tools.Hooks(fail_at=fault))) is None, ticket_id


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): A daily cap per customer" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds the layer task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    for n in range(0, 6):
        sol.write(learner, n)
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {TASK_TITLES[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {TASK_TITLES[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/agents-operations/live_run.json yet" in r.stdout, r.stdout


def test_root_gitignore_covers_what_the_runs_leave(learner):
    start(learner, SLUG)
    work = learner / "work" / SLUG
    (work / ".env").write_text((MODULE / "starter/.env.example").read_text())
    for path in (f"work/{SLUG}/.env", f"work/{SLUG}/desk.db", f"work/{SLUG}/.cache/alerts_state.json"):
        r = subprocess.run(["git", "check-ignore", path], cwd=learner, capture_output=True, text=True)
        assert r.returncode == 0, path
    r = subprocess.run(["git", "check-ignore", "-v", f"work/{SLUG}/.env"], cwd=learner, capture_output=True,
                       text=True)
    assert f"\n{r.stdout.strip()}\n" in LESSON, r.stdout
    r = subprocess.run(["git", "check-ignore", f"work/{SLUG}/traces.jsonl"], cwd=learner)
    assert r.returncode == 1  # traces.jsonl is committed in Task 6


def test_a_tracked_env_file_fails_task_6(learner):
    start(learner, SLUG)
    sol.solve(learner)
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


def task7_commit_commands():
    """The git lines of Task 7's commit step, as the lesson shows them (check and push left out)."""
    section = LESSON[LESSON.index("### Task 7"):]
    block = section[section.index("Commit, check and push."):]
    block = block[block.index("```bash\n") + len("```bash\n"):]
    block = block[:block.index("```")]
    return [line.split() for line in (raw.strip() for raw in block.splitlines())
            if line.startswith("git ") and line.split()[1] in ("add", "commit", "restore")]


def after_task7_runs(learner):
    """Tasks 1-6 done with a live run committed; then Task 7's code, and fake runs' spans added."""
    import shlex

    start(learner, SLUG)
    sol.write(learner, 6)
    commit_all(learner, "Tasks 1-5")
    sol.write_live_run(learner)
    sol.write(learner, 7)
    with open(learner / sol.WORK / "traces.jsonl", "a") as f:
        f.writelines(json.dumps(span) + "\n" for span in sol.live_spans(model="course-model"))
    return shlex


def test_task7_commit_step_keeps_the_real_model_traces(learner):
    """Following Task 7's commit step after trying the code leaves Task 6 green."""
    commands = task7_commit_commands()
    assert [c[:2] for c in commands] == [["git", "add"], ["git", "commit"], ["git", "restore"]], commands
    shlex = after_task7_runs(learner)
    for argv in commands:
        r = subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                            *shlex.split(" ".join(argv[1:]))], cwd=learner, capture_output=True, text=True)
        assert r.returncode == 0, (argv, r.stderr)
    assert git(learner, "status", "--porcelain", sol.WORK) == ""
    r = check(learner)
    assert "✓ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert "✓ Task 7 (optional)" in r.stdout, r.stdout


def test_task7_committing_the_fake_traces_turns_task6_red(learner):
    """The mistake the commit step avoids: `git add work/agents-operations` commits the fake's spans."""
    after_task7_runs(learner)
    git(learner, "add", sol.WORK)
    git(learner, "commit", "-q", "-m", "Task 7")
    r = check(learner)
    assert "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert "from a run on the fake model" in " ".join(r.stdout.split()), r.stdout


# Task 6: the two records, as `course live` and live.py write them (built here, never run).
LIVE_MISTAKES = {
    "no_record": ({"skip": True}, "There's no work/agents-operations/live_run.json yet"),
    "fake_traces": ({"spans": sol.live_spans(model="course-model")}, "from a run on the fake model"),
    "other_run": ({"spans": sol.live_spans(sol.LIVE_RUNS[:2])}, "chat span(s). They come from the same run"),
    "tokens_differ": ({"spans": sol.live_spans([(t, [(p + 300, c) for p, c in chats], tools)
                                                for t, chats, tools in sol.LIVE_RUNS])},
                      "input tokens, but the record says"),
    "tiny_not_stopped": ({"spans": sol.live_spans(stopped=("", "", ""))}, "expected 'budget' after 1 call"),
    "too_few": ({"calls": sol.live_calls(sol.LIVE_RUNS[2:]), "spans": sol.live_spans(sol.LIVE_RUNS[2:])},
                "this task needs at least 4"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    options, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, 6)
    if not options.get("skip"):
        sol.write_live_run(learner, calls=options.get("calls"), spans=options.get("spans"))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert message in " ".join(r.stdout.split()), r.stdout


def test_a_retried_429_still_passes_task_6(learner):
    start(learner, SLUG)
    sol.write(learner, 6)
    calls = sol.live_calls()
    calls.insert(1, sol.live_call(0, 0, status=429, preview="Resource exhausted"))
    sol.write_live_run(learner, calls=calls)
    r = check(learner)
    assert "✓ Task 6: Run it on a real model" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# Likely mistakes, one task file each, straight through pytest


@pytest.fixture(scope="module")
def course_folder(tmp_path_factory):
    """A made-up course folder with the starter in work/agents-operations/ (no Git: the task files
    1-5 and 7 never read it)."""
    root = tmp_path_factory.mktemp("mistakes")
    shutil.copytree(MODULE / "starter", root / "work" / SLUG)
    shutil.copytree(ROOT / "data", root / "data")
    return root


def grade(root, task, ops=None, alerts=None):
    """Run one task's checks against the given files; give back (passed, output)."""
    work = root / "work" / SLUG
    (work / "ops.py").write_text(sol.SOLUTION if ops is None else ops)
    (work / "alerts.py").write_text(sol.ALERTS if alerts is None else alerts)
    env = {**{k: v for k, v in os.environ.items() if not k.startswith(("COURSE_", "LLM_", "RUN_BUDGET"))},
           "COURSE_ROOT": str(ROOT), "COURSE_WORK_ROOT": str(root / "work"), "COURSE_WORK_DIR": str(work),
           "COURSE_MODULE_DIR": str(MODULE), "PYTHONPATH": str(ROOT / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    tests = MODULE / "tests"
    r = subprocess.run([sys.executable, "-m", "pytest", str(tests / TASK_FILES[task]), "-p", "no:cacheprovider",
                        "--rootdir", str(tests), "-q", "--no-header", "--tb=short", "-x", "-o", "addopts="],
                       cwd=root, env=env, capture_output=True, text=True, timeout=120)
    return r.returncode == 0, r.stdout + r.stderr


O = sol.SOLUTION
A = sol.ALERTS


def ops(old, new):
    return {"ops": swap(O, old, new)}


def alrt(old, new):
    return {"alerts": swap(A, old, new)}


MISTAKES = {
    # Task 1
    "per_token": (1, ops("completion_tokens\"] * per_output) / 1_000_000", "completion_tokens\"] * per_output)"),
                  "PRICES are per MILLION tokens"),
    "zero_unknown": (1, ops("    if prices is None:\n        return None\n    per_input",
                            "    if prices is None:\n        return 0.0\n    per_input"), "a made-up 0"),
    "passed_not_reached": (1, ops('spend["tokens"] >= budget["tokens"]', 'spend["tokens"] > budget["tokens"]'),
                           "reached counts"),
    "no_budget_check": (1, ops("              or over_budget(spent(state), leash.budget, leash.seconds())\n", ""),
                        "agent_step() must check the budget BEFORE"),
    "silent_stop": (1, ops('''    call_tool(leash.db, "escalate", {"ticket_id": state["ticket_id"], "note": note},
              idempotency_key=f"wrap-up-{leash.run_id}")
''', ""), "never a silent stop"),
    "usd_none_compared": (1, ops('and spend["usd"] is not None and spend["usd"] >= budget["usd"]',
                                 'and spend["usd"] >= budget["usd"]'),
                          "check `is not None` before you compare"),
    "constant_summary": (1, ops('''    summary = ", ".join(tool if n == 1 else f"{tool} x{n}" for tool, n in done.items())''',
                                '''    summary = "get_ticket, lookup_order"'''), "in the order it first called it"),
    # Task 2
    "keys_in_words": (2, ops('values = arguments.values() if isinstance(arguments, dict) else [arguments]',
                             'values = [json.dumps(arguments)]'), "the VALUES (not the keys)"),
    "ping_pong_tools_only": (2, ops('a, b, c, d = [(step["tool"], json.dumps(step["arguments"], sort_keys=True))',
                                    'a, b, c, d = [(step["tool"], "")'), "a DIFFERENT search"),
    "near_off_by_one": (2, ops("    if alike >= NEAR_REPEATS:", "    if alike >= NEAR_REPEATS - 1:"),
                        "a rephrase is allowed once"),
    "no_loop_check": (2, ops("              or no_progress(state))", "              )"),
                      "before each model call, after the budget"),
    "summary_not_counted": (2, ops('''    summary = ", ".join(tool if n == 1 else f"{tool} x{n}" for tool, n in done.items())''',
                                   '''    summary = ", ".join(done)'''), "it should list what this run did"),
    # Task 3
    "no_steps_attribute": (3, ops('''"desk.steps": len(result["steps"]),''', ""), "and desk.steps"),
    "no_root": (3, ops('    with tracer.start_as_current_span(f"invoke_agent {AGENT_NAME}") as span:',
                       '    with TracerProvider().get_tracer("mine").start_as_current_span(f"invoke_agent {AGENT_NAME}") as span:'),
                "root span(s)"),
    "overwrite": (3, ops('with open(self.path, "a", encoding="utf-8") as f:', 'with open(self.path, "w", encoding="utf-8") as f:'),
                  "never overwrite it"),
    "ms_in_ns": (3, ops('"ms": (span.end_time - span.start_time) / 1_000_000,', '"ms": span.end_time - span.start_time,'),
                 "the times being in nanoseconds"),
    "team_as_agent": (3, ops('start_as_current_span(f"invoke_workflow {TEAM_NAME}")', 'start_as_current_span(f"invoke_agent {TEAM_NAME}")'),
                      "the team's graph, not a model"),
    "no_call_id": (3, ops('"gen_ai.tool.call.id": call["id"], ', ""), "gen_ai.tool.call.id"),
    "cost_none_attribute": (3, ops("    if costs and None not in costs:\n        attributes[\"desk.cost_usd\"] = sum(costs)",
                                   "    attributes[\"desk.cost_usd\"] = None if None in costs else sum(costs)"),
                            "leave desk.cost_usd out"),
    # Task 4
    "window_from_the_start": (4, alrt('return [run for run in all_runs if start < run["end"] <= now]',
                                      'return [run for run in all_runs if run["end"] <= now]'), "expected ['6', '20']"),
    "alert_every_time": (4, alrt("for name in sorted(firing_now - before):", "for name in sorted(firing_now):"),
                         "still firing (already posted)"),
    "no_raise": (4, alrt("    response.raise_for_status()\n", ""), "pass in silence"),
    "min_runs_ignored": (4, alrt('    if values["runs"] < min_runs:\n        return set()\n', ""), "fewer than min_runs 5"),
    "mean_not_p95": (4, alrt('"p95_calls": percentile([run["calls"] for run in recent], 95),',
                             '"p95_calls": sum(run["calls"] for run in recent) / len(recent),'), "p95 of the calls"),
    # Task 5
    "switch_not_in_run_calls": (5, {"ops": O.replace(sol.function(O, "run_calls"), sol.RUN_CALLS_3.strip("\n"))},
                                "instead of running the tool"),
    "no_audit": (5, ops('    record(db, "operator", "pause", {"name": name, "reason": reason})\n', ""), "The audit trail has"),
    "refund_dropped": (5, ops('''        call_tool(leash.db, "escalate", {"ticket_id": state["ticket_id"], "note": note},
                  idempotency_key=f"paused-{call['id']}")
''', ""), "names the order"),
    "star_not_checked": (5, ops('    why = paused(leash.db, "*")\n    reason = ((f"paused: {why}" if why else None)\n              or ',
                                '    reason = ('), "it should make none"),
    "no_person_in_result": (5, ops('        result += " The refund was escalated to a person instead: tell the customer a person will look at it."\n', ""),
                            "doesn't tell the model the refund went to a person"),
    # Task 7 (optional)
    "usage_not_added": (7, ops('    add_usage(db, customer, day, result["spent"]["tokens"])\n', ""), "used_today() says 0"),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(course_folder, name):
    task, files, message = MISTAKES[name]
    passed, out = grade(course_folder, task, ops=files.get("ops"), alerts=files.get("alerts"))
    assert not passed, out
    assert " ".join(message.split()) in " ".join(out.split()), out


@pytest.mark.parametrize("task", [1, 2, 3, 4, 5, 7])
def test_the_finished_files_pass_each_task_file(course_folder, task):
    passed, out = grade(course_folder, task)
    assert passed, out
