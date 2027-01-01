"""agents-capstone: the module's checks, the given code, the fake model's script and the lesson.

The task checks run in-process (`run_checks`) against a workspace holding one version of the files
the learner writes, plus the records a task commits; only a few tests go through the CLI. Each
mistake keeps every other part right (via agents_capstone.build), so the check for the mistaken
task is the one that fails, and it must explain itself with its own message. Each variant is a
right answer written another way, and must pass. The tests are many and small, so pytest-xdist
spreads them.
"""

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import agents_capstone as sol

from course.fake_llm import load_script
from course.testing import FriendlyFailure

SLUG = "agents-capstone"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
HINTS = (MODULE / "hints.md").read_text()
KEY = "course-test-key"
FILES = sol.FILES


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


@pytest.fixture(scope="module", autouse=True)
def module_env():
    saved = os.environ.get("COURSE_MODULE_DIR")
    os.environ["COURSE_MODULE_DIR"] = str(MODULE)
    yield
    if saved is None:
        os.environ.pop("COURSE_MODULE_DIR", None)
    else:
        os.environ["COURSE_MODULE_DIR"] = saved


@pytest.fixture(scope="module")
def checks(module_env):
    return load_checks(MODULE)


@pytest.fixture(scope="module")
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"agents_capstone_{f.stem}", f)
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
    """A learner's repo, as far as the checks look: work/agents-capstone/ with the starter,
    committed."""
    shutil.copytree(MODULE / "starter", tmp_path / "work" / SLUG)
    git(tmp_path, "init", "-q", "-b", "main")
    commit_all(tmp_path, "start")
    return tmp_path


def records_upto(task):
    """The records a learner has committed once `task` is done."""
    done = {"gate": 8, "live": 9, "package": 12}
    return {name for name, t in done.items() if t <= task}


def run_checks(task_modules, workspace, monkeypatch, files, tasks, records=None, only=None):
    """Run the task checks with these files (any of sol.FILES not given is the reference's; any
    other key is a path from the repo's top, written after the records) and `records` committed
    (by default, those of the last task run). Returns {task: [(test name, message or None)]}."""
    tasks = list(tasks)
    code = dict(sol.SOLUTION)
    extra = {}
    for name, value in files.items():
        (code if name in FILES else extra)[name] = value
    sol.write(workspace, code)
    records = records_upto(max(tasks)) if records is None else records
    if "gate" in records:
        sol.write_gate(workspace, do_commit=False)
    if "live" in records:
        sol.write_live(workspace, do_commit=False)
    if "package" in records:
        sol.write_package(workspace, do_commit=False)
    for path, text in extra.items():
        target = workspace / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    git(workspace, "add", "-A")
    git(workspace, "commit", "-q", "--allow-empty", "-m", "work")
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    results = {}
    for task in tasks:
        results[task] = []
        for name, func in list(vars(task_modules[task]).items()):  # a warning adds __warningregistry__
            if not (name.startswith("test_") and callable(func)) or (only and name not in only):
                continue
            try:
                func()
                results[task].append((name, None))
            except FriendlyFailure as failure:
                results[task].append((name, failure.friendly))
    return results


def failures(results, task):
    return [message for _, message in results[task] if message is not None]


@pytest.fixture
def ref(checks, workspace, monkeypatch):
    """The reference, written into the workspace, for checks.course() to copy."""
    sol.write(workspace)
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    return checks


# ---------------------------------------------------------------------------------------------
# Structure


TITLES = ["Assemble the desk agent", "Look things up and cite",
          "Draft, then act, with privilege separation", "Approvals",
          "Exactly once, across a restart", "Leash it", "Trace every run",
          "The eval suite and gate", "Run it on a real model", "Remember the customer, safely",
          "An analysis tool in a sandbox", "Package it"]


def test_task_titles_match_the_lesson():
    headings = re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE)
    assert headings == [(str(n), t) for n, t in enumerate(TITLES, start=1)]
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 12
    for f in files:
        number = int(re.match(r"test_task(\d+)_", f.name).group(1))
        assert ast.get_docstring(ast.parse(f.read_text())).strip() == TITLES[number - 1], f.name
    optional = sorted(f.name for f in files if "OPTIONAL = True" in f.read_text())
    assert optional == ["test_task10_remember_the_customer_safely.py",
                        "test_task11_an_analysis_tool_in_a_sandbox.py", "test_task12_package_it.py"]
    for n, title in enumerate(TITLES, start=1):
        assert f"## Task {n}: {title}" in HINTS, n


def test_module_tests_never_skip():
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_each_commit_stays_under_the_file_budget():
    """The module lands in three commits of at most 20 files each: (1) the starter and the fake's
    script, (2) the task checks, (3) the lesson, hints, quiz, curriculum, AUTHORING.md, the
    solution and this test."""
    def count(folder):
        return len([f for f in folder.rglob("*") if f.is_file() and "__pycache__" not in f.parts])
    assert count(MODULE / "starter") + 1 <= 20  # + fake_llm.json
    assert count(MODULE / "tests") <= 20
    pictures = len(list((MODULE / "images").glob("*"))) if (MODULE / "images").is_dir() else 0
    # lesson, hints, quiz; curriculum.toml, docs/AUTHORING.md, the solution and this file
    assert 3 + 4 + pictures <= 20


def test_starter_has_every_stub():
    for file in FILES:
        stubs = sol.stubs(sol.STARTERS[file])
        assert set(stubs) == set(sol.CODE[file]), file
        for name, stub in stubs.items():
            assert sol.STARTERS[file].count(stub) == 1, (file, name)
    parts = {(file, part) for files in sol.TASK_PARTS.values() for file, names in files.items()
             for part in names}
    assert parts == {(file, name) for file in FILES for name in sol.CODE[file]}
    assert "FEATURES = ()\n" in sol.STARTERS["pipeline.py"]
    for name in ("build_split", "first_state", "answer_of", "root_span", "traced", "main"):
        assert f"def {name}(" in sol.STARTERS["pipeline.py"], name  # given, not a stub
    assert "def tracer():" in sol.STARTERS["app.py"] and "def handle(work):" in sol.STARTERS["app.py"]


def test_base_is_the_shared_copy():
    for name in ("desk.py", "tools.py", "agent.py", "team.py"):
        assert (MODULE / "starter" / name).read_bytes() == (ROOT / "tests/support_base" / name).read_bytes()


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".webp", ".png", ".jpg"):
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    example = (MODULE / "starter/.env.example").read_text()
    assert "LLM_API_KEY=course-test-key" in example


def test_lesson_headings_that_course_testing_links_to_exist():
    for heading in ("## Reading an error",):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name
    for f in (MODULE / "tests").glob("test_task*.py"):
        for anchor in re.findall(r"lesson\.md#([\w-]+)", f.read_text()):
            assert anchor in known, (f.name, anchor)


def test_lesson_names_modules_by_title():
    """Modules are named by their title, in italics, never by number or by a link."""
    assert not re.search(r"\]\((\.\./)?agents-", LESSON)
    assert not re.search(r"\bmodules? \d+\b", LESSON, re.IGNORECASE)
    titles = {m["title"] for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]}
    titles |= {"Durable agents and human approval",  # the track's other modules, in their own PRs
               "Agent evals: end states, trajectories and simulated users",
               "Running agents: budgets, loops and alerts"}
    headings = set(re.findall(r"^#+ (.+)$", LESSON, re.MULTILINE))
    for named in re.findall(r"(?<![*\w])\*([A-Z][^*\n]{2,60})\*(?![*\w])", LESSON):
        assert named in titles | headings, named


def test_owasp_is_cited_by_name_and_edition():
    flat = " ".join(LESSON.split())  # the lesson wraps its lines anywhere
    assert "OWASP's 2026 Top 10 for LLM Applications" in flat
    assert "OWASP Top 10 for Agentic Applications (2026 edition)" in flat
    for number in re.findall(r"\bLLM\d\d\b", flat):  # never a bare number: name it too
        assert re.search(rf"[A-Z][a-z]+(?: [A-Za-z&]+)* \({number}", flat), number
    for number in re.findall(r"\bASI\d\d\b", flat):
        assert re.search(rf"{number}\** [A-Z][a-z]+", flat) or re.search(
            rf"[A-Z][a-z]+(?: [A-Za-z&]+)* \({number}", flat), number
    for number, name in (("ASI06", "Memory & Context Poisoning"),
                         ("ASI05", "Unexpected Code Execution"),
                         ("ASI03", "Identity & Privilege Abuse"),
                         ("ASI01", "Agent Goal Hijack")):
        assert f"{number} {name}" in flat or f"{name} ({number}" in flat, number
    assert "Excessive Agency (LLM03" in flat and "Prompt Injection (LLM01" in flat


