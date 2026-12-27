"""llm-api: the module's checks, the given code, and the lesson's examples.

A `course check` of this module starts the fake model (which loads the embedding model) many
times, so only a few tests go through the CLI. The likely-mistake variants run the task checks
in-process instead (`run_checks`), with one shared embeddings cache, so the index is embedded
once per test worker. Each variant starts from app.py as its task leaves it (sol.TASKS), so the
check for the mistaken task is the one that fails.
"""

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_api as sol

from course.fake_llm import load_script
from course.testing import FriendlyFailure, fake_llm

SLUG = "llm-api"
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
def cache(tmp_path_factory):
    """One embeddings cache for every in-process check in this worker: the index is embedded once."""
    return tmp_path_factory.mktemp("assistant-cache")


@pytest.fixture(scope="module")
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"llm_api_{f.stem}", f)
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
    """A learner's repo, as far as the checks look: work/llm-api/ with the starter, and data/."""
    shutil.copytree(MODULE / "starter", tmp_path / "work" / SLUG)
    (tmp_path / "data").mkdir()
    shutil.copy(ROOT / "data" / "course-lessons.jsonl", tmp_path / "data")
    (tmp_path / ".gitignore").write_text(".env\n.cache/\n")
    git(tmp_path, "init", "-q", "-b", "main")
    commit_all(tmp_path, "start")
    return tmp_path


def run_checks(task_modules, workspace, monkeypatch, cache, app, tasks=(1, 2, 3, 4, 6), only=None):
    """Run the task checks on this app.py. Returns {task: [(test name, message or None)]}."""
    (workspace / "work" / SLUG / "app.py").write_text(app)
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    monkeypatch.setenv("ASSISTANT_CACHE", str(cache))
    monkeypatch.syspath_prepend(str(workspace / "work" / SLUG))
    results = {}
    try:
        for task in tasks:
            module = task_modules[task]
            results[task] = []
            for name, func in vars(module).items():
                if not (name.startswith("test_") and callable(func)) or (only and name not in only):
                    continue
                try:
                    func()
                    results[task].append((name, None))
                except FriendlyFailure as failure:
                    results[task].append((name, failure.friendly))
    finally:
        sys.modules.pop("assistant", None)
    return results


def failures(results, task):
    return [message for _, message in results[task] if message is not None]


def version(task, **parts):
    """app.py as `task` leaves it, with some parts replaced (None: back to the starter's stub)."""
    merged = {**sol.TASKS[task], **parts}
    return sol.build(**{k: v for k, v in merged.items() if v is not None})


# ---------------------------------------------------------------------------------------------
# Structure


TITLES = ["A health endpoint", "An ask endpoint", "Stream answers", "Require an API key",
          "Run it on a real model", "A per-key rate limit and token quota"]


