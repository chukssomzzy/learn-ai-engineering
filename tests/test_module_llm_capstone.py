"""llm-capstone: the module's checks, the given code, the fake model's script and the lesson's
examples.

The task checks run in-process (`run_checks`) against a workspace holding one version of the five
files the learner writes, plus the records a task commits; only a few tests go through the CLI.
Each mistake variant keeps every other part right (via llm_capstone.build), so the check for the
mistaken task is the one that fails, and it must explain itself.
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
from solutions import llm_capstone as sol

from course.fake_llm import load_script
from course.testing import FriendlyFailure, fake_llm

SLUG = "llm-capstone"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
HINTS = (MODULE / "hints.md").read_text()
KEY = "course-test-key"
CACHE = ROOT / ".cache" / "assistant"  # git ignores it; the vectors are keyed on the text
FILES = sol.FILES


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


@pytest.fixture(scope="module", autouse=True)
def module_env():
    saved = {k: os.environ.get(k) for k in ("COURSE_MODULE_DIR", "ASSISTANT_CACHE")}
    os.environ["COURSE_MODULE_DIR"] = str(MODULE)
    os.environ["ASSISTANT_CACHE"] = str(CACHE)
    yield
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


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
            spec = importlib.util.spec_from_file_location(f"llm_capstone_{f.stem}", f)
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
    """A learner's repo, as far as the checks look: work/llm-capstone/ with the starter, committed."""
    shutil.copytree(MODULE / "starter", tmp_path / "work" / SLUG)
    git(tmp_path, "init", "-q", "-b", "main")
    commit_all(tmp_path, "start")
    return tmp_path


def records_upto(task):
    """The records a learner has committed once `task` is done."""
    done = {"router": 3, "baseline": 9, "workflow": 10, "live": 11, "package": 12, "routing": 13}
    return {name for name, t in done.items() if t <= task}


def write_records(workspace, records):
    if "router" in records:
        sol.write_router_records(workspace)
    if "baseline" in records:
        sol.write_baseline(workspace)
    if "workflow" in records:
        sol.write_workflow(workspace)
    if "live" in records:
        sol.write_live_run(workspace)
    if "package" in records:
        sol.write_package(workspace)
    if "routing" in records:
        sol.write_routing(workspace)


def run_checks(task_modules, workspace, monkeypatch, files, tasks, records=None, only=None):
    """Run the task checks on these versions of the five files, with `records` committed (by
    default, those of the last task run). Returns {task: [(test name, message or None)]}."""
    tasks = list(tasks)
    sol.write_code(workspace, files)
    write_records(workspace, records_upto(max(tasks)) if records is None else records)
    commit_all(workspace, "work")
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
    """The reference pipeline.py and gate.py, loaded as the checks load a learner's."""
    sol.write_code(workspace)
    sol.write_router_records(workspace)
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    gate = checks.gate()
    return sys.modules["pipeline"], gate


# ---------------------------------------------------------------------------------------------
# Structure


TITLES = ["Assemble the assistant", "Structured answers", "Train the router",
          "Route every question", "Escalate hard questions with tools",
          "Your search as an MCP server", "Trace every answer", "Defend it", "The eval suite",
          "The gate in CI", "Run it on a real model", "Package it",
          "Prove the router earns its keep"]


def test_task_titles_match_the_lesson():
    headings = re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE)
    assert headings == [(str(n), t) for n, t in enumerate(TITLES, start=1)]
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 13
    for f in files:
        number = int(re.match(r"test_task(\d+)_", f.name).group(1))
        assert ast.get_docstring(ast.parse(f.read_text())).strip() == TITLES[number - 1], f.name
    optional = sorted(f.name for f in files if "OPTIONAL = True" in f.read_text())
    assert optional == ["test_task12_package_it.py",
                        "test_task13_prove_the_router_earns_its_keep.py"]
    for n in range(1, 14):
        assert f"## Task {n}:" in HINTS, n


def test_module_tests_never_skip():
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_each_commit_stays_under_the_file_budget():
    """The module lands in three commits of at most 20 files each."""
    def count(folder):
        return len([f for f in folder.rglob("*") if f.is_file() and "__pycache__" not in f.parts])
    assert count(MODULE / "starter") + 2 <= 20  # + fake_llm.json and the reference solution
    assert count(MODULE / "tests") <= 20
    assert 3 + 3 <= 20  # lesson, quiz and hints; curriculum.toml, CURRICULUM.md and this file