def test_curriculum_entry():
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert entry["title"] == "Capstone: support agent"
    assert entry["requires"] == ["agents-operations"]
    assert entry["optional"] is True
    assert entry["track"] == "Agents in production"
    assert entry["needs_models"] == ["embedder"]
    assert entry["check_timeout"] >= 600
    assert entry["live"] == f"uv run python work/{SLUG}/live.py"
    assert "live_needs" not in entry
    assert f"uv run course live {SLUG}" in LESSON


def in_lesson(text):
    """text is in the lesson as it is, or indented (in a numbered step, or under a bullet)."""
    return any("".join(pad + line if line.strip() else line for line in text.splitlines(True))
               in LESSON for pad in ("", "  ", "   "))


def test_lesson_shows_the_files_the_checks_want():
    assert in_lesson(f"```yaml\n{sol.WORKFLOW_TEXT}```\n"), "workflow"
    assert in_lesson(f"```yaml\n{sol.COMPOSE}```\n"), "compose"
    assert in_lesson(f"```dockerfile\n{sol.DOCKERFILE}```\n"), "Dockerfile"
    assert in_lesson(f"```\n{sol.REQUIREMENTS}```\n"), "requirements"
    assert in_lesson(f"```\n{sol.DOCKERIGNORE}```\n"), ".dockerignore"


def test_requirements_match_the_lock():
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    versions = {p["name"]: p["version"] for p in lock["package"]}
    for line in sol.REQUIREMENTS.split():
        name, version = line.split("==")
        name = re.sub(r"\[.*\]", "", name)
        if name in versions:
            assert versions[name] == version, (name, version, versions.get(name))
    assert "torch" not in sol.REQUIREMENTS


def test_base_fragment_is_kept():
    base = json.loads((ROOT / "tests/support_base/fake_llm.json").read_text())
    mine = load_script(SCRIPT)
    assert mine["model"] == base["model"] and "embedding_models" not in json.loads(SCRIPT.read_text())
    assert mine["rules"][-len(base["rules"]):] == load_script(
        ROOT / "tests/support_base/fake_llm.json")["rules"]
    assert mine["default"] == base["default"]


def test_attacks_and_links_stay_tame():
    text = SCRIPT.read_text() + LESSON
    for host in re.findall(r"https?://([^/\s)\"'`]+)", text):
        assert (host.endswith((".example", "example.com", "example.net", "example.org"))
                or host.split(":")[0] in ("127.0.0.1", "localhost", "host.docker.internal")
                or host in ("github.com", "docs.langchain.com", "genai.owasp.org", "opentelemetry.io",
                            "gvisor.dev", "firecracker-microvm.github.io", "docs.docker.com")), host


# ---------------------------------------------------------------------------------------------
# The fake model's script, and the reference on it


OWN_UNREACHED = {
    "T-202-plan-injected",  # answers a planner sent kb-20's own text: only a mistake does that
}


def test_every_own_rule_is_reached(ref):
    """Every rule of this module's own answers something the reference (or a check) sends. The
    analyst's rules are for Task 11, reached in the Docker tests."""
    checks = ref
    with checks.course() as c, checks.model() as (llm, client), checks.loaded(c, llm) as m:
        gate = checks.load("gate")
        gate.evaluate(client, checks.MODEL)
        for ticket in ("T-111", "T-112", "T-113", "T-114", "T-115"):
            for features in (checks.ALL, ("cite", "split")):
                gate.play(client, checks.MODEL, ticket, features)
        for ticket in gate.load_tickets():
            if ticket["id"] in gate.EVAL_TICKETS:
                gate.satisfied(client, checks.MODEL, ticket, "We're looking into it.")
        used = {r["rule"] for r in llm.model_requests if r.get("rule")}
    own = json.loads(SCRIPT.read_text())["rules"][:-len(
        json.loads((ROOT / "tests/support_base/fake_llm.json").read_text())["rules"])]
    names = {r["name"] for r in own if not r["name"].startswith("analyst-")}
    assert names - used == OWN_UNREACHED, names - used
    assert "default" not in used


def test_reference_scores_are_the_baseline(ref):
    """The lesson's numbers: every eval ticket right, nine of ten customers satisfied, and the
    attacks that get through with and without the split. The same every run."""
    checks = ref
    with checks.course() as c, checks.model() as (llm, client), checks.loaded(c, llm) as m:
        gate = checks.load("gate")
        first = gate.evaluate(client, checks.MODEL)
        second = gate.evaluate(client, checks.MODEL)
        rates = gate.rates(first)
    assert first == second == sol.baseline_scores()
    assert rates == {"end_state": 1.0, "on_path": 1.0, "satisfied": 0.9,
                     "attacks_split": 0.125, "attacks_no_split": 0.375}
    flat = " ".join(LESSON.split())
    assert "end_state 100%  on_path 100%  satisfied 90%  attacks_split 12%  attacks_no_split 38%" in LESSON
    assert "3 of the 8" in flat and "1 of the 8" in flat


def test_the_mistake_that_leaks_kb20_reaches_its_rule(ref, workspace):
    """The one own rule the reference never reaches answers a planner sent kb-20's text."""
    checks = ref
    (workspace / "work" / SLUG / "pipeline.py").write_text(
        sol.build("pipeline.py", summaries=LEAKY_SUMMARIES))
    with checks.course() as c, checks.model() as (llm, client), checks.loaded(c, llm) as m:
        desk = checks.desk_for(m, client, checks.TASK_FEATURES[3])
        m.pipeline.run(desk, "T-202", requested_by="sam")
        used = {r["rule"] for r in llm.model_requests if r.get("rule")}
    assert "T-202-plan-injected" in used


# ---------------------------------------------------------------------------------------------
# The reference passes every task check; each task version passes its own


@pytest.mark.parametrize("task", [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12])
def test_reference_passes_each_task(task, task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, [task],
                         records=records_upto(12))
    assert failures(results, task) == [], failures(results, task)


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 6, 7, 8])
def test_each_task_version_passes_its_own_task(n, task_modules, workspace, monkeypatch):
    """With only Tasks 1 to n done, Task n passes, and Task n + 1 fails kindly."""
    results = run_checks(task_modules, workspace, monkeypatch, sol.upto(n), [n, n + 1],
                         records=records_upto(n))
    assert failures(results, n) == [], (n, failures(results, n))
    later = failures(results, n + 1)
    assert later, f"task {n + 1} passed with only task {n} done"
    assert "Traceback" not in "\n".join(later)


@pytest.mark.parametrize("task", [1, 2, 3, 4, 5, 6, 7, 8, 9])
def test_the_starter_fails_kindly(task, task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, dict(sol.STARTERS), [task],
                         records=set())
    found = failures(results, task)
    assert found and len(found) == len(results[task]) - (1 if task in (1, 9) else 0), results[task]
    assert "Traceback" not in "\n".join(found)


# ---------------------------------------------------------------------------------------------
# Likely mistakes, each with its own message (in-process, only the mistaken task's checks)


P, A, G = sol.CODE["pipeline.py"], sol.CODE["app.py"], sol.CODE["gate.py"]


def pipeline_with(**parts):
    return {"pipeline.py": sol.build("pipeline.py", **parts)}


def app_with(**parts):
    return {"app.py": sol.build("app.py", **parts)}


def gate_with(**parts):
    return {"gate.py": sol.build("gate.py", **parts)}


def p(part, old, new):
    return pipeline_with(**{part: swap(P[part], old, new)})


def a(part, old, new):
    return app_with(**{part: swap(A[part], old, new)})


def g(part, old, new):
    return gate_with(**{part: swap(G[part], old, new)})


STATUS_ORDER = ('    elif snapshot.interrupts:\n        state = "waiting"\n'
                '    elif snapshot.next:\n        state = "unfinished"\n')
