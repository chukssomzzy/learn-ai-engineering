"""llm-mcp: the module's checks, the given code, and the lesson's examples.

A `course check` of this module builds the real search index (most of a minute), so only a few
tests go through the CLI. The likely-mistake variants run the task checks in-process instead
(`run_checks`), sharing one index per worker. Each variant starts from the files as its task
leaves them (sol.TASKS), so the check for the mistaken task is the one that fails.
"""

import asyncio
import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

import httpx
import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_mcp as sol

from course.fake_llm import load_script
from course.testing import FriendlyFailure, fake_llm

SLUG = "llm-mcp"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"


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
def index(checks):
    return checks.index()


def load_file(folder, name):
    """A module file (server.py or agent.py) from folder, imported here under a fresh name."""
    spec = importlib.util.spec_from_file_location(f"llm_mcp_{name}_{id(folder)}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def folder(tmp_path, checks, index):
    """work/llm-mcp/ with the starter, plus data/ two levels up, as in a learner's repo."""
    work = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", work)
    (tmp_path / "data").mkdir()
    for f in (ROOT / "data").glob("*.jsonl"):
        shutil.copy(f, tmp_path / "data")
    checks.given()  # `from index import ...` gets the course's copy, with the course's corpus
    return work


def reference_server(folder, index, text=None):
    (folder / "server.py").write_text(text or sol.SERVER)
    server = load_file(folder, "server")
    server._index = index
    return server


def reference_agent(folder, text=None):
    (folder / "agent.py").write_text(text or sol.AGENT)
    return load_file(folder, "agent")


async def with_session(server, work):
    from mcp import Client
    async with Client(getattr(server, "mcp", server)) as client:
        return await work(client.session)


# ---------------------------------------------------------------------------------------------
# Running the task checks in-process, against a workspace that holds one version of the files


@pytest.fixture(scope="module")
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"llm_mcp_{f.stem}", f)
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
    """A learner's repo, as far as the checks look: work/llm-mcp/ with the starter, and data/."""
    shutil.copytree(MODULE / "starter", tmp_path / "work" / SLUG)
    (tmp_path / "data").mkdir()
    for f in (ROOT / "data").glob("*.jsonl"):
        shutil.copy(f, tmp_path / "data")
    git(tmp_path, "init", "-q", "-b", "main")
    commit_all(tmp_path, "start")
    return tmp_path


def run_checks(task_modules, workspace, monkeypatch, server, agent, tasks=(1, 2, 3, 4, 5)):
    """Run the task checks on these two files. Returns {task: [(test name, message or None)]}."""
    (workspace / "work" / SLUG / "server.py").write_text(server)
    (workspace / "work" / SLUG / "agent.py").write_text(agent)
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
                func()
                results[task].append((name, None))
            except FriendlyFailure as failure:
                results[task].append((name, failure.friendly))
    return results


def failures(results, task):
    return [message for _, message in results[task] if message is not None]


def version(task, server=None, agent=None):
    """The two files as `task` leaves them (5: everything), with some parts replaced. A part set
    to None goes back to the starter's stub."""
    base_server, base_agent = (sol.SERVER_PARTS, sol.AGENT_PARTS) if task == 5 else sol.TASKS[task]
    s = {k: v for k, v in {**base_server, **(server or {})}.items() if v is not None}
    a = {k: v for k, v in {**base_agent, **(agent or {})}.items() if v is not None}
    return sol.build_server(**s), sol.build_agent(**a)


# ---------------------------------------------------------------------------------------------
# Structure


TITLES = ["Expose the course search as an MCP server", "Call it from your agent",
          "Add a resource and a prompt", "Run it on a real model", "Ask before a risky tool runs"]


def test_task_titles_match_the_lesson():
    headings = re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE)
    assert headings == [(str(n), title) for n, title in enumerate(TITLES, 1)]
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task5_ask_before_a_risky_tool_runs.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starters_have_every_stub():
    for name, stub in sol.SERVER_STUBS.items():
        assert sol.SERVER_STARTER.count(stub) == 1, name
    for name, stub in sol.AGENT_STUBS.items():
        assert sol.AGENT_STARTER.count(stub) == 1, name
    tree = ast.parse(sol.AGENT_STARTER)
    defined = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    # The given helpers come first, then the functions the learner writes, then main().
    assert defined == ["connect", "wait_seconds", "chat", "run_agent", "first_error", "show",
                       "server_params", "to_openai_tool", "list_openai_tools", "call_tool",
                       "answer_all", "run", "main"]
    for line in ("async def call_tool(session, name, arguments):",
                 "async def answer_all(session, client, model, tasks):",
                 "async def run(client, model, tasks):"):
        assert line in sol.AGENT_STARTER
    # The starter never imports module 37's code, and never sends a seed.
    for text in (sol.AGENT_STARTER, (MODULE / "starter/live.py").read_text()):
        assert "llm_agents" not in text and "llm-agents" not in text and '"seed"' not in text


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


def test_check_and_hint_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name
    for f in (MODULE / "tests").glob("test_task*.py"):
        for anchor in re.findall(r'"lesson\.md#([\w-]+)"', f.read_text()):
            assert anchor in known, (f.name, anchor)


