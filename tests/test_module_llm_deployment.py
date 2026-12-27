"""llm-deployment: the module's checks, the given code, the reference image, and the lesson.

Most checks only read files (the Dockerfile, compose.yaml, render.yaml, the workflow), or run the
learner's smoke.py against a stand-in server, so the many likely-mistake variants run the task
checks in-process (`run_checks`). Task 2's checks start the learner's db service with Docker,
once per test process. A few tests go through `course check`, and one builds the reference image.
Each mistake variant keeps every other file right (via llm_deployment.files), so the check for
the mistaken task is the one that fails and explains itself.
"""

import ast
import importlib.util
import os
import io
import json
import re
import shutil
import subprocess
import sys
import time
import tomllib
import uuid
from contextlib import redirect_stdout
from pathlib import Path

import httpx
import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_deployment as sol

from course.fake_llm import load_script
from course.testing import FriendlyFailure, fake_llm

SLUG = "llm-deployment"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
TITLES = {1: "A production image", 2: "The full stack in Compose", 3: "Deploy to Render",
          4: "A deploy workflow", 5: "The real deployment and its smoke test",
          6: "Run your evals after a deploy"}


def docker_works() -> bool:
    try:
        return subprocess.run(["docker", "info"], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


DOCKER = docker_works()
needs_docker = pytest.mark.skipif(not DOCKER, reason="Docker isn't running on this machine")


def swap(text, old, new):
    """text with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in text, old
    return text.replace(old, new)


def quiet(func, *args, **kwargs):
    with redirect_stdout(io.StringIO()):
        return func(*args, **kwargs)


@pytest.fixture(scope="module")
def checks():
    checks = load_checks(MODULE)
    yield checks
    checks.close()  # Task 2's database, if a test started one (xdist workers skip atexit)


# ---------------------------------------------------------------------------------------------
# Running the task checks in-process, against a workspace with one version of the files


@pytest.fixture(scope="module")
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"llm_deployment_{f.stem}", f)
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
def workspace(tmp_path, monkeypatch):
    """A learner's repo, as far as the checks look: the starter in work/<slug>/, committed."""
    shutil.copytree(MODULE / "starter", tmp_path / "work" / SLUG)
    (tmp_path / ".gitignore").write_text(".env\n")
    git(tmp_path, "init", "-q", "-b", "main")
    commit_all(tmp_path, "start")
    monkeypatch.setenv("COURSE_WORK_ROOT", str(tmp_path))
    monkeypatch.setenv("COURSE_WORK_DIR", str(tmp_path / "work" / SLUG))
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    return tmp_path


def put(workspace, task=6, record=True, **changes):
    """Every file as it is after `task`, with `changes`, committed (and a deploy_run.json)."""
    sol.write(workspace, sol.files(task, **changes))
    commit_all(workspace, f"Task {task}")
    if record and task >= 5:
        sol.write_deploy_run(workspace)


def run_checks(task_modules, tasks, only=None):
    """{task: [(test name, message or None)]}, running each task's checks in-process."""
    results = {}
    for task in tasks:
        results[task] = []
        for name, func in vars(task_modules[task]).items():
            if not (name.startswith("test_") and callable(func)) or (only and name not in only):
                continue
            try:
                quiet(func)
                results[task].append((name, None))
            except FriendlyFailure as failure:
                results[task].append((name, failure.friendly))
    return results


def failures(results, task):
    return [message for _, message in results[task] if message is not None]


NO_DOCKER_TASKS = (1, 3, 4, 5, 6)


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert title == TITLES[int(number)]
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task6_run_your_evals_after_a_deploy.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name, stub in sol.STORE_STUBS.items():
        assert sol.STORE_STARTER.count(stub) == 1, name
        assert "raise NotImplementedError" in stub, name
    for name, stub in sol.SMOKE_STUBS.items():
        assert sol.SMOKE_STARTER.count(stub) == 1, name
        assert "raise NotImplementedError" in stub, name
    assert sol.INDEX_STARTER.count(sol.INDEX_STUB) == 1
    assert sol.APP_STARTER.count(sol.VERSION_STUB) == 1
    assert sorted(p.name for p in (MODULE / "starter").iterdir()) == [
        ".env.example", "app.py", "assistant.py", "index.py", "smoke.py", "store.py"]


def test_starter_assistant_is_the_shared_one():
    assert (MODULE / "starter/assistant.py").read_bytes() == (
        ROOT / "tests/assistant_base/assistant.py").read_bytes()


def test_the_fake_script_has_the_shared_rules():
    base = json.loads((ROOT / "tests/assistant_base/fake_llm.json").read_text())
    ours = json.loads(SCRIPT.read_text())
    names = [rule["name"] for rule in ours["rules"]]
    for rule in base["rules"]:
        assert rule in ours["rules"], rule["name"]
    assert len(names) == len(set(names))


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in [*MODULE.rglob("*"), ROOT / "tests/solutions/llm_deployment.py", Path(__file__)]:
        if f.is_file() and "__pycache__" not in f.parts:
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    example = (MODULE / "starter/.env.example").read_text()
    assert "LLM_API_KEY=course-test-key" in example
    assert "ASSISTANT_MIN_SCORE" not in example


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name
    for heading in ("## Functions", "## Try your functions", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_curriculum_entry():
    data = tomllib.loads((ROOT / "curriculum.toml").read_text())
    entry = next(m for m in data["module"] if m["slug"] == SLUG)
    assert entry["requires"] == ["llm-api"] and entry["needs_models"] is True
    assert "live" not in entry and entry["check_timeout"] >= 300


def test_script_loads_and_every_rule_is_reached():
    script = load_script(SCRIPT)
    used = set()
    with fake_llm(SCRIPT) as server, httpx.Client(
            base_url=server.base_url, headers={"Authorization": f"Bearer {KEY}"}) as client:
        for rule in script["rules"]:
            when = rule["when"]
            messages = [{"role": "user", "content": when["last_user"]}]
            if "any_message" in when:
                messages.insert(0, {"role": "system", "content": f"Lessons:\n{when['any_message']}"})
            client.post("/chat/completions", json={"model": "course-model", "messages": messages})
        client.post("/chat/completions", json={"model": "course-model",
                                               "messages": [{"role": "user", "content": "Hi?"}]})
        used |= {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in script["rules"]} | {"default"}
    assert names - used == set(), names - used


def test_lesson_links_no_later_module():
    """Modules 45-49 are built alongside this one: name them by title, never link them."""
    for slug in ("llm-observability", "llm-reliability", "llm-safety", "llm-api",
                 "llm-model-serving"):
        assert f"../{slug}/" not in LESSON, slug
    for link in re.findall(r"\]\(\.\./([\w-]+)/", LESSON):
        assert (ROOT / "modules" / link / "lesson.md").is_file(), link


def test_lesson_project_files_are_the_reference():
    """The lesson's code blocks for the files the learner writes are the reference's, word for word."""
    blocks = re.findall(r"```(?:toml|dockerfile|yaml|text|python)\n(.*?)```", LESSON, re.DOTALL)
    for name, text in (("pyproject.toml", sol.PYPROJECT), ("Dockerfile", sol.DOCKERFILE),
                       (".dockerignore", sol.DOCKERIGNORE), ("compose.yaml", sol.COMPOSE),
                       ("render.yaml", sol.RENDER_YAML), ("deploy.yml", sol.DEPLOY_YML)):
        assert text in blocks, name


def test_given_code_follows_the_contract():
    """app.py: /health never touches the database (Render asks it every few seconds, and Neon
    would never sleep); the key is compared in constant time; the version comes from Task 3."""
    tree = ast.parse(sol.APP_STARTER)
    health = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "health")
    source = ast.get_source_segment(sol.APP_STARTER, health)
    assert "store" not in source and "psycopg" not in source
    assert "secrets.compare_digest" in sol.APP_STARTER
    assert "RENDER_GIT_COMMIT" in sol.VERSION and "RENDER_GIT_COMMIT" not in sol.VERSION_STUB


# ---------------------------------------------------------------------------------------------
# The reference, in-process (the checks that need no Docker), and each task's version


def test_reference_passes_the_checks_that_need_no_docker(task_modules, workspace):
    put(workspace)
    results = run_checks(task_modules, NO_DOCKER_TASKS)
    for task in NO_DOCKER_TASKS:
        assert failures(results, task) == [], (task, failures(results, task))
        assert results[task], task


def test_task_versions_explain_whats_next(task_modules, workspace):
    """After Task 3, Task 4's workflow isn't there; after Task 4, smoke.py isn't written."""
    put(workspace, task=3)
    results = run_checks(task_modules, (1, 3, 4))
    assert not failures(results, 1) and not failures(results, 3)
    assert any("There's no .github/workflows/deploy.yml yet" in m for m in failures(results, 4))
    put(workspace, task=4)
    results = run_checks(task_modules, (4, 5))
    assert not failures(results, 4)
    messages = failures(results, 5)
    assert any("wait_until_up() isn't written yet" in m for m in messages), messages
    assert any("There's no work/llm-deployment/deploy_run.json yet" in m for m in messages), messages


def test_unquoted_off_and_a_full_sha_pin_pass(task_modules, workspace):
    """YAML reads a bare off as false: both mean "don't deploy by yourself"."""
    sha = "08c6903cd8c0fde910a37f88322edcfb5dd907a8"
    put(workspace, render=swap(sol.RENDER_YAML, 'autoDeployTrigger: "off"', "autoDeployTrigger: off"),
        workflow=swap(sol.DEPLOY_YML_EVALS, "actions/checkout@v7", f"actions/checkout@{sha}"))
    results = run_checks(task_modules, (3, 4))
    assert not failures(results, 3) and not failures(results, 4), results


# ---------------------------------------------------------------------------------------------
# Task 1 mistakes (files only)

P, D, I = sol.PYPROJECT, sol.DOCKERFILE, sol.DOCKERIGNORE
CMD = 'CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}"]'
TASK1_MISTAKES = {
    "torch": (dict(pyproject=swap(P, '"httpx>=0.29.0",', '"httpx>=0.29.0",\n    "torch>=2.9",')),
              "The service doesn't need it"),
    "plain_psycopg": (dict(pyproject=swap(P, "psycopg[binary]", "psycopg")), "lists plain psycopg"),
    "no_dotenv": (dict(pyproject=swap(P, '    "python-dotenv>=1.2.4",\n', "")),
                  "missing python-dotenv"),
    "stale_lock": (dict(lock=sol.uv_lock({k: v for k, v in sol.LOCKED.items() if k != "httpx"})),
                   "uv.lock doesn't have httpx"),
    "course_lock": (dict(lock=sol.uv_lock({**sol.LOCKED, "torch": "2.10.0"})),
                    "Did you run `uv lock` in the course folder"),
    "one_stage": (dict(dockerfile="FROM python:3.12.16-slim\nCOPY . .\nRUN pip install .\n" + CMD + "\n"),
                  "The Dockerfile has one stage"),
    "full_python": (dict(dockerfile=swap(D, "FROM python:3.12.16-slim\nRUN", "FROM python:3.12.16\nRUN")),
                    "the full image of about 400 MB"),
    "python_latest": (dict(dockerfile=swap(D, "FROM python:3.12.16-slim\nRUN", "FROM python\nRUN")),
                      "Pin the exact version"),
    "uv_latest": (dict(dockerfile=swap(D, "uv:0.14.0", "uv:latest")), "Pin the version"),
    "uv_pip": (dict(dockerfile=swap(D, "uv sync --locked --no-dev --no-install-project",
                                    "uv pip install --system -r pyproject.toml")),
               "which ignores uv.lock"),
    "not_locked": (dict(dockerfile=swap(D, "uv sync --locked", "uv sync")), "has no --locked"),
    "no_venv_copy": (dict(dockerfile=swap(D, "COPY --from=build /app/.venv /app/.venv\n", "")),
                     "doesn't copy the installed packages"),
    "no_code": (dict(dockerfile=swap(D, "COPY app.py assistant.py store.py ./\n", "")),
                "never copies your code"),
    "no_store": (dict(dockerfile=swap(D, "COPY app.py assistant.py store.py", "COPY app.py assistant.py")),
                 "doesn't copy store.py"),
    "root": (dict(dockerfile=swap(D, "USER app\n", "")), "never switches away from root"),
    "user_root": (dict(dockerfile=swap(D, "USER app\n", "USER root\n")), "which is root"),
    "secret_env": (dict(dockerfile=swap(D, "PYTHONUNBUFFERED=1",
                                        "PYTHONUNBUFFERED=1 DATABASE_URL=postgresql://db/postgres")),
                   "The Dockerfile sets a secret"),
    "copy_env": (dict(dockerfile=swap(D, "COPY app.py", "COPY .env ./\nCOPY app.py")),
                 "copies .env into the image"),
    "no_healthcheck": (dict(dockerfile=re.sub(r"HEALTHCHECK.*?\n  CMD .*?\n", "", D, flags=re.S)),
                       "has no HEALTHCHECK"),
    "curl_healthcheck": (dict(dockerfile=re.sub(r"  CMD python -c .*\n",
                                                "  CMD curl -f http://127.0.0.1:10000/health\n", D)),
                         "has neither"),
    "localhost": (dict(dockerfile=swap(D, CMD, CMD.replace("--host 0.0.0.0 ", ""))),
                  "Render's traffic never gets in"),
    "port_8000": (dict(dockerfile=swap(D, CMD, CMD.replace("${PORT:-10000}", "8000"))),
                  "Render tells the server which port to use"),
    "json_form": (dict(dockerfile=swap(D, CMD, 'CMD ["uvicorn", "app:app", "--host", "0.0.0.0", '
                                              '"--port", "${PORT:-10000}"]')),
                  "JSON form, which runs no shell"),
    "no_default": (dict(dockerfile=swap(D, CMD, CMD.replace("${PORT:-10000}", "$PORT"))),
                   "with no default"),
    "no_exec": (dict(dockerfile=swap(D, CMD, CMD.replace("exec ", ""))),
                "Start uvicorn with exec in front"),
    "ignore_no_env": (dict(dockerignore=swap(I, ".env\n.env.*\n", "")), "doesn't keep .env out"),
    # .env.* matches .env.production, never .env itself (Docker's patterns, like the shell's).
    "ignore_env_star_only": (dict(dockerignore=swap(I, ".env\n.env.*\n", ".env.*\n")),
                             "doesn't keep .env out"),
    "ignore_no_venv": (dict(dockerignore=swap(I, ".venv\n", "")), "doesn't keep .venv out"),
}


@pytest.mark.parametrize("name", TASK1_MISTAKES)
def test_task1_mistake_gets_its_own_message(task_modules, workspace, name):
    changes, message = TASK1_MISTAKES[name]
    put(workspace, task=1, **changes)
    messages = failures(run_checks(task_modules, (1,)), 1)
    assert any(message in m for m in messages), messages


def test_copy_flags_in_any_order_pass(task_modules, workspace):
    """--chown before --from is the same COPY (the blind learner wrote it that way)."""
    put(workspace, task=1, dockerfile=swap(D, "COPY --from=build /app/.venv /app/.venv",
                                           "COPY --chown=app:app --from=build /app/.venv /app/.venv"))
    assert not failures(run_checks(task_modules, (1,)), 1)


def test_shell_form_cmd_with_exec_passes(task_modules, workspace):
    put(workspace, task=1, dockerfile=swap(D, CMD, "CMD exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}"))
    assert not failures(run_checks(task_modules, (1,)), 1)


# ---------------------------------------------------------------------------------------------
# Task 2: compose.yaml mistakes (read, nothing started)

C = sol.COMPOSE
COMPOSE_MISTAKES = {
    "image_not_build": (swap(C, "    build: .", "    image: course-assistant"), "uses a ready-made image:"),
    "depends_list": (swap(C, "    depends_on:\n      db:\n        condition: service_healthy",
                          "    depends_on:\n      - db"), "only waits for db's container to START"),
    "no_depends": (swap(C, "    depends_on:\n      db:\n        condition: service_healthy\n", ""),
                   "api doesn't wait for db"),
    "localhost_url": (swap(C, "@db:5432", "@localhost:5432"), "Inside a container, localhost is"),
    "host_port": (swap(C, "@db:5432", "@db:5433"), "Between containers it's Postgres's"),
    "password_in_url": (swap(C, "postgres:${POSTGRES_PASSWORD}@db", "postgres:hunter2@db"),
                        "has the password written in compose.yaml"),
    "wrong_target": (swap(C, "127.0.0.1:8000:10000", "127.0.0.1:8000:8000"), "but the server listens on 10000"),
    "no_dimensions": (swap(C, '      LLM_EMBED_DIMENSIONS: "768"\n', ""), "has no LLM_EMBED_DIMENSIONS"),
    "fake_dimensions": (swap(C, 'LLM_EMBED_DIMENSIONS: "768"', 'LLM_EMBED_DIMENSIONS: "384"'),
                        'write LLM_EMBED_DIMENSIONS: "768"'),
    "no_env_file": (swap(C, "    env_file:\n      - path: ../../.env\n        required: false\n", ""),
                    "api never gets your real provider's settings"),
    "plain_postgres": (swap(C, "pgvector/pgvector:pg17", "postgres:17"), "plain Postgres"),
    "db_password": (swap(C, "      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}", "      POSTGRES_PASSWORD: hunter2"),
                    "db's POSTGRES_PASSWORD is written in compose.yaml"),
    "no_healthcheck": (re.sub(r"    healthcheck:.*?retries: 15\n", "", C, flags=re.S),
                       "db has no health check"),
    "no_volume": (swap(C, "    volumes:\n      - pgdata:/var/lib/postgresql/data\n", ""),
                  "keeps its data in no named volume"),
    "no_api": (C.split("  db:")[0].replace("  api:", "  web:") + "  db:" + C.split("  db:")[1],
               "has no service called api"),
}


def test_reference_compose_passes(task_modules, workspace):
    put(workspace, task=2)
    assert not failures(run_checks(task_modules, (2,), only={"test_compose_file"}), 2)


@pytest.mark.parametrize("name", COMPOSE_MISTAKES)
def test_compose_mistake_gets_its_own_message(task_modules, workspace, name):
    compose, message = COMPOSE_MISTAKES[name]
    put(workspace, task=2, compose=compose)
    messages = failures(run_checks(task_modules, (2,), only={"test_compose_file"}), 2)
    assert any(message in m for m in messages), messages


# ---------------------------------------------------------------------------------------------
# Task 2: store.py and index.py mistakes (Docker: one database per test process)

CT, AC, SE, IX = sol.CREATE_TABLE, sol.ADD_CHUNKS, sol.SEARCH, sol.INDEX
STARTER_SEARCH = re.search(r"def search\(.*?\n(?=\S)|def search\(.*", (MODULE / "starter" / "store.py").read_text(),
                           flags=re.S).group(0)
PYTHON_RANKING = swap(STARTER_SEARCH, "    raise NotImplementedError", """    import math
    names = ["id", "lesson", "title", "track", "text"]
    rows = conn.execute("SELECT id, lesson, title, track, text, embedding::text FROM chunks").fetchall()
    def score(text):
        e = [float(x) for x in text.strip("[]").split(",")]
        dot = sum(a * b for a, b in zip(e, vector))
        return dot / (math.sqrt(sum(a * a for a in e)) * math.sqrt(sum(b * b for b in vector)))
    found = [{**dict(zip(names, row[:5])), "score": score(row[5])} for row in rows]
    return sorted(found, key=lambda r: -r["score"])[:k]""")
STORE_MISTAKES = {
    "no_extension": (dict(create_table=swap(CT, '    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")\n', "")),
                     None, "the vector type doesn't exist yet"),
    "fixed_size": (dict(create_table=swap(CT, "vector({int(dimensions)})", "vector(384)")), None,
                   "should be vector(256)"),
    "not_if_not_exists": (dict(create_table=swap(CT, "CREATE TABLE IF NOT EXISTS", "CREATE TABLE")), None,
                          "CREATE TABLE IF NOT EXISTS"),
    "placeholder_size": (dict(create_table=swap(swap(CT, "vector({int(dimensions)})", "vector(%s)"),
                                                '    """)', '    """, (dimensions,))')),
                         None, "can't be a %s"),
    "no_on_conflict": (dict(add_chunks=swap(AC, " ON CONFLICT (id) DO NOTHING", "")), None,
                       "ON CONFLICT (id) DO NOTHING"),
    "list_not_vector": (dict(search=SE.replace("%(v)s::vector", "%(v)s")), None,
                        "operator does not exist: vector <=> double precision[]"),
    "euclidean": (dict(search=SE.replace("<=>", "<->")), None, "the straight-line (Euclidean) distance"),
    "distance_as_score": (dict(search=swap(SE, "1 - (embedding <=> %(v)s::vector) AS score",
                                           "embedding <=> %(v)s::vector AS score")), None, "the distance"),
    "desc": (dict(search=swap(SE, "::vector LIMIT", "::vector DESC LIMIT")), None, "the LEAST similar chunks"),
    "embeds_again": ({}, swap(IX, '''    have = {row[0] for row in conn.execute("SELECT id FROM chunks")}
    new = [chunk for chunk in chunks if chunk["id"] not in have]''', "    new = chunks"),
                     "embedded"),
    "index_fixed_size": ({}, swap(IX, 'store.create_table(conn, settings["embed_dimensions"])',
                                  "store.create_table(conn, 384)"), "The size comes from the settings"),
    # Without embed()'s 4th argument the real model sends its full size (3072 for Gemini): the
    # check's run, at 256, shows the same mismatch, and the message names the argument.
    "embed_no_dimensions": ({}, swap(IX, ',\n                              settings["embed_dimensions"])', ")"),
                            "as assistant.embed()'s 4th argument"),
    # Ranking in Python under the starter's docstring, which mentions <=>.
    "ranks_in_python": (dict(search=PYTHON_RANKING), None, "isn't ranking in SQL"),
}


@needs_docker
@pytest.mark.parametrize("name", STORE_MISTAKES)
def test_store_mistake_gets_its_own_message(task_modules, workspace, name):
    store, index, message = STORE_MISTAKES[name]
    put(workspace, task=2, store=sol.build_store(**{**sol.STORE_PARTS, **store}),
        index=sol.build_index(index or IX))
    messages = failures(run_checks(task_modules, (2,)), 2)
    assert any(message in m for m in messages), messages


@needs_docker
def test_reference_store_passes_task_2(task_modules, workspace):
    put(workspace, task=2)
    results = run_checks(task_modules, (2,))
    assert not failures(results, 2), failures(results, 2)
    assert len(results[2]) == 6


# ---------------------------------------------------------------------------------------------
# Task 3: render.yaml and /health

R = sol.RENDER_YAML
RENDER_MISTAKES = {
    "auto_deploy": (dict(render=swap(R, '    autoDeployTrigger: "off"\n', "")), "deploys every push itself"),
    "no_plan": (dict(render=swap(R, "    plan: free\n", "")), "Write plan: free"),
    "python_runtime": (dict(render=swap(R, "runtime: docker", "runtime: python")), "Write runtime: docker"),
    "no_root": (dict(render=swap(R, "    rootDir: work/llm-deployment\n", "")), "write rootDir: work/llm-deployment"),
    "no_health": (dict(render=swap(R, "    healthCheckPath: /health\n", "")), "Write healthCheckPath"),
    "secret_value": (dict(render=swap(R, "      - key: LLM_API_KEY\n        sync: false",
                                      "      - key: LLM_API_KEY\n        value: replace-me")),
                     "gives LLM_API_KEY a value"),
    "no_sync": (dict(render=swap(R, "      - key: DATABASE_URL\n        sync: false", "      - key: DATABASE_URL")),
                "DATABASE_URL has no sync: false"),
    "no_keys_var": (dict(render=swap(R, "      - key: ASSISTANT_API_KEYS\n        sync: false\n", "")),
                    "render.yaml has no ASSISTANT_API_KEYS"),
    "full_size": (dict(render=swap(R, 'value: "768"', 'value: "3072"')), "It must be \"768\""),
    "ollama": (dict(render=swap(R, "https://generativelanguage.googleapis.com/v1beta/openai/",
                                "http://localhost:11434/v1")), "Render's servers can't reach a model"),
    "version_stub": (dict(app=sol.build_app(None)), "still says version \"dev\""),
}


@pytest.mark.parametrize("name", RENDER_MISTAKES)
def test_task3_mistake_gets_its_own_message(task_modules, workspace, name):
    changes, message = RENDER_MISTAKES[name]
    put(workspace, task=3, **changes)
    messages = failures(run_checks(task_modules, (3,)), 3)
    assert any(message in m for m in messages), messages


def test_uncommitted_render_yaml_is_explained(task_modules, workspace):
    put(workspace, task=2)
    sol.write(workspace, {f"{sol.WORK}/render.yaml": R})
    messages = failures(run_checks(task_modules, (3,)), 3)
    assert any("render.yaml isn't committed yet" in m for m in messages), messages


def test_a_committed_env_file_fails_task_3(task_modules, workspace):
    put(workspace, task=3)
    env = workspace / sol.WORK / ".env"
    env.write_text((MODULE / "starter/.env.example").read_text())
    git(workspace, "add", "-f", str(env))
    commit_all(workspace, "oops")
    messages = failures(run_checks(task_modules, (3,)), 3)
    assert any(f"Git is tracking {sol.WORK}/.env" in m for m in messages), messages


# ---------------------------------------------------------------------------------------------
# Task 4: the workflow

W = sol.DEPLOY_YML_REAL
WORKFLOW_MISTAKES = {
    "no_needs": (swap(W, "    needs: test\n", ""), "doesn't wait for test"),
    "one_job": (swap(W, "      - name: The service's logs\n        if: always()\n        run: docker logs api || true\n\n"
                        "  deploy:\n    needs: test\n    runs-on: ubuntu-latest\n    timeout-minutes: 15\n"
                        "    env:\n      SERVICE_URL: https://course-assistant-x1y2.onrender.com\n    steps:\n",
                     "      - name: The service's logs\n        if: always()\n        run: docker logs api || true\n\n"),
                "both tests and deploys"),
    "hook_written": (swap(W, '"${RENDER_DEPLOY_HOOK_URL}&ref=${GITHUB_SHA}"',
                          '"https://api.render.com/deploy/srv-example?key=example&ref=${GITHUB_SHA}"'),
                     "has the deploy hook's URL written in it"),
    "llm_secret": (swap(W, "      ASSISTANT_API_KEY: ci-only-key\n",
                        "      ASSISTANT_API_KEY: ci-only-key\n      LLM_API_KEY_REAL: ${{ secrets.LLM_API_KEY }}\n"),
                   "uses secrets.LLM_API_KEY"),
    "unpinned": (swap(W, "astral-sh/setup-uv@v7\n        with:\n          enable-cache: true\n          python-version: \"3.12\"\n\n      - name: Install\n",
                      "astral-sh/setup-uv@main\n        with:\n          enable-cache: true\n          python-version: \"3.12\"\n\n      - name: Install\n"),
                 "follows main"),
    "no_wait": (re.sub(r"      - name: Wait until Render serves this commit\n.*?exit 1\n\n", "", W, flags=re.S),
                "never waits for Render to serve this commit"),
    "smoke_without_key": (swap(W, "        env:\n          ASSISTANT_API_KEY: ${{ secrets.ASSISTANT_API_KEY }}\n", ""),
                          "needs the service's key"),
    "no_background": (swap(W, "fake-llm llm-deployment --background", "fake-llm llm-deployment"),
                      "without --background"),
    "no_retrieval": (swap(W, "uv sync --frozen --group retrieval", "uv sync --frozen"), "without the retrieval"),
    "no_build": (swap(W, "      - name: Build the image\n        run: docker build -t course-assistant work/llm-deployment\n\n", ""),
                 "never builds the image"),
    # The lesson's workflow, copied as it is: its address is a placeholder.
    "placeholder_url": (sol.DEPLOY_YML, "with your service's real name"),
    "no_db": (swap(W, "      - name: Start the database\n        run: docker compose up -d --wait db\n"
                      "        working-directory: work/llm-deployment\n\n", ""),
              "never starts the database"),
    "no_index": (swap(W, "      - name: Index the lessons\n        run: uv run --no-sync python "
                         "work/llm-deployment/index.py\n\n", ""), "never runs index.py"),
    "no_service": (re.sub(r"      - name: Start the service, from the image\n.*?course-assistant\n\n", "", W,
                          flags=re.S), "never starts the service"),
    "secret_in_test": (swap(W, "      ASSISTANT_API_KEY: ci-only-key\n", "      ASSISTANT_API_KEY: ${{ secrets.ASSISTANT_API_KEY }}\n"),
                       "keep secrets in the deploy job only"),
    "no_push": (swap(W, "on:\n  push:\n    branches: [main]\n    paths:\n      - \"work/llm-deployment/**\"\n"
                        "      - \"!work/llm-deployment/deploy_run.json\"\n"
                        "      - \".github/workflows/deploy.yml\"\n  workflow_dispatch:\n", "on:\n  workflow_dispatch:\n"),
                "doesn't run on push"),
}


@pytest.mark.parametrize("name", WORKFLOW_MISTAKES)
def test_task4_mistake_gets_its_own_message(task_modules, workspace, name):
    workflow, message = WORKFLOW_MISTAKES[name]
    put(workspace, task=4, workflow=workflow)
    messages = failures(run_checks(task_modules, (4,)), 4)
    assert any(message in m for m in messages), messages


# ---------------------------------------------------------------------------------------------
# Tasks 5 and 6: smoke.py, against the checks' stand-in server

WU, CR, CA, RE = sol.WAIT_UNTIL_UP, sol.CHECK_REFUSED, sol.CHECK_ANSWER, sol.RUN_EVALS
SMOKE_MISTAKES = {
    "no_backoff": (dict(wait_until_up=swap(WU, "        pause = min(pause * 2, LONGEST_PAUSE)\n", "")),
                   5, "it should pause"),
    "no_cap": (dict(wait_until_up=swap(WU, "min(pause * 2, LONGEST_PAUSE)", "pause * 2")), 5, "it should pause"),
    "never_gives_up": (dict(wait_until_up=swap(WU, '''        if time.monotonic() - started + pause > wait:
            got = response.status_code if response is not None else "no answer"
            raise SmokeError(f"GET /health didn't answer 200 within {wait} seconds (last: {got}).")
''', "")), 5, "never gives up"),
    "none_crash": (dict(wait_until_up=swap(WU, "if response is not None and response.status_code == 200:",
                                           "if response.status_code == 200:")), 5, "crashed when nothing answered"),
    "seconds_from_last_try": (dict(wait_until_up=swap(WU, "return time.monotonic() - started, health",
                                                      "return 0.0, health")), 5, "Measure from before the first try"),
    "refused_with_key": (dict(check_refused=swap(CR, 'service.call("POST", "/ask", body=',
                                                 'service.call("POST", "/ask", auth=True, body=')),
                         5, "check_refused() sent the key"),
    "refused_never_raises": (dict(check_refused=swap(CR, '''    if status != 401:
        raise SmokeError(f"POST /ask without a key got {status or 'no answer'}, not 401.")
    return {"status": 401, "detail": response.json().get("detail")}''', '''    return {"status": status, "detail": response.json().get("detail")}''')),
                             5, "open to anyone"),
    "whole_answer": (dict(check_answer=swap(CA, 'reply["answer"][:200]', 'reply["answer"]')), 5,
                     "kept the whole answer"),
    "no_citations_ok": (dict(check_answer=swap(CA, '''    if not reply.get("citations"):
        raise SmokeError(f"POST /ask answered with no citations: {reply.get('answer', '')[:200]!r}")
''', "")), 5, "an answer with no citations"),
    "evals_exact_lesson": (dict(run_evals=swap(RE, 'citation.split("#")[0] == lesson', "citation == lesson")),
                           6, "the share that passed"),
    "evals_never_raise": (dict(run_evals=swap(RE, '''    if score < threshold:
        raise SmokeError(f"the evals scored {score:.0%}, under the threshold of {threshold:.0%}.")
''', "")), 6, "under EVAL_THRESHOLD"),
}


@pytest.mark.parametrize("name", SMOKE_MISTAKES)
def test_smoke_mistake_gets_its_own_message(task_modules, workspace, name):
    parts, task, message = SMOKE_MISTAKES[name]
    put(workspace, task=6, smoke=sol.build_smoke(**{**sol.SMOKE_PARTS, **parts}))
    messages = failures(run_checks(task_modules, (task,)), task)
    assert any(message in m for m in messages), messages


def test_evals_left_out_of_the_workflow_fail_task_6_only(task_modules, workspace):
    put(workspace, task=6, workflow=sol.DEPLOY_YML_REAL)
    results = run_checks(task_modules, (4, 6))
    assert not failures(results, 4)
    assert any("doesn't run the evals" in m for m in failures(results, 6)), results


def test_a_record_of_a_local_run_fails_task_5(task_modules, workspace):
    put(workspace, task=5, record=False)
    sha = git(workspace, "rev-parse", "HEAD").strip()
    sol.write_deploy_run(workspace, sol.deploy_record(sha, url="http://127.0.0.1:8000"))
    messages = failures(run_checks(task_modules, (5,), only={"test_your_deployment"}), 5)
    assert any("Your committed work/llm-deployment/deploy_run.json is from a run against "
               "http://127.0.0.1:8000" in m for m in messages), messages


def test_an_uncommitted_local_record_is_refused_before_commit(task_modules, workspace):
    """The blind learner ran smoke.py locally, then was told to commit that record."""
    put(workspace, task=5, record=False)
    sha = git(workspace, "rev-parse", "HEAD").strip()
    sol.write_deploy_run(workspace, sol.deploy_record(sha, url="http://127.0.0.1:8000"), commit=False)
    messages = failures(run_checks(task_modules, (5,), only={"test_your_deployment"}), 5)
    assert any("so don't commit it" in m for m in messages), messages
    assert not any("git commit" in m for m in messages), messages


def test_a_local_run_after_a_committed_render_record_says_how_to_get_it_back(task_modules, workspace):
    put(workspace, task=5)
    sha = git(workspace, "rev-parse", "HEAD").strip()
    sol.write_deploy_run(workspace, sol.deploy_record(sha, url="http://127.0.0.1:8000"), commit=False)
    messages = failures(run_checks(task_modules, (5,), only={"test_your_deployment"}), 5)
    assert any("git restore work/llm-deployment/deploy_run.json" in m for m in messages), messages


def test_the_smoke_test_never_writes_the_key(checks, workspace, monkeypatch):
    """The real smoke.py, end to end, against the stand-in: the record holds no key."""
    put(workspace, task=6)
    smoke = workspace / sol.WORK / "smoke.py"
    with checks.StandIn(health=[(200, {"status": "ok", "version": "abc"})],
                        answers={"How do I undo my last commit?": (200, checks.GOOD_ANSWER)}) as standin:
        monkeypatch.setenv("ASSISTANT_API_KEY", "smoke-key")
        r = subprocess.run([sys.executable, str(smoke), standin.url], capture_output=True, text=True,
                           cwd=workspace, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Every check passed" in r.stdout
    record = (workspace / sol.WORK / "deploy_run.json").read_text()
    assert "smoke-key" not in record
    assert json.loads(record)["requests"][0]["path"] == "/health"


# ---------------------------------------------------------------------------------------------
# Through `course check` (Docker: Task 2 starts the learner's db)


def check(learner):
    return course(learner, "check", SLUG)


@needs_docker
def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner, task=6)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    for task, title in TITLES.items():
        assert title in r.stdout, title
    assert "Task 6 (optional): Run your evals after a deploy" in r.stdout


@needs_docker
def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve(learner, task=5)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "run_evals() isn't written yet" in r.stdout, r.stdout


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "✗ Task 1: A production image" in r.stdout, r.stdout
    assert "There's no work/llm-deployment/pyproject.toml yet" in r.stdout, r.stdout
    assert "There's no work/llm-deployment/Dockerfile yet" in r.stdout, r.stdout
    assert "· Task 2: The full stack in Compose  (after the task above)" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# The reference image, built for real: small, not root, on Render's PORT, healthy


@needs_docker
def test_reference_image_builds_small_runs_as_a_user_and_honours_port(tmp_path):
    context = tmp_path / "service"
    context.mkdir()
    (context / "pyproject.toml").write_text(sol.PYPROJECT)
    for name in ("app.py", "assistant.py"):
        shutil.copy(MODULE / "starter" / name, context / name)
    (context / "store.py").write_text(sol.build_store(**sol.STORE_PARTS))
    (context / "Dockerfile").write_text(sol.DOCKERFILE)
    (context / ".dockerignore").write_text(sol.DOCKERIGNORE)
    (context / ".env").write_text("LLM_API_KEY=must-stay-out\n")
    subprocess.run(["uv", "lock", "--quiet"], cwd=context, check=True, timeout=300)
    tag = f"course-llm-deployment-test-{uuid.uuid4().hex[:8]}"
    name = tag + "-run"
    try:
        subprocess.run(["docker", "build", "-q", "-t", tag, str(context)], check=True,
                       capture_output=True, timeout=900)
        size = int(subprocess.run(["docker", "image", "inspect", tag, "--format", "{{.Size}}"],
                                  capture_output=True, text=True, check=True).stdout)
        assert size < 300_000_000, size
        inside = subprocess.run(["docker", "run", "--rm", tag, "sh", "-c",
                                 "id -u; ls -a /app; python -c 'import torch' 2>&1 | tail -1"],
                                capture_output=True, text=True, timeout=120).stdout
        uid, listing, torch = inside.split("\n", 1)[0], inside, inside.strip().splitlines()[-1]
        assert uid.strip() == "10001", inside
        assert ".env" not in listing.split() and "No module named 'torch'" in torch, inside
        subprocess.run(["docker", "run", "-d", "--name", name, "-p", "127.0.0.1::9999",
                        "-e", "PORT=9999", "-e", "LLM_BASE_URL=http://127.0.0.1:9/v1",
                        "-e", f"LLM_API_KEY={KEY}", "-e", "LLM_MODEL=course-model",
                        "-e", "LLM_EMBED_MODEL=course-embed", "-e", "ASSISTANT_API_KEYS=k1",
                        "-e", "DATABASE_URL=postgresql://postgres@127.0.0.1:1/none", tag],
                       check=True, capture_output=True, timeout=60)
        port = subprocess.run(["docker", "port", name, "9999"], capture_output=True, text=True,
                              check=True).stdout.split(":")[-1].strip()
        deadline, health = time.monotonic() + 60, None
        while time.monotonic() < deadline:
            try:
                health = httpx.get(f"http://127.0.0.1:{port}/health", timeout=2)
                break
            except httpx.TransportError:
                time.sleep(1)
        assert health is not None and health.json() == {"status": "ok", "version": "dev"}, health
        refused = httpx.post(f"http://127.0.0.1:{port}/ask", json={"question": "Hi?"}, timeout=5)
        assert refused.status_code == 401
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            state = subprocess.run(["docker", "inspect", name, "--format", "{{.State.Health.Status}}"],
                                   capture_output=True, text=True).stdout.strip()
            if state != "starting":
                break
            time.sleep(2)
        assert state == "healthy", state
        started = time.monotonic()
        subprocess.run(["docker", "stop", name], check=True, capture_output=True, timeout=30)
        assert time.monotonic() - started < 8, "uvicorn didn't get the stop signal (exec)"
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)
        subprocess.run(["docker", "rmi", "-f", tag], capture_output=True)


