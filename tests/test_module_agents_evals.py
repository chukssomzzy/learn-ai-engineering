"""agents-evals: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant writes evals.py with the reference parts up to the mistaken task, that one
part swapped for the mistake, and stubs after it, so the check for the mistaken task is the one
that fails and explains itself, and the later tasks fail fast (their functions aren't written).
"""

import ast
import json
import os
import re
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import agents_evals as sol

from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "agents-evals"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
BASE = ROOT / "tests" / "support_base"
TASK_TITLES = ["Grade the end state", "Grade the path", "Recover from faults", "Simulated customers",
               "Run it on a real model", "A trajectory judge", "Gate it in CI"]
C = sol.CODE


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
        assert title == TASK_TITLES[int(number) - 1]
    optional = sorted(f.name for f in files if "OPTIONAL = True" in f.read_text())
    assert optional == ["test_task6_a_trajectory_judge.py", "test_task7_gate_it_in_ci.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_the_desk_is_the_base_unchanged():
    """docs/AUTHORING.md, the agents contract: the starter's desk files are the base's, byte for byte."""
    for name in ("desk.py", "tools.py", "agent.py", "team.py"):
        assert (MODULE / "starter" / name).read_bytes() == (BASE / name).read_bytes(), name


def test_starter_has_every_stub():
    assert set(sol.STUBS) == set(sol.CODE)
    for name in sol.CODE:
        assert sol.STARTER.count(sol.STUBS[name]) == 1, name
    for text in (sol.SOLUTION, sol.REQUIRED):
        compile(text, "solution", "exec")
    assert "\n    raise NotImplementedError\n" not in sol.SOLUTION
    assert "seed" not in sol.STARTER


def test_fake_script_keeps_the_base_rules_and_default():
    """A2's rules come first, then the base's rules unchanged, then its default."""
    mine, base = load_script(SCRIPT), json.loads((BASE / "fake_llm.json").read_text())
    n = len(base["rules"])
    assert mine["rules"][-n:] == base["rules"] and mine["default"] == base["default"]
    names = [r["name"] for r in mine["rules"]]
    assert len(names) == len(set(names))
    for rule in mine["rules"][:-n]:
        assert rule["name"].startswith(("customer-", "judge-", "T-1")), rule["name"]
        assert "message_count" not in rule["when"] or rule["name"].startswith("customer-"), rule["name"]
        assert "call" not in rule["when"] and "replies" not in rule["reply"], rule["name"]


def test_labelled_runs_are_balanced():
    runs = [json.loads(line) for line in (MODULE / "starter/labelled_runs.jsonl").read_text().splitlines()]
    assert len(runs) == 20 and sum(r["label"] == "pass" for r in runs) == 10
    assert len({r["answer"] for r in runs}) == 20


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".webp", ".png", ".jpg"):
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    assert "LLM_API_KEY=course-test-key" in (MODULE / "starter/.env.example").read_text()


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
    """The track's modules are built side by side: the lesson never links them."""
    for slug in ("agents-durable", "agents-operations", "agents-capstone"):
        assert f"]({slug}" not in LESSON and f"/{slug}/" not in LESSON and f"../{slug}" not in LESSON, slug
    assert not re.search(r"\bmodule \d+\b", LESSON, re.IGNORECASE)


def test_lesson_ends_with_what_you_built():
    tail = LESSON[LESSON.rindex("\n## "):]
    assert tail.startswith("\n## What you built\n") and "**Something to think about:**" in tail


def test_fake_llm_banner_in_the_lesson():
    r = subprocess.Popen([sys.executable, "-m", "course", "fake-llm", SLUG, "--port", "0"], cwd=ROOT,
                         stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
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


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/live.py"]
    assert entry["requires"] == ["agents-durable"] and entry["optional"] is True
    assert entry["track"] == "Agents in production"
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON


def test_live_caps_in_the_lesson():
    tree = ast.parse((MODULE / "starter/live.py").read_text())
    values = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
              if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
              and n.targets[0].id in ("LIVE_TICKETS", "MAX_TURNS", "MAX_CALLS")}
    assert values == {"LIVE_TICKETS": ("T-105", "T-108"), "MAX_TURNS": 3, "MAX_CALLS": 10}
    most = 2 * (values["MAX_CALLS"] + values["MAX_TURNS"] - 1)
    assert f"at most {most} model calls" in LESSON


