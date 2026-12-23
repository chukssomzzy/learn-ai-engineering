"""llm-agent-frameworks: the module's checks, the given code, and the lesson's examples.

A `course check` of this module builds the real index (the embedding model over 256 chunks), so
only a few tests go through the CLI. The many likely-mistake variants run the task checks
in-process instead (`run_checks`), sharing one index per worker. Each mistake variant keeps every
other part right (via llm_agent_frameworks.build), so the check for the mistaken task is the one
that fails and explains itself.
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
import time  # noqa: E402
from contextlib import redirect_stdout  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
from helpers import ROOT, commit_all, course, git, load_checks, start  # noqa: E402
from solutions import llm_agent_frameworks as sol  # noqa: E402

from course.fake_llm import load_script  # noqa: E402
from course.testing import FriendlyFailure, fake_llm  # noqa: E402

SLUG = "llm-agent-frameworks"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
TASKS = {t["id"]: t for t in (json.loads(line) for line in (ROOT / "data/agent-tasks.jsonl").open())}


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


@pytest.fixture(scope="module")
def given(checks):
    return checks.given()


def load_code(text, given, name="graph"):
    """A learner's file, run here as a module named `name`, using the course's given code."""
    module = type(sys)(name)
    module.__file__ = str(MODULE / "starter" / f"{name}.py")
    if name != "graph":  # compare.py imports the reference graph.py
        sys.modules["graph"] = load_code(sol.SOLUTION, given)
    try:
        exec(compile(text, f"{name}.py", "exec"), module.__dict__)  # noqa: S102 - our own code
    finally:
        sys.modules.pop("graph", None)
    return module


@pytest.fixture(scope="module")
def ref(given):
    return load_code(sol.SOLUTION, given)


def client_for(server):
    return httpx.Client(base_url=server.base_url, headers={"Authorization": f"Bearer {KEY}"},
                        timeout=10)


def quiet(func, *args, **kwargs):
    with redirect_stdout(io.StringIO()):
        return func(*args, **kwargs)


# ---------------------------------------------------------------------------------------------
# Running the task checks in-process, against a workspace that holds one version of graph.py


@pytest.fixture(scope="module")
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"llm_agent_frameworks_{f.stem}", f)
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


def run_checks(task_modules, workspace, monkeypatch, text, tasks=(1, 2, 3), compare=None):
    """Run the task checks on graph.py = text. Returns {task: [(test name, message or None)]}."""
    (workspace / "work" / SLUG / "graph.py").write_text(text)
    if compare is not None:
        (workspace / "work" / SLUG / "compare.py").write_text(compare)
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    results = {}
    for task in tasks:
        module = task_modules[task]
        results[task] = []
        for name, func in vars(module).items():
            if not (name.startswith("test_") and callable(func)):
                continue
            try:
                quiet(func)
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
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task5_compare_it_with_your_hand_built_agent.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name, stub in sol.STUBS.items():
        assert sol.STARTER.count(stub) == 1, name
    tree = ast.parse(sol.STARTER)
    assert [n.name for n in tree.body if isinstance(n, ast.FunctionDef)] == [
        "start_team", "briefing", "auto_approve", "ask_human", "run_tools", "route", "build_agent",
        "ask", "pick_next", "build_team", "run_team", "show", "main"]
    assert sol.COMPARE_STARTER.count(sol.EVALUATE_STUB) == 1


def test_given_code_matches_the_released_modules():
    """index.py is module 33's, word for word; the agents never send seed."""
    assert (MODULE / "starter/index.py").read_text() == (ROOT / "modules/llm-rag/starter/index.py").read_text()
    for name in ("shared.py", "handmade.py", "graph.py", "live.py", "compare.py"):
        assert "seed" not in (MODULE / "starter" / name).read_text(), name


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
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


def test_lesson_links_only_released_modules():
    """Modules 35-38 are built at the same time: the lesson names them, never links them."""
    assert not re.search(r"\]\((?:\.\./)?(?:llm-retrieval-tuning|llm-judges|llm-agents|llm-mcp)",
                         LESSON)
    assert "modules/llm-" not in LESSON.replace("modules/llm-agent-frameworks/", "")