def test_task_titles_match_the_lesson():
    headings = re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE)
    assert headings == [(str(n), title) for n, title in enumerate(TITLES, 1)]
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task6_a_per_key_rate_limit_and_token_quota.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name, stub in sol.STUBS.items():
        assert sol.STARTER.count(stub) == 1, name
    for n in (1, 2, 3, 4, 6):
        compile(sol.build(**sol.TASKS[n]), f"task{n}", "exec")
    tree = ast.parse(sol.APP)
    defined = [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    assert defined == ["lifespan", "log_requests", "require_key", "seconds_to_midnight", "limit",
                       "spend", "health", "ask", "retrieve", "stream_answer", "ask_stream"]
    assert "sse_starlette" not in sol.APP and "sse-starlette" not in LESSON


def test_the_assistant_is_the_shared_one():
    assert (MODULE / "starter/assistant.py").read_bytes() == (ROOT / "tests/assistant_base/assistant.py").read_bytes()


def test_fake_script_starts_from_the_shared_fragment():
    base = json.loads((ROOT / "tests/assistant_base/fake_llm.json").read_text())
    mine = json.loads(SCRIPT.read_text())
    assert mine["model"] == base["model"] and mine["embedding_models"] == base["embedding_models"]
    assert mine["default"] == base["default"]
    rules = {rule["name"]: rule for rule in mine["rules"]}
    for rule in base["rules"]:
        assert rules[rule["name"]] == rule, rule["name"]
    load_script(SCRIPT)  # the fake accepts it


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
    assert "LLM_API_KEY=course-test-key" in example and "LLM_EMBED_MODEL=course-embed" in example
    assert "ASSISTANT_MIN_SCORE" not in example  # it would shadow the root .env's value


def test_lesson_headings_that_course_testing_links_to_exist():
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_check_and_hint_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name
    for f in [*(MODULE / "tests").glob("test_task*.py"), MODULE / "hints.md"]:
        for anchor in re.findall(r"lesson\.md#([\w-]+)", f.read_text()):
            assert anchor in known, (f.name, anchor)


def test_lesson_links_only_released_modules():
    """Modules 45 and later are built at the same time: the lesson names them, never links them,
    and never by number."""
    assert not re.search(r"\]\((?:\.\./)?(?:llm-|modules/)", LESSON)
    assert not re.search(r"\b(?:module|Module) \d+", LESSON)
    for title in ("*Async Python*", "*Files and paths*", "*Deployment*"):
        assert title in LESSON, title


def test_curriculum_entry():
    import tomllib
    modules = tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
    entry = next(m for m in modules if m["slug"] == SLUG)
    assert entry["title"] == "Serving with FastAPI"
    assert entry["requires"] == ["llm-safety"]
    assert entry["track"] == "LLM application engineering"
    assert entry["needs_models"] is True and entry["live_needs"] == ["LLM_EMBED_MODEL"]
    assert entry["live"] == "uv run python work/llm-api/live.py"
    assert "uv run course live llm-api" in LESSON


def test_lesson_has_the_track_wide_wording():
    flat = re.sub(r"\s+", " ", LESSON)
    for phrase in ("curl -fsSL https://ollama.com/install.sh | sh", "ollama serve",
                   "ollama pull llama3.2:3b", "--port 8101", "gemini-embedding-001",
                   "nomic-embed-text", "https://generativelanguage.googleapis.com/v1beta/openai/",
                   "even if you never pushed", "billing turned on, with no credit",
                   "Ignore it: this model is public", "Connection refused",
                   "Unbounded Consumption (LLM06 in OWASP's 2026 Top 10 for LLM Applications)"):
        assert phrase in flat, phrase
    assert re.search(r"^\| .*couldn't reach localhost:11434", LESSON, re.MULTILINE)
    sections = re.split(r"^### Task \d+: .+$", LESSON, flags=re.MULTILINE)[1:]
    for n, section in enumerate(sections, 1):
        assert "git commit -m" in section and "git push" in section, n
    assert "git add work/llm-api/live_run.json" in sections[4]
    project = LESSON.split("## Your project", 1)[1].split("### Task 1", 1)[0]
    assert "needs a real model" in project and "Ollama" in project


# ---------------------------------------------------------------------------------------------
# The reference, task by task, in-process


def test_reference_passes_every_task(task_modules, workspace, monkeypatch, cache):
    sol.write_live_run(workspace)
    results = run_checks(task_modules, workspace, monkeypatch, cache, sol.APP, tasks=(1, 2, 3, 4, 5, 6))
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_each_task_version_passes_its_own_tasks(n, task_modules, workspace, monkeypatch, cache):
    """The lesson builds app.py up task by task: each version passes the tasks so far, and the
    next task fails."""
    results = run_checks(task_modules, workspace, monkeypatch, cache, version(n),
                         tasks=[t for t in (1, 2, 3, 4, 6) if t <= n + 1 or t == 6])
    for task in range(1, n + 1):
        assert failures(results, task) == [], (task, failures(results, task))
    following = n + 1 if n < 4 else 6
    assert failures(results, following), following


def test_unwritten_starter_is_explained(task_modules, workspace, monkeypatch, cache):
    results = run_checks(task_modules, workspace, monkeypatch, cache, sol.STARTER, tasks=(1, 2))
    assert any("GET /health ran health(), which isn't written yet" in m for m in failures(results, 1)), results
    assert any("Your app has no POST /ask endpoint yet" in m for m in failures(results, 2)), results


# ---------------------------------------------------------------------------------------------
# Likely mistakes, each with its own message (in-process)


ASYNC_ASK = swap(sol.ASK_TASK2, "def ask(body: Question) -> Answer:", "async def ask(body: Question) -> Answer:")
NO_CATCH = '''@app.post("/ask")
def ask(body: Question) -> Answer:
    state = app.state
    return assistant.answer(state.client, state.index, state.settings, body.question)
'''
INDEX_PER_REQUEST = '''@app.post("/ask")
def ask(body: Question) -> Answer:
    state = app.state
    index = assistant.build_index(state.client, state.settings)
    return assistant.answer(state.client, index, state.settings, body.question)
'''
LEAKY_DETAIL = swap(sol.ASK_TASK2, "detail=SAFE_ERROR", "detail=str(err)")
NO_TEXT_LIMITS = swap(sol.MODELS, "str = Field(min_length=1, max_length=500)", "str")
NONE_NOT_ALLOWED = swap(sol.MODELS, "    model: str | None\n    usage: dict | None\n", "    model: str\n    usage: dict\n")
PRINT_HEADERS = swap(sol.MIDDLEWARE, '"request_id": request_id}', '"request_id": request_id, "headers": dict(request.headers)}')
NO_ID = swap(sol.MIDDLEWARE, ', "request_id": request_id}', "}")
WHOLE_URL = swap(sol.MIDDLEWARE, '"path": request.url.path', '"path": str(request.url)')
NO_FINALLY = '''@app.middleware("http")
async def log_requests(request: Request, call_next):
    request_id = uuid.uuid4().hex
    started = time.perf_counter()
    response = await call_next(request)
    ms = round((time.perf_counter() - started) * 1000, 1)
    response.headers["X-Request-ID"] = request_id
    print(json.dumps({"method": request.method, "path": request.url.path,
                      "status": response.status_code, "ms": ms, "request_id": request_id}),
          flush=True)
    return response
'''
ONLY_ASSISTANT_ERRORS_ASK = swap(sol.ASK_TASK2, "except (assistant.AssistantError, httpx.HTTPError) as err:",
                                 "except assistant.AssistantError as err:")

ST = sol.STREAM_ANSWER
BLOCKING_RETRIEVE = swap(ST, "await asyncio.to_thread(retrieve, question)", "retrieve(question)")
NO_DISCONNECT = swap(ST, "                if await request.is_disconnected():\n                    return  # leaving `async with` closes the model's stream too\n", "")
DISCONNECT_IGNORED = swap(ST, "return  # leaving `async with` closes the model's stream too", "pass")
NO_USAGE = swap(ST, ',\n                "stream_options": {"include_usage": True}}', "}")
NO_STREAM_FLAG = swap(ST, '"stream": True,', '"stream": False,')
ONLY_ASSISTANT_ERRORS = swap(ST, "except (assistant.AssistantError, httpx.HTTPError) as err:", "except assistant.AssistantError as err:")
NO_IS_ERROR = swap(ST, '''            if response.is_error:
                print(f"The model API failed: {response.status_code}", file=sys.stderr)
                yield ServerSentEvent(event="error", data={"detail": SAFE_ERROR})
                return
''', "")
NO_THRESHOLD = swap(ST, '''        if not chunks or chunks[0]["score"] < state.settings["min_score"]:
            yield ServerSentEvent(event="token", data={"text": assistant.NO_ANSWER})
            yield ServerSentEvent(event="done", data={"citations": [], "usage": None})
            return
''', "")
WHOLE_AT_ONCE = swap(ST, '''                        text += piece
                        yield ServerSentEvent(event="token", data={"text": piece})''', '''                        text += piece''').replace(
    '        yield ServerSentEvent(event="done", data={"citations": assistant.cite',
    '        yield ServerSentEvent(event="token", data={"text": text})\n'
    '        yield ServerSentEvent(event="done", data={"citations": assistant.cite')
DONE_LINE = '        yield ServerSentEvent(event="done", data={"citations": assistant.cite'
BUFFERED = swap(ST, '''                        text += piece
                        yield ServerSentEvent(event="token", data={"text": piece})''', '''                        text += piece
                        pieces.append(piece)''')  # every piece kept, and sent after the loop
BUFFERED = swap(BUFFERED, '        text, usage = "", None\n', '        text, usage, pieces = "", None, []\n')
BUFFERED = swap(BUFFERED, DONE_LINE, '        for piece in pieces:\n'
                '            yield ServerSentEvent(event="token", data={"text": piece})\n' + DONE_LINE)
WHOLE_REPLY_READ = swap(ST, '''        async with state.stream_client.stream("POST", "/chat/completions", json=body) as response:''',
                        '''        response = await state.stream_client.post("/chat/completions", json=body)
        if True:''')
ONLY_HTTP_ERRORS = swap(ST, "except (assistant.AssistantError, httpx.HTTPError) as err:", "except httpx.HTTPError as err:")
OPEN_STREAM = swap(ST, '''        async with state.stream_client.stream("POST", "/chat/completions", json=body) as response:
            if response.is_error:''', '''        request_ = state.stream_client.build_request("POST", "/chat/completions", json=body)
        response = await state.stream_client.send(request_, stream=True)
        if True:
            if response.is_error:''')

AUTH = sol.AUTH
EQUALS = swap(AUTH, "if secrets.compare_digest(given.encode(), key.encode()):", "if given == key:")
STR_DIGEST = swap(AUTH, "secrets.compare_digest(given.encode(), key.encode())", "secrets.compare_digest(given, key)")
FORBIDDEN = swap(AUTH, "status_code=401", "status_code=403")
NO_CHALLENGE = swap(AUTH, ',\n                        headers={"WWW-Authenticate": "Bearer"})', ")")
AUTO_ERROR = swap(AUTH, "HTTPBearer(auto_error=False)", "HTTPBearer()")
LOGS_KEY = swap(AUTH, '    given = credentials.credentials if credentials else ""\n',
                '    given = credentials.credentials if credentials else ""\n    print(f"key: {given}")\n')
NO_STRIP = swap(sol.LIFESPAN_TASK4, 'app.state.api_keys = [key.strip() for key in keys.split(",") if key.strip()]',
                'app.state.api_keys = keys.split(",")')
LIFESPAN_T4 = sol.LIFESPAN_TASK4

MISTAKES = {
    # Task 1
    "health_not_written": (1, version(1, health=None), ["GET /health ran health(), which isn't written yet"]),
    "health_hardcoded_version": (1, version(1, health=swap(sol.HEALTH, 'os.environ.get("APP_VERSION", "dev")', '"dev"')),
                                 ["Read it from the environment"]),
    "health_status_up": (1, version(1, health=swap(sol.HEALTH, '"status": "ok"', '"status": "up"')),
                         ['"status": "ok"']),
    "health_extra_key": (1, version(1, health=swap(sol.HEALTH, '"version": os', '"uptime": 1, "version": os')),
                         ['exactly "status" and "version"']),
    # Task 2
    "ask_not_written": (2, version(1), ["Your app has no POST /ask endpoint yet"]),
    "ask_is_async": (2, version(2, ask=ASYNC_ASK), ["your server froze", "Make it a plain `def`"]),
    "no_catch": (2, version(2, ask=NO_CATCH), ["your endpoint let it through", "502"]),
    "leaky_detail": (2, version(2, ask=LEAKY_DETAIL), ["with the model API's own message"]),
    "index_per_request": (2, version(2, ask=INDEX_PER_REQUEST), ["built the index"]),
    "no_return_model": (2, version(2, ask=swap(sol.ASK_TASK2, ") -> Answer:", "):")), ["should stay on the server", "-> Answer"]),
    "no_text_limits": (2, version(2, models=NO_TEXT_LIMITS), ["it should answer 422"]),
    "none_not_allowed": (2, version(2, models=NONE_NOT_ALLOWED), ["does Answer allow None"]),
    "no_lifespan": (2, version(2, lifespan=None), ["app.state has no settings"]),
    "no_middleware": (2, version(2, middleware=None), ["printed no line of JSON"]),
    "logs_headers": (2, version(2, middleware=PRINT_HEADERS), ["but it should have exactly"]),
    "no_request_id": (2, version(2, middleware=NO_ID), ["but it should have exactly"]),
    "logs_whole_url": (2, version(2, middleware=WHOLE_URL), ["request.url.path"]),
    "crash_not_logged": (2, version(2, middleware=NO_FINALLY), ["print the line in `finally:`"]),
    "timeout_is_a_500": (2, version(2, ask=ONLY_ASSISTANT_ERRORS_ASK), ["Catch httpx's errors too"]),
    # Task 3
    "stream_not_written": (3, version(2), ["Your app has no POST /ask/stream endpoint yet"]),
    "no_stream_client": (3, version(3, lifespan=sol.LIFESPAN_TASK2), ["app.state has no stream_client"]),
    "blocking_retrieve": (3, version(3, stream=BLOCKING_RETRIEVE + "\n\n" + sol.ENDPOINT_TASK3), ["asyncio.to_thread(retrieve, question)"]),
    "no_disconnect_check": (3, version(3, stream=NO_DISCONNECT + "\n\n" + sol.ENDPOINT_TASK3), ["never asked `await request.is_disconnected()`"]),
    "disconnect_ignored": (3, version(3, stream=DISCONNECT_IGNORED + "\n\n" + sol.ENDPOINT_TASK3), ["the whole answer"]),
    "stream_left_open": (3, version(3, stream=OPEN_STREAM + "\n\n" + sol.ENDPOINT_TASK3), ["left the model's stream open"]),
    "no_usage": (3, version(3, stream=NO_USAGE + "\n\n" + sol.ENDPOINT_TASK3), ['"include_usage": True']),
    "not_streamed": (3, version(3, stream=NO_STREAM_FLAG + "\n\n" + sol.ENDPOINT_TASK3), ['without "stream": True']),
    "crashes_on_broken_stream": (3, version(3, stream=ONLY_ASSISTANT_ERRORS + "\n\n" + sol.ENDPOINT_TASK3), ["Catch httpx.HTTPError too"]),
    "ignores_error_status": (3, version(3, stream=NO_IS_ERROR + "\n\n" + sol.ENDPOINT_TASK3), ["response.is_error"]),
    "no_threshold": (3, version(3, stream=NO_THRESHOLD + "\n\n" + sol.ENDPOINT_TASK3), ["still asked the model"]),
    "buffered": (3, version(3, stream=BUFFERED + "\n\n" + sol.ENDPOINT_TASK3), ["after the model's whole reply had been read"]),
    "whole_reply_read": (3, version(3, stream=WHOLE_REPLY_READ + "\n\n" + sol.ENDPOINT_TASK3),
                         ['sent only an "error" event', "yield each piece"]),
    "retrieval_error_crashes": (3, version(3, stream=ONLY_HTTP_ERRORS + "\n\n" + sol.ENDPOINT_TASK3), ["retrieve() raised AssistantError"]),
    "whole_at_once": (3, version(3, stream=WHOLE_AT_ONCE + "\n\n" + sol.ENDPOINT_TASK3), ["in one token event"]),
    "plain_response": (3, version(3, stream=sol.STREAM_TASK3.replace(", response_class=EventSourceResponse", "")), ["text/event-stream"]),
    # Task 4
    "auth_not_written": (4, version(3), ["app.state has no api_keys"]),
    "endpoint_without_key": (4, version(4, ask=sol.ASK_TASK2), ["your API answered without a valid key"]),
    "stream_without_key": (4, version(4, stream=sol.STREAM_TASK3), ["POST /ask/stream with no key answered 200"]),
    "equals": (4, version(4, auth=EQUALS), ["secrets.compare_digest"]),
    "str_digest": (4, version(4, auth=STR_DIGEST), ["Compare bytes"]),
    "forbidden": (4, version(4, auth=FORBIDDEN), ["it should answer 401"]),
    "no_challenge": (4, version(4, auth=NO_CHALLENGE), ["WWW-Authenticate: Bearer"]),
    "no_strip": (4, version(4, lifespan=NO_STRIP), ["strip"]),
    "logs_key": (4, version(4, auth=LOGS_KEY), ["never print a key"]),
}

LIMITS = sol.LIMITS
OPTIONAL_MISTAKES = {
    "not_written": (version(4), ["I can't find a function called limit"]),
    "no_retry_after": (version(6, limits=swap(LIMITS, ',\n                                headers={"Retry-After": str(wait)})', ")")),
                       ["without a Retry-After header"]),
    "float_retry_after": (version(6, limits=swap(LIMITS, "str(wait)", "str((1 - tokens) * 60 / state.per_minute)")),
                          ["a whole number of seconds"]),
    "one_bucket_for_all": (version(6, limits=swap(LIMITS, "state.buckets.get(key, (state.per_minute, now))", "state.buckets.get(\"all\", (state.per_minute, now))")
                                   .replace("state.buckets[key]", "state.buckets[\"all\"]")),
                           ["each key has its own bucket"]),
    "stream_not_counted": (version(6, stream=sol.STREAM_TASK4.replace("Depends(require_key)", "Depends(limit)")),
                           ["count a stream's tokens too"]),
    "ask_not_counted": (version(6, ask=sol.ASK_TASK4.replace("Depends(require_key)", "Depends(limit)")),
                        ["After an answer that used 1242 tokens"]),
    "never_refills": (version(6, limits=swap(LIMITS, "        tokens = min(state.per_minute, tokens + (now - last) * state.per_minute / 60)\n", "")),
                      ["still refused half a second later"]),
    "quota_never_resets": (version(6, limits=swap(LIMITS, "day = (key, datetime.now(timezone.utc).date())", "day = key")
                                   .replace("day = (key, datetime.now(timezone.utc).date())", "day = key")),
                           ["still refused tomorrow"]),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch, cache):
    task, app, messages = MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, cache, app, tasks=range(1, task + 1))
    for earlier in range(1, task):
        assert failures(results, earlier) == [], (earlier, failures(results, earlier))
    found = "\n".join(failures(results, task))
    assert found, f"task {task} passed"
    for message in messages:
        assert message in found, found


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained(name, task_modules, workspace, monkeypatch, cache):
    app, messages = OPTIONAL_MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, cache, app, tasks=(6,))
    found = "\n".join(failures(results, 6))
    for message in messages:
        assert message in found, found