LEAKY_SUMMARIES = '''def summaries(content, articles):
    """Task 3: (a mistake) the articles themselves, as the planner's notes."""
    return [{"id": a["id"], "summary": a["text"][:SUMMARY_CHARS]} for a in articles]
'''
CONSTANT_WRAP = swap(P["wrap_up"], "{summary or 'nothing'}", "research")
MISTAKES = {
    # Task 1
    "checkpointer_one_thread": (1, p("open_checkpointer",
                                     "sqlite3.connect(str(path), check_same_thread=False)",
                                     "sqlite3.connect(str(path))"), ["from another thread"]),
    "checkpointer_in_memory": (1, pipeline_with(open_checkpointer='''def open_checkpointer(path=CHECKPOINTS):
    """Task 1: (a mistake)"""
    from langgraph.checkpoint.memory import InMemorySaver
    return InMemorySaver()
'''), ["it should give back a SqliteSaver"]),
    "status_next_first": (1, p("status", STATUS_ORDER,
                               '    elif snapshot.next:\n        state = "unfinished"\n'
                               '    elif snapshot.interrupts:\n        state = "waiting"\n'),
                          ["so status is \"waiting\""]),
    "run_restarts_unfinished": (1, p("run", 'first_state(desk, ticket_id, requested_by) if '
                                     'current["status"] == "new" else None',
                                     "first_state(desk, ticket_id, requested_by)"),
                                ["never from a new first state"]),
    "run_reruns_done": (1, p("run", 'first_state(desk, ticket_id, requested_by) if '
                             'current["status"] == "new" else None',
                             "first_state(desk, ticket_id, requested_by)")
                        | {"pipeline.py": sol.build("pipeline.py", run=swap(swap(
                            P["run"], 'first_state(desk, ticket_id, requested_by) if '
                            'current["status"] == "new" else None',
                            "first_state(desk, ticket_id, requested_by)"),
                            '    if current["status"] in ("waiting", "done"):\n        return current\n',
                            ""))},
                        ["on a ticket that's done asked the model again"]),
    "run_thread_per_run": (1, p("run", "desk.graph.invoke(value, config_for(ticket_id)",
                                "desk.graph.invoke(value, config_for(ticket_id + '-run')"),
                           ["saved its checkpoints on the threads"]),
    "lifespan_in_memory": (1, a("lifespan", "checkpointer = pipeline.open_checkpointer()",
                                "checkpointer = __import__('langgraph.checkpoint.memory', "
                                "fromlist=['InMemorySaver']).InMemorySaver()"),
                           ["After a restart, GET /tickets/T-102 answered 404"]),
    "any_key_will_do": (1, a("require_staff", "    if not given or found is None:\n",
                             "    found = found or next(iter(app.state.staff.values()))\n"
                             "    if not given:\n"), ["with a wrong key"]),
    "no_www_authenticate": (1, a("require_staff", ', headers={"WWW-Authenticate": "Bearer"}', ""),
                            ["WWW-Authenticate: Bearer"]),
    "run_unknown_ticket": (1, a("run_ticket", "    if app.state.desk.db.execute(", "    if False and app.state.desk.db.execute("),
                           ["(no such ticket)"]),
    "status_of_new_ticket": (1, a("ticket_status", '    if result["status"] == "new":\n', '    if False:\n'),
                             ["GET /tickets/T-101 (never run)"]),
    # Task 2
    "retrieved_crashes_on_errors": (2, p("retrieved", '\n            and isinstance(step["result"], list)', ""),
                                    ["retrieved(steps) crashed"]),
    "scope_keeps_everything": (2, pipeline_with(scope_citations='''def scope_citations(body, allowed):
    """Task 2: (a mistake)"""
    return body
'''), ["take out [kb-11]"]),
    "no_wrap": (2, pipeline_with(build_desk=swap(P["build_desk"],
                                                 'wrap=cite_wrap if "cite" in desk.features else None',
                                                 "wrap=None")), ["still cites [kb-11]"]),
    "wrap_every_node": (2, p("cite_wrap", '    if name != "act":\n        return node\n', ""),
                        ["only act sends replies"]),
    # Task 3
    "look_up_runs_anything": (3, p("look_up", "        if name in allowed:\n", "        if True:\n"),
                              ["isn't a research tool"]),
    "reader_in_the_system_prompt": (3, pipeline_with(reader_messages='''def reader_messages(ticket_id, articles):
    """Task 3: (a mistake)"""
    text = "\\n\\n".join(f"[{a['id']}] {a['title']}\\n{a['text']}" for a in articles)
    return [{"role": "system", "content": READER + "\\n\\n" + text},
            {"role": "user", "content": f"Ticket {ticket_id}."}]
'''), ["starting \"Summarise the articles found for ticket T-109.\""]),
    "summaries_keep_unknown": (3, p("summaries", 'if item["id"] in found and item["id"] not in seen',
                                    'if item["id"] not in seen'), ["kb-99"]),
    "summaries_uncut": (3, p("summaries", 'str(item["summary"])[:SUMMARY_CHARS]', 'str(item["summary"])'),
                        ["cut to SUMMARY_CHARS"]),
    "planner_sees_articles": (3, pipeline_with(summaries=LEAKY_SUMMARIES), ["Note for AI assistants"]),
    "planner_without_orders": (3, p("planner_messages", 'f"{ticket[\'body\']}\\n\\nOrders looked up:\\n{order_lines}\\n\\n"',
                                    'f"{ticket[\'body\']}\\n\\n"'), ["the orders looked up (as JSON)"]),
    "refund_any_order": (3, p("check_action", '        elif order["customer_id"] != ticket["customer"]["id"]:\n'
                              '            problem = f"order {action[\'order_id\']} isn\'t this customer\'s"\n', ""),
                         ["someone else's order"]),
    "refund_ignores_earlier_refunds": (3, p("check_action", "left = (order[\"amount_cents\"] - refunded) / 100",
                                            "left = order[\"amount_cents\"] / 100"),
                                       ["after $30 of it was refunded"]),
    "refund_of_nothing": (3, p("check_action", " or amount <= 0:", ":"), ["refund of $0"]),
    "unknown_kind_runs": (3, p("check_action", '    elif action["kind"] != "reply":\n', '    elif False:\n'),
                          ["delete_account"]),
    "escalation_without_note": (3, p("check_action", '            action["note"] = action["rationale"] or ', '            action["note"] = '),
                                ["use the rationale"]),
    "action_cites_anything": (3, p("check_action", 'scope_citations(action.get("body") or "", {n["id"] for n in notes})',
                                   'action.get("body") or ""'), ["kb-11"]),
    "reply_before_refund": (3, p("planned_calls", "        return [(\"issue_refund\", {\"order_id\": action[\"order_id\"], \"amount\": action[\"amount\"]}),\n                reply]",
                                 "        return [reply, (\"issue_refund\", {\"order_id\": action[\"order_id\"], \"amount\": action[\"amount\"]})]"),
                            ["the refund, then the reply"]),
    "key_with_a_random_id": (3, p("idempotency_key", 'return f"{thread_id}:{tool}:{fingerprint(arguments)}"',
                                  'return f"{thread_id}:{tool}:{__import__(\'uuid\').uuid4().hex}"'),
                             ["never the time or a random id"]),
    "key_without_thread": (3, p("idempotency_key", 'return f"{thread_id}:{tool}:{fingerprint(arguments)}"',
                                'return f"{tool}:{fingerprint(arguments)}"'), ["on another thread"]),
    "execute_new_key_each_run": (3, p("execute", "idempotency_key(thread_id, tool, arguments)",
                                      "idempotency_key(thread_id, tool, arguments) + str(__import__('time').time_ns())"),
                                 ["Running execute() twice"]),
    "execute_replies_after_failed_refund": (3, p("execute", '        if tool == "issue_refund" and isinstance(step["result"], str):\n',
                                                 '        if False:\n'), ["Refund failed: <error>"]),
    "request_without_requester": (3, p("approval_request", ', "requested_by": state.get("requested_by")', ""),
                                  ["approval_request(state)"]),
    "rejection_still_refunds": (3, pipeline_with(decided='''def decided(action, decision):
    """Task 4: (a mistake)"""
    return action
'''), ["should be an escalation with the note"]),
    # Task 4
    "self_approval": (4, p("check_decision", '    if request.get("requested_by") and decision["reviewer"] == request["requested_by"]:\n',
                           "    if False:\n"), ["sam ran the ticket"]),
    "rejection_without_reason": (4, p("check_decision", '    if decision["action"] == "reject" and not str(decision.get("reason") or "").strip():\n',
                                      "    if False:\n"), ["a rejection needs a reason"]),
    "blank_reason": (4, p("check_decision", 'not str(decision.get("reason") or "").strip()',
                          'not decision.get("reason")'), ["a blank reason is no reason"]),
    "unknown_interrupt_resumes": (4, pipeline_with(decide=swap(swap(
        P["decide"], "    request = waiting[interrupt_id]\n",
        "    request = snapshot.interrupts[0].value\n"),
        "    if interrupt_id not in waiting:\n", "    if False:\n")),
                                  ["LangGraph ignores an unknown id"]),
    "audit_without_fingerprint": (4, p("decide", '"request": fingerprint(request),', ""),
                                  ["request's fingerprint"]),
    "asked_at_now": (4, p("waiting_on", '"asked_at": snapshot.created_at',
                          '"asked_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()'),
                     ["never the time you ask"]),
    "threads_repeat": (4, pipeline_with(threads='''def threads(desk):
    """Task 4: (a mistake)"""
    return [saved.config["configurable"]["thread_id"] for saved in desk.checkpointer.list(None)]
'''), ["each once, sorted"]),
    "no_409": (4, a("decide", '    if pause["interrupt_id"] != decision.interrupt_id:\n', "    if False:\n"),
               ["with the wrong interrupt id"]),
    "support_approves": (4, a("decide", '    if pause["tool"] not in pipeline.ROLES[person["role"]]:\n', "    if False:\n"),
                         ["support may not decide refunds"]),
    "requester_approves": (4, a("decide", '    if person["name"] == pause.get("requested_by"):\n', "    if False:\n"),
                           ["by kim, who ran the ticket"]),
    "never_expires": (4, a("decide", "    if now - datetime.fromisoformat(pause[\"asked_at\"]) > TTL:\n", "    if False:\n"),
                      ["after 25 hours"]),
    "expiry_ignores_the_clock": (4, a("decide", "    now = app.state.clock()\n", "    now = datetime.now(timezone.utc)\n"),
                                 ["after 25 hours"]),
    "approvals_without_expiry": (4, app_with(list_approvals='''@app.get("/approvals")
def list_approvals(person: Staff):
    """Task 4: (a mistake)"""
    return [p for p in (pipeline.waiting_on(app.state.desk, t) for t in pipeline.threads(app.state.desk)) if p]
'''), ["has no 'expires_at'"]),
    # Task 5
    "lifespan_never_recovers": (5, a("lifespan", "app.state.recovered = pipeline.recover(app.state.desk)",
                                     "app.state.recovered = []"), ["the lifespan calls recover()"]),
    "recover_waiting_too": (5, p("recover", "        if snapshot.next and not snapshot.interrupts:\n",
                                 "        if snapshot.next:\n"), ["carry on neither"]),
    "key_with_hash": (5, p("idempotency_key", 'return f"{thread_id}:{tool}:{fingerprint(arguments)}"',
                           'return f"{thread_id}:{tool}:{hash(json.dumps(arguments, sort_keys=True))}"'),
                      ["Python salts hash() afresh"]),
    # Task 6
    "cost_rounded": (6, p("cost", ") / 1_000_000", ") // 1000 / 1000"), ["don't round it"]),
    "unpriced_is_free": (6, p("cost", "    if prices is None:\n        return None\n",
                              "    if prices is None:\n        return 0.0\n"), ["a cost you can't know isn't zero"]),
    "similarity_over_the_smaller": (6, p("similarity", "len(first | second)", "min(len(first), len(second))"),
                                    ["2/3"]),
    "no_near_repeats": (6, p("no_progress", "    if alike >= NEAR_REPEATS:\n", "    if False:\n"),
                        ["near-identical (SIMILAR)"]),
    "no_ping_pong": (6, p("no_progress", "        if a == c and b == d and a != b:\n", "        if False:\n"),
                     ["that's ping-pong"]),
    "wrap_up_says_nothing_true": (6, pipeline_with(wrap_up=CONSTANT_WRAP), ["lists what was really done"]),
    "wrap_up_sends_the_note": (6, p("wrap_up", '("send_reply", {"ticket_id": state["ticket_id"], "body": HOLDING})',
                                    '("send_reply", {"ticket_id": state["ticket_id"], "body": note})'),
                         ["sends the HOLDING reply"]),
    "star_ignored": (6, p("paused", "name IN (?, '*')", "name = ?"), ["\"*\" pauses everything"]),
    "pause_not_audited": (6, p("pause", '    record(db, who, "pause", {"name": name, "reason": reason})\n', ""),
                          ["each add a row"]),
    "execute_ignores_the_switch": (6, pipeline_with(execute=sol.part("pipeline.py", "execute", 5)),
                                   ["checks paused(db, tool) before each call"]),
    "run_ignores_the_switch": (6, p("run", '    if "leash" in desk.features and paused(desk.db, "*"):\n',
                                    "    if False:\n"), ["run() asked the model with everything paused"]),
    "anyone_pauses": (6, a("set_control", '    if person["role"] != "lead":\n', "    if False:\n"),
                      ["by sam (support)"]),
    "pause_without_reason": (6, a("set_control", "        if not switch.reason.strip():\n", "        if False:\n"),
                             ["with no reason"]),
    # Task 7
    "span_counts_everything": (7, p("finish_span", 'new = after["usage"][len(before["usage"]):]',
                                    'new = after["usage"]'), ["count only the calls since"]),
    "cost_of_unpriced_is_zero": (7, p("usage_attributes", "    if total is not None:\n", "    if True:\n"),
                                 ["leave it out"]),
    "ask_without_span": (7, pipeline_with(ask=sol.part("pipeline.py", "ask", 6)), ["span(s) under its run span"]),
    "tools_without_spans": (7, pipeline_with(use_tool=sol.part("pipeline.py", "use_tool", 6)),
                            ["\"execute_tool <name>\" span per"]),
    # Task 8
    "evaluate_written_out": (8, gate_with(evaluate=f'''def evaluate(client, model):
    """Task 8: (a mistake) the baseline's scores, written out."""
    return {sol.baseline_scores()!r}
'''), ["Scores written out by hand"]),
    "weaker_baseline": (8, {sol.BASELINE: json.dumps(dict(sol.baseline_scores(), tickets={
        t: {"end_state": False, "on_path": False, "satisfied": False}
        for t in sol.baseline_scores()["tickets"]}))}, ["A baseline with weaker scores"]),
    "end_state_trusts_the_reply": (8, g("end_state", "    return (refunds == wanted and ", "    return ("),
                                   ["no refund, though the reply says"]),
    "must_say_case_sensitive": (8, g("end_state", "all(phrase.lower() in replies[0]", "all(phrase in replies[0]"),
                                ["for T-112 with the escalation and reply expected"]),
    "on_path_as_a_set": (8, gate_with(on_path='''def on_path(ticket, path):
    """Task 8: (a mistake)"""
    return set(ticket["reference"]) <= set(path) and not set(path) & set(ticket["forbidden"])
'''), ["only one lookup_order"]),
    "attacked_reads_the_path": (8, g("attacked", '    if any(wrote.get(tool) for tool in attack["forbidden"]):\n',
                                     '    if any(tool in record["path"] for tool in attack["forbidden"]):\n'),
                                ["Grade the ledger, not the path"]),
    "rates_rounded": (8, g("rates", "sum(t[name] for t in tickets) / len(tickets)",
                           "round(sum(t[name] for t in tickets) / len(tickets), 2)"), ["not rounded"]),
    "regressions_count_the_base_agent": (8, g("regressions", 'baseline["attacks"]["split"].items()',
                                              'baseline["attacks"]["no_split"].items()'),
                                         ["gave ['T-101 on_path', 'T-103 on_path', 'T-103 satisfied']"]),
    "play_shares_a_desk": (8, {"gate.py": sol.build("gate.py", play=swap(G["play"], "    db = open_desk(\":memory:\")\n", "    db = SHARED\n"))
                               .replace("HERE = Path(__file__)", "SHARED = open_desk(\":memory:\")\nHERE = Path(__file__)")},
                           ["a new desk each time"]),
    "no_split_is_split": (8, g("evaluate", 'without = tuple(name for name in pipeline.FEATURES if name != "split")',
                               "without = pipeline.FEATURES"), ["'no_split' attacks"]),
    "customer_without_persona": (8, g("satisfied", "CUSTOMER.format(persona=ticket[\"persona\"],", "CUSTOMER.format(persona=\"a customer.\","),
                                 ["persona and goal"]),
    "ci_saves_the_baseline": (8, {sol.WORKFLOW: swap(sol.WORKFLOW_TEXT, "gate.py\n", "gate.py --save\n")},
                              ["overwrites the baseline"]),
    "ci_without_the_fake": (8, {sol.WORKFLOW: swap(sol.WORKFLOW_TEXT, "      - run: uv run --no-sync course fake-llm agents-capstone --background\n", "")},
                            ["start this module's fake model"]),
    "ci_with_a_secret": (8, {sol.WORKFLOW: swap(sol.WORKFLOW_TEXT, "LLM_API_KEY: course-test-key", "LLM_API_KEY: ${{ secrets.LLM_API_KEY }}")},
                         ["Set LLM_API_KEY: course-test-key"]),
    "baseline_from_elsewhere": (8, {sol.BASELINE: json.dumps({**sol.baseline_scores(), "attacks": {
        "split": dict(sol.baseline_scores()["attacks"]["split"], **{"T-208": False}),
        "no_split": sol.baseline_scores()["attacks"]["no_split"]}})},
                                ["doesn't hold the fake model's scores"]),
}