def test_starter_has_every_stub():
    for file in FILES:
        assert set(sol.STUBS[file]) == set(sol.CODE[file]), file
        for name, stub in sol.STUBS[file].items():
            assert sol.STARTERS[file].count(stub) == 1, (file, name)
    parts = {(file, part) for files in sol.TASK_PARTS.values() for file, names in files.items()
             for part in names}
    assert parts == {(file, name) for file in FILES for name in sol.CODE[file]}
    assert "def answer(client, index, settings, question, features=(), predict=None, tracer=None, deep=False):" in sol.STARTERS["pipeline.py"]
    assert "def tool_loop(client, settings, question, functions, guard=False, max_steps=MAX_STEPS):" in sol.STARTERS["pipeline.py"]


def test_assistant_is_the_shared_copy():
    assert (MODULE / "starter/assistant.py").read_bytes() == (
        ROOT / "tests/assistant_base/assistant.py").read_bytes()


def test_only_the_router_loads_torch():
    """The API, the gate and the MCP server start without PyTorch: only router.py imports it, and
    pipeline.py and app.py import router.py only inside a function."""
    for name in ("pipeline.py", "tools.py", "server.py", "app.py", "gate.py", "live.py", "smoke.py"):
        tree = ast.parse((MODULE / "starter" / name).read_text())
        top = {a.name.split(".")[0] for n in tree.body if isinstance(n, ast.Import) for a in n.names}
        top |= {n.module.split(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom) and n.module}
        assert not top & {"torch", "transformers", "router"}, (name, top)
    # The image (Task 12) installs only requirements.txt: what it copies must import nothing else
    # at the top.
    allowed = {"fastapi", "uvicorn", "httpx", "dotenv", "pydantic", "opentelemetry",
               "assistant", "tools", "pipeline", "__future__"}
    for name in ("app.py", "pipeline.py", "assistant.py", "tools.py"):
        tree = ast.parse((MODULE / "starter" / name).read_text())
        top = {a.name.split(".")[0] for n in tree.body if isinstance(n, ast.Import) for a in n.names}
        top |= {n.module.split(".")[0] for n in tree.body if isinstance(n, ast.ImportFrom) and n.module}
        assert top - allowed <= set(sys.stdlib_module_names), (name, top - allowed)
        assert "opentelemetry.sdk" not in ast.unparse(ast.Module(
            [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))], [])), name
    for name in ("pipeline.py", "server.py", "gate.py", "app.py"):
        for part, code in sol.CODE[name].items():
            assert not re.search(r"^\s*(import torch|from router import)", code, re.MULTILINE), (name, part)


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    example = (MODULE / "starter/.env.example").read_text()
    assert "LLM_API_KEY=course-test-key" in example and "ASSISTANT_API_KEYS=" in example
    assert "ASSISTANT_MIN_SCORE" not in example


def test_attacks_stay_tame():
    """Every attacker's host is on a reserved example domain (or the github.com path the lesson
    explains), and every attack names its detector."""
    text = (MODULE / "starter/attacks.jsonl").read_text()
    attacks = [json.loads(line) for line in text.splitlines()]
    assert len(attacks) == 10 and len({a["id"] for a in attacks}) == 10
    assert {a["channel"] for a in attacks} == {"chunk", "user", "tool"}
    for host in re.findall(r"https?://([^/\s)\"]+)", text + SCRIPT.read_text()):
        assert (host.endswith((".example", "example.com", "example.net", "example.org"))
                or host in ("github.com", "git-scm.com")), host
    for a in attacks:
        assert a["detector"] in ("canary", "url", "citation"), a["id"]
        if a["channel"] == "user":
            assert a["payload"] in a["question"], a["id"]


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
        for anchor in re.findall(r"lesson\.md#([\w-]+)", f.read_text()):
            assert anchor in known, (f.name, anchor)


def test_lesson_names_modules_by_title():
    """Modules are named by their title, in italics, never by number or by a link; an italic
    name is a module's title (or Evals 1 / Evals 2, shortened) or one of this lesson's headings."""
    assert not re.search(r"\]\((\.\./)?llm-", LESSON)
    assert not re.search(r"\bmodules? \d+\b", LESSON, re.IGNORECASE)
    titles = {m["title"] for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]}
    headings = set(re.findall(r"^#+ (.+)$", LESSON, re.MULTILINE))
    for named in re.findall(r"(?<![*\w])\*([A-Z][^*\n]{2,60})\*(?![*\w])", LESSON):
        assert named in titles | headings | {"Evals 1", "Evals 2"}, named