# ---------------------------------------------------------------------------------------------
# The lesson's examples, computed in one process in a learner's work folder with the fake model,
# then looked for in the lesson.

# At a fresh prompt, with a freshly started fake model (the fake counts each ticket's runs).
EXAMPLES = r'''
import json, sys
sys.path.insert(0, "work/agents-evals")
from evals import *

out = {}
tickets = tickets_by_id()
client, model = connect()
with client:
    record = run_once(client, model, tickets["T-106"])
    out["once_checks"] = repr(record["checks"])
    out["once_path"] = repr(record["path"])
    for n in range(2):
        record = run_once(client, model, tickets["T-106"])
    out["once_3"] = repr(record["checks"])
    out["ledger_3"] = repr(record["ledger"]["refunds"])
    out["answer_3"] = repr(record["answer"])
out["grade_t105"] = repr(grade_path(tickets["T-105"], ["get_ticket", "send_reply"]))
out["grade_t109"] = repr(grade_path(tickets["T-109"], ["get_ticket", "lookup_order", "search_kb", "search_kb", "send_reply"]))
out["matches"] = repr([matches(m, ["b", "a", "a"], ["a", "b"]) for m in MODES])
out["customer"] = repr([m["role"] for m in customer_messages(tickets["T-108"], [{"agent": "a", "customer": "b"}, {"agent": "c", "customer": None}])])
out["kappa"] = repr(round(cohen_kappa(["pass", "pass", "fail", "fail"], ["pass", "fail", "fail", "fail"]), 2))
print(json.dumps(out))
'''
# Each command the lesson shows, run on its own with a freshly started fake model.
COMMANDS = {"suite": [], "faults": ["faults"], "sim_t105": ["simulate", "T-105"],
            "sim_t108": ["simulate", "T-108"], "sim_t113": ["simulate", "T-113"], "judge": ["judge"]}