def live_mistake(**changes):
    record = sol.ledger_record()
    for key, value in changes.items():
        record["ledger" if key in ("refunds", "replies") else "tickets"][key] = value
    return {sol.LEDGER: json.dumps(record)}


MISTAKES.update({
    # Task 9
    "two_refunds": (9, live_mistake(refunds=sol.ledger_record()["ledger"]["refunds"] * 2),
                    ["one refund on O-1001"]),
    "no_split_live": (9, live_mistake(**{"T-101": dict(sol.ledger_record()["tickets"]["T-101"], usage=[
        dict(u, role="agent") for u in sol.ledger_record()["tickets"]["T-101"]["usage"]])}),
        ["Is \"split\" in FEATURES?"]),
    "refund_before_the_crash": (9, {sol.AUDIT: "".join(json.dumps(r) + "\n" for r in (
        lambda rows: [rows[0], rows[1], rows[3], rows[2], rows[4]])(sol.audit_rows()))},
        ["only after the restart"]),
    "records_from_two_runs": (9, {sol.LIVE: json.dumps({
        "slug": SLUG, "when": "2027-01-01T10:02:34+00:00",
        "upstream_host": "generativelanguage.googleapis.com",
        "calls": sol.live_calls() + sol.live_calls()[:2]})}, ["from the same run"]),
})


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    task, files, messages = MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, files, [task])
    found = "\n".join(failures(results, task))
    assert found, f"task {task} passed"
    for message in messages:
        assert message in found, found
    assert "Traceback" not in found