# ---------------------------------------------------------------------------------------------
# The lesson


def test_lesson_quotes_the_numbers_the_code_uses(checks):
    assert "768" in LESSON and "2000" in LESSON and "10000" in LESSON
    assert checks.GEMINI_URL in LESSON
    smoke = (MODULE / "starter/smoke.py").read_text()
    for name, value in (("WAIT", 180), ("FIRST_PAUSE", 2), ("LONGEST_PAUSE", 15)):
        assert re.search(rf"^{name} = {value}\b", smoke, re.MULTILINE), name


def test_lesson_python_i_examples_start_with_their_setup():
    for block in re.findall(r"```(?:text|python|console)\n(.*?)```", LESSON, re.DOTALL):
        if ">>> " in block:
            first = next(line for line in block.splitlines() if line.startswith(">>> "))
            assert first.startswith((">>> import", ">>> from", ">>> conn", ">>> service")), first


def test_lesson_reading_an_error_covers_the_likely_ones():
    section = LESSON.split("## Reading an error", 1)[1].split("\n## ", 1)[0]
    for words in ("vector <=> double precision[]", "8100", "Connection refused", "401", "402", "429",
                  "2000", "SQLSTATE 53000", "exec format error",
                  "HTTP 403: Resource not accessible by integration", "is from a run against",
                  "Re-run failed jobs"):
        assert words in section, words