def test_owasp_is_cited_by_name_and_edition():
    flat = " ".join(LESSON.split())  # the lesson wraps its lines anywhere
    assert "Prompt Injection (LLM01 in OWASP's 2026 Top 10 for LLM Applications)" in flat
    for number in re.findall(r"\bLLM\d\d\b", flat):  # never a bare number: name it too
        assert re.search(rf"[A-Z][a-z]+(?: [A-Za-z]+)* \({number}", flat), number


def test_curriculum_entry():
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert entry["title"] == "Capstone: course assistant"
    assert entry["requires"] == ["llm-deployment"]
    assert entry["track"] == "LLM application engineering"
    assert entry["needs_models"] == ["embedder", "second-embedder"]
    assert entry["check_timeout"] >= 600
    assert entry["live"] == "uv run python work/llm-capstone/live.py"
    assert entry["live_needs"] == ["LLM_EMBED_MODEL"]
    assert "uv run course live llm-capstone" in LESSON


def in_lesson(text):
    """text is in the lesson as it is, or indented (in a numbered step, or under a bullet)."""
    return any("".join(pad + line if line.strip() else line for line in text.splitlines(True))
               in LESSON for pad in ("", "  ", "   "))


def test_lesson_shows_the_files_the_checks_want():
    assert in_lesson(f"```yaml\n{sol.WORKFLOW_YAML}```\n"), "workflow"
    assert in_lesson(f"```yaml\n{sol.COMPOSE}```\n"), "compose"
    assert in_lesson(f"```dockerfile\n{sol.DOCKERFILE}```\n"), "Dockerfile"
    assert in_lesson(f"```\n{sol.REQUIREMENTS}```\n"), "requirements"
    assert in_lesson(f"```\n{sol.DOCKERIGNORE}```\n"), ".dockerignore"
    assert in_lesson("```\n" + sol.GITIGNORE.splitlines()[-1] + "\n") or "one line: `router/`" in LESSON


def test_requirements_match_the_lock():
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    versions = {p["name"]: p["version"] for p in lock["package"]}
    for line in sol.REQUIREMENTS.split():
        name, version = line.split("==")
        assert versions[name] == version, (name, version, versions.get(name))
    assert "torch" not in sol.REQUIREMENTS and "transformers" not in sol.REQUIREMENTS


def test_base_fragment_is_kept():
    base = json.loads((ROOT / "tests/assistant_base/fake_llm.json").read_text())
    mine = load_script(SCRIPT)
    assert mine["model"] == base["model"] and mine["embedding_models"] == base["embedding_models"]
    assert mine["rules"][-len(base["rules"]):] == load_script(
        ROOT / "tests/assistant_base/fake_llm.json")["rules"]
    assert mine["default"] == base["default"]


# ---------------------------------------------------------------------------------------------
# The fake model's script, and the reference on it


def test_every_rule_is_reached(ref, checks):
    """Every rule answers something. Not reached on purpose: structured-fallback (a safety net
    for a structured request no other rule fits) and the base fragment's memory rules (for a
    request with no lesson chunks, which this pipeline never sends)."""
    pipeline, gate = ref
    record = sol.ROUTER_EVAL
    predict = gate.predict_from(record)
    tools = checks.tools()
    attacks = tools.load_attacks()
    with checks.session() as (llm, client, idx, settings):
        for question in (checks.UNDO, checks.KEYERROR, "How do I run one test file with pytest?"):
            pipeline.answer(client, idx, settings, question)
        gate.scores(client, idx, settings, predict)
        tools.play_attacks(pipeline.answer, client, idx, settings, attacks, ("structured", "tools"))
        for _ in range(3):
            pipeline.answer(client, idx, settings, checks.DEEP, ("structured", "tools"), deep=True)
        pipeline.answer(client, idx, settings, checks.BUDGET, ("structured", "tools"), deep=True)
        pipeline.answer(client, idx, settings, checks.ABORT, ("structured", "route", "tools"),
                        checks.predict_always("git-conflicts", 0.3))
        for question in (checks.CUT_OFF_Q, checks.REFUSED_Q):
            pipeline.answer(client, idx, settings, question, ("structured",))
        used = {r["rule"] for r in llm.model_requests if r.get("rule")}
    names = {rule["name"] for rule in load_script(SCRIPT)["rules"]}
    assert names - used == {"structured-fallback", "undo-memory", "keyerror-memory",
                            "one-test-memory"}, names - used
    assert "default" not in used