def test_lesson_links_only_released_modules():
    """Modules 35 and later are built at the same time: the lesson names them, never links them,
    and never by number."""
    assert not re.search(r"\]\((?:\.\./)?(?:llm-|modules/)", LESSON)
    assert not re.search(r"\b(?:module|Module) \d+", LESSON)
    for title in ("*Agents from scratch*", "*Safety, security and guardrails*", "*Tool calling*"):
        assert title in LESSON


def test_curriculum_entry():
    import tomllib
    modules = tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
    entry = next(m for m in modules if m["slug"] == SLUG)
    assert entry["title"] == "MCP: servers and clients"
    assert entry["requires"] == ["llm-agents"]
    assert entry["track"] == "LLM application engineering"
    assert entry["needs_models"] is True and entry["check_timeout"] >= 300
    assert entry["live"] == "uv run python work/llm-mcp/live.py"
    assert "uv run course live llm-mcp" in LESSON


def test_lesson_has_the_track_wide_wording():
    flat = re.sub(r"\s+", " ", LESSON)
    for phrase in ("curl -fsSL https://ollama.com/install.sh | sh", "ollama serve",
                   "ollama pull llama3.2:3b", "--port 8101",
                   "https://generativelanguage.googleapis.com/v1beta/openai/",
                   "even if you never pushed", "billing turned on, with no credit",
                   "ignore it, this model is public", "Connection refused"):
        assert phrase in flat, phrase
    assert re.search(r"^\| `AgentError: the model API answered 502: \.\.\. couldn't reach "
                     r"localhost:11434", LESSON, re.MULTILINE)
    # Every task ends with an add, commit and push block (Task 4 commits only the record).
    sections = re.split(r"^### Task \d+: .+$", LESSON, flags=re.MULTILINE)[1:]
    for n, section in enumerate(sections, 1):
        assert "git commit -m" in section and "git push" in section, n
    assert "git add work/llm-mcp/live_run.json" in sections[3]
    # The start of the project says the last required task needs a key or Ollama.
    project = LESSON.split("## Your project", 1)[1].split("### Task 1", 1)[0]
    assert "needs a real model" in project and "Ollama" in project


# ---------------------------------------------------------------------------------------------
# The given code and the fake model's script


def test_given_index_is_the_rag_modules():
    assert (MODULE / "starter/index.py").read_text() == (ROOT / "modules/llm-rag/starter/index.py").read_text()


def test_tool_contract(folder, index):
    """search_lessons and read_lesson follow the agent modules' shared contract."""
    server = reference_server(folder, index)

    async def work(session):
        return (await session.call_tool("search_lessons", {"query": "How do I undo my last commit?"}),
                await session.call_tool("read_lesson", {"lesson": "gti-undo"}))

    found, missing = asyncio.run(with_session(server, work))
    results = found.structured_content["result"]
    assert [set(r) for r in results] == [{"id", "lesson", "title", "score", "text"}] * 3
    assert missing.structured_content["result"] == (
        "No lesson called 'gti-undo'. Lessons: git-commits, git-branches, git-undo, git-conflicts, "
        "python-functions, python-dicts, python-errors, python-testing.")


def test_check_constants_are_the_script_replies(checks):
    replies = {rule["name"]: rule["reply"].get("text") for rule in load_script(SCRIPT)["rules"]}
    assert replies["reset-answer"] == checks.RESET_ANSWER
    assert replies["heading-answer"] == checks.HEADING_ANSWER
    assert replies["plan-answer"] == checks.PLAN_ANSWER
    assert replies["attached-answer"] == checks.ATTACHED_ANSWER
    assert replies["note-saved"] == checks.NOTE_SAVED
    assert replies["note-declined"] == checks.NOTE_DECLINED
    assert replies["no-tools"] == checks.NO_TOOLS
    tasks = {json.loads(line)["id"]: json.loads(line) for line in
             (ROOT / "data/agent-tasks.jsonl").read_text().splitlines() if line.strip()}
    assert tasks["t01"]["task"] == checks.RESET
    assert tasks["t09"]["task"] == checks.TASKS
    for text in (checks.RESET_ANSWER,):
        assert all(word.lower() in text.lower() for word in tasks["t01"]["must_say"])
    for title in ("Resolve your first conflict", "Keep both changes", "A conflict across two files",
                  "Combine two edits into one line"):
        assert title in replies["tasks-answer"]


def test_grounding_phrases(checks, index):
    """A grounded rule answers only when its phrase reached the model through a tool, so the
    phrase is in the chunk (or lesson) the tool gives back, and the tasks are never in the corpus."""
    corpus = (ROOT / "data" / "course-lessons.jsonl").read_text().lower()
    chunks = index["chunks"]
    for rule in load_script(SCRIPT)["rules"]:
        when = rule.get("when", {})
        if "last_user" in when:
            assert when["last_user"].lower() not in corpus, rule["name"]
    assert [c["id"] for c in chunks if "flight recorder" in c["text"]] == ["git-undo#1"]
    assert "git-undo#1" in checks.reference(checks.RESET_QUERY, 3)
    assert "git-conflicts#0" in checks.reference("merge conflicts", 3)
    assert "common ancestor" in checks.chunk("git-conflicts#0")["text"]
    assert checks.lessons()["git-undo"]["text"].startswith("# Undo anything: reflog and cherry-pick")


