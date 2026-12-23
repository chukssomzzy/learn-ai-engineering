"""llm-open-models: the module's checks, the given code, and the lesson's examples.

A `course check` of this module needs no model and no Docker (the fake serves Ollama's own API
too), so it's quick; still, only a few tests go through the CLI. The likely-mistake variants run
the task checks in-process (`run_checks`). Each mistake variant keeps every other part right (via
llm_open_models.build), so the check for the mistaken task is the one that fails and explains
itself.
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
from solutions import llm_open_models as sol

from course.fake_llm import load_script
from course.testing import FriendlyFailure, fake_llm, fake_model_names

SLUG = "llm-open-models"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
MODELS = ["smollm2:360m-instruct-q4_K_M", "smollm2:360m-instruct-q8_0", "smollm2:360m-instruct-fp16"]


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
def shared(checks):
    return checks.given()


def load_code(text, shared):
    """A learner's golocal.py, run here as a module, using the course's given shared.py."""
    module = type(sys)("golocal")
    module.__file__ = str(MODULE / "starter" / "golocal.py")
    exec(compile(text, "golocal.py", "exec"), module.__dict__)  # noqa: S102 - our own code
    return module


@pytest.fixture(scope="module")
def ref(shared):
    return load_code(sol.SOLUTION, shared)


def client_for(server, timeout=10):
    return httpx.Client(base_url=server.base_url, headers={"Authorization": f"Bearer {KEY}"},
                        timeout=timeout)


def quiet(func, *args, **kwargs):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return func(*args, **kwargs)


# ---------------------------------------------------------------------------------------------
# Running the task checks in-process, against a workspace that holds one version of golocal.py


@pytest.fixture(scope="module")
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"llm_open_models_{f.stem}", f)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules[int(re.match(r"test_task(\d+)", f.stem).group(1))] = module
    finally:
        if saved is None:
            sys.modules.pop("_checks", None)
        else:
            sys.modules["_checks"] = saved
    modules[0] = checks  # some checks import _checks when they run, so run_checks puts it back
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


def put(workspace, text, compose=sol.COMPOSE, gitignore=sol.GITIGNORE, commit=True):
    folder = workspace / "work" / SLUG
    (folder / "golocal.py").write_text(text)
    for name, content in (("compose.yaml", compose), (".gitignore", gitignore)):
        if content is None:
            (folder / name).unlink(missing_ok=True)
        else:
            (folder / name).write_text(content)
    if commit:
        commit_all(workspace, "work")


def run_checks(task_modules, workspace, monkeypatch, text, tasks=(1, 2, 3, 4), **files):
    """Run the task checks on golocal.py = text. Returns {task: [(test name, message or None)]}.
    files are put()'s compose, gitignore and commit (commit=False leaves the work uncommitted)."""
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


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task6_compare_quality_and_speed_with_a_hosted_model.py"]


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
        "memory_gb", "reasons_against", "pick_model", "hello", "connect", "chat", "ask",
        "ollama_root", "model_facts", "tokens_per_second", "score_reply", "quality", "compare",
        "compare_hosted", "show_table", "main"]


def test_no_real_looking_keys_or_unknown_fields_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    assert "LLM_API_KEY=course-test-key" in (MODULE / "starter/.env.example").read_text()
    assert "LLM_HOSTED" not in (MODULE / "starter/.env.example").read_text()
    for name in ("shared.py", "golocal.py"):
        text = (MODULE / "starter" / name).read_text()
        assert '"seed"' not in text and '"keep_alive"' not in text, name
    assert '"seed"' not in sol.SOLUTION and "keep_alive" not in sol.SOLUTION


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
    """Modules 41-44 are built at the same time: the lesson names them, never links them."""
    assert not re.search(r"\]\((?:\.\./)?(?:llm-training-basics|llm-finetune-data|llm-finetune|"
                         r"llm-multimodal)", LESSON)
    assert "modules/llm-" not in LESSON.replace("modules/llm-open-models/", "")
    assert not re.search(r"\bmodule \d+\b", LESSON, re.IGNORECASE)


def test_curriculum_entry():
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert entry["requires"] == ["llm-agent-frameworks"]
    assert entry["track"] == "LLM application engineering"
    assert "needs_models" not in entry and "needs_groups" not in entry
    assert entry["live"] == "uv run python work/llm-open-models/golocal.py compare"
    assert "live_needs" not in entry
    assert "uv run course live llm-open-models" in LESSON


def test_hub_snapshot():
    """hub_models.json: nine models, each with the Hub's facts, including the planned traps."""
    data = json.loads((MODULE / "starter/hub_models.json").read_text())
    assert data["fetched"] == "2026-12-19"
    models = {m["id"]: m for m in data["models"]}
    assert len(models) == 9
    for m in models.values():
        assert set(m) == {"id", "licence", "gated", "parameters", "downloads", "gguf_builds",
                          "ollama", "revision"}
        assert re.fullmatch(r"[0-9a-f]{40}", m["revision"])
    assert models["google/gemma-3-270m-it"]["gated"] == "manual"
    assert models["jinaai/reader-lm-0.5b"]["licence"] == "cc-by-nc-4.0"
    assert models["openai-community/gpt2"]["ollama"] is None
    assert models["Qwen/Qwen2.5-14B-Instruct"]["parameters"] > 10e9


# ---------------------------------------------------------------------------------------------
# The fake model's script


def test_fake_never_names_a_real_model():
    """A live run answered by a real Ollama's smollm2 must never count as fake."""
    script = load_script(SCRIPT)
    assert "models" not in script and "model" not in script
    assert not any(name.startswith("smollm2") for name in fake_model_names())


def test_fake_ollama_models_are_the_real_tags():
    script = json.loads(SCRIPT.read_text())
    tags = {m["name"]: m for m in script["ollama_models"]}
    assert list(tags) == MODELS
    assert [tags[n]["size"] for n in MODELS] == [270603315, 386417713, 725566512]
    assert [tags[n]["quantization_level"] for n in MODELS] == ["Q4_K_M", "Q8_0", "F16"]
    assert all(tags[n]["parameter_count"] == 361821120 for n in MODELS)


def test_every_rule_is_reached_by_the_reference(ref, shared):
    used = set()
    questions = shared.load_questions(shared.QUESTION_IDS)
    examples = shared.load_questions(shared.EXAMPLE_IDS)
    with fake_llm(SCRIPT) as server, client_for(server, timeout=10) as client:
        quiet(ref.compare, client, server.url, path=os.devnull)
        quiet(ref.tokens_per_second, client, "course-hosted")
        quiet(ref.quality, client, "course-hosted", questions, examples)
        for name in MODELS:
            ref.hello(server.base_url, name)
            ref.ask(client, name, "What is a Git branch?")
        ref.chat(client, MODELS[0], [{"role": "user", "content": "Are you awake yet?"}])
        ref.chat(client, MODELS[0], [{"role": "user", "content": "Are you still loading?"}])
        ref.chat(client, MODELS[0], [{"role": "user", "content": "Something else"}])
        ref.chat(client, MODELS[0], shared.finder_messages("A question nobody recorded?", examples))
        used |= {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in load_script(SCRIPT)["rules"]} | {"default"}
    assert names - used == set(), names - used


def test_finder_rules_match_only_their_question(shared):
    """Each recorded question is unique: no question's text holds another's."""
    questions = [q["question"] for q in shared.load_questions(shared.QUESTION_IDS)]
    for a in questions:
        assert sum(a.lower() in b.lower() for b in questions) == 1, a
    for q in shared.load_questions(shared.EXAMPLE_IDS):
        assert all(q["question"].lower() not in b.lower() for b in questions)


# ---------------------------------------------------------------------------------------------
# The lesson's examples are what the given code, the fake model and the reference really give


def lesson_blocks():
    """The lesson's `>>>` blocks, indented ones (inside a numbered step) included, dedented."""
    blocks = []
    for indent, body in re.findall(r"^( *)```python\n((?:\1>>> ).*?)^\1```", LESSON,
                                   re.DOTALL | re.MULTILINE):
        blocks.append("\n".join(line[len(indent):] for line in body.splitlines()) + "\n")
    return blocks


def test_lesson_examples(shared, ref, tmp_path):
    """Every `>>>` block of the lesson, run against a fresh fake model, prints what the lesson
    shows. Timings (tokens per second) vary, so a line with `# about` is compared loosely."""
    blocks = lesson_blocks()
    assert len(blocks) >= 12, len(blocks)
    results = tmp_path / "results.json"
    results.write_text(json.dumps({"questions": [], "models": []}))
    with fake_llm(SCRIPT) as server, client_for(server, timeout=10) as client:
        env = {**vars(ref)}
        env.update(base_url=server.base_url, root=server.url, _results=results)
        for block in blocks:
            block = block.replace("http://127.0.0.1:8100/v1", server.base_url)
            block = block.replace("http://127.0.0.1:8100", server.url)
            block = block.replace('open("work/llm-open-models/hub_models.json")',
                                  f'open({str(MODULE / "starter/hub_models.json")!r})')
            block = block.replace('compare_hosted(client, "course-hosted")',
                                  'compare_hosted(client, "course-hosted", path=_results)')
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
                    if code.startswith("client, model = connect()"):
                        env.update(client=client, model=MODELS[0])
                        continue
                    try:
                        value = eval(compile(code, "<lesson>", "eval"), env)  # noqa: S307 - our lesson
                        if value is not None:
                            print(repr(value))
                    except SyntaxError:
                        exec(compile(code + "\n", "<lesson>", "exec"), env)  # noqa: S102 - our lesson
            got = out.getvalue().rstrip("\n").splitlines()
            want = "\n".join(shown).rstrip("\n").splitlines()
            assert len(got) == len(want), (block, got)
            for g, w in zip(got, want):
                if "# about" in w:
                    continue
                assert g == w, (block, g, w)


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


def test_lesson_compose_and_gitignore_are_the_references():
    assert sol.COMPOSE in LESSON
    assert yaml.safe_load(sol.COMPOSE)["services"]["ollama"]["image"] == "ollama/ollama:0.40.24"
    assert sol.GITIGNORE in LESSON


def test_main_runs_every_command_on_the_fake(tmp_path, monkeypatch):
    """golocal.py's commands, as the lesson runs them, against a fake model."""
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    (folder / "golocal.py").write_text(sol.SOLUTION)
    with fake_llm(SCRIPT) as server:
        env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
        env.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODELS[0],
                   LLM_HOSTED_BASE_URL=server.base_url, LLM_HOSTED_API_KEY=KEY,
                   LLM_HOSTED_MODEL="course-hosted")
        data_dir = tmp_path / "data"
        shutil.copytree(ROOT / "data", data_dir)

        def run(*args):
            r = subprocess.run([sys.executable, str(folder / "golocal.py"), *args], env=env,
                               cwd=tmp_path, capture_output=True, text=True, timeout=120)
            assert r.returncode == 0, r.stderr
            return r.stdout

        assert "Pick: HuggingFaceTB/SmolLM2-360M-Instruct" in run("pick")
        assert run("hello").strip()
        assert run("ask", "What is a Git branch?").strip()
        shown = run("compare")
        assert all(name in shown for name in MODELS)
        results = json.loads((folder / "results.json").read_text())
        assert [row["name"] for row in results["models"]] == MODELS
        assert "course-hosted" in run("hosted")
        assert json.loads((folder / "results.json").read_text())["hosted"]["name"] == "course-hosted"


@pytest.mark.parametrize("stage, command", [("TASK1", "pick"), ("TASK2", "hello"),
                                            ("TASK3", "ask"), ("TASK4", "compare")])
def test_each_command_works_at_its_task(tmp_path, stage, command):
    """The lesson runs `golocal.py pick` after Task 1, `hello` after Task 2, and so on: each works
    with only the functions written so far."""
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    shutil.copytree(ROOT / "data", tmp_path / "data")
    (folder / "golocal.py").write_text(sol.build(**getattr(sol, stage)))
    with fake_llm(SCRIPT) as server:
        env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
        env.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODELS[0])
        r = subprocess.run([sys.executable, str(folder / "golocal.py"), command], env=env,
                           cwd=tmp_path, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip()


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


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "uses memory_gb(), which isn't written yet" in r.stdout, r.stdout
    assert "Task 1: Pick a model from the Hub" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    commit_all(learner, "work")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 5: Run it on a real model" in r.stdout
    assert "Task 6 (optional): Compare quality and speed with a hosted model" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    commit_all(learner, "work")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout


TITLES = ["Pick a model from the Hub", "Run it with Ollama", "Switch your assistant to it",
          "Compare quantised sizes", "Run it on a real model"]


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_each_task_version_passes_its_own_task(learner, n):
    """The lesson builds golocal.py up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    if n == 1:
        sol.write_only(learner, compose=None, gitignore=None, **sol.TASK1)
    else:
        sol.write_only(learner, **getattr(sol, f"TASK{n}"))
    commit_all(learner, "work")
    r = check(learner)
    for done in range(n):
        assert f"✓ Task {done + 1}: {TITLES[done]}" in r.stdout, (n, r.stdout)
    assert f"✗ Task {n + 1}: {TITLES[n]}" in r.stdout, (n, r.stdout)
    if n == 4:
        assert f"There's no work/{SLUG}/live_run.json yet" in r.stdout, r.stdout


def test_reference_passes_in_process(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace, results=sol.hosted_results())
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(1, 2, 3, 4, 5, 6))
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


def test_a_tracked_env_file_fails_task_3(workspace, task_modules, monkeypatch):
    env = workspace / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(workspace, "add", "-f", str(env))
    commit_all(workspace, "oops")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(3,))
    assert any(f"Git is tracking work/{SLUG}/.env" in m for m in failures(results, 3))


# ---------------------------------------------------------------------------------------------
# Likely mistakes, each with its own message (in-process)


P = sol.PARTS
T1, T2, T3, T4 = sol.TASK1, sol.TASK2, sol.TASK3, sol.TASK4


def part(name, old, new):
    return swap(P[name], old, new)


MISTAKES = {
    # Task 1
    "memory_not_written": (1, {}, ["uses memory_gb(), which isn't written yet"]),
    "memory_no_overhead": (1, dict(T1, memory_gb=part("memory_gb", " + OVERHEAD_GB", "")), ["Add OVERHEAD_GB"]),
    "memory_bits_not_bytes": (1, dict(T1, memory_gb=part("memory_gb", " / 8", "")), ["half a byte"]),
    "memory_in_bytes": (1, dict(T1, memory_gb=part("memory_gb", " / 1e9", "")), ["that's bytes"]),
    "memory_fixed_bits": (1, dict(T1, memory_gb=part("memory_gb", "parameters * bits", "parameters * 4")),
                          ["Use the bits argument"]),
    "gated_is_true": (1, dict(T1, reasons_against=part("reasons_against", 'if model["gated"]:', 'if model["gated"] is True:')),
                      ["test `if model[\"gated\"]:`", "any value but false"]),
    "no_licence_rule": (1, dict(T1, reasons_against=part("reasons_against", 'if model["licence"] not in licences:', "if False:")),
                        ["non-commercial", "its licence is llama3.2"]),
    "licence_constant": (1, dict(T1, reasons_against=part("reasons_against", 'not in licences:', "not in OPEN_LICENCES:")),
                         ["not OPEN_LICENCES"]),
    "budget_constant": (1, dict(T1, reasons_against=part("reasons_against", "if need > budget_gb:", "if need > MEMORY_GB:")),
                        ["not with MEMORY_GB"]),
    "no_ollama_rule": (1, dict(T1, reasons_against=part("reasons_against", 'if not model["ollama"]:', "if False:")),
                       ["no build in Ollama's library"]),
    "license_spelling": (1, dict(T1, reasons_against=part("reasons_against", 'model["licence"] not in', 'model["license"] not in')),
                         ["spelled \"licence\""]),
    "ranked_by_downloads": (1, dict(T1, pick_model=part("pick_model", 'key=lambda model: (model["parameters"], -model["downloads"])',
                                                         'key=lambda model: -model["downloads"]')),
                            ["the most downloaded"]),
    "no_tie_break": (1, dict(T1, pick_model=part("pick_model", 'key=lambda model: (model["parameters"], -model["downloads"])',
                                                  'key=lambda model: (model["parameters"], model["downloads"])')),
                     ["more\n             downloads", "more downloads"]),
    "pick_prints_nothing": (1, dict(T1, pick_model=part("pick_model", '    print(f"Pick: {best[\'id\']}', '    (f"Pick: {best[\'id\']}')),
                            ["didn't print it"]),
    "budget_not_passed": (1, dict(T1, pick_model=part("pick_model", "reasons_against(model, budget_gb, licences)", "reasons_against(model)")),
                          ["pass budget_gb on"]),
    "pick_none_crashes": (1, dict(T1, pick_model=part("pick_model", '    if not passed:\n        print("No model passes every rule.")\n        return None\n', "")),
                          ["crashed with IndexError"]),
    # Task 2
    "no_compose": (2, dict(T2, compose=sol.STUBS and "# Your Compose file.\n"), ["has no services yet"]),
    "latest_image": (2, dict(T2, compose=sol.COMPOSE.replace("ollama/ollama:0.40.24", "ollama/ollama:latest")), ["can change under you"]),
    "other_tag": (2, dict(T2, compose=sol.COMPOSE.replace("0.40.24", "0.12.0")), ["This module pins ollama/ollama:0.40.24"]),
    "wrong_service_name": (2, dict(T2, compose=sol.COMPOSE.replace("  ollama:\n", "  llm:\n", 1)), ["no service called ollama"]),
    "no_port": (2, dict(T2, compose=sol.COMPOSE.replace('    ports:\n      - "127.0.0.1:11434:11434"\n', "")), ["publish Ollama's port, 11434"]),
    "other_port": (2, dict(T2, compose=sol.COMPOSE.replace('"127.0.0.1:11434:11434"', '"127.0.0.1:8080:11434"')), ["publish Ollama's port, 11434"]),
    "qualified_latest": (2, dict(T2, compose=sol.COMPOSE.replace("ollama/ollama:0.40.24", "docker.io/ollama/ollama:latest")), ["can change under you"]),
    "bind_mount": (2, dict(T2, compose=sol.COMPOSE.replace("- ollama-models:/root/.ollama", "- ./ollama:/root/.ollama")),
                   ["Use a named volume instead"]),
    "volume_not_declared": (2, dict(T2, compose=sol.COMPOSE.replace("\nvolumes:\n  ollama-models:\n", "\n")),
                            ["refers to undefined volume"]),
    "no_volume": (2, dict(T2, compose=sol.COMPOSE.replace("    volumes:\n      - ollama-models:/root/.ollama\n", "")),
                  ["keeps no volume at /root/.ollama"]),
    "tab_in_compose": (2, dict(T2, compose=sol.COMPOSE.replace("    image", "\timage")), ["has a tab on line"]),
    "no_gitignore": (2, dict(T2, gitignore=None), ["There's no work/llm-open-models/.gitignore"]),
    "gitignore_misses_gguf": (2, dict(T2, gitignore=sol.GITIGNORE.replace("*.gguf\n", "")),
                              ["doesn't ignore smollm2-360m-q4_k_m.gguf", "Add the line *.gguf"]),
    "gitignore_too_much": (2, dict(T2, gitignore=sol.GITIGNORE + "*.json\n"), ["also ignores results.json"]),
    "hello_no_key": (2, dict(T2, hello=part("hello", '                          headers={"Authorization": "Bearer ollama"},\n', "")),
                     ["need one that isn't empty"]),
    "hello_double_slash": (2, dict(T2, hello=part("hello", 'base_url.rstrip("/") + "/chat/completions"', 'base_url + "/chat/completions"')),
                           ["Join them cleanly", "double slash"]),
    "hello_no_v1_path": (2, dict(T2, hello=part("hello", 'base_url.rstrip("/") + "/chat/completions"', 'base_url.rstrip("/") + "/api/chat"')),
                         ["/chat/completions"]),
    "hello_returns_json": (2, dict(T2, hello=part("hello", 'return response.json()["choices"][0]["message"]["content"]', "return response.json()")),
                           ["Give back the reply's text"]),
    # Task 3
    "connect_short_timeout": (3, dict(T3, connect=part("connect", "timeout=timeout,", "timeout=5,")),
                              ["waits 5 seconds"]),
    "connect_no_key": (3, dict(T3, connect=part("connect", '\n                          headers={"Authorization": f"Bearer {key}"}', "")),
                       ["doesn't send the key"]),
    "connect_ignores_prefix": (3, dict(T3, connect=part("connect", 'names = [prefix + "BASE_URL", prefix + "API_KEY", prefix + "MODEL"]',
                                                         'names = ["LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"]')),
                               ["build each name from the prefix"]),
    "chat_no_retry": (3, dict(T3, chat=part("chat", '    try:\n        return post(client, body)\n    except httpx.TimeoutException:\n'
                                             '        print("(no answer in time: the model may still be loading. Trying once more.)",\n'
                                             '              file=sys.stderr)\n        return post(client, body)\n',
                                             "    return post(client, body)\n")),
                      ["catch httpx.TimeoutException"]),
    "chat_retries_forever": (3, dict(T3, chat=part("chat", '    try:\n        return post(client, body)\n    except httpx.TimeoutException:\n'
                                                    '        print("(no answer in time: the model may still be loading. Trying once more.)",\n'
                                                    '              file=sys.stderr)\n        return post(client, body)\n',
                                                    "    for _ in range(3):\n        try:\n            return post(client, body)\n"
                                                    "        except httpx.TimeoutException:\n            pass\n    return None\n")),
                             ["Try once more\n             only", "Try once more only"]),
    "chat_no_options": (3, dict(T3, chat=part("chat", ', **options}', '}')), ["didn't send \"temperature\": 0"]),
    "chat_returns_text": (3, dict(T3, chat=part("chat", "        return post(client, body)\n    except", "        return post(client, body)[\"choices\"][0][\"message\"][\"content\"]\n    except"),
                                  ask=part("ask", 'return reply["choices"][0]["message"]["content"]', "return reply")),
                          ["should give back the whole reply"]),
    "chat_sends_keep_alive": (3, dict(T3, chat=part("chat", '**options}', '"keep_alive": "30m", **options}')),
                              ["sent \"keep_alive\""]),
    "ask_no_system": (3, dict(T3, ask=part("ask", '[{"role": "system", "content": ASSISTANT_SYSTEM},\n                {"role": "user", "content": question}]',
                                           '[{"role": "user", "content": question}]')),
                      ["ASSISTANT_SYSTEM as a system message first"]),
    # Task 4
    "root_keeps_slash": (4, dict(T4, ollama_root=part("ollama_root", 'base_url.rstrip("/")', "base_url")), ["take it off first"]),
    "facts_under_v1": (4, dict(T4, model_facts=part("model_facts", 'httpx.get(root + "/api/tags"', 'httpx.get(root + "/v1/api/tags"')),
                       ["not under /v1", "not\n             under /v1", "not under\n             /v1"]),
    "facts_mebibytes": (4, dict(T4, model_facts=part("model_facts", "round(size / 1e6)", "round(size / 1024 / 1024)")), ["mebibytes"]),
    "facts_label_parameters": (4, dict(T4, model_facts=part("model_facts", 'parameters = info["model_info"]["general.parameter_count"]',
                                                             'parameters = info["details"]["parameter_size"]')),
                               ["rounded label", "crashed"]),
    "facts_get_show": (4, dict(T4, model_facts=part("model_facts", 'httpx.post(root + "/api/show", json={"model": name}', 'httpx.request("GET", root + "/api/show", json={"model": name}')),
                       ["didn't ask POST /api/show", "another method"]),
    "speed_no_warm_up": (4, dict(T4, tokens_per_second=part("tokens_per_second",
                                                            '    chat(client, model, [{"role": "user", "content": prompts[0]}], max_tokens=SPEED_MAX_TOKENS)\n', "")),
                         ["one first that isn't timed"]),
    "speed_times_warm_up": (4, dict(T4, tokens_per_second=part("tokens_per_second", "    for prompt in prompts:\n        started", "    started = time.perf_counter()\n    for prompt in prompts:\n        started0")
                                     .replace("    chat(client, model, [{\"role\": \"user\", \"content\": prompts[0]}], max_tokens=SPEED_MAX_TOKENS)\n",
                                              "    first = time.perf_counter()\n    warm = chat(client, model, [{\"role\": \"user\", \"content\": prompts[0]}], max_tokens=SPEED_MAX_TOKENS)\n")
                                     .replace("        seconds += time.perf_counter() - started\n", "")
                                     .replace("    return round(tokens / seconds, 1)",
                                              "    tokens += warm[\"usage\"][\"completion_tokens\"]\n    return round(tokens / (time.perf_counter() - first), 1)")),
                            ["it timed the first\n             call too", "timed the first"]),
    "speed_total_tokens": (4, dict(T4, tokens_per_second=part("tokens_per_second", 'reply["usage"]["completion_tokens"]', 'reply["usage"]["total_tokens"]')),
                           ["not total_tokens"]),
    "speed_no_max_tokens": (4, dict(T4, tokens_per_second=part("tokens_per_second", "        reply = chat(client, model, [{\"role\": \"user\", \"content\": prompt}],\n                     max_tokens=SPEED_MAX_TOKENS)",
                                                               "        reply = chat(client, model, [{\"role\": \"user\", \"content\": prompt}])")),
                            ["SPEED_MAX_TOKENS"]),
    "score_accepts_fences": (4, dict(T4, score_reply=part("score_reply", "answer = json.loads(text)", "answer = json.loads(text.strip().strip('`').removeprefix('json'))")),
                             ["``` fence"]),
    "score_no_type_check": (4, dict(T4, score_reply=part("score_reply", '    if not isinstance(answer, dict) or not isinstance(answer.get("lesson"), str):\n        return False, False\n',
                                                         '    if not isinstance(answer, dict):\n        return False, False\n')),
                            ["isn't a string", "no \"lesson\""]),
    "quality_percent": (4, dict(T4, quality=part("quality", '{"valid_json": valid / len(questions), "lesson_accuracy": right / len(questions)}',
                                                 '{"valid_json": 100 * valid / len(questions), "lesson_accuracy": 100 * right / len(questions)}')),
                        ["percentages"]),
    "quality_no_temperature": (4, dict(T4, quality=part("quality", "chat(client, model, messages, temperature=0)", "chat(client, model, messages)")),
                               ["temperature=0"]),
    "quality_counts": (4, dict(T4, quality=part("quality", '{"valid_json": valid / len(questions), "lesson_accuracy": right / len(questions)}',
                                                '{"valid_json": valid, "lesson_accuracy": right}')),
                       ["give back fractions"]),
    "compare_one_model": (4, dict(T4, compare=part("compare", "quality(client, name, questions, examples)", "quality(client, models[0], questions, examples)")),
                          ["Ask quality() with each row's own"]),
    "compare_no_file": (4, dict(T4, compare=part("compare", '    with open(path, "w") as f:\n        json.dump({"questions": QUESTION_IDS, "models": rows}, f, indent=2)\n', "")),
                        ["didn't write the results file"]),
}


@pytest.mark.parametrize("compose", [
    sol.COMPOSE.replace('"127.0.0.1:11434:11434"', '"11434:11434"'),  # every interface: allowed
    sol.COMPOSE.replace("ollama/ollama:0.40.24", "docker.io/ollama/ollama:0.40.24"),
    sol.COMPOSE.replace("ollama/ollama:0.40.24", "docker.io/library/ollama/ollama:0.40.24"),
], ids=["all_interfaces", "docker_io", "docker_io_library"])
def test_other_good_compose_files_pass(compose, task_modules, workspace, monkeypatch):
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**T2), tasks=(1, 2),
                         compose=compose)
    assert failures(results, 2) == [], failures(results, 2)


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    task, parts, messages = MISTAKES[name]
    parts = dict(parts)
    files = {k: parts.pop(k) for k in ("compose", "gitignore") if k in parts}
    if task >= 2:
        files.setdefault("compose", sol.COMPOSE)
        files.setdefault("gitignore", sol.GITIGNORE)
    else:
        files = {"compose": None, "gitignore": None}
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**parts),
                         tasks=range(1, task + 1), **files)
    for earlier in range(1, task):
        assert failures(results, earlier) == [], (earlier, failures(results, earlier))
    found = "\n".join(failures(results, task))
    assert found, f"task {task} passed"
    assert any(message in found for message in messages), found


OPTIONAL_MISTAKES = {
    "not_written": (sol.STUBS["compare_hosted"], ["uses compare_hosted(), which isn't written yet"]),
    "overwrites_file": (swap(sol.COMPARE_HOSTED, '    with open(path) as f:\n        data = json.load(f)\n    data["hosted"] = row\n',
                             '    data = {"hosted": row}\n'), ["keep what the results file already holds"]),
    "not_saved": (swap(sol.COMPARE_HOSTED, '    with open(path, "w") as f:\n        json.dump(data, f, indent=2)\n', ""),
                  ["under\n             \"hosted\"", "under \"hosted\""]),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained(name, task_modules, workspace, monkeypatch):
    code, messages = OPTIONAL_MISTAKES[name]
    sol.write_live_run(workspace, results=sol.hosted_results())
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**{**P, "compare_hosted": code}),
                         tasks=(6,))
    found = "\n".join(failures(results, 6))
    assert any(message in found for message in messages), found


# Task 5: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, f"There's no work/{SLUG}/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "gemini": ([dict(c, model="gemini-3.5-flash-lite") for c in sol.LIVE_CALLS],
               {"upstream_host": "generativelanguage.googleapis.com"}, "runs on your own Ollama"),
    "no_show": ([c for c in sol.LIVE_CALLS if c["path"] != "/api/show"], {}, "never asked Ollama's /api/show"),
    "one_model_missing": ([c for c in sol.LIVE_CALLS if c["model"] != MODELS[2]], {},
                          f"{MODELS[2]} answered 0 request(s)"),
    "fake_model": ([dict(c, model="course-model") for c in sol.LIVE_CALLS], {}, "from a run on the course's fake model"),
    "too_few": (sol.LIVE_CALLS[:20], {}, "needs at least 30"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(name, task_modules, workspace, monkeypatch):
    calls, kwargs, message = LIVE_MISTAKES[name]
    if calls is not None:
        sol.write_live_run(workspace, calls, **kwargs)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(5,),
                         commit=kwargs.get("commit", True))
    assert any(message in m for m in failures(results, 5)), failures(results, 5)


def test_live_run_on_127_0_0_1_passes(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace, upstream_host="127.0.0.1:11434")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(5,))
    assert failures(results, 5) == []


def test_results_not_committed_is_explained(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace, commit=False)
    git(workspace, "add", sol.LIVE)
    git(workspace, "commit", "-q", "-m", "only the record")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(5,), commit=False)
    assert any("results.json isn't committed" in m for m in failures(results, 5)), failures(results, 5)


def _results_with(**changes):
    """live_results() with the q4_K_M row changed."""
    data = sol.live_results()
    data["models"][0].update(changes)
    return data


RESULTS_MISTAKES = {
    "fake_speeds": (dict(tokens_per_second=448.3), "its fastest reply got 32.0"),
    "percent": (dict(valid_json=100), "a fraction from 0 to 1"),
    "not_a_count": (dict(lesson_accuracy=0.25), "isn't a count out of the 10 questions"),
    "right_beats_valid": (dict(valid_json=0.1, lesson_accuracy=0.2), "which can't happen"),
    "no_speed": (dict(tokens_per_second=None), "a number above 0"),
}


@pytest.mark.parametrize("name", RESULTS_MISTAKES)
def test_results_that_dont_fit_the_run_are_refused(name, task_modules, workspace, monkeypatch):
    changes, message = RESULTS_MISTAKES[name]
    sol.write_live_run(workspace, results=_results_with(**changes))
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(5,))
    assert any(message in m for m in failures(results, 5)), failures(results, 5)


def test_hosted_row_from_the_fake_is_refused(task_modules, workspace, monkeypatch):
    data = sol.hosted_results()
    data["hosted"]["name"] = "course-hosted"
    sol.write_live_run(workspace, results=data)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(6,))
    assert any("not a hosted one" in m for m in failures(results, 6)), failures(results, 6)