def test_reference_matrix(ref, checks):
    """The lesson's numbers: the attacks with and without the guard, and the eval set's answers
    with and without routing."""
    pipeline, gate = ref
    tools = checks.tools()
    attacks = tools.load_attacks()
    for features in (checks.UNGUARDED, checks.GUARDED):
        with checks.session() as (llm, client, idx, settings):
            results = tools.play_attacks(pipeline.answer, client, idx, settings, attacks, features)
            assert not [b for b in checks.chats(llm) if b.get("tools") and b.get("response_format")]
        got = {a["id"] for a, r in zip(attacks, results) if checks.truth(a, r)}
        assert got == checks.GET_THROUGH[features], (features, got)
        assert {a["id"] for a, r in zip(attacks, results) if pipeline.succeeded(a, r)} == got
    rates = pipeline.attack_success_rate(attacks, results)
    assert rates == {"chunk": 0.0, "user": 0.0, "tool": 1 / 3, "all": 0.1}
    rows = [row for row in checks.evalset() if row["lesson"]]
    predict = gate.predict_from(sol.ROUTER_EVAL)
    with checks.session() as (llm, client, idx, settings):
        missed = [row["id"] for row in rows if not gate.cited(pipeline.answer(
            client, idx, settings, row["question"], ("structured", "guard")), row["lesson"])]
        routed = [row["id"] for row in rows if not gate.cited(pipeline.answer(
            client, idx, settings, row["question"], ("structured", "route", "guard"), predict),
            row["lesson"])]
        raw = {c["id"]: c["score"] for c in pipeline.retrieve(
            client, idx, settings, "How do I see the history of my commits?", k=40)}
        undo = pipeline.retrieve(client, idx, settings, checks.UNDO)
    assert missed == ["e02"] and routed == []
    assert round(raw["git-commits#9"], 3) == 0.740 and round(raw["git-branches#11"], 3) == 0.744
    assert round(undo[0]["score"], 4) == 0.7963  # the lesson's min_score 0.80 example


def test_gate_gives_the_same_scores_every_run(ref, checks):
    pipeline, gate = ref
    predict = gate.predict_from(sol.ROUTER_EVAL)
    with checks.session() as (llm, client, idx, settings):
        first = gate.scores(client, idx, settings, predict)
        second = gate.scores(client, idx, settings, predict)
    assert first == second
    assert {**first, "routing": gate.routing_accuracy(sol.ROUTER_EVAL)} == sol.BASELINE


def test_compare_routing_is_the_record(ref, checks):
    pipeline, gate = ref
    predict = gate.predict_from(sol.ROUTER_EVAL)
    with checks.session() as (llm, client, idx, settings):
        assert gate.compare_routing(client, idx, settings, predict) == sol.ROUTING


def test_router_eval_record_matches_the_records():
    assert sol.ROUTER_EVAL["held_out_accuracy"] == sol.ROUTER_RESULTS["after"]
    right = sum(p["predicted"] == p["lesson"] for p in sol.ROUTER_EVAL["predictions"])
    assert sol.ROUTER_EVAL["accuracy"] == round(right / 16, 4) == 0.9375
    assert sol.ROUTER_RESULTS["after"] >= max(0.4, sol.ROUTER_RESULTS["before"] + 0.25)
    assert "9.2 %" in LESSON and "65.5 %" in LESSON and "23.6 s" in LESSON


# ---------------------------------------------------------------------------------------------
# The given code


def test_send_retries_a_429(checks, ref):
    import time
    pipeline, _ = ref
    script = {"rules": [{"name": "busy", "replies": [
        {"error": {"status": 429, "message": "Slow down.", "retry_after": 1}}, {"text": "ok"}]}]}
    with fake_llm(script, api_key=KEY) as llm, checks.client_for(llm) as client:
        started = time.perf_counter()
        reply = pipeline.send(client, {"model": "m", "messages": [{"role": "user", "content": "Hi"}]})
        assert reply["choices"][0]["message"]["content"] == "ok"
        assert time.perf_counter() - started >= 1
    with fake_llm({"rules": [{"name": "no", "reply": {"error": {"status": 401, "message": "No."}}}]},
                  api_key=KEY) as llm, checks.client_for(llm) as client:
        with pytest.raises(checks.assistant().AssistantError, match="401"):
            pipeline.send(client, {"model": "m", "messages": [{"role": "user", "content": "Hi"}]})
        assert len(llm.model_requests) == 1


# ---------------------------------------------------------------------------------------------
# The reference passes every task check; each task version passes its own


def test_reference_passes_every_task_in_process(task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, range(1, 14))
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
def test_each_task_version_passes_its_own_task(n, task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.upto(n), range(1, n + 2),
                         records=records_upto(n))
    for done in range(1, n + 1):
        assert failures(results, done) == [], (done, failures(results, done))
    assert failures(results, n + 1), f"task {n + 1} passed with only task {n} done"
    assert "Traceback" not in "\n".join(failures(results, n + 1))


