"""agents-durable: the module's checks, its given code, and its fake model's script.

Only a few tests go through the CLI (`course check` starts a fake model and many processes). The
task versions and likely-mistake variants run the task checks in-process instead (`run_checks`).
Each mistake variant keeps every other part right (via agents_durable.build), so the check for
the mistaken task is the one that fails and explains itself.
"""

import os

# As the checks do: a graph that never stops fails in seconds, not after LangGraph's 10,007 steps.
os.environ.setdefault("LANGGRAPH_DEFAULT_RECURSION_LIMIT", "80")

import ast  # noqa: E402
import importlib.util  # noqa: E402
import io  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from contextlib import redirect_stderr, redirect_stdout  # noqa: E402

import pytest  # noqa: E402
from helpers import ROOT, commit_all, course, git, load_checks, start  # noqa: E402
from solutions import agents_durable as sol  # noqa: E402

from course.fake_llm import load_script  # noqa: E402
from course.testing import FriendlyFailure, fake_llm  # noqa: E402

SLUG = "agents-durable"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
TITLES = ["Survive a restart and a crash", "Exactly-once side effects",
          "Approve, edit or reject a tool call", "Decide later, from another process",
          "Only the right person, on the record", "Run it on a real model",
          "Recover every unfinished run at startup", "Retry without repeating"]


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


@pytest.fixture(scope="module", autouse=True)
def module_dir_set():
    saved = os.environ.get("COURSE_MODULE_DIR")
    os.environ["COURSE_MODULE_DIR"] = str(MODULE)
    yield
    if saved is None:
        os.environ.pop("COURSE_MODULE_DIR", None)
    else:
        os.environ["COURSE_MODULE_DIR"] = saved


@pytest.fixture(scope="module")
def checks(module_dir_set):
    return load_checks(MODULE)


# ---------------------------------------------------------------------------------------------
# Running the task checks in-process, against a workspace with one version of the two files


@pytest.fixture(scope="module")
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"agents_durable_{f.stem}", f)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules[int(re.match(r"test_task(\d+)", f.stem).group(1))] = module
    finally:
        if saved is None:
            sys.modules.pop("_checks", None)
        else:
            sys.modules["_checks"] = saved
    return modules


@pytest.fixture
def workspace(tmp_path):
    """A learner's repo, as far as the checks look: work/<slug>/ with the starter, committed."""
    shutil.copytree(MODULE / "starter", tmp_path / "work" / SLUG)
    git(tmp_path, "init", "-q", "-b", "main")
    commit_all(tmp_path, "start")
    return tmp_path


def run_checks(task_modules, workspace, monkeypatch, durable=None, api=None,
               tasks=(1, 2, 3, 4, 5, 7, 8)):
    """Run the task checks on these versions of durable.py and approvals_api.py (the full
    solution's by default). Returns {task: [(test name, message or None)]}."""
    folder = workspace / "work" / SLUG
    (folder / "durable.py").write_text(durable if durable is not None else sol.build(**sol.PARTS))
    (folder / "approvals_api.py").write_text(api if api is not None
                                             else sol.build_api(**sol.API_PARTS))
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(folder))
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    results = {}
    for task in tasks:
        results[task] = []
        for name, func in vars(task_modules[task]).items():
            if not (name.startswith("test_") and callable(func)):
                continue
            try:
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    func()
                results[task].append((name, None))
            except FriendlyFailure as failure:
                results[task].append((name, failure.friendly))
    return results


def failures(results, task):
    return [message for _, message in results[task] if message is not None]


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 8
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert title == TITLES[int(number) - 1]
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name[:10] for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task7", "test_task8"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name, stub in sol.STUBS.items():
        assert sol.STARTER.count(stub) == 1, name
    for name, stub in sol.API_STUBS.items():
        assert sol.API_STARTER.count(stub) == 1, name
    for name in ("open_checkpointer", "carry_on", "resume", "idempotency_key", "decide", "act",
                 "check_edit", "check_decision", "threads", "refunded_meanwhile", "build_graph",
                 "recover"):
        assert "raise NotImplementedError" in sol.STUBS[name], name