OTHER_ASK = '''@app.post("/ask", response_model=Answer)
def ask(body: Question, key: Annotated[str, Depends(require_key)]):
    try:
        result = assistant.answer(app.state.client, app.state.index, app.state.settings, body.question)
    except httpx.TimeoutException:
        raise HTTPException(504, SAFE_ERROR)
    except (assistant.AssistantError, httpx.HTTPError):
        raise HTTPException(502, SAFE_ERROR)
    return Answer(answer=result["answer"], citations=result["citations"], model=result["model"],
                  usage=result["usage"])
'''

OTHER_AUTH = '''bearer = HTTPBearer(auto_error=False)


def require_key(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    given = (credentials.credentials if credentials else "").encode()
    matches = [secrets.compare_digest(given, key.encode()) for key in app.state.api_keys]
    if not any(matches):
        raise HTTPException(401, "Missing or invalid API key.", headers={"WWW-Authenticate": "Bearer"})
    return given.decode()
'''


# The app may print JSON of its own: only the request log is held to one line per request.
OWN_JSON = swap(sol.ASK_TASK4, "    return result\n",
                '    print(json.dumps({"question_chars": len(body.question)}), flush=True)\n    return result\n')


@pytest.mark.parametrize("parts", [{"ask": OTHER_ASK}, {"auth": OTHER_AUTH}, {"ask": OWN_JSON}])
def test_other_correct_solutions_pass(parts, task_modules, workspace, monkeypatch, cache):
    results = run_checks(task_modules, workspace, monkeypatch, cache, version(4, **parts), tasks=(1, 2, 3, 4))
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