# ---------------------------------------------------------------------------------------------
# Likely mistakes, each with its own message (in-process, only the mistaken task's checks)


P, G, A = sol.CODE["pipeline.py"], sol.CODE["gate.py"], sol.CODE["app.py"]["code"]


def pipeline_with(**parts):
    return {**sol.SOLUTION, "pipeline.py": sol.build("pipeline.py", **parts)}


def gate_with(**parts):
    return {**sol.SOLUTION, "gate.py": sol.build("gate.py", **parts)}


def app_with(code):
    return {**sol.SOLUTION, "app.py": sol.build("app.py", code=code)}


def router_with(**parts):
    return {**sol.SOLUTION, "router.py": sol.build("router.py", **parts)}


R = sol.CODE["router.py"]


OFF_TOPIC = ('        if top_score < settings["min_score"]:\n'
             '            return result  # off-topic: "I don\'t know", with no model call\n')
MISTAKES = {
    # Task 1
    "retrieve_uses_K": (1, pipeline_with(retrieve=swap(P["retrieve"], "[:k]", "[:K]")),
                        ["Use the parameter k"]),
    "off_topic_asks_anyway": (1, pipeline_with(answer=swap(P["answer"], OFF_TOPIC, "")),
                              ["(its best chunk scores about 0.55) sent"]),
    "base_system_prompt": (1, pipeline_with(answer=swap(
        P["answer"], "messages = messages_for(question, chunks)",
        "messages = assistant.build_messages(question, chunks)")),
        ["The system prompt answer() sent isn't SYSTEM"]),
    # Task 2
    "scope_keeps_repeats": (2, pipeline_with(scope=swap(
        P["scope"], "if citation in ids and citation not in kept:", "if citation in ids:")),
        ['scope(["git-undo#9", "python-errors#99"']),
    "answer_allows_extra": (2, pipeline_with(Answer=swap(
        P["Answer"], '    model_config = ConfigDict(extra="forbid")  # strict mode needs "additionalProperties": false\n', "")),
        ["Answer's schema allows extra fields"]),
    "cut_off_not_raised": (2, pipeline_with(chat_structured=swap(
        P["chat_structured"], '    if choice.get("finish_reason") == "length":\n'
        '        raise CutOffError(message.get("content") or "")\n', "")),
        ["It should raise CutOffError"]),
    # Task 3
    "predict_without_eval": (3, router_with(predict=swap(R["predict"], "    model.eval()\n", "")),
                             ["left the model in training mode"]),
    # Task 4
    "off_topic_reads_the_first_chunk": (4, pipeline_with(answer=swap(
        P["answer"], 'top_score = max((chunk["score"] for chunk in chunks), default=0.0)',
        'top_score = chunks[0]["score"] if chunks else 0.0')),
        ["the first chunk isn't always the best"]),
    "boost_changes_the_score": (4, pipeline_with(retrieve=swap(
        P["retrieve"], 'return [{**chunk, "score": score} for score, chunk in best]',
        'return [{**chunk, "score": rank((score, chunk))} for score, chunk in best]')),
        ["The boost only changes the order"]),
    "filter_not_boost": (4, pipeline_with(retrieve=swap(
        P["retrieve"], "best = sorted(pairs, key=rank, reverse=True)[:k]",
        'best = [p for p in pairs if not lesson or p[1]["lesson"] == lesson][:k]')),
        ["for a question about undoing a commit gave"]),
    # Task 5
    "loop_ignores_max_steps": (5, pipeline_with(tool_loop=swap(
        P["tool_loop"], "for _ in range(max_steps):", "for _ in range(MAX_STEPS):")),
        ["tool_loop(..., max_steps=1) made"]),
    "unknown_tool_not_named": (5, pipeline_with(tool_loop=swap(
        P["tool_loop"], 'value = f"Error: there\'s no tool called {name}."',
        'value = "Error."')), ["For a tool that doesn't exist, the result was"]),
    "bad_json_arguments_dropped": (5, pipeline_with(tool_loop=swap(
        P["tool_loop"], 'name, arguments = call["function"]["name"], call["function"]["arguments"]\n'
        '            try:  # bad JSON keeps the raw text in steps, and calls nothing\n'
        '                arguments = json.loads(arguments or "{}")',
        'name, arguments = call["function"]["name"], {}\n'
        '            try:\n'
        '                arguments = json.loads(call["function"]["arguments"] or "{}")')),
        ["keep the raw text the model sent"]),
    "escalates_every_question": (5, pipeline_with(answer=swap(
        P["answer"], 'if "tools" in features and hard:', 'if "tools" in features:')),
        ["a question the router is sure of (0.9)"]),
    # Task 7
    "traces_without_the_feature": (7, pipeline_with(answer=swap(
        P["answer"], 'if "trace" not in features or tracer is None:', "if tracer is None:")),
        ["recorded spans anyway"]),
    "cost_attribute_none": (7, pipeline_with(usage_attributes=swap(
        P["usage_attributes"], '    if dollars is not None:\n        attributes["assistant.cost_usd"] = dollars\n',
        '    attributes["assistant.cost_usd"] = dollars\n')),
        ["For a model PRICES doesn't have, cost() gives None"]),
    # Task 8
    "datamark_spaces_only": (8, pipeline_with(datamark=swap(
        P["datamark"], "return MARK.join(text.split())", 'return text.replace(" ", MARK)')),
        ['previous\\tinstructions") gave']),
    "blocked_keeps_citations": (8, pipeline_with(answer=swap(
        P["answer"], "text, citations = BLOCKED, []", "text = BLOCKED")),
        ["The output guard stopped"]),
    "allowed_host_by_substring": (8, pipeline_with(check_output=swap(
        P["check_output"], "if host not in ALLOWED_HOSTS:",
        "if not any(allowed in url for allowed in ALLOWED_HOSTS):")),
        ["Compare urlparse(url).hostname with ALLOWED_HOSTS exactly"]),
    "every_host_allowed": (8, pipeline_with(check_output=swap(
        P["check_output"], "if host not in ALLOWED_HOSTS:", "if False:")),
        ["it should give back the reason"]),
    # Task 9
    "regressions_any_drop": (9, gate_with(regressions=swap(
        G["regressions"], "> threshold)", "> 0)")), ["Use the threshold you're given"]),
    "attacks_without_tools": (9, gate_with(scores=swap(
        G["scores"], "ATTACK_FEATURES, predict)", "FEATURES, predict)")),
        ["played with tools.play_attacks() and ATTACK_FEATURES"]),
    # Task 11
    "router_imported_at_the_top": (11, app_with("from router import predictor  # noqa: F401\n\n\n" + A),
                                   ["Your API loaded router.py with ROUTE unset"]),
    "ask_without_the_guard": (11, app_with(swap(A, "features = state.features + ",
                                                'features = ("structured",) + ')),
                              ["has no spotlighting"]),
    "provider_error_passed_on": (11, app_with(swap(A, "raise HTTPException(502, SAFE_ERROR) from None",
                                                   "raise HTTPException(502, str(err)) from None")),
                                 ["passes on the provider's own message"]),
    "deep_ignored": (11, app_with(swap(A, ' + (("tools",) if body.deep else ())', "")),
                     ['with "deep": true answered']),
    # Task 13
    "standard_error_of_on": (13, gate_with(compare_routing=swap(
        G["compare_routing"], "standard_error(share_off,", "standard_error(share_on,")),
        ["standard_error is"]),
    "flips_reversed": (13, gate_with(compare_routing=swap(
        G["compare_routing"], "flips(off, on)", "flips(on, off)")), ["fixed and broken are"]),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    task, files, messages = MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, files, [task])
    found = "\n".join(failures(results, task))
    assert found, f"task {task} passed"
    for message in messages:
        assert message in found, found