def test_given_code_is_the_shared_base():
    """desk.py, tools.py, agent.py and team.py are the track's base, word for word."""
    for name in ("desk.py", "tools.py", "agent.py", "team.py"):
        assert (MODULE / "starter" / name).read_bytes() == \
            (ROOT / "tests/support_base" / name).read_bytes(), name


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".webp", ".png"):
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
    for f in (MODULE / "tests").glob("test_task*.py"):
        for anchor in re.findall(r'"lesson\.md#([a-z0-9-]+)"', f.read_text()):
            assert anchor in known, (f.name, anchor)


def test_curriculum_entry():
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert entry["requires"] == ["llm-capstone"]
    assert entry["track"] == "Agents in production" and entry["optional"] is True
    assert entry["live"] == f"uv run python work/{SLUG}/live.py"
    assert f"uv run course live {SLUG}" in LESSON


def test_lesson_says_chat_gives_back_two_things():
    assert "message, usage = chat(" in LESSON


# ---------------------------------------------------------------------------------------------
# The fake model's script


def test_script_is_the_base_fragment_plus_this_modules_rules():
    mine = load_script(SCRIPT)["rules"]
    base = json.loads((ROOT / "tests/support_base/fake_llm.json").read_text())["rules"]
    assert [r["name"] for r in mine[4:]] == [r["name"] for r in base]
    assert [r["name"] for r in mine[:4]] == ["A1-T-102-rejected", "A1-T-102-edited",
                                             "A1-T-102-changed", "A1-T-103-rejected"]


def test_this_modules_rules_are_reached_by_the_reference(workspace, monkeypatch, checks):
    """Rejects, an edit, and a refund someone else made meanwhile each reach their A1 rule."""
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    sol.write(workspace)
    sol.write_api(workspace)
    decisions = {
        "A1-T-102-rejected": {"action": "reject", "note": "Send a lid.", "by": "k"},
        "A1-T-102-edited": {"action": "edit", "arguments": {"order_id": "O-1002", "amount": 10.0},
                            "by": "k"},
        "A1-T-102-changed": {"action": "approve", "by": "k"},
        "A1-T-103-rejected": {"action": "reject", "note": "Don't promise a refund.", "by": "k"},
    }
    for rule, decision in decisions.items():
        ticket = rule[3:8]
        with checks.course() as c, checks.model() as (llm, client), checks.loaded(c, llm) as m:
            from desk import open_desk
            from tools import call_tool
            _, _, graph = checks.graph_for(m, client)
            m.durable.carry_on(graph, ticket, ticket)
            if rule == "A1-T-102-changed":
                call_tool(open_desk(c.folder / "desk.db"), "issue_refund",
                          {"order_id": "O-1002", "amount": 12.5}, idempotency_key="someone-else")
            state = m.durable.resume(graph, ticket, decision)
            assert llm.model_requests[-1]["rule"] == rule
            assert not state.get("__interrupt__"), rule  # none of the three replies pauses


# ---------------------------------------------------------------------------------------------
# The checks, in-process


def test_reference_passes_every_check(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace)
    results = run_checks(task_modules, workspace, monkeypatch, tasks=(1, 2, 3, 4, 5, 6, 7, 8))
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_each_task_version_passes_its_own_task(task_modules, workspace, monkeypatch, n):
    """The lesson builds durable.py up task by task: each version passes the tasks so far, and
    not the next one."""
    parts = getattr(sol, f"TASK{n}")
    api = sol.build_api(**sol.API_TASK4) if n == 4 else None
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**parts),
                         api if api is not None else sol.API_STARTER, tasks=range(1, n + 2))
    for done in range(1, n + 1):
        assert failures(results, done) == [], (n, done, failures(results, done))
    assert failures(results, n + 1), n


def test_the_required_tasks_leave_the_optional_ones_undone(task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**sol.TASK4),
                         sol.build_api(**sol.API_TASK5), tasks=(5, 7, 8))
    assert failures(results, 5) == []
    assert any("recover(), which isn't written yet" in m for m in failures(results, 7))
    assert any("raise ToolFault again" in m or "no retry policy" in m
               for m in failures(results, 8)), failures(results, 8)