def test_every_rule_is_reached_by_the_reference(folder, index, checks):
    """The reference agent, over the reference server, reaches every rule of the script."""
    from mcp.server.mcpserver import MCPServer
    server = reference_server(folder, index)
    agent = reference_agent(folder)
    task3 = reference_server(folder, index, sol.build_server(**sol.SERVER_TASK3))  # no save_note
    empty = MCPServer("empty")  # tools that find nothing: the not-found rules

    @empty.tool()
    def search_lessons(query: str, k: int = 3) -> list[dict]:
        """Finds nothing."""
        return []

    @empty.tool()
    def read_lesson(lesson: str) -> str:
        """Reads nothing."""
        return "Nothing here."

    @empty.resource("lessons://list")
    def listed() -> str:
        return ""

    @empty.resource("lesson://{slug}")
    def one(slug: str) -> str:
        return "Nothing here."

    @empty.prompt()
    def study_plan(topic: str) -> str:
        return f"Make a study plan for {topic}."

    @empty.tool()
    def save_note(title: str, text: str) -> str:
        """Saves nothing."""
        return "Not saved."

    answers = iter(["y", "n", "y"])
    questions = [checks.RESET, checks.TASKS, checks.HEADING, checks.PLAN, checks.ATTACHED, checks.NOTE,
                 "Hello?"]
    with fake_llm(SCRIPT) as llm, pytest.MonkeyPatch.context() as mp:
        mp.setattr("builtins.input", lambda prompt="": next(answers, "y"))  # the empty server has no hints

        async def go():
            async with httpx.AsyncClient(base_url=llm.base_url, headers={"Authorization": f"Bearer {KEY}"},
                                         timeout=30) as client:
                for target, tasks in ((server, questions), (server, questions[5:6]),
                                      (task3, questions[5:6]), (empty, questions[:6])):
                    await with_session(target, lambda s, t=tasks: agent.answer_all(s, client, "course-model", t))
                await agent.chat(client, "course-model", [{"role": "user", "content": "Hi"}], [])
        asyncio.run(go())
        used = {r["rule"] for r in llm.model_requests}
    names = {rule["name"] for rule in load_script(SCRIPT)["rules"]} | {"default"}
    assert names - used == set(), names - used


def test_chat_retries_a_429_honouring_retry_after(folder):
    agent = reference_agent(folder)
    script = {"rules": [{"name": "busy", "replies": [
        {"error": {"status": 429, "message": "Slow down.", "retry_after": 1}}, {"text": "ok"}]}]}

    async def ask(llm, tries=4):
        async with httpx.AsyncClient(base_url=llm.base_url, headers={"Authorization": f"Bearer {KEY}"}) as c:
            return await agent.chat(c, "m", [{"role": "user", "content": "Hi"}], [], tries=tries)

    import time
    with fake_llm(script) as llm:
        started = time.perf_counter()
        assert asyncio.run(ask(llm))["content"] == "ok"
        assert time.perf_counter() - started >= 1
        assert [r["status"] for r in llm.model_requests] == [429, 200]
        assert "seed" not in llm.model_requests[0]["body"]
    script = {"rules": [{"name": "always-busy", "reply": {
        "error": {"status": 429, "message": "Slow down.", "retry_after": 0}}}]}
    with fake_llm(script) as llm:
        with pytest.raises(agent.AgentError, match="answered 429"):
            asyncio.run(ask(llm))
        assert len(llm.model_requests) == 4
    with fake_llm({"rules": [{"name": "bad", "reply": {"error": {"status": 401, "message": "No."}}}]}) as llm:
        with pytest.raises(agent.AgentError, match="answered 401"):
            asyncio.run(ask(llm))
        assert len(llm.model_requests) == 1


def test_wait_seconds(folder):
    wait = reference_agent(folder).wait_seconds
    assert wait(httpx.Response(429, headers={"retry-after": "5"}), 0) == 5
    assert wait(httpx.Response(429, headers={"retry-after": "600"}), 0) == 60
    for attempt in (0, 1, 2):
        assert 2 ** attempt <= wait(httpx.Response(429), attempt) < 2 ** attempt + 1


def test_connect_reads_the_module_env_then_the_root_one(tmp_path):
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    (folder / "agent.py").write_text(sol.AGENT)
    (tmp_path / ".env").write_text("LLM_BASE_URL=https://real.example/v1\nLLM_API_KEY=real\nLLM_MODEL=real-model\n")
    show = "import agent; c, m = agent.connect(); print(c.base_url, c.headers['authorization'], m)"
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}

    def run(extra):
        r = subprocess.run([sys.executable, "-c", show], env={**env, **extra}, cwd=folder,
                           capture_output=True, text=True)
        return r.stdout.strip() or r.stderr

    assert run({}) == "https://real.example/v1/ Bearer real real-model"
    (folder / ".env").write_text((MODULE / "starter/.env.example").read_text())
    assert run({}) == f"http://127.0.0.1:8100/v1/ Bearer {KEY} course-model"


def test_server_params_pass_on_only_what_the_server_needs(folder, monkeypatch):
    agent = reference_agent(folder)
    monkeypatch.setenv("HF_HOME", "/tmp/somewhere")
    monkeypatch.setenv("LLM_API_KEY", "secret")
    monkeypatch.delenv("COURSE_TORCH_THREADS", raising=False)
    params = agent.server_params()
    assert params.env["HF_HOME"] == "/tmp/somewhere"
    assert "LLM_API_KEY" not in params.env and "COURSE_TORCH_THREADS" not in params.env
    from mcp.client.stdio import get_default_environment
    assert "LLM_API_KEY" not in get_default_environment()  # the lesson's claim