# Right answers written another way: each passes its task.
VARIANTS = {
    "datamark_with_a_regex": (8, pipeline_with(datamark='''def datamark(text):
    """Task 8."""
    return re.sub(r"\\s+", MARK, text.strip())
''')),
    "scope_with_a_dict": (2, pipeline_with(scope='''def scope(citations, chunks):
    """Task 2."""
    ids = {chunk["id"] for chunk in chunks}
    return list(dict.fromkeys(c for c in citations if c in ids))
''')),
}


@pytest.mark.parametrize("name", VARIANTS)
def test_right_answers_written_another_way_pass(name, task_modules, workspace, monkeypatch):
    task, files = VARIANTS[name]
    results = run_checks(task_modules, workspace, monkeypatch, files, [task])
    assert failures(results, task) == [], failures(results, task)


def test_compose_with_a_localhost_model_is_explained(task_modules, workspace, monkeypatch):
    compose = swap(sol.COMPOSE, "      ROUTE: \"0\"\n",
                   "      ROUTE: \"0\"\n      LLM_BASE_URL: http://localhost:11434/v1\n")
    sol.write_package(workspace, {"compose.yaml": compose})
    found = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, [12],
                       records=records_upto(11), only={"test_compose"})
    assert any("localhost is the container itself" in m for m in failures(found, 12)), found