def test_the_starter_explains_what_to_write(task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.STARTER, sol.API_STARTER,
                         tasks=(1, 2, 4))
    assert any("DURABILITY is still None" in m for m in failures(results, 1))
    assert any("isn't written yet" in m and "Task 1" in m for m in failures(results, 1))
    assert any("idempotency_key(), which isn't written yet" in m for m in failures(results, 2))
    assert any("isn't written yet" in m for m in failures(results, 4)), failures(results, 4)


# ---------------------------------------------------------------------------------------------
# Likely mistakes, each with its own message (in-process)

P = sol.PARTS
A = sol.API_PARTS
MISTAKES = {
    # Task 1
    "async": (1, dict(P, durability=swap(sol.DURABILITY, '= "sync"', '= "async"')), None,
              ["DURABILITY is 'async'"]),
    "starter_comment": (1, dict(P, durability='# comment above it that says why.\n'
                                              'DURABILITY = "sync"\n'), None,
                        ["Put a comment of your own"]),
    "no_comment": (1, dict(P, durability='DURABILITY = "sync"\n'), None,
                   ["Put a comment of your own"]),
    "always_fresh": (1, dict(P, carry_on=swap(sol.CARRY_ON, "return graph.invoke(None, config, "
                                              "durability=DURABILITY)", "raise EmptyInputError()")),
                     None, ["the ticket again"]),
    "no_checkpointer": (1, dict(P, build_graph=swap(sol.BUILD_GRAPH, "compile(checkpointer="
                                                    "checkpointer)", "compile()")), None,
                        ["without the checkpointer"]),
    # Task 2
    "key_from_call_id": (2, dict(P, decide=swap(sol.DECIDE, 'key = idempotency_key(state["thread_id"], '
                                                'state["ticket_id"], item["tool"], arguments)',
                                                'key = item["call_id"]')), None,
                         ["call_A and call_B"]),
    "unsorted_key": (2, dict(P, idempotency_key=swap(sol.IDEMPOTENCY_KEY, ", sort_keys=True", "")),
                     None, ["in another order"]),
    "act_uses_call_id": (2, dict(P, act=swap(sol.ACT, 'idempotency_key=item["key"]',
                                             'idempotency_key=item["call_id"]')), None,
                         ["with the key decide() saved"]),
    "pending_kept": (2, dict(P, act=swap(sol.ACT, '"pending": []}', '"pending": state["pending"]}')),
                     None, ['"pending": []']),
    # Task 3
    "no_limit": (3, dict(P, needs_approval=swap(sol.NEEDS_APPROVAL, 'LIMIT.sub("", body)', "body")),
                 None, ["limit, not a promise"]),
    "blunt_reply_rule": (3, dict(P, needs_approval=swap(sol.NEEDS_APPROVAL, 'and not refunded:',
                                                         ':')), None,
                         ["talks about a refund the run never made"]),
    "fail_open": (3, dict(P, act=swap(sol.ACT, "decision = decision_of(item)",
                                      'decision = item.get("decision") or {"action": "approve"}')),
                  None, ["A missing decision must never mean approve"]),
    "bool_amount": (3, dict(P, check_edit=swap(sol.CHECK_EDIT, "isinstance(value, bool) or ", "")),
                    None, ["an amount that's True"]),
    "resume_unchecked": (3, dict(P, resume=swap(sol.RESUME, "    check_decision(waiting[0].value, "
                                                "decision)  # before resuming: a resume value is "
                                                "saved\n", "")), None,
                         ["resume() took an edit"]),
    "edit_ignored": (3, dict(P, decide=swap(sol.DECIDE, 'decision["arguments"] if decision["action"]'
                                            ' == "edit" else item["arguments"]',
                                            'item["arguments"]')), None,
                     ["After an edit to $10.00"]),
    "reject_runs": (3, dict(P, act=swap(sol.ACT, 'if decision["action"] == "reject":',
                                        'if decision["action"] == "never":')), None,
                    ["A rejected refund was made anyway"]),
    # Task 4
    "threads_repeat": (4, dict(P, threads=swap(sol.THREADS, "        if thread_id not in found:\n"
                                               "            found.append(thread_id)",
                                               "        found.append(thread_id)")), None,
                       ["keep each once"]),
    "no_meanwhile": (4, dict(P, act=swap(sol.ACT, 'elif item["tool"] == "issue_refund" and '
                                         'refunded_meanwhile(db, item):', "elif False:")), None,
                     ["made another refund"]),
    # Task 5
    "no_auth": (5, P, sol.build_api(**dict(A, auth=swap(
        sol.AUTH, "Depends(require_reviewer)", 'Depends(lambda: {"name": "anyone", "role": "lead"})'))),
                ["answered 200"]),
    "self_approval": (5, P, sol.build_api(**dict(A, decide=swap(sol.DECIDE_API,
                                                                'reviewer["name"] == pause.get("requested_by")',
                                                                "False"))),
                      ["kim approving a refund in the run kim started"]),
    "no_id_match": (5, P, sol.build_api(**dict(A, decide=swap(sol.DECIDE_API,
                                                              ' or pause["interrupt_id"] != decision.interrupt_id',
                                                              ""))),
                    ["an interrupt id that isn't its pause's"]),
    "no_role_check": (5, P, sol.build_api(**dict(A, decide=swap(sol.DECIDE_API,
                                                                'if pause["tool"] not in ROLES[reviewer["role"]]:',
                                                                "if False:"))),
                      ["sam (role support) approving a refund"]),
    "no_expiry": (5, P, sol.build_api(**dict(A, decide=swap(sol.DECIDE_API,
                                                            'if now - datetime.fromisoformat(pause["asked_at"]) > app.state.ttl:',
                                                            "if False:"))),
                  ["waited 25 hours"]),
    "audit_after_resume": (5, P, sol.build_api(**dict(A, decide=swap(
        swap(sol.DECIDE_API, "    state = durable.resume(app.state.graph, thread_id, value)\n", ""),
        '    record(app.state.db, reviewer["name"]',
        '    state = durable.resume(app.state.graph, thread_id, value)\n'
        '    record(app.state.db, reviewer["name"]'))),
        ["must be written before the run resumes"]),
    "asked_at_now": (4, P, sol.build_api(**dict(A, waiting_on=swap(
        sol.WAITING_ON, '"asked_at": snapshot.created_at',
        '"asked_at": datetime.now(timezone.utc).isoformat()'))), ["Use the snapshot's created_at"]),
    "executed_on_approve": (5, P, sol.build_api(**dict(A, decide=swap(
        sol.DECIDE_API, '{"approve": shown, "edit": decision.arguments, "reject": None}'
        '[decision.action]', "decision.arguments"))), ['For an approval, detail["executed"]']),
    # Task 7
    "recover_paused": (7, dict(P, recover=swap(sol.RECOVER, "if snapshot.interrupts:",
                                               "if False:")), None, ["recover resumed"]),
    # Task 8
    "no_reraise": (8, dict(P, look_up=sol.LOOK_UP.replace("        except ToolFault:\n"
                                                          "            raise\n", "")), None,
                   ["raise ToolFault again"]),
    "retry_act": (8, dict(P, build_graph=swap(sol.BUILD_GRAPH, 'graph.add_node("act", lambda state: '
                                              'act(db, state, hooks))',
                                              'graph.add_node("act", lambda state: act(db, state, '
                                              'hooks), retry_policy=retry)')), None,
                  ["The act node has a retry policy too"]),
    "retry_everything": (8, dict(P, build_graph=swap(sol.BUILD_GRAPH, "retry_on=ToolFault",
                                                     "retry_on=ToolError")), None,
                         ["Retry only ToolFault"]),
}