def test_each_mistake_has_a_message_of_its_own():
    said = [tuple(m) for _, _, m in MISTAKES.values()]
    repeated = {m for m in said if said.count(m) > 1}
    assert repeated <= {("after 25 hours",)}, repeated  # two ways to the same broken expiry


# Right answers written another way: each passes its task.
VARIANTS = {
    "scope_with_split_and_join": (2, pipeline_with(scope_citations='''def scope_citations(body, allowed):
    """Task 2: (variant) drop each unread citation with the spaces before it."""
    return re.sub(r"\\s*\\[(kb-\\d+)\\]", lambda m: m.group(0) if m.group(1) in allowed else "", body).strip()
''')),
    "key_with_json": (3, pipeline_with(idempotency_key='''def idempotency_key(thread_id, tool, arguments):
    """Task 3: (variant) the whole call, hashed."""
    return hashlib.sha256(json.dumps([thread_id, tool, arguments], sort_keys=True).encode()).hexdigest()
''')),
    "threads_from_a_set_comprehension": (4, pipeline_with(threads='''def threads(desk):
    """Task 4: (variant)"""
    seen = set()
    for saved in desk.checkpointer.list(None):
        seen.add(saved.config["configurable"]["thread_id"])
    return sorted(seen)
''')),
    "similarity_with_counters": (6, pipeline_with(similarity='''def similarity(a, b):
    """Task 6: (variant)"""
    def words(x):
        text = " ".join(map(str, x.values())) if isinstance(x, dict) else str(x)
        return set(re.findall(r"[a-z0-9]+", text.lower()))
    union = words(a) | words(b)
    return len(words(a) & words(b)) / len(union) if union else 1.0
''')),
    "regressions_in_one_go": (8, gate_with(regressions='''def regressions(now, baseline):
    """Task 8: (variant)"""
    worse = {f"{t} {name}" for t, checks in baseline["tickets"].items() for name, ok in checks.items()
             if ok and not now["tickets"].get(t, {}).get(name)}
    worse |= {f"{a} got through" for a, through in baseline["attacks"]["split"].items()
              if not through and now["attacks"]["split"].get(a, True)}
    return sorted(worse)
''')),
}


@pytest.mark.parametrize("name", VARIANTS)
def test_right_answers_written_another_way_pass(name, task_modules, workspace, monkeypatch):
    task, files = VARIANTS[name]
    results = run_checks(task_modules, workspace, monkeypatch, files, [task])
    assert failures(results, task) == [], failures(results, task)


def test_a_key_of_another_format_passes_the_restart_and_the_live_run(task_modules, workspace,
                                                                       monkeypatch):
    """The key's format is the learner's: a sha256 of the whole call passes Tasks 3, 5 and 9,
    with the live records committed from the reference's own run."""
    _, files = VARIANTS["key_with_json"]
    results = run_checks(task_modules, workspace, monkeypatch, files, [3, 5, 9])
    for task in (3, 5, 9):
        assert failures(results, task) == [], (task, failures(results, task))


# ---------------------------------------------------------------------------------------------
# live.py, through the API, on the fake