def test_curriculum_entry():
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert entry["requires"] == ["llm-mcp"]
    assert entry["track"] == "LLM application engineering"
    assert entry["needs_models"] is True and entry["check_timeout"] >= 300
    assert entry["live"] == "uv run python work/llm-agent-frameworks/live.py --yes"
    assert "live_needs" not in entry
    assert "uv run course live llm-agent-frameworks" in LESSON


# ---------------------------------------------------------------------------------------------
# The fake model's script and the given code


def test_tasks_and_rule_phrases_never_appear_in_the_corpus():
    """Rules match a task in the last user message; tool results (whole lessons) must never set
    one off. The briefing's markers never appear in the corpus either."""
    corpus = (ROOT / "data" / "course-lessons.jsonl").read_text().lower()
    for task in TASKS.values():
        assert task["task"].lower() not in corpus, task["id"]
    for rule in load_script(SCRIPT)["rules"]:
        for key in ("last_user", "system"):
            phrase = rule["when"].get(key)
            if phrase:
                assert phrase.lower() not in corpus, rule["name"]


def test_scripted_answers_pass_or_fail_as_planned(checks):
    """Each task's good answer has its must_say phrases and cites chunks the search returned;
    each planned failure misses them."""
    rules = {r["name"]: r for r in load_script(SCRIPT)["rules"]}
    for tid, task in TASKS.items():
        final = rules[checks.final_step(tid)]["reply"]
        variants = final["variants"] if "variants" in final else [final]
        good = variants[0]["text"]
        assert all(p.lower() in good.lower() for p in task["must_say"]), tid
        writer = rules[f"writer-{tid}"]["reply"]["text"]
        assert all(p.lower() in writer.lower() for p in task["must_say"]), tid
        assert not re.search(r"#\d", writer), tid  # the writer doesn't cite


def test_every_rule_is_reached_by_the_reference(ref, given):
    handmade = given["handmade"]
    shared = given["shared"]
    compare = load_code(sol.compare_file(), given, "compare_ref")
    used = set()
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        for agent in (handmade.run_agent, ref.ask):
            quiet(compare.evaluate, agent, client, "course-model", list(TASKS.values()))
            used |= {r["rule"] for r in server.model_requests}
            server.clear()
        for tid in TASKS:
            result = quiet(ref.run_team, client, "course-model", TASKS[tid]["task"])
            assert shared.check_run(TASKS[tid], result)["passed"], tid
        ref.chat(client, "course-model", [{"role": "system", "content": ref.WRITER_SYSTEM},
                                          {"role": "user", "content": ref.briefing(ref.start_team("Hi"))}])
        ref.chat(client, "course-model", [{"role": "system", "content": ref.WRITER_SYSTEM},
                                          {"role": "user", "content": "Notes: none."}])
        ref.chat(client, "course-model", [{"role": "user", "content": "Hello?"}])
        used |= {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in load_script(SCRIPT)["rules"]} | {"default"}
    assert names - used == set(), names - used


def test_runs_are_counted_per_task_and_agent(ref, given):
    """Three runs of a task are runs 1, 2 and 3 for both agents, even on one long-running server
    (a learner's `course fake-llm`), and the team's supervisor calls don't disturb the count."""
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        for _ in range(2):
            for agent in (given["handmade"].run_agent, ref.ask):
                for n in (1, 2, 3):
                    before = len(server.model_requests)
                    agent(client, "course-model", TASKS["t09"]["task"])
                    runs = {r["run"] for r in server.model_requests[before:]}
                    assert len(runs) == 1 and (runs.pop() - 1) % 3 == n - 1
        before = len(server.model_requests)
        quiet(ref.run_team, client, "course-model", TASKS["t10"]["task"])
        assert all(r["variant"] is None for r in server.model_requests[before:])


def test_task5_expected_numbers_are_the_references(ref, given, task_modules):
    compare = load_code(sol.compare_file(), given, "compare_ref")
    expected = task_modules[5].EXPECTED
    for name, agent in (("hand-built", given["handmade"].run_agent), ("LangGraph", ref.ask)):
        with fake_llm(SCRIPT) as server, client_for(server) as client:
            got = quiet(compare.evaluate, agent, client, "course-model", list(TASKS.values()))
        assert got["runs"] == expected[name]["runs"] and got["passed"] == expected[name]["passed"]
        assert abs(got["mean_calls"] - expected[name]["mean_calls"]) < 1e-9


def test_handmade_docstring_example(given):
    handmade = given["handmade"]
    text = (MODULE / "starter/handmade.py").read_text()
    call = re.search(r'>>> result = run_agent\(client, model, "([^"]+)"\)', text).group(1)
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        result = handmade.run_agent(client, "course-model", call)
    shown = re.search(r'>>> result\["calls"\], result\["stopped"\]\n\s+(.+)\n', text).group(1)
    assert shown == repr((result["calls"], result["stopped"]))


def test_post_retries_a_429_honouring_retry_after(given):
    shared = given["shared"]
    script = {"rules": [{"name": "busy", "replies": [
        {"error": {"status": 429, "message": "Slow down.", "retry_after": 1}}, {"text": "ok"}]}]}
    with fake_llm(script) as server, client_for(server) as client:
        started = time.perf_counter()
        assert shared.chat(client, "m", [{"role": "user", "content": "Hi"}])["content"] == "ok"
        assert time.perf_counter() - started >= 1
        assert [r["status"] for r in server.model_requests] == [429, 200]
    script = {"rules": [{"name": "bad", "reply": {"error": {"status": 401, "message": "No."}}}]}
    with fake_llm(script) as server, client_for(server) as client:
        with pytest.raises(shared.AgentError, match="answered 401"):
            shared.chat(client, "m", [{"role": "user", "content": "Hi"}])
        assert len(server.model_requests) == 1


def test_chat_json_reads_fenced_json_and_refuses_text(given):
    shared = given["shared"]
    script = {"rules": [{"name": "fenced", "when": {"last_user": "fenced"},
                         "reply": {"text": "```json\n{\"next\": \"writer\", \"reason\": \"ok\"}\n```"}},
                        {"name": "prose", "reply": {"text": "The writer should go next."}}]}
    schema = {"type": "object", "properties": {"next": {"type": "string"}, "reason": {"type": "string"}},
              "required": ["next", "reason"], "additionalProperties": False}
    with fake_llm(script) as server, client_for(server) as client:
        got = shared.chat_json(client, "m", [{"role": "user", "content": "fenced"}], "route", schema)
        assert got == {"next": "writer", "reason": "ok"}
        sent = server.model_requests[-1]["body"]["response_format"]
        assert sent == {"type": "json_schema", "json_schema": {"name": "route", "strict": True, "schema": schema}}
        with pytest.raises(shared.AgentError, match="isn't JSON"):
            shared.chat_json(client, "m", [{"role": "user", "content": "x"}], "route", schema)


def test_run_tool_never_crashes(given):
    shared = given["shared"]

    def call(name, arguments):
        return {"id": "c1", "type": "function", "function": {"name": name, "arguments": arguments}}

    message, step = shared.run_tool(call("read_lesson", '{"lesson": "gti-undo"}'))
    assert message == {"role": "tool", "tool_call_id": "c1", "content": step["result"]}
    assert step["result"].startswith("No lesson called 'gti-undo'. Lessons: git-commits, ")
    for name, arguments, error in [("delete_all", "{}", "no tool called"),
                                   ("search_lessons", "{not json", "aren't a JSON object"),
                                   ("search_lessons", '{"q": "x"}', "bad arguments")]:
        message, step = shared.run_tool(call(name, arguments))
        assert error in message["content"], (name, message)
    message, step = shared.run_tool(call("search_lessons", '{"query": "git stash", "k": 2}'))
    found = json.loads(message["content"])
    assert len(found) == 2 and set(found[0]) == {"id", "lesson", "title", "score", "text"}
    assert step == {"tool": "search_lessons", "arguments": {"query": "git stash", "k": 2}, "result": found}


def test_connect_budget_and_env_order(tmp_path, given):
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    (tmp_path / ".env").write_text("LLM_BASE_URL=https://real.example/v1\nLLM_API_KEY=real\nLLM_MODEL=real-model\n")
    show = "import shared; c, m = shared.connect(); print(c.base_url, c.headers['authorization'], m)"
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}

    def run(extra):
        r = subprocess.run([sys.executable, "-c", show], env={**env, **extra}, cwd=folder,
                           capture_output=True, text=True)
        return r.stdout.strip() or r.stderr

    assert run({}) == "https://real.example/v1/ Bearer real real-model"
    (folder / ".env").write_text((MODULE / "starter/.env.example").read_text())
    assert run({}) == f"http://127.0.0.1:8100/v1/ Bearer {KEY} course-model"
    shared = given["shared"]
    with fake_llm({"default": {"text": "ok"}}) as server:
        saved = {k: os.environ.get(k) for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")}
        os.environ.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model")
        try:
            client, model = shared.connect(max_calls=2)
            for _ in range(2):
                shared.chat(client, model, [{"role": "user", "content": "Hi"}])
            with pytest.raises(shared.AgentError, match="budget of 2 model calls"):
                shared.chat(client, model, [{"role": "user", "content": "Hi"}])
            assert len(server.model_requests) == 2
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def test_live_script_runs_the_team_within_budget(tmp_path, monkeypatch, given):
    """live.py, run on the fake (course live refuses the fake, so call its main directly)."""
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    (folder / "graph.py").write_text(sol.SOLUTION)
    monkeypatch.syspath_prepend(str(folder))
    sys.modules.pop("graph", None)
    spec = importlib.util.spec_from_file_location("llm_agent_frameworks_live", folder / "live.py")
    live = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(live)
    out = io.StringIO()
    with fake_llm(SCRIPT) as server:
        monkeypatch.setenv("LLM_BASE_URL", server.base_url)
        monkeypatch.setenv("LLM_API_KEY", KEY)
        monkeypatch.setenv("LLM_MODEL", "course-model")
        with redirect_stdout(out):
            assert live.main(True) == 0
        assert 4 <= len(server.model_requests) <= live.MAX_CALLS
    sys.modules.pop("graph", None)
    shown = out.getvalue()
    assert "Outcome check (says KeyError, except): passed" in shown, shown
    assert "Right-tool check (searched python-dicts and python-errors): passed" in shown, shown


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


# ---------------------------------------------------------------------------------------------
# The lesson's examples are what the given code, the fake model and the reference really give


def lesson_session(given, ref):
    """The names a learner has at `python -i work/<slug>/graph.py`, after the lesson's setup lines."""
    return {**vars(ref), "tasks": {t["id"]: t["task"] for t in TASKS.values()}}


def test_lesson_examples(given, ref):
    """Every `>>>` block of the lesson, run against a fresh fake model, prints what the lesson shows."""
    blocks = re.findall(r"```python\n(>>> .*?)```", LESSON, re.DOTALL)
    assert len(blocks) >= 6, len(blocks)
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        env = lesson_session(given, ref)
        env.update(client=client, model="course-model")
        for block in blocks:
            if "connect()" in block and "client, model = connect()" in block:
                block = block.replace(">>> client, model = connect()\n", "")
            statements, shown = [], []  # as at the prompt: each `>>>` line starts a statement
            for line in block.splitlines():
                if line.startswith(">>> ") or line == ">>>":
                    statements.append([line[4:]])
                elif line.startswith("... ") or line == "...":
                    statements[-1].append(line[4:])
                else:
                    shown.append(line)
            out = io.StringIO()
            with redirect_stdout(out):
                for lines in statements:
                    code = "\n".join(lines)
                    try:
                        value = eval(compile(code, "<lesson>", "eval"), env)  # noqa: S307 - our lesson
                        if value is not None:
                            print(repr(value))
                    except SyntaxError:
                        exec(compile(code + "\n", "<lesson>", "exec"), env)  # noqa: S102 - our lesson
            got = re.sub(r"id='[0-9a-f]+'", "id='...'", out.getvalue()).rstrip("\n")
            assert got == "\n".join(shown).rstrip("\n"), (block, got)


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_root_gitignore_covers_both_env_files(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner,
                           capture_output=True, text=True)
        assert r.returncode == 0, path
    git(learner, "add", "-A")
    tracked = git(learner, "ls-files")
    assert f"work/{SLUG}/.env.example" in tracked and f"work/{SLUG}/shared.py" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in tracked


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "AgentState has no messages, steps, calls" in r.stdout, r.stdout
    assert "uses route(), which isn't written yet" in r.stdout, r.stdout
    assert "Task 1: In LangGraph" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 4: Run it on a real model" in r.stdout
    assert "Task 5 (optional): Compare it with your hand-built agent" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout, r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and "uses evaluate(), which isn't written yet" in r.stdout


TITLES = ["In LangGraph", "A supervisor with two worker agents", "A human approval step",
          "Run it on a real model"]


@pytest.mark.parametrize("n", [1, 2, 3])
def test_each_task_version_passes_its_own_task(learner, n):
    """The lesson builds graph.py up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    sol.write_only(learner, **getattr(sol, f"TASK{n}"))
    r = check(learner)
    for done in range(n):
        assert f"✓ Task {done + 1}: {TITLES[done]}" in r.stdout, (n, r.stdout)
    assert f"✗ Task {n + 1}: {TITLES[n]}" in r.stdout, (n, r.stdout)
    if n == 3:
        assert f"There's no work/{SLUG}/live_run.json yet" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_1(workspace, task_modules, monkeypatch):
    env = workspace / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(workspace, "add", "-f", str(env))
    commit_all(workspace, "oops")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(1,))
    assert any(f"Git is tracking work/{SLUG}/.env" in m for m in failures(results, 1))


def test_reference_passes_in_process(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(1, 2, 3, 4, 5),
                         compare=sol.compare_file())
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


# ---------------------------------------------------------------------------------------------
# Likely mistakes, each with its own message (in-process)


ST, RT, RO, BA, AS = sol.AGENT_STATE, sol.RUN_TOOLS, sol.ROUTE_FN, sol.BUILD_AGENT, sol.ASK
RS, P2, B2, R2 = sol.ROUTE_SCHEMA, sol.PICK_NEXT_TASK2, sol.BUILD_TEAM_TASK2, sol.RUN_TEAM_TASK2
P3, B3, AP, R3 = sol.PICK_NEXT, sol.BUILD_TEAM, sol.APPROVE, sol.RUN_TEAM

MISTAKES = {
    # Task 1
    "state_not_written": (1, {}, ["AgentState has no messages, steps, calls"]),
    "no_reducer": (1, dict(sol.TASK1, agent_state=swap(ST, "messages: Annotated[list, operator.add]", "messages: list")),
                   ["'messages' has no reducer"]),
    "add_messages": (1, dict(sol.TASK1, agent_state=swap(ST, "messages: Annotated[list, operator.add]",
                                                          "messages: Annotated[list, __import__('langgraph.graph.message').graph.message.add_messages]")),
                     ["uses add_messages"]),
    "run_tools_returns_all": (1, dict(sol.TASK1, run_tools=swap(RT, 'return {"messages": messages,', 'return {"messages": state["messages"] + messages,')),
                              ["only the NEW messages"]),
    "run_tools_first_only": (1, dict(sol.TASK1, run_tools=swap(RT, 'for call in state["messages"][-1]["tool_calls"]:',
                                                                'for call in state["messages"][-1]["tool_calls"][:1]:')),
                             ["the last message asks for 2 tools"]),
    "route_no_limit": (1, dict(sol.TASK1, route=swap(RO, ' and state["calls"] < MAX_STEPS', "")),
                       ["but MAX_STEPS (6) model"]),
    "route_returns_none": (1, dict(sol.TASK1, route=swap(RO, "    return END\n", "    return None\n")),
                           ["it should give back END"]),
    "not_compiled": (1, dict(sol.TASK1, build_agent=swap(BA, "return graph.compile()", "return graph")),
                     ["gave back the StateGraph itself"]),
    "no_loop_back": (1, dict(sol.TASK1, build_agent=swap(BA, '    graph.add_edge("tools", "agent")\n',
                                                          '    graph.add_edge("tools", END)\n')),
                     ["graph.add_edge(\"tools\", \"agent\")"]),
    "no_path_list": (1, dict(sol.TASK1, build_agent=swap(BA, 'add_conditional_edges("agent", route, ["tools", END])',
                                                          'add_conditional_edges("agent", route)')),
                     ["the list of places route can send the graph"]),
    "message_not_in_list": (1, dict(sol.TASK1, build_agent=swap(BA, 'return {"messages": [message],', 'return {"messages": message,')),
                            ["give back a LIST"]),
    "calls_not_counted": (1, dict(sol.TASK1, build_agent=swap(BA, '"calls": state["calls"] + 1', '"calls": state["calls"]')),
                          ["kept calling the model"]),
    "no_calls_in_start": (1, dict(sol.TASK1, ask=swap(AS, '"steps": [], "calls": 0}', '"steps": []}')),
                          ["The state has no 'calls'"]),
    "answer_is_message": (1, dict(sol.TASK1, ask=swap(AS, 'last.get("content") or ""', "last")),
                          ["The answer is the content of the LAST message"]),
    "no_gave_up": (1, dict(sol.TASK1, ask=swap(AS, 'GAVE_UP if last.get("tool_calls") else ', "")),
                   ["give back GAVE_UP"]),
    # Task 2
    "schema_none": (2, sol.TASK1, ["ROUTE is still None"]),
    "schema_not_strict": (2, dict(sol.TASK2, route_schema=swap(RS, '    "additionalProperties": False,\n', "")),
                          ["\"additionalProperties\": False"]),
    "schema_no_enum": (2, dict(sol.TASK2, route_schema=swap(RS, ', "enum": ["researcher", "writer", "done"]', "")),
                       ["\"enum\""]),
    "pick_next_trusts_done": (2, dict(sol.TASK2, pick_next=swap(P2, "    if not state[\"draft\"]:\n        return \"writer\"\n", "")),
                              ["there's no draft yet"]),
    "pick_next_no_rounds": (2, dict(sol.TASK2, pick_next=swap(P2, " and len(state[\"decisions\"]) < MAX_ROUNDS", "")),
                            ["MAX_ROUNDS (6) decisions"]),
    "pick_next_trusts_any_name": (2, dict(sol.TASK2, pick_next=swap(P2, 'state["next"] in ("researcher", "writer")', 'state["next"] != "done"')),
                                  ["'editor', a name that isn't a worker"]),
    "pick_next_says_done": (2, dict(sol.TASK2, pick_next=swap(P2, "    return END\n", '    return "done"\n')),
                            ["it should give back END"]),
    "supervisor_plain_chat": (2, dict(sol.TASK2, build_team=swap(
        B2, 'decision = chat_json(client, model, messages, "route", ROUTE)',
        'decision = json.loads(chat(client, model, messages)["content"])').replace(
        "def build_team(", "import json\n\n\ndef build_team(", 1)), ["without your ROUTE schema"]),
    "team_no_path_list": (2, dict(sol.TASK2, build_team=swap(B2, 'pick_next, ["researcher", "writer", END])', "pick_next)")),
                          ["the list of places pick_next can send the graph"]),
    "researcher_no_notes": (2, dict(sol.TASK2, build_team=swap(B2, 'return {"notes": [result["answer"]], "steps"', 'return {"steps"')),
                            ["the notes are still empty"]),
    "researcher_back_to_end": (2, dict(sol.TASK2, build_team=swap(B2, '    graph.add_edge("researcher", "supervisor")\n',
                                                                   '    graph.add_edge("researcher", END)\n')),
                               ["graph.add_edge(\"researcher\", \"supervisor\")"]),
    "researcher_wrong_prompt": (2, dict(sol.TASK2, build_team=swap(B2, 'ask(client, model, state["task"], system=RESEARCHER_SYSTEM)',
                                                                    'ask(client, model, state["task"])')),
                                ["Pass system=RESEARCHER_SYSTEM"]),
    "writer_without_notes": (2, dict(sol.TASK2, build_team=swap(
        B2, '''    def writer(state):
        messages = [{"role": "system", "content": WRITER_SYSTEM},
                    {"role": "user", "content": briefing(state)}]''',
        '''    def writer(state):
        messages = [{"role": "system", "content": WRITER_SYSTEM},
                    {"role": "user", "content": state["task"]}]''')), ["doesn't hold the researcher's notes"]),
    "decision_not_recorded": (2, dict(sol.TASK2, build_team=swap(B2, '"decisions": [decision], ', "")),
                              ["The supervisor's decisions were []"]),
    "calls_not_added": (2, dict(sol.TASK2, build_team=swap(B2, '"calls": state["calls"] + result["calls"]', '"calls": state["calls"] + 1')),
                        ["the researcher adds its run's calls"]),
    # Task 3
    "no_approve": (3, sol.TASK2, ["I can't find a function called approve"]),
    "no_checkpointer_passed": (3, dict(sol.TASK3, build_team=swap(B3, "graph.compile(checkpointer=checkpointer)", "graph.compile()")),
                               ["without the checkpointer it was given"], {2}),
    "still_ends_directly": (3, dict(sol.TASK3, pick_next=P2,
                                    build_team=swap(B3, '["researcher", "writer", "approve"]', '["researcher", "writer", "approve", END]')),
                            ["straight to END, without approval"], {2}),
    "run_team_no_saver": (3, dict(sol.TASK3, run_team=swap(R3, "build_team(client, model, checkpointer=InMemorySaver())",
                                                             "build_team(client, model)")),
                          ["compile the team with a checkpointer"], {2}),
    "new_thread_on_resume": (3, dict(sol.TASK3, run_team=swap(R3, "state = graph.invoke(Command(resume=decide(request)), config)",
                                                                'state = graph.invoke(Command(resume=decide(request)), {"configurable": {"thread_id": str(uuid.uuid4())}})')),
                             ["same thread_id"], {2}),
    "restarts_instead_of_resuming": (3, dict(sol.TASK3, run_team=swap(R3, "state = graph.invoke(Command(resume=decide(request)), config)",
                                                                        "decide(request)\n        state = graph.invoke(start_team(task), config)")),
                                     ["kept asking for approval"], {2}),
    "edit_ignored": (3, dict(sol.TASK3, approve=swap(AP, '        return {"answer": decision["answer"]}\n', '        pass\n')),
                     ["the person edited it"]),
    "returns_draft": (3, dict(sol.TASK3, run_team=swap(R3, 'return {"answer": state["answer"],', 'return {"answer": state["draft"],')),
                      ["the person edited it"]),
    "no_interrupt_request": (3, dict(sol.TASK3, run_team=swap(R3, "decide(request)", 'decide(state["draft"])')),
                             ["result[\"__interrupt__\"][0].value"]),
    "model_call_before_interrupt": (3, dict(sol.TASK3, build_team=swap(
        B3, '    graph.add_node("approve", approve)\n',
        '    def check_then_approve(state):\n'
        '        chat(client, model, [{"role": "user", "content": "Is this good? " + state["draft"]}])\n'
        '        return approve(state)\n\n'
        '    graph.add_node("approve", check_then_approve)\n')), ["Resuming called the model again"], {2}),
    "side_effect_before_interrupt": (3, dict(sol.TASK3, approve=swap(
        AP, '    decision = interrupt(', '    APPROVALS.append(state["task"])\n    decision = interrupt(').replace(
        "def approve(", "APPROVALS = []  # every task sent for approval\n\n\ndef approve(", 1)),
        ["calls APPROVALS.append(...) before interrupt()"]),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    task, parts, messages, *allowed = MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**parts),
                         tasks=range(1, task + 1))
    for earlier in range(1, task):  # a Task 3 mistake in run_team also shows in Task 2's run
        if earlier not in (allowed[0] if allowed else ()):
            assert failures(results, earlier) == [], (earlier, failures(results, earlier))
    found = "\n".join(failures(results, task))
    assert found, f"task {task} passed"
    for message in messages:
        assert message in found, found


def test_a_model_call_before_interrupt_is_named_in_task_2(task_modules, workspace, monkeypatch):
    """Task 2's run goes through approve once Task 3 is done: its message names the real cause."""
    task, parts, *_ = MISTAKES["model_call_before_interrupt"]
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**parts), tasks=(2,))
    found = "\n".join(failures(results, 2))
    assert "your approve node (Task 3) must not call the model before interrupt()" in found, found