@pytest.mark.parametrize("name", sorted(MISTAKES))
def test_likely_mistakes_are_explained(task_modules, workspace, monkeypatch, name):
    task, parts, api, expected = MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**parts), api,
                         tasks=(task,))
    got = failures(results, task)
    for phrase in expected:
        assert any(phrase in message for message in got), (name, got)


# ---------------------------------------------------------------------------------------------
# Task 6's check, on records with problems


def live_results(task_modules, workspace, monkeypatch, **kwargs):
    sol.write_live_run(workspace, **kwargs)
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    out = []
    for name, func in vars(task_modules[6]).items():
        if name.startswith("test_") and callable(func):
            try:
                func()
            except FriendlyFailure as failure:
                out.append(failure.friendly)
    return out


def test_task6_passes_on_the_real_runs_shape(task_modules, workspace, monkeypatch):
    assert live_results(task_modules, workspace, monkeypatch) == []


def test_task6_needs_every_record(task_modules, workspace, monkeypatch):
    got = live_results(task_modules, workspace, monkeypatch, files=("live",))
    assert any("history.json isn't committed" in m for m in got), got


def test_task6_history_must_match_the_calls(task_modules, workspace, monkeypatch):
    other = sol.history([sol.live_call("x", 700 + n) for n in range(4)])
    got = live_results(task_modules, workspace, monkeypatch, history_record=other)
    assert any("come from different runs" in m for m in got), got
    fewer = sol.history(sol.LIVE_CALLS[:3])
    got = live_results(task_modules, workspace, monkeypatch, history_record=fewer)
    assert any("keeps 3 model calls" in m for m in got), got