def section_of(heading):
    return LESSON.split(heading, 1)[1].split("\n#", 1)[0]


def test_lesson_rollback_stops_the_pipeline_first():
    """Render's rollback only turns off automatic deploys; this service deploys through the hook,
    so the next push (or a re-run) would deploy the bad code again unless the workflow is off."""
    bad = LESSON.split("**A bad version is live.**", 1)[1].split("\n## ", 1)[0]
    assert "so a push\ndoesn't undo your rollback" not in LESSON
    assert bad.index("Disable\n     workflow") < bad.index("**Roll back.**") < bad.index("**Fix, then")
    for words in ("gh workflow disable deploy.yml", "the hook still works", "git revert",
                  "gh\n     workflow enable deploy.yml", "render.com/docs/rollbacks",
                  "doesn't undo anything"):
        assert words in bad, words


def test_lesson_closes_the_blind_learners_gaps():
    task2 = section_of("### Task 2:")
    assert 'settings["embed_dimensions"])`' in task2 and "4th argument" in task2
    task5 = section_of("### Task 5:")
    assert "The record to commit is this one" in task5 and "http://127.0.0.1:8000" in task5
    assert 'conn.execute("CREATE INDEX IF NOT EXISTS chunks_embedding_idx "' in LESSON
    assert "id        text PRIMARY KEY," in LESSON
    assert "**no rate limit and no spend\ncap**" in LESSON
    assert '-H "Authorization: Bearer change-me-too"' in section_of("## Try your functions")
    assert "stop it with Ctrl+C and start it\nagain" in LESSON
    assert "docker image inspect course-assistant --format '{{.Size}}'" in section_of("### Task 1:")
    assert "you make that one in Task 2" in section_of("### Task 1:")
    assert "New\nrepository secret" in LESSON and "New repository secret" in task_text(4)
    assert "up to 60\n  times" in LESSON and "$(seq 60)" in sol.DEPLOY_YML
    assert "`<your service>` with your service's name" in LESSON
    for words in ("0.25 CU-hours", "`ARG NAME`", "Each `-e NAME` with no", "Using CPython",
                  "GET /v1/models"):
        assert words in LESSON, words