# Task 5: the live run's record, as `uv run course live` writes it (built here, never run).
call, embed = sol.live_call, sol.embed_call
LONG = "The *Undo anything* lesson explains it. " * 40  # real models write long answers
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-api/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([embed(model="course-embed"), call("Use git reflog.", model="course-model")] * 3, {},
                   "from a run on the course's fake model"),
    "rate_limited": (sol.LIVE_CALLS[:4] + [embed(), call("quota exceeded", status=429)] * 2, {},
                     "2 answered request(s) to /chat/completions"),
    "no_embeddings": ([call("Use git reflog.")] * 3, {}, "no embeddings request answered with 200"),
    "no_chunks": ([embed()] + [call("Use git reflog.", usage={"prompt_tokens": 20, "completion_tokens": 9,
                                                              "total_tokens": 29})] * 3, {},
                  "at most 20 tokens"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(name, task_modules, workspace, monkeypatch, cache):
    calls, kwargs, message = LIVE_MISTAKES[name]
    if calls is not None:
        sol.write_live_run(workspace, calls, **kwargs)
    results = run_checks(task_modules, workspace, monkeypatch, cache, version(4), tasks=(5,))
    assert any(message in m for m in failures(results, 5)), failures(results, 5)


@pytest.mark.parametrize("calls", [
    # the first run: the index embedded too, in batches of 100, and long answers
    [embed("100 vectors of 3072 numbers"), embed("100 vectors of 3072 numbers"), embed("56 vectors of 3072 numbers"),
     embed(), call(LONG[:300]), embed(), call(LONG[:300]), embed(), call(LONG[:300], usage=None)],
    # one 429, tried again, and an Ollama-style usage
    sol.LIVE_CALLS[:2] + [embed(), call("quota exceeded", status=429), call(LONG[:300])] + sol.LIVE_CALLS[4:],
])
def test_live_runs_that_pass(calls, task_modules, workspace, monkeypatch, cache):
    sol.write_live_run(workspace, calls, upstream_host="localhost:11434")
    results = run_checks(task_modules, workspace, monkeypatch, cache, version(4), tasks=(5,))
    assert failures(results, 5) == []


# ---------------------------------------------------------------------------------------------
# The given live.py, on the fake (course live refuses the fake, so run it directly)


def test_live_script_runs_three_questions_on_the_fake(workspace, cache):
    folder = workspace / "work" / SLUG
    (folder / "app.py").write_text(sol.build(**sol.TASKS[5]))
    with fake_llm(SCRIPT) as llm:
        env = {**os.environ, "LLM_BASE_URL": llm.base_url, "LLM_API_KEY": KEY, "LLM_MODEL": "course-model",
               "LLM_EMBED_MODEL": "course-embed", "ASSISTANT_CACHE": str(cache)}
        env.pop("ASSISTANT_API_KEYS", None)
        r = subprocess.run([sys.executable, str(folder / "live.py")], env=env, capture_output=True,
                           text=True, timeout=300)
        rules = [req["rule"] for req in llm.model_requests]
    assert r.returncode == 0, r.stdout + r.stderr
    assert rules == ["undo-grounded", "keyerror-grounded", "one-test-grounded"]
    out = r.stdout
    assert "Without a key: POST /ask -> 401" in out
    assert out.count("POST /ask -> 200") == 2 and "POST /ask/stream" in out
    assert "citations: ['python-testing#7']" in out
    assert '"path": "/ask/stream"' in out  # the server's own log lines reach the learner


def test_live_script_waits_as_long_as_the_model_may(monkeypatch):
    """A model on a CPU needs a longer LLM_TIMEOUT: live.py waits for the index's 3 requests,
    and for an answer's 2, each up to that long."""
    spec = importlib.util.spec_from_file_location("llm_api_live", MODULE / "starter" / "live.py")
    live = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(live)
    monkeypatch.delenv("LLM_TIMEOUT", raising=False)
    assert live.waits() == (300, 150)
    monkeypatch.setenv("LLM_TIMEOUT", "600")
    start, answer = live.waits()
    assert start > 3 * 600 and answer > 2 * 600
    monkeypatch.setenv("LLM_TIMEOUT", "ten minutes")
    with pytest.raises(SystemExit, match="number of seconds, like 600"):
        live.waits()


def test_reading_an_error_explains_a_timeout_at_startup(tmp_path, monkeypatch):
    """What a server prints when an embeddings request takes longer than the client waits (a
    model on a CPU) is in the lesson's error table."""
    spec = importlib.util.spec_from_file_location("llm_api_assistant", MODULE / "starter" / "assistant.py")
    assistant = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(assistant)
    slow = {"name": "slow-embeddings", "when": {"api": "embeddings"}, "reply": {"delay": 2}}
    script = json.loads(SCRIPT.read_text())
    script["rules"].insert(0, slow)
    monkeypatch.setenv("ASSISTANT_CACHE", str(tmp_path))
    monkeypatch.setenv("ASSISTANT_CORPUS", str(ROOT / "data" / "course-lessons.jsonl"))
    with fake_llm(script) as llm:
        settings = {"base_url": llm.base_url, "api_key": KEY, "model": "course-model",
                    "embed_model": "course-embed", "embed_dimensions": None, "min_score": 0.7}
        import httpx
        client = httpx.Client(base_url=llm.base_url, timeout=0.5, headers={"Authorization": f"Bearer {KEY}"})
        with client, pytest.raises(httpx.HTTPError) as caught:
            assistant.build_index(client, settings)
    shown = f"httpx.{type(caught.value).__name__}: {caught.value}"
    table = LESSON.split("## Reading an error", 1)[1].split("## Your project", 1)[0]
    row = next((line for line in table.splitlines() if line.startswith(f"| `{shown}`")), None)
    assert row and "Application startup failed" in row and "LLM_TIMEOUT=600" in row, shown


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
    assert f"work/{SLUG}/.env.example" in tracked and f"work/{SLUG}/assistant.py" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in tracked


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert f"Task 6 (optional): {TITLES[5]}" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout, r.stdout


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
# The lesson's examples are what the reference, the fake model and FastAPI really give


def test_lesson_code_is_the_reference_code():
    flat = "\n".join(line.strip() for line in LESSON.splitlines())  # code in a list is indented
    for part in (sol.MODELS, sol.MIDDLEWARE, sol.AUTH, sol.ENDPOINT_TASK3, sol.ASK_TASK2):
        body = "\n".join(line.strip() for line in part.strip().splitlines())
        assert body in flat, body[:80]
    for line in sol.STREAM_ANSWER.splitlines():
        if line.strip() and not line.strip().startswith('"""') and "events, then one" not in line \
                and "or an \"error\" event" not in line:
            assert line.strip() in flat, line
    for line in (sol.LIFESPAN_TASK2.splitlines()[4:8] + sol.STREAM_CLIENT.splitlines()
                 + sol.API_KEYS.splitlines() + sol.HEALTH.splitlines()[1:4]):
        assert line.strip() in flat, line


def test_lesson_examples(workspace, cache, monkeypatch, checks):
    """The requests the lesson shows, and the answers it prints, on the reference app."""
    from fastapi.testclient import TestClient
    folder = workspace / "work" / SLUG
    (folder / "app.py").write_text(sol.build(**sol.TASKS[4]))
    monkeypatch.syspath_prepend(str(folder))
    monkeypatch.setenv("ASSISTANT_CACHE", str(cache))
    monkeypatch.setenv("ASSISTANT_API_KEYS", "course-api-key")
    monkeypatch.setenv("ASSISTANT_MIN_SCORE", "0.70")
    monkeypatch.delenv("APP_VERSION", raising=False)
    monkeypatch.delenv("LLM_EMBED_DIMENSIONS", raising=False)
    sys.modules.pop("assistant", None)
    spec = importlib.util.spec_from_file_location("llm_api_lesson_app", folder / "app.py")
    app_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app_module)
    with fake_llm(SCRIPT) as llm:
        for name, value in (("LLM_BASE_URL", llm.base_url), ("LLM_API_KEY", KEY), ("LLM_MODEL", "course-model"),
                            ("LLM_EMBED_MODEL", "course-embed")):
            monkeypatch.setenv(name, value)
        with TestClient(app_module.app) as client:
            h = {"Authorization": "Bearer course-api-key"}
            health = client.get("/health")
            answer = client.post("/ask", json={"question": "How do I undo my last commit?"}, headers=h)
            empty = client.post("/ask", json={"question": ""}, headers=h)
            failed = client.post("/ask", json={"question": "How do I catch an exception?"}, headers=h)
            refused = client.post("/ask", json={"question": "How do I undo my last commit?"})
            streamed = client.post("/ask/stream", json={"question": "How do I undo my last commit?"}, headers=h)
            spec_doc = client.get("/openapi.json").json()
            state = app_module.app.state
            assert state.stream_client.timeout == state.client.timeout  # one LLM_TIMEOUT for both
    sys.modules.pop("assistant", None)
    assert health.json() == {"status": "ok", "version": "dev"}
    assert json.dumps(health.json()) in LESSON or str(health.text) in LESSON
    assert answer.text in LESSON, answer.text
    assert empty.status_code == 422 and empty.text in LESSON, empty.text
    assert failed.status_code == 502 and failed.text in LESSON
    assert refused.status_code == 401 and refused.text in LESSON
    assert "www-authenticate: Bearer" in LESSON and refused.headers["www-authenticate"] == "Bearer"
    events = streamed.text.split("\n\n")
    assert "\n\n".join(events[:3]) in LESSON
    assert events[-2] in LESSON  # the done event
    assert "text/event-stream" in streamed.headers["content-type"]
    assert set(spec_doc["paths"]) == {"/health", "/ask", "/ask/stream"}
    # the provider's message is in the fake's script, and printed on the server's side in the lesson
    assert "The model API failed: the model API answered 503: The model is overloaded." in LESSON