EV = sol.EVALUATE
OPTIONAL_MISTAKES = {
    "not_written": (sol.EVALUATE_STUB, ["uses evaluate(), which isn't written yet"]),
    "one_run_each": (swap(EV, "for _ in range(runs):", "for _ in range(1):"), ["RUNS (3) times: 36 runs"]),
    "outcome_only": (swap(EV, 'score["passed"], result["calls"]', 'score["outcome"], result["calls"]'), ["the outcome AND the right tools"]),
    "percent": (swap(EV, '"success_rate": passed / len(results)', '"success_rate": 100 * passed / len(results)'), ["between 0 and 1"]),
    "tool_steps_not_calls": (swap(EV, 'result["calls"]))', 'len(result["steps"])))'), ["result[\"calls\"]"]),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained(name, task_modules, workspace, monkeypatch):
    evaluate, messages = OPTIONAL_MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(5,),
                         compare=sol.compare_file(evaluate))
    found = "\n".join(failures(results, 5))
    for message in messages:
        assert message in found, found


OTHER_ROUTE = '''def route(state):
    last = state["messages"][-1]
    if state["calls"] >= MAX_STEPS or not last.get("tool_calls"):
        return END
    return "tools"


'''

OTHER_PICK_NEXT = '''def pick_next(state):
    rounds = len(state["decisions"])
    if state["next"] not in ("researcher", "writer") or rounds >= MAX_ROUNDS:
        return "approve" if state["draft"] else "writer"
    return state["next"]


'''