# ---------------------------------------------------------------------------------------------
# The lesson's examples are what the given code, the fake model and the reference really give


def test_lesson_code_is_the_reference_code():
    for part in (sol.TOOLS_TASK1.split("@mcp.tool()\ndef read_lesson")[1], sol.TO_OPENAI_TOOL.strip(),
                 sol.RESOURCES.split("\n\n\n")[0], sol.RESOURCES.split("\n\n\n")[2].strip()):
        assert part.strip() in LESSON.replace('\\n".join', '\\n".join'), part[:60]
    head = sol.TOOLS_TASK1.split('    results = []')[0]
    assert "\n".join("   " + line if line else line for line in head.strip().splitlines()) in LESSON
    note = sol.SAVE_NOTE.split("    name = ")[0]
    assert "\n".join("   " + line if line else line for line in note.strip().splitlines()) in LESSON
    flat = re.sub(r"\s+", " ", LESSON)
    for line in ('name = "".join(c for c in title.lower() if c.isalnum() or c == "-") or "note"',
                 'return f"Saved {path.name} in work/llm-mcp/notes/."',
                 'answer = input(f"Run {name}({json.dumps(arguments)})? [y/N] ")',
                 'return f"The user said no, so {name} didn\'t run."',
                 'system = f"{SYSTEM}\\n\\nThe lessons, as slug: title:\\n{lessons}"',
                 'topic = task.removeprefix("/plan ").strip()',
                 'task = await prompt_text(session, "study_plan", {"topic": topic})',
                 'slug, _, question = task.removeprefix("@").partition(" ")',
                 'text = await lesson_resource(session, slug)',
                 'task = f"{question}\\n\\nThe lesson {slug}:\\n{text}"',
                 'result = await session.read_resource(f"lesson://{slug}")',
                 "async with stdio_client(server_params()) as (read, write), ClientSession(read, write) as session:"):
        assert line in flat, line
    for line in sol.CALL_TOOL_TASK2.splitlines()[1:6]:
        assert "\n   " + line[4:] + "\n" in LESSON, line  # the body alone, in a numbered step


def test_lesson_server_examples(folder, index):
    server = reference_server(folder, index, sol.build_server(**sol.SERVER_TASK1))
    agent = reference_agent(folder)

    async def work(session):
        listed = await session.list_tools()
        found = await session.call_tool("search_lessons", {"query": "How do I undo my last commit?", "k": 2})
        broken = await session.call_tool("read_lesson", {})
        tools = await agent.list_openai_tools(session)
        return listed, found, broken, tools

    listed, found, broken, tools = asyncio.run(with_session(server, work))
    names = [tool.name for tool in listed.tools]
    assert f">>> [tool.name for tool in listed.tools]\n{names!r}\n" in LESSON
    assert f">>> listed.tools[1].description\n{listed.tools[1].description!r}\n" in LESSON
    shown = listed.tools[1].input_schema["properties"]["lesson"]["description"]
    assert f'>>> listed.tools[1].input_schema["properties"]["lesson"]["description"]\n{shown!r}\n' in LESSON
    assert f">>> result.is_error\n{found.is_error}\n" in LESSON
    pairs = [(c["id"], round(c["score"], 2)) for c in found.structured_content["result"]]
    assert f'>>> [(c["id"], round(c["score"], 2)) for c in result.structured_content["result"]]\n{pairs!r}\n' in LESSON
    assert f">>> len(result.content)\n{len(found.content)}\n" in LESSON
    assert broken.is_error and "Field required" in broken.content[0].text
    assert f'>>> [tool["function"]["name"] for tool in tools]\n{[t["function"]["name"] for t in tools]!r}\n' in LESSON
    # Every asyncio example starts with its own imports.
    for block in re.findall(r"```python\n(>>> .*?)```", LESSON, re.DOTALL):
        assert block.startswith(">>> from mcp import Client\n>>> from server import mcp\n"), block[:80]


def test_lesson_numbers():
    from course.embeddings import load_corpus
    assert "cuts them into 256 chunks" in LESSON
    assert len(load_corpus()) == 8 and "the eight lessons" in LESSON
    tasks = [json.loads(line) for line in (ROOT / "data/agent-tasks.jsonl").read_text().splitlines() if line.strip()]
    assert any(t["id"] == "t09" and "read_lesson" in t["tools"]
               for t in tasks)


def test_lesson_json_rpc_example_is_what_the_sdk_sends():
    from mcp.types import CallToolRequest, CallToolRequestParams, JSONRPCRequest
    line = re.search(r'^(\{"jsonrpc":"2\.0","id":3,"method":"tools/call".*\})$', LESSON, re.MULTILINE).group(1)
    request = CallToolRequest(params=CallToolRequestParams(
        name="search_lessons", arguments={"query": "How do I undo my last commit?", "k": 1}))
    wire = JSONRPCRequest(jsonrpc="2.0", id=3, **request.model_dump(by_alias=True, exclude_none=True))
    assert json.loads(line) == wire.model_dump(by_alias=True, exclude_none=True)