def test_task6_needs_the_crash_and_one_refund(task_modules, workspace, monkeypatch):
    got = live_results(task_modules, workspace, monkeypatch,
                       history_record=sol.history(crash={"at": None, "exit_code": 0}))
    assert any("kills the API at after_refund_key" in m for m in got), got
    rows = sol.audit_rows()
    got = live_results(task_modules, workspace, monkeypatch, audit=rows + [rows[2]])
    assert any("audit.jsonl has 2 refunds" in m for m in got), got
    got = live_results(task_modules, workspace, monkeypatch, audit=[rows[0], rows[2], rows[1]])
    assert any("the restart after the crash" in m for m in got), got
    got = live_results(task_modules, workspace, monkeypatch, audit=rows[1:])
    assert any("no reviewer's approval of the refund" in m for m in got), got


# ---------------------------------------------------------------------------------------------
# live.py, on the fake model


def test_live_script_crashes_restarts_and_records(tmp_path):
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    shutil.copytree(ROOT / "data", tmp_path / "data")
    (folder / "durable.py").write_text(sol.build(**sol.PARTS))
    (folder / "approvals_api.py").write_text(sol.build_api(**sol.API_PARTS))
    with fake_llm(SCRIPT, api_key="course-test-key") as llm:
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("LLM_", "COURSE_")) and k not in ("CRASH_AT", "FAIL_AT")}
        env.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY="course-test-key",
                   LLM_MODEL="course-model")
        done = subprocess.run([sys.executable, str(folder / "live.py")], cwd=tmp_path, env=env,
                              capture_output=True, text=True, timeout=240)
        counts = [(len(r["body"]["messages"]), r["run"]) for r in llm.model_requests]
    assert done.returncode == 0, done.stdout + done.stderr
    assert counts == [(2, 1), (4, 1), (6, 1), (8, 1), (10, 1)], counts
    history = json.loads((folder / "history.json").read_text())
    assert history["crash"] == {"at": "after_refund_key", "exit_code": 137}
    assert history["finished"] and len(history["usage"]) == 5
    rows = [json.loads(line) for line in (folder / "audit.jsonl").read_text().splitlines()]
    actions = [r["action"] for r in rows]
    assert actions.count("issue_refund") == 1 and "restart" in actions
    assert actions.index("approve") < actions.index("restart") < actions.index("issue_refund")
    assert not (folder / "desk.db").exists()  # live.py keeps its own desk in live/


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "DURABILITY is still None" in r.stdout, r.stdout
    assert "Task 1: Survive a restart and a crash" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 8 (optional): Retry without repeating" in r.stdout


def test_optional_tasks_do_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout
