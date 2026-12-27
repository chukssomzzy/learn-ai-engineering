"""llm-model-serving: the module's checks, the given code, and the lesson's examples.

A `course check` of this module needs no model and no Docker: the fake answers like llama.cpp's
own server (/health, /props, timings, 4 slots). Only a few tests go through the CLI. The
likely-mistake variants run the task checks in-process (`run_checks`); each keeps every other part
right (via llm_model_serving.build), so the check for the mistaken task is the one that fails and
explains itself.
"""

import ast
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout

import httpx
import pytest
import yaml
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_model_serving as sol

from course.fake_llm import load_script
from course.testing import FriendlyFailure, fake_llm, fake_model_names

SLUG = "llm-model-serving"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
MODEL = "smollm2-360m-instruct"


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def flat(text):
    return " ".join(text.split())


def quiet(func, *args, **kwargs):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return func(*args, **kwargs)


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


def load_code(text, folder=MODULE / "starter"):
    """A learner's serve.py, run here as a module."""
    module = type(sys)("serve")
    module.__file__ = str(folder / "serve.py")
    exec(compile(text, "serve.py", "exec"), module.__dict__)  # noqa: S102 - our own code
    return module


@pytest.fixture(scope="module")
def ref():
    return load_code(sol.SOLUTION)


def client_for(server, timeout=30):
    return httpx.Client(base_url=server.base_url, headers={"Authorization": f"Bearer {KEY}"},
                        timeout=timeout)


# ---------------------------------------------------------------------------------------------
# Running the task checks in-process, against a workspace that holds one version of the work


@pytest.fixture(scope="module")
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"llm_model_serving_{f.stem}", f)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules[int(re.match(r"test_task(\d+)", f.stem).group(1))] = module
    finally:
        if saved is None:
            sys.modules.pop("_checks", None)
        else:
            sys.modules["_checks"] = saved
    modules[0] = checks
    return modules


@pytest.fixture
def workspace(tmp_path):
    """A learner's repo, as far as the checks look: work/<slug>/ with the starter, committed,
    and the course's root .gitignore."""
    shutil.copytree(MODULE / "starter", tmp_path / "work" / SLUG)
    shutil.copy(ROOT / ".gitignore", tmp_path / ".gitignore")
    git(tmp_path, "init", "-q", "-b", "main")
    commit_all(tmp_path, "start")
    return tmp_path


def put(workspace, text, compose=sol.COMPOSE, commit=True):
    folder = workspace / "work" / SLUG
    (folder / "serve.py").write_text(text)
    if compose is not None:
        (folder / "compose.yaml").write_text(compose)
    if commit and git(workspace, "status", "--porcelain").strip():
        commit_all(workspace, "work")


def run_checks(task_modules, workspace, monkeypatch, text, tasks=(1, 2, 3), **files):
    """Run the task checks on serve.py = text. Returns {task: [(test name, message or None)]}."""
    put(workspace, text, **files)
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(sys.modules, "_checks", task_modules[0])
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


def assert_found(results, task, messages):
    found = "\n".join(failures(results, task))
    assert found, f"task {task} passed"
    assert any(flat(m) in flat(found) for m in messages), found


# ---------------------------------------------------------------------------------------------
# Structure


TITLES = ["Serve a quantised model with llama.cpp on the CPU",
          "Call it as an OpenAI-compatible endpoint", "Measure tokens per second and batching",
          "Run it on a real model", "vLLM on a free GPU notebook"]


def test_task_titles_match_the_lesson():
    headings = re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE)
    assert headings == [(str(i), t) for i, t in enumerate(TITLES, 1)]
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert title == TITLES[int(number) - 1], f.name
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task5_vllm_on_a_free_gpu_notebook.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name, stub in sol.STUBS.items():
        assert sol.STARTER.count(stub) == 1, name
        assert "raise NotImplementedError" in stub, name
    tree = ast.parse(sol.STARTER)
    assert [n.name for n in tree.body if isinstance(n, ast.FunctionDef)] == [
        "connect", "server_root", "wait_until_ready", "server_info", "complete", "run_batch",
        "benchmark", "find_knee", "measure", "show_table", "main"]
    starter = load_code(sol.STARTER)
    assert starter.BENCH_OPTIONS == {"ignore_eos": True, "cache_prompt": False}
    assert starter.LEVELS == (1, 2, 4, 8) and starter.TIMEOUT >= 600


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


def test_checks_never_print_the_environment():
    """No check reads os.environ or a .env file itself (expect_env_not_tracked does it safely)."""
    for f in (MODULE / "tests").glob("*.py"):
        text = f.read_text()
        assert "os.environ" not in text and "dotenv" not in text and ".env\"" not in text, f.name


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


def test_lesson_links_no_module_of_its_batch():
    """The modules built at the same time are named by title, never linked."""
    assert not re.search(r"\]\((?:\.\./)?(?:llm-observability|llm-reliability|llm-safety|llm-api|"
                         r"llm-deployment)", LESSON)
    assert "modules/llm-" not in LESSON
    assert not re.search(r"\bmodule \d+\b", LESSON, re.IGNORECASE)


def test_curriculum_entry():
    import tomllib
    modules = tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
    slugs = [m["slug"] for m in modules]
    assert slugs.index(SLUG) == slugs.index("llm-api") + 1
    entry = modules[slugs.index(SLUG)]
    assert entry["requires"] == ["llm-api"]
    assert entry["optional"] is True
    assert entry["track"] == "LLM application engineering"
    assert "needs_models" not in entry and "needs_groups" not in entry
    assert "live_needs" not in entry
    assert entry["live"] == "uv run python work/llm-model-serving/serve.py bench"
    assert entry["check_timeout"] >= 300
    assert "uv run course live llm-model-serving" in LESSON


# ---------------------------------------------------------------------------------------------
# The fake model's script


def test_fake_never_names_a_real_model():
    """A live run answered by a real llama.cpp's smollm2 must never count as fake."""
    script = load_script(SCRIPT)
    assert script["server"] == "llama.cpp" and script["slots"] == 4
    assert script["model"].startswith("course-")
    assert not any("smollm2" in name.lower() for name in fake_model_names())
    for rule in script["rules"]:
        assert "smollm2" not in str(rule.get("reply", {}).get("model", "")).lower()


def test_every_rule_is_reached_by_the_reference(ref):
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        quiet(ref.measure, client, server.base_url, MODEL, path=os.devnull)
        ref.complete(client, MODEL, "What is a Git branch?", max_tokens=200)
        ref.complete(client, MODEL, "Something else")
        used = {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in load_script(SCRIPT)["rules"]} | {"default"}
    assert names - used == set(), names - used


def test_fake_benchmark_reply_matches_the_real_one():
    """The benchmark's recorded reply is the real server's, 64 tokens, with its 217-token prompt."""
    rule = next(r for r in load_script(SCRIPT)["rules"] if r["name"] == "benchmark")
    usage = rule["reply"]["usage"]
    assert (usage["prompt_tokens"], usage["completion_tokens"]) == (217, 64)
    assert rule["reply"]["text"].startswith(sol.PREVIEW[:60])


# ---------------------------------------------------------------------------------------------
# The lesson's examples are what the given code, the fake model and the reference really give


def lesson_blocks():
    """The lesson's `>>>` blocks, indented ones (inside a numbered step) included, dedented."""
    blocks = []
    for indent, body in re.findall(r"^( *)```python\n((?:\1>>> ).*?)^\1```", LESSON,
                                   re.DOTALL | re.MULTILINE):
        blocks.append("\n".join(line[len(indent):] for line in body.splitlines()) + "\n")
    return blocks


def test_lesson_examples(ref):
    """Every `>>>` block of the lesson, in order, run against one freshly started fake, prints
    what the lesson shows (the first asks /health while the fake is still "loading")."""
    blocks = lesson_blocks()
    assert len(blocks) >= 5, len(blocks)
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        env = {**vars(ref)}
        for block in blocks:
            block = block.replace("http://127.0.0.1:8100/v1", server.base_url)
            block = block.replace("http://127.0.0.1:8100", server.url)
            statements, shown = [], []
            for line in block.splitlines():
                if line.startswith(">>> ") or line == ">>>":
                    statements.append([line[4:]])
                elif line.startswith("... ") or line == "...":
                    statements[-1].append(line[4:])
                else:
                    shown.append(line)
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(io.StringIO()):
                for lines in statements:
                    code = "\n".join(lines)
                    if code.startswith("client, model, base_url = connect()"):
                        env.update(client=client, model=MODEL, base_url=server.base_url)
                        continue
                    try:
                        value = eval(compile(code, "<lesson>", "eval"), env)  # noqa: S307 - our lesson
                        if value is not None:
                            print(repr(value))
                    except SyntaxError:
                        exec(compile(code + "\n", "<lesson>", "exec"), env)  # noqa: S102 - our lesson
            got = out.getvalue().rstrip("\n").splitlines()
            want = "\n".join(shown).rstrip("\n").splitlines()
            assert got == want, (block, got)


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


def test_lesson_compose_is_the_reference():
    assert sol.COMPOSE in LESSON
    data = yaml.safe_load(sol.COMPOSE)
    assert data["services"]["llama"]["image"] == "ghcr.io/ggml-org/llama.cpp:server-v1.2.0"
    assert sol.MODEL_URL in LESSON


def test_lesson_real_numbers_are_the_recorded_run():
    """The table at the top of the lesson is the course's own run, as recorded in the solution."""
    data = sol.live_results()
    out = io.StringIO()
    with redirect_stdout(out):
        load_code(sol.SOLUTION).show_table(data)
    for line in out.getvalue().strip().splitlines():
        assert line in LESSON, line


def run_command(tmp_path, text, *args, script=SCRIPT):
    folder = tmp_path / "work" / SLUG
    if not folder.exists():
        shutil.copytree(MODULE / "starter", folder)
    (folder / "serve.py").write_text(text)
    with fake_llm(script) as server:
        env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
        env.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL)
        return subprocess.run([sys.executable, str(folder / "serve.py"), *args], env=env,
                              cwd=tmp_path, capture_output=True, text=True, timeout=180)


def test_main_runs_every_command_on_the_fake(tmp_path):
    r = run_command(tmp_path, sol.SOLUTION, "ask", "What is a Git branch?")
    assert r.returncode == 0, r.stderr
    assert "course-llama: 4 slots of 2048 tokens" in r.stdout
    assert "36 prompt tokens at" in r.stdout and "200 written at" in r.stdout
    r = run_command(tmp_path, sol.SOLUTION, "bench")
    assert r.returncode == 0, r.stderr
    assert "Knee: 4 at once." in r.stdout, r.stdout
    data = json.loads((tmp_path / "work" / SLUG / "results.json").read_text())
    assert [row["requests"] for row in data["rows"]] == [1, 2, 4, 8] and data["knee"] == 4
    r = run_command(tmp_path, sol.SOLUTION)
    assert r.returncode == 0 and "bench" in r.stdout


@pytest.mark.parametrize("stage, command", [("TASK2", ["ask", "What is a Git branch?"]),
                                            ("TASK3", ["bench"])])
def test_each_command_works_at_its_task(tmp_path, stage, command):
    r = run_command(tmp_path, sol.build(**getattr(sol, stage)), *command)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip()


def test_a_server_error_is_a_short_message(tmp_path):
    broken = {"server": "llama.cpp", "model": "course-llama", "rules": [
        {"name": "x", "reply": {"error": {"status": 400, "message": "too long"}}}]}
    r = run_command(tmp_path, sol.SOLUTION, "ask", "Hi", script=broken)
    assert r.returncode == 1
    assert "ServeError: the model server answered 400" in r.stderr
    assert "Traceback" not in r.stderr


def test_notebook_todos_are_filled_and_every_cell_parses():
    nb = sol.notebook_solved()
    code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    for source in code:
        lines = [line for line in source.splitlines() if not line.lstrip().startswith(("%", "!"))]
        ast.parse("\n".join(lines))
    text = "\n".join(code)
    starter = "".join("".join(c["source"]) for c in json.loads(sol.NOTEBOOK)["cells"])
    for todo in sol.NOTEBOOK_TODOS:
        assert todo not in text and todo in starter, todo
    starter = json.loads(sol.NOTEBOOK)
    assert starter["metadata"]["accelerator"] == "GPU"
    assert "vllm==0.35.0" in sol.NOTEBOOK and "a10cc1512eabd3dde888204e902eca88bddb4951" in sol.NOTEBOOK


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_root_gitignore_covers_both_env_files(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=llama\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner,
                           capture_output=True, text=True)
        assert r.returncode == 0, path


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    commit_all(learner, "work")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert f"Task 4: {TITLES[3]}" in r.stdout
    assert f"Task 5 (optional): {TITLES[4]}" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    commit_all(learner, "work")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout, r.stdout
    assert f"✗ Task 5 (optional): {TITLES[4]}" in r.stdout


@pytest.mark.parametrize("n", [1, 2, 3])
def test_each_task_version_passes_its_own_task(learner, n):
    """The lesson builds the work up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    sol.write_only(learner, **({} if n == 1 else getattr(sol, f"TASK{n}")))
    commit_all(learner, "work")
    r = check(learner)
    for done in range(n):
        assert f"✓ Task {done + 1}: {TITLES[done]}" in r.stdout, (n, r.stdout)
    assert f"✗ Task {n + 1}: {TITLES[n]}" in r.stdout, (n, r.stdout)
    if n == 1:
        assert "uses server_root(), which isn't written yet" in r.stdout, r.stdout
    if n == 3:
        assert f"There's no work/{SLUG}/live_run.json yet" in r.stdout, r.stdout


def test_reference_passes_in_process(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace)
    sol.write_gpu_run(workspace)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(1, 2, 3, 4, 5))
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


def test_a_tracked_env_file_fails_task_4(workspace, task_modules, monkeypatch):
    sol.write_live_run(workspace)
    env = workspace / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(workspace, "add", "-f", str(env))
    commit_all(workspace, "oops")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    assert any(f"Git is tracking work/{SLUG}/.env" in m for m in failures(results, 4))


# ---------------------------------------------------------------------------------------------
# Task 1: compose.yaml, the likely mistakes and the other right answers


C = sol.COMPOSE
URL = sol.MODEL_URL

COMPOSE_MISTAKES = {
    "starter": ((MODULE / "starter/compose.yaml").read_text(), ["has no services yet"]),
    "latest_image": (C.replace("server-v1.2.0", "latest"), ["can change under you"]),
    "server_tag": (C.replace("server-v1.2.0", "server"), ["can change under you"]),
    "light_tag": (C.replace("server-v1.2.0", "light"), ["not the server"]),
    "cuda_tag": (C.replace("server-v1.2.0", "server-cuda"), ["a build for a GPU"]),
    "other_version": (C.replace("server-v1.2.0", "server-v1.1.0"), ["This module pins"]),
    "other_image": (C.replace("ghcr.io/ggml-org/llama.cpp:server-v1.2.0", "ollama/ollama:0.40.24"),
                    ["llama.cpp's own images are on GitHub's registry"]),
    "service_name": (C.replace("  llama:\n", "  llm:\n", 1), ["no service called llama"]),
    "no_command": (C[:C.index("    command:")] + C[C.index("    ports:"):], ["has no command:"]),
    "starts_with_program": (C.replace("    command:\n", "    command:\n      - llama-server\n"),
                            ["the image already starts it"]),
    "hf_flag": (C.replace(f"      - --model-url\n      - {URL}\n",
                          "      - -hf\n      - bartowski/SmolLM2-360M-Instruct-GGUF:Q4_K_M\n"),
                ["it can't pin a revision"]),
    "main_revision": (C.replace(sol.MODEL_URL.split("/resolve/")[1].split("/")[0], "main"),
                      ["A branch name like main can change under you"]),
    "blob_url": (C.replace("/resolve/", "/blob/"), ["/blob/"]),
    "other_file": (C.replace("Q4_K_M.gguf\n      - --model\n", "Q8_0.gguf\n      - --model\n"),
                   ["this module serves the 4-bit file"]),
    "other_repo": (C.replace("bartowski/", "someone/"), ["this module serves the file from"]),
    "no_model_path": (C.replace("      - --model\n      - /models/SmolLM2-360M-Instruct-Q4_K_M.gguf\n", ""),
                      ["has no --model."]),
    "model_path_folder": (C.replace("      - /models/SmolLM2-360M-Instruct-Q4_K_M.gguf\n", "      - /models\n"),
                          ["Give the full path of a .gguf file"]),
    "no_parallel": (C.replace('      - --parallel\n      - "4"\n', ""), ["has no --parallel"]),
    "parallel_8": (C.replace('      - --parallel\n      - "4"\n', '      - --parallel\n      - "8"\n'),
                   ["this module serves 4 slots"]),
    "no_ctx": (C.replace('      - --ctx-size\n      - "8192"\n', ""), ["has no --ctx-size"]),
    "ctx_too_small": (C.replace('"8192"', '"1024"'), ["too few for the benchmark's prompt"]),
    "no_port": (C.replace('    ports:\n      - "127.0.0.1:8080:8080"\n', ""),
                ["listens on port 8080 inside the container"]),
    "wrong_container_port": (C.replace('"127.0.0.1:8080:8080"', '"127.0.0.1:8080:80"'),
                             ["listens on port 8080 inside the container"]),
    "bind_mount": (C.replace("- llama-models:/models", "- ./models:/models"),
                   ["Use a named volume instead"]),
    "volume_not_declared": (C.replace("\nvolumes:\n  llama-models:\n", "\n"),
                            ["refers to undefined volume"]),
    "no_volume": (C.replace("    volumes:\n      - llama-models:/models\n", ""),
                  ["keeps no volume at /models"]),
    "volume_elsewhere": (C.replace("- llama-models:/models", "- llama-models:/data"),
                         ["keeps no volume at /models"]),
    "tab": (C.replace("    image", "\timage"), ["has a tab on line"]),
    "bad_yaml": (C.replace("    ports:\n", "    ports\n"), ["isn't valid YAML"]),
}


@pytest.mark.parametrize("name", COMPOSE_MISTAKES)
def test_compose_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    compose, messages = COMPOSE_MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, sol.STARTER, tasks=(1,),
                         compose=compose)
    assert_found(results, 1, messages)


def test_uncommitted_compose_is_explained(task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.STARTER, tasks=(1,),
                         commit=False)
    assert_found(results, 1, ["has changes that aren't committed"])


GOOD_COMPOSE = {
    "other_host_port": C.replace('"127.0.0.1:8080:8080"', '"127.0.0.1:8081:8080"'),
    "all_interfaces": C.replace('"127.0.0.1:8080:8080"', '"8080:8080"'),
    "long_port": C.replace('      - "127.0.0.1:8080:8080"\n',
                           "      - target: 8080\n        published: 8081\n        host_ip: 127.0.0.1\n"),
    "no_alias": C.replace("      - --alias\n      - smollm2-360m-instruct\n", ""),
    "short_flags": C.replace("--model-url", "-mu").replace("--parallel", "-np")
                    .replace("--ctx-size", "-c").replace("      - --model\n", "      - -m\n"),
    "equals_flags": C.replace('      - --parallel\n      - "4"\n', "      - --parallel=4\n"),
    "string_command": C[:C.index("    command:")] + (
        f"    command: --model-url {URL} --model /models/SmolLM2-360M-Instruct-Q4_K_M.gguf "
        "--parallel 4 --ctx-size 8192\n") + C[C.index("    ports:"):],
    "bigger_ctx": C.replace('"8192"', '"16384"'),
    "other_volume_name": C.replace("llama-models", "models"),
}


@pytest.mark.parametrize("name", GOOD_COMPOSE)
def test_other_good_compose_files_pass(name, task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.STARTER, tasks=(1,),
                         compose=GOOD_COMPOSE[name])
    assert failures(results, 1) == [], failures(results, 1)


# ---------------------------------------------------------------------------------------------
# Tasks 2 and 3: likely mistakes, each with its own message (in-process)


P = sol.PARTS
T2, T3 = sol.TASK2, sol.TASK3


def part(name, old, new):
    return swap(P[name], old, new)


SEQUENTIAL = '''def run_batch(client, model, n, prompt=BENCH_PROMPT):
    started = time.perf_counter()
    replies = [complete(client, model, prompt, **BENCH_OPTIONS) for _ in range(n)]
    seconds = time.perf_counter() - started
    tokens = sum(reply["completion_tokens"] for reply in replies)
    return {"requests": n, "seconds": round(seconds, 2), "completion_tokens": tokens,
            "tokens_per_second": round(tokens / seconds, 1),
            "mean_latency": round(sum(reply["seconds"] for reply in replies) / n, 2),
            "prefill_per_second": round(sum(r["prefill_per_second"] for r in replies) / n, 1),
            "decode_per_second": round(sum(r["decode_per_second"] for r in replies) / n, 1)}


'''

KNEE_MAX = '''def find_knee(rows, gain=KNEE_GAIN):
    return max(rows, key=lambda row: row["tokens_per_second"])["requests"]


'''

MISTAKES = {
    # Task 2
    "nothing_written": (2, {}, ["uses server_root(), which isn't written yet"]),
    "root_strip": (2, dict(T2, server_root=part("server_root", '.rstrip("/").removesuffix("/v1")', '.strip("/v1")')),
                   ['.strip("/v1")']),
    "root_keeps_slash": (2, dict(T2, server_root=part("server_root", '.rstrip("/").removesuffix("/v1")', '.removesuffix("/v1")')),
                         ["take any trailing / off first"]),
    "wait_any_200": (2, dict(T2, wait_until_ready=part("wait_until_ready", "            if not ok:\n", "            if False:\n")),
                     ["Any server answers 200"]),
    "wait_gives_up_on_503": (2, dict(T2, wait_until_ready=part("wait_until_ready", "response.status_code != 503", "response.status_code != 200")),
                             ["gave up when /health answered 503"]),
    "wait_no_transport_catch": (2, dict(T2, wait_until_ready=part("wait_until_ready", "        except httpx.TransportError:", "        except ValueError:")),
                                ["crashed with ConnectError at once"]),
    "wait_json_not_caught": (2, dict(T2, wait_until_ready=part("wait_until_ready", "except (ValueError, AttributeError):", "except AttributeError:")),
                             ["Catch ValueError around response.json()"]),
    "wait_returns_nothing": (2, dict(T2, wait_until_ready=part("wait_until_ready", "            return round(time.perf_counter() - started, 1)", "            return")),
                             ["the seconds it waited"]),
    "info_total_context": (2, dict(T2, server_info=part("server_info", 'props["default_generation_settings"]["n_ctx"]',
                                                        'props["default_generation_settings"]["n_ctx"] * props["total_slots"]')),
                           ["8192 / 4"]),
    "info_under_v1": (2, dict(T2, server_info=part("server_info", 'root + "/props"', 'root + "/v1/props"')),
                      ["are at the server's root, not under /v1"]),
    "complete_no_options": (2, dict(T2, complete=part("complete", ', **options}', '}')),
                            ["didn't send ignore_eos, cache_prompt"]),
    "complete_always_options": (2, dict(T2, complete=part("complete", ', **options}', ', **BENCH_OPTIONS}')),
                                ["when it wasn't given them"]),
    "complete_no_temperature": (2, dict(T2, complete=part("complete", '"temperature": 0, ', '')),
                                ['"temperature": 0']),
    "complete_fixed_max_tokens": (2, dict(T2, complete=part("complete", '"max_tokens": max_tokens', '"max_tokens": MAX_TOKENS')),
                                  ["not MAX_TOKENS"]),
    "complete_swapped_speeds": (2, dict(T2, complete=part("complete", 'timings.get("prompt_per_second"),\n            "decode_per_second": timings.get("predicted_per_second")',
                                                          'timings.get("predicted_per_second"),\n            "decode_per_second": timings.get("prompt_per_second")')),
                                ["You swapped the two"]),
    "complete_own_decode": (2, dict(T2, complete=part("complete", '"decode_per_second": timings.get("predicted_per_second")',
                                                      '"decode_per_second": reply["usage"]["completion_tokens"] / seconds')),
                            ["That's the tokens over your own seconds"]),
    "complete_no_error_check": (2, dict(T2, complete=part("complete", "    if response.is_error:\n", "    if False:\n")),
                                ["which hides what the server said"]),
    "complete_untimed": (2, dict(T2, complete=part("complete", '"seconds": seconds,', '"seconds": 0,')),
                         ["Time the request yourself"]),
    # Task 3
    "batch_sequential": (3, dict(T3, run_batch=SEQUENTIAL), ["sent its 4 requests one after another"]),
    "batch_no_options": (3, dict(T3, run_batch=part("run_batch", "prompt, **BENCH_OPTIONS)", "prompt)")),
                         ["sent its requests without ignore_eos, cache_prompt"]),
    "batch_decode_as_throughput": (3, dict(T3, run_batch=part("run_batch", '"tokens_per_second": round(tokens / seconds, 1)',
                                                              '"tokens_per_second": round(sum(r["decode_per_second"] for r in replies) / n, 1)')),
                                   ["Throughput is all the requests' tokens together"]),
    "batch_summed_rates": (3, dict(T3, run_batch=part("run_batch", '"tokens_per_second": round(tokens / seconds, 1)',
                                                      '"tokens_per_second": round(sum(r["completion_tokens"] / r["seconds"] for r in replies), 1)')),
                           ["Throughput is all the requests' tokens together"]),
    "batch_latency_is_batch": (3, dict(T3, run_batch=part("run_batch", '"mean_latency": round(sum(reply["seconds"] for reply in replies) / n, 2)',
                                                          '"mean_latency": round(seconds, 2)')),
                               ["Average each request's own seconds"]),
    "batch_one_reply_tokens": (3, dict(T3, run_batch=part("run_batch", 'tokens = sum(reply["completion_tokens"] for reply in replies)',
                                                          'tokens = replies[0]["completion_tokens"]')),
                               ["add up every reply's completion_tokens"]),
    "bench_no_warm_up": (3, dict(T3, benchmark=part("benchmark", "    complete(client, model, prompt, **BENCH_OPTIONS)  # the warm-up: not timed\n", "")),
                         ["a warm-up you don't time"]),
    "bench_ignores_levels": (3, dict(T3, benchmark=part("benchmark", "    for n in levels:", "    for n in LEVELS:")),
                             ["it should send 1 + 1 + 3 = 5"]),
    "knee_max_throughput": (3, dict(T3, find_knee=KNEE_MAX), ["the knee is 4"]),
    "knee_after": (3, dict(T3, find_knee=part("find_knee", '            return before["requests"]', '            return after["requests"]')),
                   ["this row's requests is the knee"]),
    "knee_no_fallback": (3, dict(T3, find_knee=part("find_knee", '    return rows[-1]["requests"]', "    return None")),
                         ["give back the last row's requests"]),
    "knee_fixed_gain": (3, dict(T3, find_knee=part("find_knee", "* gain:", "* KNEE_GAIN:")),
                        ["Use the gain argument"]),
    "measure_no_wait": (3, dict(T3, measure=part("measure", "    wait_until_ready(root)\n", "")),
                        ["didn't wait for the server first"]),
    "measure_no_file": (3, dict(T3, measure=part("measure", '    with open(path, "w") as f:\n        json.dump(data, f, indent=2)\n', "")),
                        ["didn't write the file it was given"]),
    "measure_fixed_path": (3, dict(T3, measure=part("measure", 'open(path, "w")', 'open(RESULTS, "w")')),
                           ["didn't write the file it was given"]),
    "measure_no_knee": (3, dict(T3, measure=part("measure", ', "knee": find_knee(rows)}', '}')),
                        ['"knee" (from find_knee)']),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    task, parts, messages = MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**parts),
                         tasks=range(1, task + 1))
    for earlier in range(1, task):
        assert failures(results, earlier) == [], (earlier, failures(results, earlier))
    assert_found(results, task, messages)


def test_wait_loop_without_a_timeout_is_stopped(task_modules, workspace, monkeypatch):
    """A wait that never gives up fails with its own message, instead of hanging the check."""
    endless = part("wait_until_ready", "        if time.perf_counter() - started > timeout:\n", "        if False:\n")
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**dict(T2, wait_until_ready=endless)),
                         tasks=(2,))
    assert_found(results, 2, ["was still running after 30 seconds"])


def test_a_rounded_or_unrounded_row_passes(task_modules, workspace, monkeypatch):
    unrounded = part("run_batch", '"tokens_per_second": round(tokens / seconds, 1)', '"tokens_per_second": tokens / seconds')
    unrounded = swap(unrounded, '"mean_latency": round(sum(reply["seconds"] for reply in replies) / n, 2)',
                     '"mean_latency": sum(reply["seconds"] for reply in replies) / n')
    unrounded = swap(unrounded, '"seconds": round(seconds, 2)', '"seconds": seconds')
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**dict(T3, run_batch=unrounded)),
                         tasks=(3,))
    assert failures(results, 3) == [], failures(results, 3)


# ---------------------------------------------------------------------------------------------
# Task 4: the live run and results.json


def calls_with(model=sol.REAL_MODEL, drop=(), chats=16):
    calls = [c for c in sol._live_calls(model) if c["path"] not in drop]
    head = [c for c in calls if not c["path"].endswith("/chat/completions")]
    return head + [c for c in calls if c["path"].endswith("/chat/completions")][:chats]


def results_with(**changes):
    data = sol.live_results()
    for key, value in changes.items():
        if key in data["server"]:
            data["server"][key] = value
        else:
            data[key] = value
    return data


LIVE_MISTAKES = {
    "hosted_host": (dict(upstream_host="generativelanguage.googleapis.com"), ["went to generativelanguage"]),
    "no_props": (dict(calls=calls_with(drop=("/props",))), ["never got an answer from"]),
    "ollama_model": (dict(calls=calls_with(model="smollm2:360m-instruct-q4_K_M")), ["the replies came from"]),
    "other_model": (dict(calls=calls_with(model="gemini-3.5-flash-lite")), ["the replies came from"]),
    "too_few": (dict(calls=calls_with(chats=10)), ["needs at least 15"]),
    "fake_results": (dict(results=results_with(model="course-llama")), ["is from the fake model"]),
    "other_file": (dict(results=results_with(model_path="/models/SmolLM2-360M-Instruct-Q8_0.gguf")),
                   ["SmolLM2-360M-Instruct-Q4_K_M.gguf"]),
    "one_slot": (dict(results=results_with(slots=1)), ["had 1 slots"]),
    "few_rows": (dict(results=results_with(rows=sol.live_results()["rows"][:3])), ["has rows for [1, 2, 4]"]),
    "zero_speed": (dict(results=results_with(rows=[dict(r, tokens_per_second=0) for r in sol.live_results()["rows"]])),
                   ["a number above 0"]),
    "not_the_same_run": (dict(results=results_with(rows=[dict(r, completion_tokens=r["completion_tokens"] * 2)
                                                         for r in sol.live_results()["rows"]])),
                         ["have to come from the same run"]),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    changes, messages = LIVE_MISTAKES[name]
    sol.write_live_run(workspace, **changes)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    assert_found(results, 4, messages)


def test_no_live_run_yet(task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    assert_found(results, 4, [f"There's no work/{SLUG}/live_run.json yet"])


def test_live_run_without_results(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace, commit=False)
    (workspace / sol.RESULTS).unlink()
    sol._commit(workspace, sol.LIVE, message="live run only")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    assert_found(results, 4, [f"work/{SLUG}/results.json isn't committed"])


@pytest.mark.parametrize("host", ["localhost:8091", "127.0.0.1:8081", "[::1]:8080", "localhost:8080"])
def test_a_real_run_on_any_local_port_passes(host, task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace, upstream_host=host)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    assert failures(results, 4) == [], failures(results, 4)


def test_a_run_without_the_alias_passes(task_modules, workspace, monkeypatch):
    """Without --alias, llama.cpp answers as its file's path."""
    path = "/models/SmolLM2-360M-Instruct-Q4_K_M.gguf"
    sol.write_live_run(workspace, calls=calls_with(model=path), results=results_with(model=path))
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    assert failures(results, 4) == [], failures(results, 4)


def test_a_run_on_the_fake_is_refused(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace, calls=calls_with(model="course-llama"))
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    assert_found(results, 4, ["is from a run on the course's fake model"])


# ---------------------------------------------------------------------------------------------
# Task 5: the vLLM notebook


def gpu_rows(speeds):
    return [(n, t, 0.5) for n, t in zip([1, 2, 4, 8, 16, 32], speeds)]


GPU_MISTAKES = {
    "cpu": (dict(record=sol.gpu_record(gpu="cpu")), ["isn't an NVIDIA GPU"]),
    "other_model": (dict(record=sol.gpu_record(model="Qwen/Qwen2.5-0.5B-Instruct")), ["served Qwen"]),
    "flat": (dict(record=sol.gpu_record(rows=gpu_rows([216.4, 220.1, 221.3, 222.0, 223.9, 224.2]))),
             ["at least 2 times as much"]),
    "short_table": (dict(record=sol.gpu_record(rows=sol.GPU_TABLE[:4])), ["it should start at 1 and go up to 32"]),
    "no_outputs": (dict(notebook=sol.notebook_solved()), ["has no outputs"]),
    "todos_left": ("todos", ["still has TODOs to fill in"]),
    "hand_edited": ("edited", ["doesn't match the committed notebook's outputs"]),
    "not_a_record": (dict(record={"gpu": "Tesla T4"}), ["isn't the record the notebook's last cell writes"]),
}


@pytest.mark.parametrize("name", GPU_MISTAKES)
def test_gpu_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    how, messages = GPU_MISTAKES[name]
    if how == "todos":
        nb = sol.ran_notebook()
        starter = json.loads(sol.NOTEBOOK)
        for cell, original in zip(nb["cells"], starter["cells"]):
            cell["source"] = original["source"]
        sol.write_gpu_run(workspace, notebook=nb)
    elif how == "edited":
        record = sol.gpu_record()
        better = sol.gpu_record(rows=[(n, t * 1.5, lat) for n, t, lat in sol.GPU_TABLE])
        sol.write_gpu_run(workspace, record=better, notebook=sol.ran_notebook(printed=record))
    else:
        record = how.get("record")
        notebook = how.get("notebook") or (sol.ran_notebook(record) if record and "rows" in record else
                                           sol.ran_notebook())
        sol.write_gpu_run(workspace, record=record, notebook=notebook)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(5,))
    assert_found(results, 5, messages)


def test_no_gpu_run_yet(task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(5,))
    assert_found(results, 5, ["There's no work/llm-model-serving/gpu_serving_run.json yet"])


def test_gpu_run_not_committed(task_modules, workspace, monkeypatch):
    sol.write_gpu_run(workspace, commit=False)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(5,), commit=False)
    assert_found(results, 5, ["isn't committed yet"])