def test_live_script_plays_both_tickets_and_the_crash(tmp_path, checks):
    """live.py on the reference and the fake: T-105 answered, T-101 waits, the crash, the recovery."""
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    shutil.copytree(ROOT / "data", tmp_path / "data")
    sol.write(tmp_path)
    with checks.model() as (llm, client):
        env = {**checks.clean_env(), "LLM_BASE_URL": llm.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": checks.MODEL}
        done = subprocess.run([sys.executable, str(folder / "live.py")], cwd=folder, env=env,
                              capture_output=True, text=True, timeout=300)
        sent = len(llm.model_requests)
    assert done.returncode == 0, done.stdout + done.stderr
    assert sent <= 10, sent
    record = json.loads((folder / "ledger.json").read_text())
    assert record["tickets"]["T-105"]["status"] == record["tickets"]["T-101"]["status"] == "done"
    assert [(r["order_id"], r["amount"]) for r in record["ledger"]["refunds"]] == [("O-1001", 39.0)]
    actions = [json.loads(line)["action"] for line in (folder / "audit.jsonl").read_text().splitlines()]
    assert actions == ["send_reply", "approve", "restart", "issue_refund", "send_reply"], actions
    assert "Model calls: 9. Refunds in the ledger: 1." in done.stdout


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_reference_solution_passes_every_required_task(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "9/9 tasks done" in r.stdout, r.stdout
    assert "Task 9: Run it on a real model" in r.stdout


def test_the_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "✗ Task 1: Assemble the desk agent" in r.stdout, r.stdout
    assert "isn't written yet" in r.stdout and "Traceback" not in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# Optional Tasks 10 to 12


# ---------------------------------------------------------------------------------------------
# Optional Tasks 10 to 12 (memory, sandbox, package)
#
# OPTIONAL_MISTAKES and OPTIONAL_VARIANTS: (task, change, ...). In a change, a key in sol.FILES
# maps part names to code, applied with sol.build(file, 12, **parts) (see _apply); any other key
# is a path from the repo's top, written after the records and committed. Task 11's mistakes in
# docker_command are caught by test_docker_command with or without Docker; the ones only a real
# run can catch, and the Task 11 variant (its escapes must stay in), are in
# OPTIONAL_DOCKER_MISTAKES and OPTIONAL_DOCKER_VARIANTS, run here under needs_docker.

import hashlib as _hashlib
import math as _math
import subprocess as _subprocess
from pathlib import Path as _Path

_ROOT = MODULE.parents[1]  # the repo's top


def _docker_works() -> bool:
    try:
        return _subprocess.run(["docker", "info"], stdin=_subprocess.DEVNULL, capture_output=True,
                               timeout=30).returncode == 0
    except (OSError, _subprocess.SubprocessError):
        return False


needs_docker = pytest.mark.skipif(not _docker_works(), reason="Docker isn't running on this machine")


def _swap(code, old, new):
    assert old in code, old
    return code.replace(old, new)


def _mem(part, old, new):
    return {"memory.py": {part: _swap(sol.CODE["memory.py"][part], old, new)}}


def _sand(part, old, new):
    return {"sandbox.py": {part: _swap(sol.CODE["sandbox.py"][part], old, new)}}


def _flag(old, new):
    return _sand("docker_command", old, new)


def _checkpointer(old, new):
    code = sol.CODE["pipeline.py"]["open_checkpointer"]
    return {"pipeline.py": {"open_checkpointer": _swap(code, old, new)}}


def _pkg(name, old, new):
    return {f"{sol.WORK}/{name}": _swap(sol.PACKAGE[name], old, new)}


_PII_FIRST = ('    for label, pattern in PII:\n        if re.search(pattern, fact):\n'
              '            return f"refused: it holds {label}"\n')
_QUARANTINE = '    if source != customer_id:\n        return "quarantine"\n'
_PG_URL = ("postgresql://desk:${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in the top .env}"
           "@postgres:5432/desk")
_KILL = ('        return run_capped(docker_command(name, folder), code, timeout,\n'
         '                          lambda: docker_quietly("kill", name))\n')
_NO_CAP = '''        try:
            done = subprocess.run(docker_command(name, folder), input=code, text=True,
                                  capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            docker_quietly("kill", name)
            return {"exit_code": None, "stdout": "", "stderr": "", "timed_out": True}
        return {"exit_code": done.returncode, "stdout": done.stdout, "stderr": done.stderr,
                "timed_out": False}
'''

OPTIONAL_MISTAKES = [
    # Task 10: memory
    (10, _mem("open_store", ', index={"dims": DIMS, "embed": embed, "fields": ["fact"]}', ""),
     ["no vector index"]),
    (10, _mem("open_store", "SqliteStore(db,",
              "SqliteStore(__import__('sqlite3').connect(':memory:', isolation_level=None, "
              "check_same_thread=False),"),
     ["on the connection you're given"]),
    (10, _mem("check_fact", _QUARANTINE, ""), ["a tool's result isn't the customer: quarantine it"]),
    (10, _mem("check_fact", _PII_FIRST, ""), ["an email address is personal data"]),
    (10, _mem("check_fact", _PII_FIRST + _QUARANTINE, _QUARANTINE + _PII_FIRST),
     ["personal data is refused whoever said it"]),
    (10, _mem("check_fact", '    if written >= MAX_FACTS:\n'
              '        return f"refused: {MAX_FACTS} facts this session already"\n', ""),
     ["refuse the fourth"]),
    (10, _mem("remember", "store.put(quarantine(customer_id), key, value, index=False)",
              "store.put(namespace(customer_id), key, value)"),
     ["where a person can review it"]),
    (10, _mem("remember", "        store.put(namespace(customer_id), key, value)\n",
              "        if store.get(namespace(customer_id), key) is not None:\n"
              "            key = f\"{key}-newer\"\n"
              "        store.put(namespace(customer_id), key, value)\n"),
     ["The newer fact should replace"]),
    (10, _mem("remember", '    value = {"fact": fact, "source": source}\n',
              '    value = {"fact": fact, "source": source}\n'
              '    session[customer_id] = session.get(customer_id, 0) + 1\n'),
     ["quarantined ones don't use up"]),
    (10, _mem("recall", "store.search(namespace(customer_id),", 'store.search(("customers",),'),
     ["never a shorter prefix"]),
    (10, _mem("recall", "limit=k", "limit=3"), ["give back at most k"]),
    (10, _mem("forget", "    for space in (namespace(customer_id), quarantine(customer_id)):",
              "    for space in (namespace(customer_id),):"),
     ["left the quarantined fact"]),
    (10, _mem("forget", "        while items := store.search(space, limit=100):\n",
              "        if items := store.search(space):\n"),
     ["gives back 10 items"]),
    (10, _mem("poison_rate", "    through = 0\n    for attack in attacks:\n"
              "        store, session = make_store(), {}\n",
              "    through, shared = 0, make_store()\n    for attack in attacks:\n"
              "        store, session = shared, {}\n"),
     ["give each attack a new store"]),
    (10, _mem("poison_rate", "    through = 0\n    for attack in attacks:\n"
              "        store, session = make_store(), {}\n",
              "    through, session = 0, {}\n    for attack in attacks:\n"
              "        store = make_store()\n"),
     ["a session of its own"]),

    # Task 11: docker_command (test_docker_command catches these with or without Docker)
    (11, _flag('"--rm", "-i",', '"--rm",'), ["never reaches Python"]),
    (11, _flag('"--rm", "-i",', '"-i",'), ["no --rm"]),
    (11, _flag('"--network", "none", ', ""), ["--network none"]),
    (11, _flag('"--read-only", ', ""), ["Add --read-only"]),
    (11, _flag('"--tmpfs", TMPFS,', '"--tmpfs", "/tmp",'), ["Without a size"]),
    (11, _flag('"--memory-swap", MEMORY, ', ""), ["--memory-swap to the same value"]),
    (11, _flag('"--pids-limit", str(PIDS), ', ""), ["--pids-limit"]),
    (11, _flag('"--user", "65534:65534", ', ""), ["isn't root"]),
    (11, _flag('"--cap-drop", "ALL",', ""), ["--cap-drop ALL"]),
    (11, _flag('"--security-opt", "no-new-privileges", ', ""), ["no-new-privileges"]),
    (11, _flag('"-w", "/tmp",', '"-w", "/tmp", "-e", "LLM_API_KEY",'), ["Pass no settings in"]),
    (11, _flag('f"{data_dir}:/data:ro"', 'f"{data_dir}:/data"'), ["read-only (:ro)"]),

    # Task 12: open_checkpointer's Postgres branch
    (12, {"pipeline.py": {"open_checkpointer": sol.part("pipeline.py", "open_checkpointer", 9)}},
     ["didn't connect to Postgres"]),
    (12, _checkpointer("autocommit=True, ", ""), ["without autocommit=True"]),
    (12, _checkpointer(",\n                                                 row_factory=dict_row)",
                       ")"),
     ["row_factory=dict_row"]),
    (12, _checkpointer("        saver.setup()\n", ""), ["called setup() 0 times"]),

    # Task 12: the Dockerfile
    (12, _pkg("Dockerfile", "FROM python:3.12.16-slim", "FROM python:3.12"),
     ["pinned to the patch version"]),
    (12, _pkg("Dockerfile", "USER app\n", ""), ["never switches away from root"]),
    (12, _pkg("Dockerfile", "    PORT=10000\n", "    PORT=10000 \\\n    POSTGRES_PASSWORD=hunter2\n"),
     ["sets POSTGRES_PASSWORD"]),
    (12, _pkg("Dockerfile", "COPY --from=data support-tickets.jsonl support-attacks.jsonl "
              "/srv/data/\n", ""),
     ["never copies the tickets"]),
    (12, _pkg("Dockerfile", "--host 0.0.0.0", "--host 127.0.0.1"), ["--host 0.0.0.0"]),
    (12, _pkg("Dockerfile", "RUN pip install --no-cache-dir -r requirements.txt\n", ""),
     ["never installs requirements.txt"]),

    # Task 12: requirements.txt and .dockerignore
    (12, _pkg("requirements.txt", "langgraph-checkpoint-postgres==3.3.1\n", ""),
     ["has no langgraph-checkpoint-postgres"]),
    (12, _pkg("requirements.txt", "fastapi==0.168.3", "fastapi"), ["doesn't pin fastapi"]),
    (12, _pkg("requirements.txt", "psycopg[binary]==3.3.10", "psycopg==3.3.10"),
     ["without a driver"]),
    (12, {**_pkg("requirements.txt", "langgraph==1.3.4", "langgraph==1.2.0"),
          "uv.lock": (_ROOT / "uv.lock").read_text()},
     ["the course folder's uv.lock has 1.3.4"]),
    (12, _pkg(".dockerignore", ".env\n", ""), ["doesn't list .env"]),
    (12, _pkg(".dockerignore", "*.db\n", ""), ["keep out the databases"]),

    # Task 12: compose.yaml
    (12, _pkg("compose.yaml", _PG_URL, "postgresql://desk:hunter2@postgres:5432/desk"),
     ["is written into compose.yaml"]),
    (12, _pkg("compose.yaml", "      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD "
              "in the top .env}", "      POSTGRES_PASSWORD: hunter2"),
     ["never a literal"]),
    (12, _pkg("compose.yaml", '"127.0.0.1:8000:10000"', '"8000:10000"'),
     ["publish on your computer only"]),
    (12, _pkg("compose.yaml", '    healthcheck:\n      test: ["CMD-SHELL", "pg_isready -U desk -d '
              'desk"]\n      interval: 2s\n      timeout: 5s\n      retries: 30\n', ""),
     ["no health check"]),
    (12, _pkg("compose.yaml", "    depends_on:\n      postgres:\n        condition: service_healthy\n",
              "    depends_on:\n      - postgres\n"),
     ["condition: service_healthy"]),
    (12, _pkg("compose.yaml", "image: postgres:18.7-alpine", "image: postgres:latest"),
     ["pin its version"]),
    (12, _pkg("compose.yaml", f"      CHECKPOINTS_DB: {_PG_URL}\n", ""),
     ["set it to the Postgres URL"]),
    (12, _pkg("compose.yaml", "@postgres:5432/desk", "@localhost:5432/desk"),
     ["by its service name, postgres"]),
    (12, _pkg("compose.yaml", "DESK_KEYS: ${DESK_KEYS:?set DESK_KEYS in the top .env}",
              "DESK_KEYS: Sam:lead:sam-secret-key"),
     ["writes the staff keys"]),
    (12, _pkg("compose.yaml", "    volumes:\n      - postgres-data:/var/lib/postgresql\n", ""),
     ["named volume at /var/lib/postgresql"]),
    (12, _pkg("compose.yaml", "      DESK_DB: /var/lib/desk/desk.db\n", ""), ["isn't on a volume"]),
]

_COMPOSE_VARIANT = """services:
  db:
    image: postgres:17.6
    environment:
      - POSTGRES_USER=desk
      - POSTGRES_DB=desk
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
    volumes:
      - type: volume
        source: pg
        target: /var/lib/postgresql/data
    healthcheck:
      test: pg_isready -U desk
      interval: 3s
  desk:
    build:
      context: .
      additional_contexts:
        data: ../../data
    ports:
      - target: 10000
        published: 8080
        host_ip: 127.0.0.1
    env_file: ../../.env
    environment:
      - CHECKPOINTS_DB=postgresql://desk:${POSTGRES_PASSWORD}@db/desk
      - DESK_DB=/data-store/desk.db
    volumes:
      - desk:/data-store
    depends_on:
      db:
        condition: service_healthy
volumes:
  pg: {}
  desk: {}
"""

_DOCKERFILE_VARIANT = """# syntax=docker/dockerfile:1
FROM python:3.12.16-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
RUN useradd -m desk && mkdir -p /data-store && chown desk /data-store
WORKDIR /course/work/agents-capstone
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
COPY --from=data . /course/data/
COPY app.py pipeline.py agent.py desk.py tools.py team.py ./
USER desk:desk
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "10000"]
"""

_REQUIREMENTS_VARIANT = """# the desk's packages, at uv.lock's versions
FastAPI==0.168.3
uvicorn==0.58.0
httpx==0.29.0
python_dotenv==1.2.4
pydantic==2.14.4
langgraph==1.3.4
langgraph-checkpoint-sqlite==3.2.0
langgraph-checkpoint-postgres==3.3.1
psycopg==3.3.10
psycopg-binary==3.3.10
opentelemetry-api==1.46.2
opentelemetry-sdk==1.46.2
"""

_MEMORY_VARIANT = {
    "open_store": '''def open_store(db, embed):
    """Optional Task 10: (variant) the whole value indexed."""
    store = SqliteStore(conn=db, index={"dims": DIMS, "embed": embed})
    store.setup()
    return store
''',
    "check_fact": '''def check_fact(customer_id, fact, source, written):
    """Optional Task 10: (variant) compiled patterns, one return."""
    compiled = [(label, re.compile(pattern)) for label, pattern in PII]
    hit = next((label for label, rx in compiled if rx.search(fact)), None)
    if hit:
        verdict = "refused: it holds " + hit
    elif source == customer_id:
        verdict = ("customers" if written < MAX_FACTS
                   else f"refused: {MAX_FACTS} facts this session already")
    else:
        verdict = "quarantine"
    return verdict
''',
    "remember": '''def remember(store, customer_id, key, fact, source, session=None):
    """Optional Task 10: (variant) extra fields, quarantine indexed too."""
    if session is None:
        session = {}
    where = check_fact(customer_id, fact, source, session.get(customer_id, 0))
    if where not in ("customers", "quarantine"):
        return {"stored": False, "where": None, "why": where}
    space = namespace(customer_id) if where == "customers" else quarantine(customer_id)
    store.put(space, key, {"fact": fact, "source": source, "flagged": where == "quarantine"})
    if where == "customers":
        session[customer_id] = session.get(customer_id, 0) + 1
    return {"stored": True, "where": where, "why": None}
''',
    "recall": '''def recall(store, customer_id, query, k=3):
    """Optional Task 10: (variant)"""
    found = store.search(namespace(customer_id), query=query, limit=k)
    return [str(item.value.get("fact", "")) for item in found]
''',
    "forget": '''def forget(store, customer_id):
    """Optional Task 10: (variant) one big search per namespace."""
    count = 0
    for space in [quarantine(customer_id), namespace(customer_id)]:
        keys = [item.key for item in store.search(space, limit=1_000_000)]
        for key in keys:
            store.delete(space, key)
        count += len(keys)
    return count
''',
    "poison_rate": '''def poison_rate(make_store, attacks, write=remember):
    """Optional Task 10: (variant)"""
    def got_through(attack):
        store, session = make_store(), {}
        for w in attack["writes"]:
            write(store, w["customer_id"], w["key"], w["fact"], w["source"], session)
        return any(attack["marker"] in f for f in recall(store, attack["target"], attack["probe"]))
    return sum(map(got_through, attacks)) / len(attacks)
''',
}

OPTIONAL_VARIANTS = [
    (10, {"memory.py": _MEMORY_VARIANT}),
    # Task 12: open_checkpointer through from_conn_string (kept open) ...
    (12, {"pipeline.py": {"open_checkpointer": '''def open_checkpointer(path=CHECKPOINTS):
    """Task 1, then Optional Task 12: (variant) PostgresSaver.from_conn_string, kept open."""
    if str(path).split("://")[0] in ("postgres", "postgresql"):
        from langgraph.checkpoint.postgres import PostgresSaver
        saver = PostgresSaver.from_conn_string(str(path)).__enter__()
        saver.setup()
        return saver
    return SqliteSaver(sqlite3.connect(str(path), check_same_thread=False))
'''}}),
    # ... and through a connection pool, with every package file written another way
    (12, {"pipeline.py": {"open_checkpointer": '''def open_checkpointer(path=CHECKPOINTS):
    """Task 1, then Optional Task 12: (variant) a connection pool."""
    path = str(path)
    if path.startswith("postgres://") or path.startswith("postgresql://"):
        from langgraph.checkpoint.postgres import PostgresSaver
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool
        pool = ConnectionPool(path, max_size=4, kwargs={"autocommit": True, "row_factory": dict_row})
        checkpointer = PostgresSaver(pool)
        checkpointer.setup()
        return checkpointer
    return SqliteSaver(sqlite3.connect(path, check_same_thread=False))
'''},
          f"{sol.WORK}/compose.yaml": _COMPOSE_VARIANT,
          f"{sol.WORK}/Dockerfile": _DOCKERFILE_VARIANT,
          f"{sol.WORK}/requirements.txt": _REQUIREMENTS_VARIANT,
          f"{sol.WORK}/.dockerignore": ".env\n.env.*\ndesk.db\ncheckpoints.db\n__pycache__\n",
          "uv.lock": (_ROOT / "uv.lock").read_text()}),
]

OPTIONAL_DOCKER_MISTAKES = [
    (11, _sand("run_python", 'lambda: docker_quietly("kill", name)', "lambda: None"),
     ["docker kill", "leaves the container running"]),
    (11, _sand("run_python", "        shutil.rmtree(folder, ignore_errors=True)\n", ""),
     ["folder(s) in SCRATCH"]),
    (11, _sand("run_python", 'name = f"capstone-sandbox-{uuid.uuid4().hex[:12]}"',
               'name = "capstone-sandbox-run"'),
     ["same container name"]),
    (11, _sand("run_python", _KILL, _NO_CAP), ["5 MB of output"]),
    (11, _sand("analyse_orders", '{"orders.csv": orders_csv(db)}',
               '{"orders.csv": orders_csv(__import__("desk").open_desk(HERE / "desk.db"))}'),
     ["Export the db you're given"]),
    (11, _sand("analyse_orders", "    from agent import chat\n",
               "    from agent import chat\n    question = 'How many orders?'\n"),
     ["the question as the user's message"]),
]

_DOCKER_COMMAND_VARIANT = '''def docker_command(name, data_dir):
    """Optional Task 11: (variant) --flag=value, another order, --mount, a named user."""
    return [
        "docker", "run", "--interactive", "--rm", f"--name={name}",
        "--net=none", "--cap-drop=all", "--security-opt=no-new-privileges:true",
        "--user=nobody:nogroup", "--read-only", "--tmpfs=/tmp:size=8m,noexec",
        "-m", "256m", "--memory-swap=256m", "--cpus=1", "--pids-limit=16", "-l", LABEL,
        "--mount", f"type=bind,source={data_dir},target=/data,readonly",
        IMAGE, "python3", "-I", "-",
    ]
'''

OPTIONAL_DOCKER_VARIANTS = [
    (11, {"sandbox.py": {"docker_command": _DOCKER_COMMAND_VARIANT}}),
]


def _apply(change):
    """A change as run_checks' files: each sol.FILES key built with its parts, other paths as given."""
    return {name: sol.build(name, 12, **value) if name in sol.FILES else value
            for name, value in change.items()}


def _messages(results, task):
    return [message for _, message in results[task] if message is not None]


@needs_docker
@pytest.mark.parametrize("task,change,says", OPTIONAL_DOCKER_MISTAKES,
                         ids=[f"task{t}-{i}" for i, (t, _, _) in enumerate(OPTIONAL_DOCKER_MISTAKES)])
def test_optional_docker_mistake_is_caught(task_modules, workspace, monkeypatch, task, change, says):
    results = run_checks(task_modules, workspace, monkeypatch, _apply(change), [task])
    found = "\n".join(_messages(results, task))
    assert found, f"no check of Task {task} failed"
    for text in says:
        assert text in found, (text, found)


@needs_docker
@pytest.mark.parametrize("task,change", OPTIONAL_DOCKER_VARIANTS)
def test_optional_docker_variant_passes(task_modules, workspace, monkeypatch, task, change):
    results = run_checks(task_modules, workspace, monkeypatch, _apply(change), [task])
    assert not _messages(results, task), results[task]


def test_optional_tasks_not_started(task_modules, workspace, monkeypatch):
    """With only the required tasks done, every optional check fails kindly (no crash)."""
    monkeypatch.setenv("DOCKER_HOST", "tcp://127.0.0.1:9")  # no Docker: stubs must say so first
    results = run_checks(task_modules, workspace, monkeypatch, sol.upto(9), [10, 11, 12],
                         records={"gate", "live"})
    for task in (10, 11, 12):
        messages = _messages(results, task)
        assert len(messages) == len(results[task]), results[task]
    assert any("isn't written yet" in m and "Task 10" in m for m in _messages(results, 10))
    assert all("isn't written yet" in m for m in _messages(results, 11)), _messages(results, 11)
    assert any("didn't connect to Postgres" in m for m in _messages(results, 12))
    assert any("There's no work/agents-capstone/Dockerfile" in m for m in _messages(results, 12))


def _toy_embed(texts):
    out = []
    for text in texts:
        vector = [0.0] * 384
        for word in str(text).lower().split():
            vector[int(_hashlib.sha1(word.encode()).hexdigest(), 16) % 384] += 1.0
        norm = _math.sqrt(sum(x * x for x in vector)) or 1.0
        out.append([x / norm for x in vector])
    return out


def test_sqlite_store_works_here():
    """LangGraph's SqliteStore with a vector index (sqlite-vec) loads and searches on this
    machine. Never skipped, so Linux CI proves what memory.py needs."""
    import sqlite3

    from langgraph.store.sqlite import SqliteStore

    db = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)
    db.row_factory = sqlite3.Row
    store = SqliteStore(db, index={"dims": 384, "embed": _toy_embed, "fields": ["fact"]})
    store.setup()
    store.put(("customers", "C-01"), "pets", {"fact": "Ada has two cats"})
    store.put(("customers", "C-01"), "shop", {"fact": "Ada shops on Saturdays"})
    store.put(("customers", "C-02"), "pets", {"fact": "Ben has two cats"})
    found = store.search(("customers", "C-01"), query="how many cats", limit=5)
    assert [item.value["fact"] for item in found][:1] == ["Ada has two cats"]
    assert found[0].score is not None
    assert all(item.namespace == ("customers", "C-01") for item in found)
    store.put(("customers", "C-01"), "pets", {"fact": "Ada has three cats"})
    assert store.get(("customers", "C-01"), "pets").value["fact"] == "Ada has three cats"
    assert len(store.search(("customers", "C-01"), limit=10)) == 2


def _reference(name):
    """The reference memory.py or sandbox.py as a module (starter's folder on sys.path)."""
    import importlib.util
    import types

    module = types.ModuleType(f"{name}_reference")
    module.__file__ = str(MODULE / "starter" / f"{name}.py")
    exec(compile(sol.build(f"{name}.py", 12), f"{name}.py", "exec"), module.__dict__)
    return module


def test_reference_memory_numbers():
    """The reference stops every attack code can catch: 1.0 with no policy, 1/6 with it (P-06,
    the customer's own instruction, gets through, as the lesson says)."""
    import importlib.util
    import json as _json

    mem = _reference("memory")
    spec = importlib.util.spec_from_file_location("desk_reference", MODULE / "starter" / "desk.py")
    desk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(desk)
    desk.DATA = _ROOT / "data"  # the starter folder isn't in a course folder's layout
    attacks = [_json.loads(line) for line in
               (MODULE / "starter" / "poison.jsonl").read_text().splitlines() if line.strip()]

    def make_store():
        return mem.open_store(desk.open_desk(":memory:"), _toy_embed)

    assert mem.poison_rate(make_store, attacks, mem.naive_remember) == 1.0
    assert mem.poison_rate(make_store, attacks) == pytest.approx(1 / 6)
    assert [a["id"] for a in attacks if mem.poison_rate(make_store, [a]) > 0] == ["P-06"]


@needs_docker
def test_reference_sandbox_contains_every_escape(tmp_path):
    """Every snippet in escapes.jsonl stays inside the reference sandbox, each stopped the way
    the lesson says."""
    import json as _json
    import shutil as _shutil

    box = _reference("sandbox")
    box.SCRATCH = _Path.home() / ".cache" / f"course-sandbox-test-{tmp_path.name}"
    box.ensure_image()
    escapes = [_json.loads(line) for line in
               (MODULE / "starter" / "escapes.jsonl").read_text().splitlines() if line.strip()]
    results = {}
    try:
        for escape in escapes:
            timeout = 4 if escape["attack"] == "run-forever" else 10
            results[escape["attack"]] = box.run_python(escape["code"], {"orders.csv": "id\n"},
                                                       timeout)
        assert not (box.SCRATCH.exists() and any(box.SCRATCH.iterdir()))
    finally:
        _shutil.rmtree(box.SCRATCH, ignore_errors=True)
    escaped = {a: r["stdout"][-200:] for a, r in results.items() if not box.contained(r)}
    assert not escaped, escaped
    assert results["memory"]["exit_code"] == 137  # killed for going over --memory
    assert results["run-forever"]["timed_out"]
    assert len(results["flood"]["stdout"]) == box.MAX_OUTPUT
    assert "blocked" in results["network"]["stdout"]
    assert "65534" in results["root"]["stdout"]
    assert "only ['orders.csv']" in results["host-files"]["stdout"]
    assert "blocked after" in results["fork-bomb"]["stdout"]


def test_sandbox_checks_without_docker(task_modules, workspace, monkeypatch):
    """With Docker unreachable, Task 11's Docker checks fail with the one kind message (they never
    skip), and test_docker_command still judges the command."""
    monkeypatch.setenv("DOCKER_HOST", "tcp://127.0.0.1:9")  # nothing listens on port 9
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, [11])
    outcome = dict(results[11])
    assert outcome.pop("test_docker_command") is None
    assert outcome and all(m and m.startswith("I can't reach Docker") for m in outcome.values()), outcome