def test_lesson_counts_geminis_quota_per_text():
    """Gemini's free tier counts each embedded text (100 a minute, 1,000 a day): the index is
    256 of them, not "3 requests", and a 429 that says "per day" means tomorrow."""
    assert "3 embedding requests" not in LESSON
    for n in (2, 3):
        text = task_text(n)
        assert "counts **each text** as one request: 256 of its 100 a minute and 1,000 a day" in text, n
        assert "(embeddings: 429, trying again in 30 s)" in text and "two or three minutes" in text, n
        assert '"per day", the day\'s 1,000 are used up: run it again tomorrow' in text, n
    assert "doesn't use the vectors the assistant cached in `.cache/assistant/`" in task_text(2)
    errors = section_of("## Reading an error")
    assert '1,000 a day (each text counts' in errors and 'says "per day"' in errors
    hints = (MODULE / "hints.md").read_text()
    assert "100 a minute and 1,000 a day" in hints and '"per day"' in hints


def task_text(n):
    return " ".join(section_of(f"### Task {n}:").split())


# ---------------------------------------------------------------------------------------------
# Failure output never shows the environment (or .env values)


def run_pytest_directly(env, *paths):
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                           "--tb=long", *map(str, paths)], env=env, cwd=MODULE / "tests",
                          capture_output=True, text=True, timeout=300)


def test_failure_output_never_shows_the_environment(tmp_path):
    """pytest's tracebacks print each frame's arguments, and os.environ's own frame is
    `self = environ({...})`: every variable, a Codespace's GITHUB_TOKEN and the learner's keys
    included. A guard: a learner file that crashes on os.environ["MISSING"], with keys in the
    environment and in .env, must not print them in the raw output (`course check --verbose`)."""
    secret = "planted-" + uuid.uuid4().hex
    # First, so it would be inside the part of environ({...}) pytest shows before truncating.
    base = {"AAA_PLANTED_TOKEN": secret, **{k: v for k, v in os.environ.items()
                                            if not k.startswith(("COURSE_", "PYTEST_"))}}
    base["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src"), base.get("PYTHONPATH", "")])
    work = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", work)
    git(tmp_path, "init", "-q", "-b", "main")
    commit_all(tmp_path, "start")
    (work / ".env").write_text(f"LLM_API_KEY={secret}\nASSISTANT_API_KEYS={secret}\n"
                               f"DATABASE_URL=postgresql://postgres:{secret}@127.0.0.1:5433/postgres\n")
    (work / "app.py").write_text('import os\nMISSING = os.environ["COURSE_NOT_SET_ANYWHERE"]\n'
                                 + (work / "app.py").read_text())
    graded = {**base, "COURSE_ROOT": str(ROOT), "COURSE_WORK_ROOT": str(tmp_path),
              "COURSE_WORK_DIR": str(work), "COURSE_MODULE_DIR": str(MODULE)}
    crashed = run_pytest_directly(graded, *sorted((MODULE / "tests").glob("test_task*.py")))
    assert "crashed while loading: KeyError" in crashed.stdout, redacted(crashed, secret)
    out = crashed.stdout + crashed.stderr
    assert "environ({" not in out and secret not in out, "the environment leaked (not shown)"


def redacted(result, secret):
    """The end of a run's output for an assertion message, never the environment itself."""
    lines = (result.stdout + result.stderr).splitlines()[-40:]
    return "\n".join("<line with the environment, hidden>" if "environ(" in line or secret in line
                     else line for line in lines)