def test_a_kaggle_gpu_name_passes(task_modules, workspace, monkeypatch):
    record = sol.gpu_record(gpu="Tesla T4", rows=[(n, round(t * 0.9, 1), lat) for n, t, lat in sol.GPU_TABLE])
    sol.write_gpu_run(workspace, record=record)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(5,))
    assert failures(results, 5) == [], failures(results, 5)


def test_notebook_cells_run_against_a_fake(tmp_path, monkeypatch):
    """The solved notebook's cells 4-6 (wait, benchmark, record) run against the fake, with a
    stand-in for the vLLM process and nvidia-smi: the given code has no typo a learner can't fix.
    The notebook's client gets at most 4 connections here: the fake's accept queue is short."""
    import importlib.metadata
    import time
    import types
    monkeypatch.chdir(tmp_path)
    (tmp_path / "vllm.log").write_text("INFO GPU KV cache size: 191,680 tokens\n"
                                       "INFO Maximum concurrency for 2,048 tokens per request: 93.59x\n")
    monkeypatch.setattr(importlib.metadata, "version", lambda name: "0.0-test")
    nb = sol.notebook_solved()
    cells = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    waits, bench, record = cells[3], cells[4], cells[5]
    assert "def wait_until_ready" in waits and "def run_batch" in bench and "gpu_serving_run" in record
    bench = swap(bench, "timeout=300)", "timeout=300, limits=httpx.Limits(max_connections=4))")

    class Process:
        def poll(self):
            return None

        def terminate(self):
            pass

    def nvidia_smi(*args, **kwargs):
        return types.SimpleNamespace(stdout="Tesla T4, 7.5\n")

    with fake_llm(SCRIPT) as server:
        env = {"time": time, "server": Process(), "launched": time.perf_counter(), "ROOT": server.url,
               "MODEL": "HuggingFaceTB/SmolLM2-360M-Instruct",
               "subprocess": types.SimpleNamespace(run=nvidia_smi)}
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            for cell in (waits, bench, record):
                exec(compile(cell, "<notebook>", "exec"), env)  # noqa: S102 - our notebook
    shown = out.getvalue()
    assert "vLLM is ready after" in shown and "Maximum concurrency" in shown
    data = json.loads((tmp_path / "gpu_serving_run.json").read_text())
    assert [r["requests"] for r in data["rows"]] == [1, 2, 4, 8, 16, 32]
    assert data["gpu"] == "Tesla T4" and data["model"] == "HuggingFaceTB/SmolLM2-360M-Instruct"
    assert data["rows"][-1]["tokens_per_second"] > 2 * data["rows"][0]["tokens_per_second"]


def test_fake_results_committed_after_task_3(task_modules, workspace, monkeypatch, ref):
    """The lesson's Task 3 commits the results.json bench wrote on the fake. Task 4 then asks
    for the live run and says the results are the fake's, without blaming a run never made."""
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        data = quiet(ref.measure, client, server.base_url, MODEL, path=workspace / sol.RESULTS)
    assert data["server"]["model"] == "course-llama"
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(4,))
    found = flat("\n".join(failures(results, 4)))
    assert f"There's no work/{SLUG}/live_run.json yet" in found, found
    assert "is from the fake model (its server is course-llama), not your llama.cpp server" in found
    assert "after your live run" not in found


def test_compose_committed_with_windows_line_endings_passes(task_modules, workspace, monkeypatch):
    """With core.autocrlf, the file on disk has CRLF and the commit LF: it's still committed."""
    git(workspace, "config", "core.autocrlf", "true")
    results = run_checks(task_modules, workspace, monkeypatch, sol.STARTER, tasks=(1,),
                         compose=sol.COMPOSE.replace("\n", "\r\n"))
    assert failures(results, 1) == [], failures(results, 1)