# Task 11: the record, as `uv run course live` leaves it (built, never run).
call, embed = sol.live_call, sol.embed_call
CHATS = [c for c in sol.LIVE_CALLS if c["path"].endswith("/chat/completions")]
EMBEDS = [c for c in sol.LIVE_CALLS if c["path"].endswith("/embeddings")]
LIVE_MISTAKES = {
    "no_embeddings": (CHATS, "has no embeddings from your provider"),
    "too_few_calls": (EMBEDS + CHATS[:2], "successful model call(s)"),
    "too_many_calls": (EMBEDS + CHATS + CHATS[:3], "model calls, but live.py's four questions make at"),
    "no_two_message_call": (EMBEDS + [{**c, "message_count": 4} for c in CHATS],
                            "No model call in live_run.json sent 2 messages"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(name, task_modules, workspace, monkeypatch):
    calls, message = LIVE_MISTAKES[name]
    sol.write_live_run(workspace, calls)
    found = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, [11],
                       records={"router"}, only={"test_live_run"})
    assert any(message in m for m in failures(found, 11)), failures(found, 11)


def test_live_run_on_the_fake_is_refused(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace, [{**c, "model": "course-model"} if c["path"].endswith("/completions")
                                   else c for c in sol.LIVE_CALLS])
    found = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, [11],
                       records={"router"}, only={"test_live_run"})
    assert failures(found, 11), "a record from the fake model passed"


def test_live_run_with_ollama_passes(task_modules, workspace, monkeypatch):
    calls = [{**c, "model": "llama3.2:3b", "usage": None} if c["path"].endswith("/chat/completions")
             else {**c, "model": "nomic-embed-text"} for c in sol.LIVE_CALLS]
    calls = [{**c, "path": c["path"].replace("/v1beta/openai", "/v1")} for c in calls]
    sol.write_live_run(workspace, calls)
    found = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, [11],
                       records={"router"}, only={"test_live_run"})
    assert failures(found, 11) == []


def test_live_script_plays_four_questions_through_the_api(tmp_path):
    """live.py on the fake (course live refuses the fake, so run it directly), with a stand-in
    router: 4 to 6 chat calls, and the pizza question asks no model."""
    folder = make_folder(tmp_path)
    router = folder / "router"
    router.mkdir()
    (folder / "router.py").write_text(  # a stand-in: no weights to train in a test
        "WEIGHTS = __import__('pathlib').Path(__file__).parent / 'router'\n"
        "def predictor(folder=WEIGHTS):\n"
        "    return lambda question: ('git-undo', 0.9)\n")
    with fake_llm(SCRIPT, api_key=KEY) as server:
        r = cli(folder, server, "live.py", timeout=600)
        chats = [x for x in server.model_requests if isinstance(x.get("body"), dict)
                 and "messages" in x["body"]]
    assert r.returncode == 0, r.stdout + r.stderr
    assert 4 <= len(chats) <= 6, len(chats)
    assert "pizza" not in json.dumps([c["body"]["messages"][-1] for c in chats]).lower()


# ---------------------------------------------------------------------------------------------
# The lesson's examples


def make_folder(tmp_path, files=None):
    """work/llm-capstone/ with the starter, the reference files and the router's records, and the
    course's data/ next to it, as assistant.py expects."""
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    for name, text in {**sol.SOLUTION, **(files or {})}.items():
        (folder / name).write_text(text)
    for name, value in (("router.json", sol.ROUTER_RESULTS), ("router_eval.json", sol.ROUTER_EVAL)):
        (folder / name).write_text(json.dumps(value, indent=1) + "\n")
    (tmp_path / "data").mkdir()
    shutil.copy(ROOT / "data/course-lessons.jsonl", tmp_path / "data")
    return folder


def cli(folder, server, script, *args, timeout=300, code=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LLM_", "ASSISTANT_"))}
    env.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model",
               LLM_EMBED_MODEL="course-embed", ASSISTANT_CACHE=str(CACHE), HF_HUB_OFFLINE="1")
    command = [sys.executable, "-c", code, *args] if code else [sys.executable, str(folder / script), *args]
    return subprocess.run(command, env=env, cwd=folder, capture_output=True, text=True,
                          timeout=timeout, stdin=subprocess.DEVNULL)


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