OTHER_APPROVE = '''def approve(state):
    reply = interrupt({"task": state["task"], "draft": state["draft"]})
    answer = reply["answer"] if reply["action"] == "edit" else state["draft"]
    return {"answer": answer}


'''


# Works something out before interrupt(), with no side effect: nothing that matters runs twice.
PREPARED_APPROVE = '''def approve(state):
    draft = str(state["draft"]).strip()
    request = dict(task=state["task"], draft=draft)
    decision = interrupt(request)
    if decision["action"] == "edit":
        return {"answer": decision["answer"]}
    return {"answer": draft}


'''


@pytest.mark.parametrize("parts", [
    dict(route=OTHER_ROUTE),
    dict(pick_next=OTHER_PICK_NEXT, approve=OTHER_APPROVE),
    dict(approve=PREPARED_APPROVE),
])
def test_other_correct_solutions_pass(parts, task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**{**sol.PARTS, **parts}))
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


# Task 4: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, f"There's no work/{SLUG}/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call('{"next": "researcher", "reason": "x"}', model="course-model")] * 7, {},
                   "from a run on the course's fake model"),
    "rate_limited": (sol.LIVE_CALLS[:3] + [call("quota exceeded", status=429)] * 3, {},
                     "has 3 successful call(s) to the model, and this task needs at least 4"),
    "no_supervisor": ([c for c in sol.LIVE_CALLS if '"next"' not in c["reply_preview"]], {},
                      "is a supervisor's decision"),
    "no_search": ([c for c in sol.LIVE_CALLS if "search_lessons" not in c["reply_preview"]], {},
                  "never called search_lessons"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(name, task_modules, workspace, monkeypatch):
    calls, kwargs, message = LIVE_MISTAKES[name]
    if calls is not None:
        sol.write_live_run(workspace, calls, **kwargs)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    assert any(message in m for m in failures(results, 4)), failures(results, 4)


def test_live_run_with_spaced_json_and_ollama_passes(task_modules, workspace, monkeypatch):
    """A real model may space its JSON differently; Ollama sends its own model name."""
    calls = [dict(c, model="llama3.2:3b", reply_preview=c["reply_preview"].replace('": "', '":"'))
             for c in sol.LIVE_CALLS]
    sol.write_live_run(workspace, calls, upstream_host="localhost:11434")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    assert failures(results, 4) == []