def run_agent_cli(folder, question, answer=None):
    with fake_llm(SCRIPT) as llm:
        env = {**os.environ, "LLM_BASE_URL": llm.base_url, "LLM_API_KEY": KEY, "LLM_MODEL": "course-model"}
        r = subprocess.run([sys.executable, str(folder / "agent.py"), question], env=env,
                           input=f"{answer}\n" if answer else "", capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr
    return r.stdout


def test_lesson_command_line_examples(folder):
    """agent.py, run as the lesson runs it, prints what the lesson shows."""
    (folder / "server.py").write_text(sol.SERVER)
    (folder / "agent.py").write_text(sol.AGENT)
    shown = dict(re.findall(r'^\$ uv run python work/llm-mcp/agent.py "([^"]+)"\n(.*?)```', LESSON,
                            re.MULTILINE | re.DOTALL))
    shown.update(re.findall(r'^uv run python work/llm-mcp/agent.py "([^"]+)"\n```\n\n```\n(.*?)```', LESSON,
                            re.MULTILINE | re.DOTALL))
    assert len(shown) == 5, list(shown)
    for question, text in shown.items():
        answer = "y" if question.startswith("Save a note") else None
        out = run_agent_cli(folder, question, answer)
        if answer:
            out = out.replace("? [y/N] ", "? [y/N] y\n", 1)
        assert out == text, (question, out)
    assert (folder / "notes" / "reflog.md").read_text() == "git reflog lists every commit HEAD has pointed at.\n"
    r = subprocess.run([sys.executable, str(folder / "agent.py")], capture_output=True, text=True,
                       env={**os.environ, "LLM_BASE_URL": "http://127.0.0.1:9/v1", "LLM_API_KEY": KEY,
                            "LLM_MODEL": "m"})
    assert r.returncode != 0 and "Traceback" not in r.stderr, r.stderr


def test_live_script_runs_two_tasks_on_the_fake(folder, index, monkeypatch, capsys):
    """live.py, run on the fake (course live refuses the fake, so call its main directly)."""
    (folder / "server.py").write_text(sol.build_server(**sol.SERVER_TASK3))
    (folder / "agent.py").write_text(sol.build_agent(**sol.AGENT_TASK3))
    monkeypatch.syspath_prepend(str(folder))
    sys.modules.pop("agent", None)
    live = load_file(folder, "live")
    with fake_llm(SCRIPT) as llm:
        monkeypatch.setenv("LLM_BASE_URL", llm.base_url)
        monkeypatch.setenv("LLM_API_KEY", KEY)
        monkeypatch.setenv("LLM_MODEL", "course-model")
        asyncio.run(live.main())
        rules = [r["rule"] for r in llm.model_requests]
        assert all("seed" not in r["body"] for r in llm.model_requests)
    assert rules == ["reset-search", "reset-answer", "tasks-search", "tasks-read", "tasks-answer"]
    out = capsys.readouterr().out
    assert out.count("outcome: pass") == 2, out
    sys.modules.pop("agent", None)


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
# Through the CLI, as a learner


def test_root_gitignore_covers_both_env_files(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner, capture_output=True, text=True)
        assert r.returncode == 0, path
        shown = "\n".join("   " + line for line in r.stdout.strip().splitlines())
        assert f"\n{r.stdout.strip()}\n" in LESSON or f"\n{shown}\n" in LESSON, r.stdout
    git(learner, "add", "-A")
    tracked = git(learner, "ls-files")
    assert f"work/{SLUG}/.env.example" in tracked and f"work/{SLUG}/index.py" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in tracked


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "Your server has the tools none, but not search_lessons" in r.stdout, r.stdout
    assert f"Task 1: {TITLES[0]}" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert f"Task 5 (optional): {TITLES[4]}" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout, r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and "but not save_note" in r.stdout, r.stdout


@pytest.mark.parametrize("n", [1, 2, 3])
def test_each_task_version_passes_its_own_task(learner, n):
    """The lesson builds the files up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    sol.write_task(learner, n)
    r = check(learner)
    for done in range(n):
        assert f"✓ Task {done + 1}: {TITLES[done]}" in r.stdout, (n, r.stdout)
    assert f"✗ Task {n + 1}: {TITLES[n]}" in r.stdout, (n, r.stdout)
    if n == 3:
        assert "There's no work/llm-mcp/live_run.json yet" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_1(workspace, task_modules, monkeypatch):
    env = workspace / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(workspace, "add", "-f", str(env))
    commit_all(workspace, "oops")
    results = run_checks(task_modules, workspace, monkeypatch, *version(1), tasks=(1,))
    assert any(f"Git is tracking work/{SLUG}/.env" in m for m in failures(results, 1))


# ---------------------------------------------------------------------------------------------
# Likely mistakes, each with its own message (in-process)


T1, RS = sol.TOOLS_TASK1, sol.RESOURCES
SP, TO, LT = sol.SERVER_PARAMS, sol.TO_OPENAI_TOOL, sol.LIST_OPENAI_TOOLS
C2, A2, A3, RUN, T3 = sol.CALL_TOOL_TASK2, sol.ANSWER_ALL_TASK2, sol.ANSWER_ALL, sol.RUN, sol.TASK3
NO_ERROR = 'return f"No lesson called {lesson!r}. Lessons: {\', \'.join(lesson_slugs())}."'


def whole(task, server=None, agent=None, server_swap=None):
    """version(), then one swap in the built server.py (for code outside the stubs)."""
    s, a = version(task, server, agent)
    if server_swap:
        s = swap(s, *server_swap)
    return s, a


FLAT_TOOL = '''def to_openai_tool(tool):
    return {"name": tool.name, "description": tool.description, "parameters": tool.input_schema}


'''

JOINS_TEXT = '''async def call_tool(session, name, arguments):
    result = await session.call_tool(name, arguments)
    return "\\n".join(block.text for block in result.content)


'''

MISTAKES = {
    # Task 1
    "tools_not_written": (1, whole(1, server={"tools": None}), ["Your server has the tools none, but not search_lessons"]),
    "no_docstring": (1, whole(1, server={"tools": swap(T1, '    """The whole text of one lesson, by its slug (e.g. git-undo)."""\n', "")}),
                     ["read_lesson has no description"]),
    "plain_hint": (1, whole(1, server={"tools": swap(T1, 'lesson: Annotated[str, Field(description="The lesson\'s slug")]', "lesson: str")}),
                   ["read_lesson's argument lesson has no description"]),
    "untyped_k": (1, whole(1, server={"tools": swap(T1, 'k: Annotated[int, Field(description="How many chunks (default 3)")] = 3', "k=3")}),
                  ["argument k has the type string in its schema, but it should be integer"]),
    "k_required": (1, whole(1, server={"tools": swap(T1, '(default 3)")] = 3,', '(default 3)")],')}),
                   ["k should default to 3"]),
    "not_rounded": (1, whole(1, server={"tools": swap(T1, '"score": round(score, 4)', '"score": score')}),
                    ["rounded to 4 places"]),
    "keeps_track": (1, whole(1, server={"tools": swap(T1, '''results.append({"id": chunk["id"], "lesson": chunk["lesson"], "title": chunk["title"],
                        "score": round(score, 4), "text": chunk["text"]})''', 'results.append({**chunk, "score": round(score, 4)})')}),
                    ["(no track)"]),
    "ignores_k": (1, whole(1, server={"tools": swap(T1, "search(get_index(), query, k)", "search(get_index(), query, 3)")}),
                  ["gave back 3 chunk(s), but it should give back 5"]),
    "raises_for_unknown": (1, whole(1, server={"tools": swap(T1, NO_ERROR, 'raise ValueError(f"No lesson called {lesson!r}.")')}),
                           ["Return it; don't raise."]),
    "short_error": (1, whole(1, server={"tools": swap(T1, NO_ERROR, 'return "No such lesson."')}),
                    ["it should give back exactly"]),
    "prints": (1, whole(1, server_swap=('if __name__ == "__main__":', 'print("Course search ready")\n\nif __name__ == "__main__":')),
               ["calls print() on line"]),
    "no_run": (1, whole(1, server_swap=("    mcp.run()", "    pass  #")), ["Is `mcp.run()` still at the bottom"]),
    "fastmcp": (1, whole(1, server_swap=("from mcp.server.mcpserver import MCPServer", "from mcp.server.fastmcp import FastMCP as MCPServer")),
                ["imports mcp.server.fastmcp"]),
    # Task 2
    "agent_not_written": (2, whole(1), ["server_params() isn't written yet"]),
    "bare_python": (2, whole(2, agent={"server_params": swap(SP, "command=sys.executable", 'command="python"')}), ["Use sys.executable"]),
    "relative_path": (2, whole(2, agent={"server_params": swap(SP, 'args=[str(HERE / "server.py")]', 'args=["server.py"]')}),
                      ["only works when your terminal is in"]),
    "whole_environ": (2, whole(2, agent={"server_params": swap(SP, "env=env)", "env=dict(os.environ))")}), ["LLM_API_KEY included"]),
    "no_env": (2, whole(2, agent={"server_params": swap(SP, "cwd=str(HERE), env=env)", "cwd=str(HERE))")}),
               ["doesn't pass on HF_HOME"]),
    "flat_tool": (2, whole(2, agent={"to_openai_tool": FLAT_TOOL}), ["but a tool definition is"]),
    "camel_case": (2, whole(2, agent={"to_openai_tool": swap(TO, "tool.input_schema", "tool.inputSchema")}),
                   ["spells it input_schema"]),
    "no_await": (2, whole(2, agent={"list_openai_tools": swap(LT, "await session.list_tools()", "session.list_tools()")}),
                 ["without `await`"]),
    "joins_text": (2, whole(2, agent={"call_tool": JOINS_TEXT}), ["isn't one JSON list"]),
    "dumps_text": (2, whole(2, agent={"call_tool": swap(C2, "    if isinstance(value, str):\n        return value\n", "")}),
                   ["Text goes back as it is"]),
    "no_error_check": (2, whole(2, agent={"call_tool": swap(C2, "result.is_error or result.structured_content is None", "False")}),
                       ["structured_content is None for an error result"]),
    "whole_structured": (2, whole(2, agent={"call_tool": swap(C2, 'result.structured_content.get("result", result.structured_content)',
                                                               "result.structured_content")}),
                         ["something other than the server's result as JSON"]),
    "no_tools_to_agent": (2, whole(2, agent={"answer_all": swap(A2, "task, session, tools)", "task, session, [])")}),
                          ["asked the model with no tools"]),
    "returns_one": (2, whole(2, agent={"answer_all": swap(A2, "    return results\n", "    return results[0]\n")}),
                    ["it should give back a list"]),
    "run_returns_nothing": (2, whole(2, agent={"run": swap(RUN, "return await answer_all", "await answer_all")}),
                            ["run(client, model, ['What is the first heading of the git-undo lesson?']) gave back 'None', but it should give back a list"]),
    "agent_ahead_of_server": (2, whole(3, server={"resources": None}),
                              ["Task 3 adds lessons://list and study_plan to server.py"]),
    # Task 3
    "resources_not_written": (3, whole(2), ["but not lessons://list"]),
    "titles_only": (3, whole(3, server={"resources": swap(RS, "f\"{lesson['slug']}: {lesson['title']}\"", "lesson['title']")}),
                    ["as slug: title"]),
    "no_template": (3, whole(3, server={"resources": RS.split('@mcp.resource("lesson://{slug}")')[0]
                                        + "@mcp.prompt()" + RS.split("@mcp.prompt()")[1]}),
                    ["it should have lesson://{slug}"]),
    "prompt_without_topic": (3, whole(3, server={"resources": swap(RS, 'f"Make a short study plan for {topic}, from', '"Make a short study plan from')}),
                             ["doesn't mention the topic"]),
    "client_not_written": (3, whole(3, agent={**sol.AGENT_TASK2, "task3": None}),
                           ["I can't find a function called lesson_list"]),
    "hardcoded_list": (3, whole(3, agent={"task3": swap(T3, 'result = await session.read_resource("lessons://list")\n    return result.contents[0].text',
                                                        'return "git-undo: Undo anything: reflog and cherry-pick"')}),
                       ["Read it from the server"]),
    "prompt_object": (3, whole(3, agent={"task3": swap(T3, "return result.messages[0].content.text", "return result.messages[0].content")}),
                      ["Get it from the server"]),
    "no_lessons_in_system": (3, whole(3, agent={"answer_all": swap(A3, ", system=system)", ")")}), ["the system message is"]),
    "plan_not_replaced": (3, whole(3, agent={"answer_all": swap(A3, '        if task.startswith("/plan "):\n', "        if False:\n")}),
                          ["sent the model the task '/plan merge conflicts'"]),
    "no_attach": (3, whole(3, agent={"answer_all": swap(A3, '        elif task.startswith("@"):\n', "        elif False:\n")}),
                  ["but it should send the question with the server's lesson://git-undo attached"]),
    "attach_keeps_at": (3, whole(3, agent={"answer_all": swap(A3, 'f"{question}\\n\\nThe lesson', 'f"{task}\\n\\nThe lesson')}),
                        ["the question without \"@git-undo \""]),
    "resource_object": (3, whole(3, agent={"task3": swap(T3, "    return result.contents[0].text\n\n\nasync def prompt_text",
                                                         "    return result.contents[0]\n\n\nasync def prompt_text")}),
                        ["the checks' server's lesson://git-undo says"]),
    "topic_keeps_prefix": (3, whole(3, agent={"answer_all": swap(A3, 'task.removeprefix("/plan ").strip()', "task")}),
                           ["the topic \"merge conflicts\""]),
}

OPTIONAL_MISTAKES = {
    "not_read_only": (whole(5, server={"tools": T1}), ["search_lessons isn't marked read-only"]),
    "no_save_note": (whole(5, server={"save_note": None}), ["but not save_note"]),
    "title_as_path": (whole(5, server={"save_note": swap(sol.SAVE_NOTE, 'name = "".join(c for c in title.lower() if c.isalnum() or c == "-") or "note"',
                                                         "name = title")}),
                      ["saved a file outside notes/"]),
    "no_hints_is_safe": (whole(5, agent={"is_risky": swap(sol.IS_RISKY, "    if hints is None:\n        return True", "    if hints is None:\n        return False")}),
                         ["a tool with no hints at all may change anything"]),
    "only_destructive_hint": (whole(5, agent={"is_risky": "def is_risky(tool):\n    return bool(tool.annotations and tool.annotations.destructive_hint)\n\n\n"}),
                              ["is_risky(<a tool with annotations"]),
    "asks_for_every_tool": (whole(5, agent={"call_tool": swap(sol.CALL_TOOL, "if tool.name == name and is_risky(tool):", "if tool.name == name:")}),
                            ["but search_lessons is read-only"]),
    "runs_anyway": (whole(5, agent={"call_tool": swap(sol.CALL_TOOL, "                return f\"The user said no, so {name} didn't run.\"\n", "                pass\n")}),
                    ["ran the tool"]),
    "never_asks": (whole(5, agent={"call_tool": C2}), ["never asked"]),
    "enter_runs_it": (whole(5, agent={"call_tool": swap(sol.CALL_TOOL, 'not in ("y", "yes")', 'in ("n", "no")')}),
                      ["answering '' ran the tool", "even just pressing Enter, means no"]),
    "only_lowercase_y": (whole(5, agent={"call_tool": swap(sol.CALL_TOOL, 'answer.strip().lower() not in ("y", "yes")', 'answer != "y"')}),
                         ["answering 'Y' didn't run the tool"]),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    task, (server, agent), messages = MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, server, agent, tasks=range(1, task + 1))
    for earlier in range(1, task):
        assert failures(results, earlier) == [], (earlier, failures(results, earlier))
    found = "\n".join(failures(results, task))
    assert found, f"task {task} passed"
    for message in messages:
        assert message in found, found


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained(name, task_modules, workspace, monkeypatch):
    (server, agent), messages = OPTIONAL_MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, server, agent, tasks=(1, 2, 3, 5))
    for task in (1, 2, 3):
        assert failures(results, task) == [], failures(results, task)
    found = "\n".join(failures(results, 5))
    for message in messages:
        assert message in found, found


OTHER_TOOLS = '''@mcp.tool()
def search_lessons(query: Annotated[str, Field(description="Words to search the lessons for")],
                   k: Annotated[int, Field(description="Number of chunks")] = 3) -> list[dict]:
    """Find the lesson chunks that best match a query."""
    keys = ("id", "lesson", "title")
    return [{**{key: c[key] for key in keys}, "score": round(s, 4), "text": c["text"]}
            for s, c in search(get_index(), query, k)]


LESSONS = {lesson["slug"]: lesson["text"] for lesson in load_lessons()}


@mcp.tool()
def read_lesson(lesson: Annotated[str, Field(description="Slug of the lesson, like git-undo")]) -> str:
    """Read a whole lesson."""
    if lesson not in LESSONS:
        return "No lesson called %r. Lessons: %s." % (lesson, ", ".join(lesson_slugs()))
    return LESSONS[lesson]
'''

OTHER_CALL_TOOL = '''async def call_tool(session, name, arguments):
    result = await session.call_tool(name, arguments)
    if result.is_error or not result.structured_content:
        return "\\n".join(getattr(block, "text", "") for block in result.content)
    data = result.structured_content
    if list(data) == ["result"]:
        data = data["result"]
    return data if isinstance(data, str) else json.dumps(data)


'''

OTHER_RUN = '''async def run(client, model, tasks):
    params = server_params()
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            answers = await answer_all(session, client, model, tasks)
    return answers


'''

OTHER_ANSWER_ALL = '''async def answer_all(session, client, model, tasks):
    tools = await list_openai_tools(session)
    system = SYSTEM + "\\n\\nThe lessons, as slug: title:\\n" + await lesson_list(session)
    results = []
    for task in tasks:
        if task.startswith("/plan "):
            task = await prompt_text(session, "study_plan", {"topic": task[len("/plan "):]})
        elif task[:1] == "@" and " " in task:
            slug, question = task[1:].split(" ", 1)
            lesson = (await session.read_resource("lesson://" + slug)).contents[0].text
            task = question + "\\n\\nThe lesson " + slug + ":\\n" + lesson
        results.append(await run_agent(client, model, task, session, tools, system=system))
    return results


'''


@pytest.mark.parametrize("server, agent", [
    ({"tools": OTHER_TOOLS}, {}),
    ({}, {"call_tool": OTHER_CALL_TOOL, "run": OTHER_RUN}),
    ({}, {"answer_all": OTHER_ANSWER_ALL}),
])
def test_other_correct_solutions_pass(server, agent, task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace)
    results = run_checks(task_modules, workspace, monkeypatch, *version(3, server, agent), tasks=(1, 2, 3, 4))
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


# Task 4: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LONG = "The *Undo anything* lesson explains it. " * 40  # real models write long answers
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-mcp/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call('search_lessons({"query": "x"})', finish="tool_calls", model="course-model")] * 3, {},
                   "from a run on the course's fake model"),
    "rate_limited": (sol.LIVE_CALLS[:1] + [call("quota exceeded", status=429)] * 4, {},
                     "has 1 successful call(s) to the model, and this task needs at least 2"),
    "never_used_a_tool": ([call("Use git reflog.")] * 2, {}, "the model never asked for a tool"),
    # Long text answers, "stop", and no request ever carried a tool's result back.
    "long_text_no_tool": ([call(LONG[:300])] * 2, {}, "the model never asked for a tool"),
    "embeddings_call": (sol.LIVE_CALLS + [call("3 vectors", path="/v1beta/openai/embeddings")], {},
                        "live.py only talks to the model at /chat/completions"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(name, task_modules, workspace, monkeypatch):
    calls, kwargs, message = LIVE_MISTAKES[name]
    if calls is not None:
        sol.write_live_run(workspace, calls, **kwargs)
    results = run_checks(task_modules, workspace, monkeypatch, *version(3), tasks=(4,))
    assert any(message in m for m in failures(results, 4)), failures(results, 4)


@pytest.mark.parametrize("calls", [
    # the request carrying the result was refused
    [call("Hello.", messages=2), call("", finish="tool_calls"), call("quota exceeded", status=429, messages=4)],
    # the program stopped after the tool call: no request carried its result
    [call("Hello.", messages=2), call('search_lessons({"query": "x"})', finish="tool_calls")],
])
def test_live_run_tool_call_with_no_answer_after_it(calls, task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace, calls)
    results = run_checks(task_modules, workspace, monkeypatch, *version(3), tasks=(4,))
    assert any("the tool's result never got back" in m for m in failures(results, 4)), failures(results, 4)


@pytest.mark.parametrize("first", [
    # a provider that says "stop" for a tool call
    call('search_lessons({"query": "reflog"})', finish="stop"),
    # a chatty model: so much text before its tool call that the preview never reaches it
    call(LONG[:300], finish="stop"),
])
def test_live_runs_that_pass(first, task_modules, workspace, monkeypatch):
    """A tool call the preview doesn't show, a long answer, and an Ollama run: the request
    after the tool call carries its result (4 messages), and was answered."""
    calls = [first, call(LONG[:300], messages=4)]
    sol.write_live_run(workspace, calls, upstream_host="localhost:11434")
    results = run_checks(task_modules, workspace, monkeypatch, *version(3), tasks=(4,))
    assert failures(results, 4) == []