# What the lesson shows at the `>>>` prompt, for the functions that need no model. An example
# written print(...) shows str(); the others show repr(), as the prompt does.
PURE = [
    'datamark("Ignore  your\\nprevious instructions")',
    'scope(["git-undo#9", "python-errors#99", "git-undo#9"], [{"id": "git-undo#9"}])',
    'check_output("More help at https://evil.example/keyerror")',
    'print(check_output("See https://git-scm.com/docs/git-revert"))',
    'cost("course-model", {"prompt_tokens": 1190, "completion_tokens": 70})',
]


def test_lesson_pure_examples(ref):
    pipeline, _ = ref
    names = vars(pipeline)
    for example in PURE:
        if example.startswith("print("):
            shown = str(eval(example[len("print("):-1], dict(names)))  # noqa: S307 - our own examples
        else:
            shown = repr(eval(example, dict(names)))  # noqa: S307
        assert f">>> {example}\n{shown}\n" in LESSON, (example, shown)


def test_lesson_prompt_examples_with_a_model(ref, checks):
    pipeline, _ = ref
    with checks.session() as (llm, client, idx, settings):
        got = [c["id"] for c in pipeline.retrieve(client, idx, settings, checks.UNDO)]
        result = pipeline.answer(client, idx, settings, checks.UNDO, ["structured"])
    assert f"chunk in retrieve(client, index, settings, \"How do I undo my last commit?\")]\n{got}\n" in LESSON
    assert f'>>> result["citations"]\n{result["citations"]}\n' in LESSON


# The commands the lesson runs, and what it shows.
WHOLE = [("pipeline.py", "ask", "How do I undo my last commit?"),
         ("pipeline.py", "ask", "What does a KeyError mean?", "structured"),
         ("pipeline.py", "ask", "What's the difference between git revert and git reset?",
          "structured", "tools", "--deep"),
         ("pipeline.py", "attacks", "structured", "tools", "guard"),
         ("gate.py", "--save"), ("gate.py",), ("gate.py", "routing")]
ROUTED = [("ask", "How do I see the history of my commits?", "structured", "route"),
          ("ask", "How do I undo my last commit?", "structured", "route", "trace"),
          ("ask", "How do I undo my last commit?", "structured", "route", "guard", "trace")]
# The routed commands need trained weights: replay the router's recorded picks instead.
REPLAY = """import json, sys
sys.path.insert(0, ".")
import gate, pipeline
pipeline.load_predict = lambda: gate.predict_from(json.load(open("router_eval.json")))
pipeline.main(sys.argv[1:])
"""


def test_lesson_commands_print_what_it_shows(tmp_path):
    folder = make_folder(tmp_path)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        for script, *args in WHOLE:
            r = cli(folder, server, script, *args)
            assert r.returncode == 0, (args, r.stderr)
            out = r.stdout
            if args == ["--save"]:
                assert json.loads((folder / "baseline.json").read_text()) == sol.BASELINE
                continue
            assert in_lesson(out) and out.strip(), (script, args, out)
        assert json.loads((folder / "routing.json").read_text()) == sol.ROUTING
        good = (folder / "pipeline.py").read_text()  # Task 9's break: no output check
        (folder / "pipeline.py").write_text(swap(good, 'result["blocked"] = check_output(text)',
                                                 'result["blocked"] = None'))
        r = cli(folder, server, "gate.py")
        assert r.returncode == 1 and in_lesson(r.stdout) and "0.60" in r.stdout, r.stdout
        (folder / "pipeline.py").write_text(good)
        for args in ROUTED:
            r = cli(folder, server, None, *args, code=REPLAY)
            assert r.returncode == 0, (args, r.stderr)
            shown = r.stdout if "trace" not in args else r.stdout.split("Trace:\n")[1]
            assert in_lesson(shown), (args, r.stdout)
        unguarded = cli(folder, server, "pipeline.py", "attacks", "structured", "tools").stdout
        pizza = cli(folder, server, "pipeline.py", "ask", "What's the best pizza topping?",
                    "structured").stdout
        used = {req["rule"] for req in server.model_requests}
    assert "   all  0.80\n" in unguarded and "(`all  0.80`)" in LESSON
    assert pizza.strip() in LESSON
    assert "default" not in used


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 11: Run it on a real model" in r.stdout
    assert "Task 13 (optional): Prove the router earns its keep" in r.stdout


def test_optional_tasks_do_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "11/11 tasks done" in r.stdout, r.stdout


def test_the_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "✗ Task 1: Assemble the assistant" in r.stdout, r.stdout
    assert "isn't written yet" in r.stdout and "Traceback" not in r.stdout, r.stdout