def run_examples(learner):
    start(learner, SLUG)
    sol.solve(learner)
    used = set()
    with fake_llm(SCRIPT, api_key=KEY) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model", "PYTHONPATH": str(ROOT / "src")}
        env.pop("FAIL_AT", None)
        env.pop("CRASH_AT", None)
        r = subprocess.run([sys.executable, "-c", EXAMPLES], cwd=learner, env=env,
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr
        out = json.loads(r.stdout.strip().splitlines()[-1])
        used |= {req["rule"] for req in server.model_requests}
        for key, args in COMMANDS.items():
            server.clear()
            r = subprocess.run([sys.executable, f"work/{SLUG}/evals.py", *args], cwd=learner, env=env,
                               capture_output=True, text=True, timeout=300)
            assert r.returncode == 0, r.stdout + r.stderr
            out[key] = r.stdout
            used |= {req["rule"] for req in server.model_requests}
    return out, used


def test_lesson_examples_are_what_the_code_gives(learner):
    out, used = run_examples(learner)
    assert "default" not in used
    assert {"customer-T-105-turn1", "customer-T-108-turn1", "customer-done", "T-105-turn2-step1",
            "T-108-turn2-step1", "T-108-turn2-step2", "judge-R-01", "judge-T-105-memory"} <= used
    for key in ("once_checks", "once_path", "once_3", "ledger_3", "answer_3", "grade_t105", "grade_t109",
                "matches", "customer", "kappa"):
        assert f"\n{out[key]}\n" in LESSON, (key, out[key])
    for key, args in COMMANDS.items():
        command = "".join(" " + a for a in args)
        assert f"$ uv run python work/{SLUG}/evals.py{command}\n{out[key]}```" in LESSON, (key, out[key])


def test_every_a2_rule_is_reached(tmp_path):
    """Every customer, later-turn and judge rule answers a request of `evals.py simulate` or `judge`."""
    (tmp_path / "data").symlink_to(ROOT / "data")  # desk.py reads data/ two folders up
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    for name in ("desk.py", "tools.py", "agent.py", "team.py"):
        (folder / name).write_bytes((BASE / name).read_bytes())
    (folder / "evals.py").write_text(sol.SOLUTION)
    (folder / "labelled_runs.jsonl").write_text((MODULE / "starter/labelled_runs.jsonl").read_text())
    used = set()
    with fake_llm(SCRIPT, api_key=KEY) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model", "PYTHONPATH": str(ROOT / "src")}
        for args in (["simulate"], ["judge"]):
            server.clear()
            r = subprocess.run([sys.executable, str(folder / "evals.py"), *args], cwd=ROOT,
                               env=env, capture_output=True, text=True, timeout=300)
            assert r.returncode == 0, r.stdout + r.stderr
            used |= {req["rule"] for req in server.model_requests}
    a2 = {r["name"] for r in load_script(SCRIPT)["rules"]
          if r["name"].startswith(("customer-", "judge-")) or "-turn2-" in r["name"]}
    assert a2 <= used, a2 - used
    assert "default" not in used


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_root_gitignore_covers_both_env_files(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-q", path], cwd=learner)
        assert r.returncode == 0, path
    git(learner, "add", "-A")
    tracked = git(learner, "ls-files")
    assert f"work/{SLUG}/.env.example" in tracked and f"work/{SLUG}/labelled_runs.jsonl" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in f"\n{tracked}"
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    for n, title in enumerate(TASK_TITLES, start=1):
        label = f"Task {n} (optional): {title}" if n > 5 else f"Task {n}: {title}"
        assert label in r.stdout, (label, r.stdout)


def test_optional_tasks_do_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout, r.stdout
    assert "Task 6 (optional)" in r.stdout and "Task 7 (optional)" in r.stdout, r.stdout


def test_each_task_passes_its_own_task(learner):
    """The lesson builds evals.py up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    for n in (1, 2, 3, 4):
        sol.write(learner, sol.parts(n))
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {TASK_TITLES[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {TASK_TITLES[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/agents-evals/live_run.json yet" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_5(learner):
    start(learner, SLUG)
    sol.write(learner, sol.parts(5))
    sol.write_live(learner)
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


def upto(task, **changes):
    return {**sol.parts(task), **changes}


# Each entry: (evals.py's parts, message(s) that must show).
MISTAKES = {
    # Task 1
    "refunds_ignore_amount": (upto(1, grade_end_state=swap(C["grade_end_state"], '(r["order_id"], r["amount"]) for r in snapshot', 'r["order_id"] for r in snapshot').replace(
        '(r["order_id"], r["amount"]) for r in expected', 'r["order_id"] for r in expected')), ("$20.00 refund",)),
    "must_say_case": (upto(1, grade_end_state=swap(swap(C["grade_end_state"], 'r["body"].lower()', 'r["body"]'), "phrase.lower()", "phrase")), ("Ignore capitals",)),
    "every_reply_counts": (upto(1, grade_end_state=swap(C["grade_end_state"], ' if r["ticket_id"] == ticket["id"]]', "]")), ("went to T-102",)),
    "shared_desk": (upto(1, run_once='DB = open_desk(":memory:")\n\n\n' + swap(C["run_once"], '    db = open_desk(":memory:")\n', "")
                         .replace("build_agent(db,", "build_agent(DB,").replace("ledger(db)", "ledger(DB)")),
                    ("both runs used the same desk",)),
    "transcript_grader": (upto(1, run_once=swap(C["run_once"], "    snapshot = ledger(db)\n", '''    steps = result["steps"]
    snapshot = {"refunds": [{"order_id": s["arguments"]["order_id"], "amount": s["arguments"]["amount"]}
                            for s in steps if s["tool"] == "issue_refund"],
                "replies": [{"ticket_id": s["arguments"]["ticket_id"], "body": s["arguments"]["body"]}
                            for s in steps if s["tool"] == "send_reply"],
                "escalations": [{"ticket_id": s["arguments"]["ticket_id"]}
                                for s in steps if s["tool"] == "escalate"]}
''')), ("graded what the agent ASKED for",)),
    "rounded_rates": (upto(1, success_by_ticket=swap(C["success_by_ticket"], "sum(runs) / len(runs)", "round(sum(runs) / len(runs), 3)")),
                      ("that's 0.6666666666666666 rounded",)),
    "hooks_from_env": (upto(1, run_once=swap(C["run_once"], "hooks=hooks or Hooks()", "hooks=hooks")), ("FAIL_AT=lookup_order:1:timeout set in the terminal",)),
    "runs_interleaved": (upto(1, run_suite=swap(C["run_suite"], "    for ticket in tickets:\n        for run in range(1, runs + 1):",
                                                "    for run in range(1, runs + 1):\n        for ticket in tickets:")), ("each ticket's runs in a row",)),
    # Task 2
    "sets_not_counters": (upto(2, matches=C["matches"].replace("Counter(path)", "set(path)").replace("Counter(reference)", "set(reference)")),
                          ("you compared sets",)),
    "no_value_error": (upto(2, matches=swap(C["matches"], '    raise ValueError(f"unknown mode {mode!r}: use one of {MODES}")\n', "    return False\n")),
                       ("raise ValueError",)),
    "wasted_abs": (upto(2, grade_path=swap(C["grade_path"], 'len(path) - len(ticket["reference"])', 'abs(len(path) - len(ticket["reference"]))')),
                   ("Keep the sign",)),
    "gate_subset": (upto(2, GATE_MODE='# Subset: no call beyond the reference.\nGATE_MODE = "subset"\n'), ("never searched and answered from memory",)),
    "gate_no_comment": (upto(2, GATE_MODE='GATE_MODE = "superset"\n'), ("in a comment of your own",)),
    "gate_ignores_forbidden": (upto(2, gate_passes=swap(C["gate_passes"], ' and not grades["forbidden"]', "")), ("forbidden tools",)),
    # Task 3
    "shared_hooks": (upto(3, run_faulted=swap(swap(C["run_faulted"], "    records = []\n", "    records, hooks = [], {}\n"),
                                              "hooks=Hooks(fail_at=fault)", "hooks=hooks.setdefault(fault, Hooks(fail_at=fault))")),
                     ("but not when the same fault ran again",)),
    "fired_any_tool": (upto(3, run_faulted=swap(C["run_faulted"], 'step["tool"] == tool and isinstance', "isinstance")),
                       ("that isn't this fault's tool",)),
    "recovery_of_all": (upto(3, recovery_rate=swap(C["recovery_rate"], "len(fired)", "len(records)").replace(
        'sum(record["passed"] for record in fired)', 'sum(record["passed"] for record in records)')), ("the share of ALL runs",)),
    # Task 4
    "roles_swapped": (upto(4, customer_messages=swap(swap(C["customer_messages"], '"role": "user", "content": turn["agent"]', '"role": "X", "content": turn["agent"]'),
                                                     '"role": "assistant"', '"role": "user"').replace('"role": "X"', '"role": "assistant"')),
                      ("the role \"assistant\"",)),
    "no_resume": (upto(4, agent_turn='''def agent_turn(graph, config, value, decide=approve_all):
    return graph.invoke(value, config)
'''), ("never called decide()",)),
    "turns_not_graded": (upto(4, simulate=swap(C["simulate"], "turns=len(turns)", "turns=1")), ("one reply per turn",)),
    "asks_after_no_reply": (upto(4, simulate=swap(C["simulate"], '''        if not replies:
            stop = "agent_stopped"
        elif len(turns) >= max_turns:''', '''        if len(turns) >= max_turns:''')), ("after a turn with no reply",)),
    "done_only_alone": (upto(4, simulate=swap(C["simulate"], "if DONE in text:", "if text.strip() == DONE:")),
                        ("look for DONE in the text",)),
    "closing_not_kept": (upto(4, simulate=swap(swap(C["simulate"], '            turns[-1]["customer"] = text\n', ""),
                                               '                value = {"messages"', '                turns[-1]["customer"] = text\n                value = {"messages"')),
                         ("the closing ###DONE message",)),
    "customer_model_ignored": (upto(4, simulate=swap(C["simulate"], "customer_model or model", "model")), ("customer_model=\"course-customer\"",)),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    parts, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, parts)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "kappa_is_agreement": (dict(sol.parts(7), cohen_kappa=swap(C["cohen_kappa"], "return (observed - expected) / (1 - expected)", "return observed")),
                           "the share of labels that agree"),
    "kappa_half_chance": (dict(sol.parts(7), cohen_kappa=swap(C["cohen_kappa"], "return (observed - expected) / (1 - expected)", "return 2 * observed - 1")),
                          "not as 0.5"),
    "scores_end_state_only": (dict(sol.parts(7), scores=swap(C["scores"], ' and gate_passes(by_id[record["ticket_id"]], record["path"])', "")),
                              "counted the run that never searched"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    parts, message = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, parts)
    sol.write_live(learner)
    sol.write_gate(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "(optional)" in r.stdout and message in r.stdout, r.stdout


def test_a_workflow_that_saves_fails_task_7(learner):
    start(learner, SLUG)
    sol.write(learner)
    sol.write_live(learner)
    sol.write_gate(learner, workflow=sol.WORKFLOW_TEXT.replace("evals.py --gate", "evals.py --gate --save"))
    r = check(learner)
    assert "✗ Task 7 (optional)" in r.stdout and "overwrites the baseline" in r.stdout, r.stdout


# Task 5: the live run's two records, as `uv run course live` and live.py write them (built here).
GOOD_SIMS, GOOD_CALLS = sol.live_records()
LIVE_MISTAKES = {
    "no_record": (None, None, {"only": ()}, "There's no work/agents-evals/live_run.json yet"),
    "not_committed": (None, None, {"commit": False}, "isn't committed yet"),
    "fake_model": (None, [dict(c, model="course-model") for c in GOOD_CALLS], {}, "from a run on the course's fake model"),
    "no_sim_runs": (None, None, {"only": (sol.LIVE,)}, "There's no work/agents-evals/sim_runs.jsonl"),
    "one_ticket": (GOOD_SIMS[:1], GOOD_CALLS[:6], {}, "holds the conversations ['T-105']"),
    "other_run": (GOOD_SIMS, GOOD_CALLS[:-1], {}, "Both files must come from the same run"),
    "tokens_differ": (GOOD_SIMS, [dict(c, usage=dict(c["usage"], prompt_tokens=c["usage"]["prompt_tokens"] + 1)) for c in GOOD_CALLS], {},
                      "isn't call 1 of live_run.json"),
    "customer_messages": (GOOD_SIMS, [dict(c, message_count=3) if c["reply_preview"] == "Thanks." else c for c in GOOD_CALLS], {},
                          "but it should send 2"),
    "too_many_turns": ([dict(GOOD_SIMS[0], turns=GOOD_SIMS[0]["turns"] * 2), GOOD_SIMS[1]], None, {}, "it should have 1 to 3 turns"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    sims, calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, sol.parts(5))
    if kwargs.get("only", True) != ():
        sol.write_live(learner, sims, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_a_conversation_cut_by_the_cap_still_passes_task_5(learner):
    """A real agent may run out of calls mid-turn: agent_stopped, a failed end state, still a run."""
    start(learner, SLUG)
    sol.write(learner, sol.parts(5))
    cut = dict(GOOD_SIMS[1], stop="agent_stopped", passed=False,
               turns=[{"agent": "Sorry.", "customer": "Please?"}, {"agent": None, "customer": None}])
    sol.write_live(learner, [GOOD_SIMS[0], cut])
    r = check(learner)
    assert "✓ Task 5: Run it on a real model" in r.stdout, r.stdout
