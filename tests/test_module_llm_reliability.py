"""llm-reliability: the module's checks, the given code, and the lesson's examples.

A few tests go through the CLI, as a learner would; the likely-mistake variants run the task
checks in-process (`run_checks`). Each mistake variant keeps every other part right (via
llm_reliability.build), so the check for the mistaken task is the one that fails and explains
itself. The fake model's embeddings are real bge vectors, so these tests need the embedding
model (`uv run course models`).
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
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_reliability as sol

from course.fake_llm import load_script
from course.testing import FriendlyFailure, fake_llm

SLUG = "llm-reliability"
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
def given(checks):
    return checks.given()


def load_code(text, given, file=MODULE / "starter" / "reliable.py"):
    """A learner's reliable.py, run here as a module, with the course's given assistant.py."""
    module = type(sys)("reliable")
    module.__file__ = str(file)
    exec(compile(text, "reliable.py", "exec"), module.__dict__)  # noqa: S102 - our own code
    return module


@pytest.fixture(scope="module")
def ref(given):
    return load_code(sol.SOLUTION, given)


def settings_for(server, **changes):
    return {"base_url": server.base_url, "api_key": KEY, "model": "course-model",
            "embed_model": "course-embed", "embed_dimensions": None, "min_score": 0.70, **changes}


def client_for(server, timeout=10):
    return httpx.Client(base_url=server.base_url, headers={"Authorization": f"Bearer {KEY}"},
                        timeout=timeout)


def quiet(func, *args, **kwargs):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return func(*args, **kwargs)


# ---------------------------------------------------------------------------------------------
# Running the task checks in-process, against a workspace that holds one version of reliable.py


@pytest.fixture(scope="module")
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"llm_reliability_{f.stem}", f)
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


def put(workspace, text, gitignore=sol.GITIGNORE, budget=None, commit=True):
    folder = workspace / "work" / SLUG
    (folder / "reliable.py").write_text(text)
    for name, content in ((".gitignore", gitignore), ("test_budget.py", budget)):
        if content is None:
            (folder / name).unlink(missing_ok=True)
        else:
            (folder / name).write_text(content)
    if commit:
        git(workspace, "add", "-A")
        git(workspace, "commit", "-q", "--allow-empty", "-m", "work")


def run_checks(task_modules, workspace, monkeypatch, text, tasks=(1, 2, 3, 4, 5), only=None,
               **files):
    """Run the task checks on reliable.py = text. Returns {task: [(test name, message or None)]},
    each message ending with the "(see lesson.md#...)" link the learner gets. `only` keeps the
    checks whose name contains it."""
    put(workspace, text, **files)
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    for name in list(os.environ):
        if name.startswith("LLM_"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setitem(sys.modules, "_checks", task_modules[0])
    results = {}
    for task in tasks:
        module = task_modules[task]
        results[task] = []
        for name, func in vars(module).items():
            if not (name.startswith("test_") and callable(func)) or (only and only not in name):
                continue
            try:
                quiet(func)
                results[task].append((name, None))
            except FriendlyFailure as failure:
                link = f"\n(see {failure.see})" if failure.see else ""
                results[task].append((name, failure.friendly + link))
    return results


def failures(results, task):
    return [message for _, message in results[task] if message is not None]


# ---------------------------------------------------------------------------------------------
# Structure


TITLES = ["Retries with backoff", "Exact response caching", "Semantic caching",
          "Fall back to a second model", "Stream for perceived speed", "Run it on a real model",
          "A latency and cost budget test"]


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 7
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert title == TITLES[int(number) - 1]
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task7_a_latency_and_cost_budget_test.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name, stub in sol.STUBS.items():
        assert sol.STARTER.count(stub) == 1, name
        assert "raise NotImplementedError" in stub or "None" in stub, name
    assert "raise NotImplementedError" not in sol.SOLUTION


def test_starter_assistant_is_the_shared_one():
    assert (MODULE / "starter/assistant.py").read_bytes() == \
        (ROOT / "tests/assistant_base/assistant.py").read_bytes()


def test_fake_starts_from_the_shared_fragment():
    base = json.loads((ROOT / "tests/assistant_base/fake_llm.json").read_text())
    mine = json.loads(SCRIPT.read_text())
    assert mine["model"] == base["model"] and mine["embedding_models"] == base["embedding_models"]
    assert mine["default"] == base["default"]
    names = [r["name"] for r in mine["rules"]]
    for rule in base["rules"]:
        assert rule in mine["rules"], rule["name"]
    # The streamed undo reply must come before the shared grounded one, which would answer first.
    assert names.index("stream-undo") < names.index("undo-grounded")


def test_no_real_looking_keys_or_unknown_fields_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    env = (MODULE / "starter/.env.example").read_text()
    assert "LLM_API_KEY=course-test-key" in env and "LLM_EMBED_MODEL=course-embed" in env
    assert "ASSISTANT_MIN_SCORE" not in env  # it would shadow the root .env's in a live run
    assert "\nLLM_FALLBACK_MODEL" not in env  # commented until Task 4
    assert '"seed"' not in sol.SOLUTION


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
    """Modules 45-50 are built at the same time: the lesson names them, never links them."""
    assert not re.search(r"\]\((?:\.\./)?(?:llm-observability|llm-safety|llm-api|"
                         r"llm-model-serving|llm-deployment)", LESSON)
    assert "modules/llm-" not in LESSON.replace("modules/llm-reliability/", "")
    assert not re.search(r"\bmodule \d+\b", LESSON, re.IGNORECASE)


def test_curriculum_entry():
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert entry["requires"] == ["llm-observability"]
    assert entry["track"] == "LLM application engineering"
    assert entry["needs_models"] is True
    assert entry["live"] == "uv run python work/llm-reliability/reliable.py live"
    assert entry["live_needs"] == ["LLM_EMBED_MODEL"]
    assert "uv run course live llm-reliability" in LESSON


def test_pairs_file():
    """pairs.jsonl: 40 pairs, half dev and half held out, half same and half different."""
    data = [json.loads(line) for line in (MODULE / "starter/pairs.jsonl").read_text().splitlines()]
    assert len(data) == 40
    assert all(set(p) == {"a", "b", "same", "split"} for p in data)
    for split in ("dev", "test"):
        part = [p for p in data if p["split"] == split]
        assert len(part) == 20 and sum(p["same"] for p in part) == 10, split
    assert {"a": "How do I undo my last commit?", "b": "How do I undo my last push?",
            "same": False, "split": "dev"} in data


# ---------------------------------------------------------------------------------------------
# The fake model's script, and the reference against it


def test_every_rule_is_reached_by_the_reference(ref, checks):
    index = checks.index()
    used = set()
    sleeps = checks.Sleeps()
    with fake_llm(SCRIPT) as server, client_for(server, timeout=1) as client:
        for text in ("Test my retries", "Take your time"):
            quiet(ref.chat_with_retries, client, "course-model", [{"role": "user", "content": text}],
                  sleep=sleeps)
        with pytest.raises(Exception, match="503"):
            quiet(ref.chat_with_retries, client, "course-down", [{"role": "user", "content": "Hi"}],
                  sleep=sleeps)
        used |= {r["rule"] for r in server.model_requests}
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        settings = settings_for(server)
        for question in ("How do I undo my last commit?", "What does a KeyError mean?",
                         "How do I run one test file with pytest?", "What does git status show?"):
            quiet(ref.ask, client, index, settings, question)
            quiet(ref.chat_with_retries, client, "course-model", [{"role": "user", "content": question}])
        quiet(ref.stream_question, client, index, settings, "How do I undo my last commit?")
        used |= {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in load_script(SCRIPT)["rules"]} | {"default"}
    assert names - used == set(), names - used


def test_the_tuning_numbers_the_lesson_shows(ref, given):
    """Real bge numbers, through the fake and the assistant's embed(): the pick is 0.94, and the
    held-out set finds one wrong hit (test file vs test function)."""
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            pick, row = ref.tune(client, settings_for(server))
    assert pick == 0.94
    assert row == {"threshold": 0.94, "hit_rate": 0.2, "wrong_hits": 1}
    assert "wrong hit: 0.96  How do I run one test file with pytest? | How do I run one test " \
           "function with pytest?" in out.getvalue()
    for line in out.getvalue().splitlines():
        assert line in LESSON, line


def test_scores_keep_away_from_the_grid(ref, given):
    """No pair scores within 0.001 of a threshold in the table, so another CPU's last digits
    can't change the lesson's counts."""
    pairs = ref.load_pairs(MODULE / "starter/pairs.jsonl")
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        scores = ref.pair_scores(client, settings_for(server), pairs)
    assert min(abs(s - t) for s in scores for t in ref.THRESHOLDS) > 0.001


# ---------------------------------------------------------------------------------------------
# The lesson's examples are what the given code, the fake model and the reference really give


def lesson_blocks():
    """The lesson's `>>>` blocks, indented ones (inside a numbered step) included, dedented."""
    blocks = []
    for indent, body in re.findall(r"^( *)```python\n((?:\1>>> ).*?)^\1```", LESSON,
                                   re.DOTALL | re.MULTILINE):
        blocks.append("\n".join(line[len(indent):] for line in body.splitlines()) + "\n")
    return blocks


def test_lesson_examples(given, checks, tmp_path):
    """Every `>>>` block of the lesson, run against a fresh fake model, prints what the lesson
    shows. A line with `# about` is a timing, compared loosely; `...` in a shown line matches
    anything."""
    blocks = lesson_blocks()
    assert len(blocks) >= 8, len(blocks)
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    ref = load_code(sol.SOLUTION, given, file=folder / "reliable.py")
    index = checks.index()
    for block in blocks:
        with fake_llm(SCRIPT) as server, client_for(server) as client:
            env = {**vars(ref), "index": index}
            statements, shown = [], []
            for line in block.splitlines():
                if line.startswith(">>> ") or line == ">>>":
                    statements.append([line[4:]])
                elif line.startswith("... ") or line == "...":
                    statements[-1].append(line[4:])
                else:
                    shown.append(line)
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(out):
                for lines in statements:
                    code = "\n".join(lines)
                    if code.startswith("settings = load_settings()"):
                        env["settings"] = settings_for(server)
                        continue
                    if code.startswith("client = open_client(settings)"):
                        env["client"] = client
                        continue
                    if code.startswith("index = build_index("):
                        # The real one embeds or reads the cache: the counts vary, the line doesn't.
                        print(f"Indexed {len(index['chunks'])} chunks: 0 embedded, "
                              f"{len(index['chunks'])} from the cache.", file=sys.stderr)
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
                pattern = re.escape(w).replace(re.escape("..."), ".*")
                assert re.fullmatch(pattern, g), (block, g, w)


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


def test_lesson_shows_the_reference_files():
    """Word for word, inside the numbered step that gives each one."""
    import textwrap
    assert textwrap.indent(sol.GITIGNORE, "   ") in LESSON
    assert textwrap.indent(sol.BUDGET_TEST, "   ") in LESSON


def section(heading):
    """The lesson's text from this heading to the next heading of the same level or higher."""
    start = LESSON.index(heading)
    level = heading.split(" ")[0]
    ends = [LESSON.find(f"\n{h} ", start + 1) for h in ("#" * n for n in range(1, len(level) + 1))]
    ends = [e for e in ends if e != -1]
    return LESSON[start:min(ends) if ends else len(LESSON)]


def test_lesson_fixes_from_the_evaluation():
    """What the 2026-12-22 evaluation found unclear or wrong in the lesson stays fixed."""
    flat = " ".join(LESSON.split())
    # The early `>>>` examples need setup that comes later: say so before the first one.
    assert flat.index("read them, don't type them yet") < flat.index(">>> ")
    # A dropped stream raises from httpx (the lines don't just stop), and [DONE] doesn't mean
    # the answer is whole: a token-limited one ends with "length" and [DONE] too.
    streaming = " ".join(section("## Streaming and time to first token").split())
    assert "the lines just stop" not in flat.replace("a proxy ends it cleanly, the lines just stop", "")
    assert "httpx.ReadError" in streaming and "httpx.TransportError" in streaming
    assert '"finish_reason": "length"' in streaming
    task5 = " ".join(section("### Task 5: Stream for perceived speed").split())
    assert "except httpx.TransportError as err:" in task5
    assert "`if piece:`" in task5
    # What the layers don't protect: the embedding calls and the stream.
    assert "can be retried only before its first piece" in flat
    assert "run `uv run course live llm-reliability` again" in flat
    # The worst-case wait, and a deadline for the whole request.
    assert "an overall deadline" in flat
    # The time it takes, by the lesson's own numbers: 1.5 h + 6 tasks of half an hour.
    assert "about **four and a half hours**" in flat
    # A cache hit still embeds the question; the in-memory semantic cache empties at exit.
    assert "it costs nothing and answers in a millisecond" not in flat
    assert "every cache hit costs $0" not in flat
    assert "empties when the program stops" in flat
    # A module the curriculum doesn't have yet is described, not named.
    assert "Serving with FastAPI" not in flat
    # If 8101 is busy too.
    assert "--port 8102" in flat
    # The budget test asks with no cache: it can't catch a missing one.
    assert "a missing cache" not in flat
    # Ollama in Docker on a Mac: too slow for the index.
    ollama = flat[flat.index("No key? Run the models with Ollama."):]
    assert "Docker" in ollama


def test_hints_and_starter_name_the_dropped_connection():
    """Task 5's hint and the stub's docstring say what the dropped-connection check wants."""
    hints = (MODULE / "hints.md").read_text()
    task5 = hints[hints.index("## Task 5"):hints.index("## Task 6")]
    assert "except httpx.TransportError as err:" in task5
    assert "httpx.TransportError" in sol.STUBS["stream_chat"]


def test_main_runs_every_command_on_the_fake(tmp_path):
    """reliable.py's commands, as the lesson runs them, against a fake model."""
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    (folder / "reliable.py").write_text(sol.SOLUTION)
    shutil.copytree(ROOT / "data", tmp_path / "data")
    shutil.copytree(ROOT / ".cache" / "assistant", tmp_path / ".cache" / "assistant",
                    dirs_exist_ok=True) if (ROOT / ".cache" / "assistant").is_dir() else None
    with fake_llm(SCRIPT) as server:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("LLM_", "ASSISTANT_"))}
        env.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model",
                   LLM_EMBED_MODEL="course-embed")

        def run(*args):
            r = subprocess.run([sys.executable, str(folder / "reliable.py"), *args], env=env,
                               cwd=tmp_path, capture_output=True, text=True, timeout=180)
            assert r.returncode == 0, r.stderr
            return r.stdout, r.stderr

        out, err = run("retry")
        assert "It worked on the third try." in out and "(503: trying again in" in err
        out, _ = run("ask", "How do I undo my last commit?")
        assert "(answered by course-model)" in out
        out, _ = run("ask", "How do I undo my last commit?")
        assert "(from the exact cache: no model call)" in out
        assert (folder / "cache.db").is_file()
        assert "Pick: 0.94" in run("tune")[0]
        out, _ = run("stream", "How do I undo my last commit?")
        assert "(first token after" in out
        env["LLM_FALLBACK_MODEL"] = "course-backup"
        env["LLM_MODEL"] = "course-down"
        out, _ = run("ask", "What does a KeyError mean?")
        assert "(answered by course-backup, the fallback)" in out


@pytest.mark.parametrize("stage, command", [("TASK1", ["retry"]),
                                            ("TASK2", ["ask", "What does a KeyError mean?"]),
                                            ("TASK3", ["tune"])])
def test_each_command_works_at_its_task(tmp_path, stage, command):
    """The lesson runs `reliable.py retry` after Task 1, `ask` after Task 2, and so on: each works
    with only the functions written so far."""
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    shutil.copytree(ROOT / "data", tmp_path / "data")
    (folder / "reliable.py").write_text(sol.build(**getattr(sol, stage)))
    with fake_llm(SCRIPT) as server:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("LLM_", "ASSISTANT_"))}
        env.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model",
                   LLM_EMBED_MODEL="course-embed")
        r = subprocess.run([sys.executable, str(folder / "reliable.py"), *command], env=env,
                           cwd=tmp_path, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip()


def test_live_on_the_fake_writes_the_results(tmp_path, monkeypatch):
    """live() itself, pointed at the fake (course live would refuse it; this is the code path):
    the second pass makes no chat call, and the record ends with it."""
    folder = tmp_path / "work" / SLUG
    shutil.copytree(MODULE / "starter", folder)
    (folder / "reliable.py").write_text(sol.SOLUTION)
    shutil.copytree(ROOT / "data", tmp_path / "data")
    with fake_llm(SCRIPT) as server:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("LLM_", "ASSISTANT_"))}
        env.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model",
                   LLM_EMBED_MODEL="course-embed", LLM_FALLBACK_MODEL="course-backup")
        r = subprocess.run([sys.executable, str(folder / "reliable.py"), "live"], env=env,
                           cwd=tmp_path, capture_output=True, text=True, timeout=180)
        assert r.returncode == 0, r.stderr
        paths = [q["path"] for q in server.requests]
        bodies = [q["body"] for q in server.requests]
    results = json.loads((folder / "live_results.json").read_text())
    assert results["first_pass"]["model_calls"] == 4
    assert results["second_pass"] == {"model_calls": 0, "cache_hits": 4,
                                      "top_scores": results["first_pass"]["top_scores"]}
    assert 0 < results["stream"]["ttft"] < results["stream"]["seconds"]
    chats = [i for i, p in enumerate(paths) if p.endswith("/chat/completions")]
    assert len(chats) == 5 and all(b["model"] == "course-model" for b in bodies if "messages" in b)
    assert all(p.endswith("/embeddings") for p in paths[chats[-1] + 1:])
    assert len(paths[chats[-1] + 1:]) == 4


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_root_gitignore_covers_env_but_not_the_cache(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    for path, ignored in ((f"work/{SLUG}/.env", True), (".env", True),
                          (f"work/{SLUG}/cache.db", False)):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner,
                           capture_output=True, text=True)
        assert (r.returncode == 0) == ignored, path


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "RETRY_STATUSES is still None" in r.stdout, r.stdout
    assert "Task 1: Retries with backoff" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)  # it commits its own work, live run included
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): A latency and cost budget test" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)  # it commits its own work, live run included
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5])
def test_each_task_version_passes_its_own_task(learner, n):
    """The lesson builds reliable.py up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    sol.write_only(learner, gitignore=None if n == 1 else sol.GITIGNORE, **getattr(sol, f"TASK{n}"))
    commit_all(learner, "work")
    r = check(learner)
    for done in range(n):
        assert f"✓ Task {done + 1}: {TITLES[done]}" in r.stdout, (n, r.stdout)
    assert f"✗ Task {n + 1}: {TITLES[n]}" in r.stdout, (n, r.stdout)
    if n == 5:
        assert f"There's no work/{SLUG}/live_run.json yet" in r.stdout, r.stdout


def test_reference_passes_in_process(task_modules, workspace, monkeypatch):
    sol.write_live_run(workspace)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION,
                         tasks=(1, 2, 3, 4, 5, 6, 7), budget=sol.BUDGET_TEST)
    for task in results:
        assert failures(results, task) == [], (task, failures(results, task))


def test_a_tracked_env_file_fails_task_2(workspace, task_modules, monkeypatch):
    env = workspace / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(workspace, "add", "-f", str(env))
    commit_all(workspace, "oops")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(2,), only="env")
    assert any(f"Git is tracking work/{SLUG}/.env" in m for m in failures(results, 2))


def test_a_committed_cache_fails_task_2(workspace, task_modules, monkeypatch):
    db = workspace / "work" / SLUG / "cache.db"
    db.write_bytes(b"")
    git(workspace, "add", "-f", str(db))
    commit_all(workspace, "oops")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(2,),
                         only="cache_file")
    assert any("Git is tracking work/llm-reliability/cache.db" in m for m in failures(results, 2))


# ---------------------------------------------------------------------------------------------
# Likely mistakes, each with its own message (in-process)


P = sol.PARTS
T1, T2, T3, T4, T5 = sol.TASK1, sol.TASK2, sol.TASK3, sol.TASK4, sol.TASK5


def part(name, old, new):
    return swap(P[name], old, new)


R = "chat_with_retries"
MISTAKES = {
    # Task 1
    "statuses_not_set": (1, {}, "statuses", ["RETRY_STATUSES is still None"]),
    "statuses_with_400": (1, dict(T1, RETRY_STATUSES="RETRY_STATUSES = {400, 408, 429, 500, 502, 503, 504}\n"),
                          "statuses", ["Never retry them"]),
    "statuses_missing_408": (1, dict(T1, RETRY_STATUSES="RETRY_STATUSES = {429, 500, 502, 503, 504}\n"),
                             "statuses", ["missing 408"]),
    "statuses_missing_links_the_table": (1, dict(T1, RETRY_STATUSES="RETRY_STATUSES = {429, 500, 502, 503, 504}\n"),
                                         "statuses", ["own trouble). (see lesson.md#how-model-apis-fail)"]),
    "statuses_extra_links_the_table": (1, dict(T1, RETRY_STATUSES="RETRY_STATUSES = {408, 409, 429, 500, 502, 503, 504}\n"),
                                       "statuses", ["also has 409. Keep to 408, 429, 500, 502, 503 and 504. "
                                                    "(see lesson.md#how-model-apis-fail)"]),
    "statuses_strings": (1, dict(T1, RETRY_STATUSES='RETRY_STATUSES = {"408", "429", "500", "502", "503", "504"}\n'),
                         "statuses", ["write 429, not \"429\""]),
    "retry_after_text": (1, dict(T1, retry_after_seconds="def retry_after_seconds(value, now=None):\n    return value or None\n\n\n"),
                         "retry_after", ["float(value)"]),
    "retry_after_no_date": (1, dict(T1, retry_after_seconds="def retry_after_seconds(value, now=None):\n    if not value:\n        return None\n    try:\n        return max(0.0, float(value))\n    except ValueError:\n        return None\n\n\n"),
                            "retry_after", ["parsedate_to_datetime"]),
    "retry_after_ignores_now": (1, dict(T1, retry_after_seconds=part("retry_after_seconds", "(now or datetime.now(timezone.utc))",
                                                                     "datetime.now(timezone.utc)")),
                                "retry_after", ["Use the `now`"]),
    "retry_after_negative": (1, dict(T1, retry_after_seconds=part("retry_after_seconds", "return max(0.0, seconds)", "return seconds")),
                             "retry_after", ["max(0.0, seconds)"]),
    "backoff_no_cap": (1, dict(T1, backoff_delay=part("backoff_delay", "min(MAX_DELAY, BASE_DELAY * 2 ** attempt)", "BASE_DELAY * 2 ** attempt")),
                       "backoff", ["MAX_DELAY"]),
    "backoff_no_jitter": (1, dict(T1, backoff_delay=part("backoff_delay", "return rng.uniform(0, min(MAX_DELAY, BASE_DELAY * 2 ** attempt))",
                                                         "rng.random()\n    return min(MAX_DELAY, BASE_DELAY * 2 ** attempt)")),
                          "backoff", ["that's no jitter"]),
    "backoff_equal_jitter": (1, dict(T1, backoff_delay=part("backoff_delay", "return rng.uniform(0, min(MAX_DELAY, BASE_DELAY * 2 ** attempt))",
                                                            "half = min(MAX_DELAY, BASE_DELAY * 2 ** attempt) / 2\n    return half + rng.uniform(0, half)")),
                             "backoff", ["equal jitter"]),
    "backoff_random_module": (1, dict(T1, backoff_delay=part("backoff_delay", "rng.uniform(", "random.uniform(")),
                              "backoff", ["didn't use the rng"]),
    "backoff_linear": (1, dict(T1, backoff_delay=part("backoff_delay", "BASE_DELAY * 2 ** attempt", "BASE_DELAY * (attempt + 1)")),
                       "backoff", ["doubled each try"]),
    "no_retry_at_all": (1, dict(T1, chat_with_retries="def chat_with_retries(client, model, messages, attempts=MAX_ATTEMPTS, sleep=time.sleep,\n                      rng=random, **params):\n    response = client.post(\"/chat/completions\", json={\"model\": model, \"messages\": messages, **params})\n    if response.is_error:\n        raise AssistantError(response.status_code, assistant._error_message(response))\n    return response.json()\n\n\n"),
                        "until_it_works", ["gave up after the first answer"]),
    "retries_everything": (1, dict(T1, chat_with_retries=part(R, "            if response.status_code not in RETRY_STATUSES:\n                raise problem  # 400, 401, 403, 404, 422...: trying again won't help\n", "")),
                           "client_error", ["Never retry them", "is a client error"]),
    "ignores_retry_after": (1, dict(T1, chat_with_retries=part(R, 'wait = retry_after_seconds(response.headers.get("retry-after"))', "wait = None")),
                            "until_it_works", ["Retry-After: 1"]),
    "real_sleep": (1, dict(T1, chat_with_retries=part(R, "        sleep(wait)\n", "        time.sleep(0.01)\n")),
                   "until_it_works", ["not\n             time.sleep", "not time.sleep"]),
    "sleeps_after_last": (1, dict(T1, chat_with_retries=part(R, "        if attempt == attempts - 1:\n            raise problem\n        if wait is None:\n            wait = backoff_delay(attempt, rng)\n        elif wait > MAX_RETRY_AFTER:\n            raise problem\n        say(f\"({problem.status or 'no answer'}: trying again in {wait:.1f} s)\")\n        sleep(wait)\n",
                                                              "        if wait is None:\n            wait = backoff_delay(attempt, rng)\n        elif wait > MAX_RETRY_AFTER:\n            raise problem\n        sleep(wait)\n        if attempt == attempts - 1:\n            raise problem\n")),
                          "gives_up", ["Wait only\n             between tries", "Wait only between tries"]),
    "max_attempts_constant": (1, dict(T1, chat_with_retries=part(R, "for attempt in range(attempts):", "for attempt in range(MAX_ATTEMPTS):").replace("if attempt == attempts - 1:", "if attempt == MAX_ATTEMPTS - 1:")),
                              "gives_up", ["not MAX_ATTEMPTS"]),
    "no_timeout_retry": (1, dict(T1, chat_with_retries=part(R, "except httpx.TransportError as err:", "except httpx.ConnectError as err:")),
                         "timeout", ["A timeout is worth another try"]),
    "transport_error_escapes": (1, dict(T1, chat_with_retries=part(R, "        if attempt == attempts - 1:\n            raise problem\n",
                                                                    "        if attempt == attempts - 1:\n            raise RuntimeError(problem.message)\n")),
                                "no_answer", ["Raise AssistantError(None"]),
    "waits_too_long": (1, dict(T1, chat_with_retries=part(R, "        elif wait > MAX_RETRY_AFTER:\n            raise problem\n", "")),
                       "too_long", ["longer than MAX_RETRY_AFTER"]),
    "raise_for_status": (1, dict(T1, chat_with_retries=part(R, "            if not response.is_error:\n                return response.json()\n",
                                                            "            response.raise_for_status()\n            return response.json()\n")),
                         "until_it_works", ["raise_for_status()", "gave up after the first answer"]),
    "statuses_with_404": (1, dict(T1, RETRY_STATUSES="RETRY_STATUSES = {404, 408, 429, 500, 502, 503, 504}\n"),
                          "statuses", ["Never retry them. (see lesson.md#how-model-apis-fail)"]),
    "client_errors_400_401_only": (1, dict(T1, chat_with_retries=part(R, "if response.status_code not in RETRY_STATUSES:",
                                                                       "if response.status_code in (400, 401):")),
                                   "client_error", ["404 is a client error: the same request gets the same answer, so raise "
                                                    "AssistantError at once. (see lesson.md#how-model-apis-fail)"]),
    # Task 2
    "no_gitignore": (2, dict(T2, gitignore=None), "cache_file", ["Git doesn't ignore work/llm-reliability/cache.db"]),
    "key_not_sorted": (2, dict(T2, cache_key=part("cache_key", ", sort_keys=True", "")), "cache_key", ["sort_keys=True"]),
    "key_no_model": (2, dict(T2, cache_key=part("cache_key", "[CACHE_VERSION, model, messages, params or {}]", "[CACHE_VERSION, messages, params or {}]")),
                     "cache_key", ["only the model changed"]),
    "key_no_params": (2, dict(T2, cache_key=part("cache_key", "[CACHE_VERSION, model, messages, params or {}]", "[CACHE_VERSION, model, messages]")),
                      "cache_key", ["only the temperature changed"]),
    "key_no_version": (2, dict(T2, cache_key=part("cache_key", "[CACHE_VERSION, model, messages, params or {}]", "[model, messages, params or {}]")),
                       "cache_key", ["after CACHE_VERSION changed"]),
    "key_question_only": (2, dict(T2, cache_key=part("cache_key", "[CACHE_VERSION, model, messages, params or {}]", "[CACHE_VERSION, model, messages[-1], params or {}]")),
                          "cache_key", ["only the system prompt changed"]),
    "key_md5_style": (2, dict(T2, cache_key=part("cache_key", "hashlib.sha256(text.encode()).hexdigest()", "str(hash(text))")),
                      "cache_key", ["64 hex"]),
    "key_none_vs_empty": (2, dict(T2, cache_key=part("cache_key", "params or {}", "params")), "cache_key", ["params or {}"]),
    "caches_cut_off": (2, dict(T2, cacheable=part("cacheable", 'choice.get("finish_reason") == "stop" and ', "")), "cacheable", ["\"length\""]),
    "caches_refusals": (2, dict(T2, cacheable=part("cacheable", ' and bool(choice["message"].get("content"))', "")), "cacheable", ["refusal"]),
    "no_i_dont_know": (2, dict(T2, cacheable=part("cacheable", 'bool(choice["message"].get("content"))',
                                                  'bool(choice["message"].get("content")) and not choice["message"]["content"].startswith("I don\'t know")')),
                       "cacheable", ["I don't know"]),
    "get_ignores_ttl": (2, dict(T2, get=part("get", " or self.clock() - row[1] >= self.ttl", "")), "response_cache", ["61 seconds after"]),
    "get_uses_time": (2, dict(T2, get=part("get", "self.clock() - row[1]", "time.time() - row[1]")), "response_cache", ["not time.time()"]),
    "no_counts": (2, dict(T2, get=part("get", "            self.misses += 1\n", "")), "response_cache", ["Add 1 to self.misses"]),
    "put_no_commit": (2, dict(T2, put=part("put", "        self.db.commit()\n", "")), "response_cache", ["self.db.commit()"]),
    "put_dict_not_json": (2, dict(T2, put=part("put", "json.dumps(reply)", "reply")), "response_cache", ["json.dumps(reply)"]),
    "put_insert_only": (2, dict(T2, put=part("put", "INSERT OR REPLACE", "INSERT OR IGNORE")), "response_cache", ["INSERT OR REPLACE"]),
    "cacheable_only_rejects_length": (2, dict(T2, cacheable=part("cacheable", 'choice.get("finish_reason") == "stop" and ',
                                                                 'choice.get("finish_reason") != "length" and ')),
                                      "cacheable", ['(finish_reason "content_filter")']),
    # Task 3
    "lookup_first_not_best": (3, dict(T3, lookup=part("lookup", "            if score > best_score:\n", "            if best is None:\n")),
                              "lookup", ["the closest of the two"]),
    "lookup_no_threshold": (3, dict(T3, lookup=part("lookup", "if best is None or best_score < self.threshold:", "if best is None:")),
                            "lookup", ["under the threshold 0.9"]),
    "lookup_query_not_normalised": (3, dict(T3, lookup=part("lookup", "query = normalise(vector)", "query = vector")),
                                    "lookup", ["Normalise the query too"]),
    "add_not_normalised": (3, dict(T3, add=part("add", '"vector": normalise(vector)', '"vector": vector')), "lookup", ["[0.6, 0.8]"]),
    "lookup_entry_first": (3, dict(T3, lookup=part("lookup", "return best_score, best", "return best, best_score")), "lookup", ["the score first", "score"]),
    "scores_two_calls": (3, dict(T3, pair_scores="def pair_scores(client, settings, pairs):\n    a = [normalise(v) for v in embed(client, settings[\"embed_model\"], [p[\"a\"] for p in pairs])]\n    b = [normalise(v) for v in embed(client, settings[\"embed_model\"], [p[\"b\"] for p in pairs])]\n    return [sum(x * y for x, y in zip(u, v)) for u, v in zip(a, b)]\n\n\n"),
                         "pair_scores", ["call embed() once"]),
    "scores_not_normalised": (3, dict(T3, pair_scores=part("pair_scores", "[normalise(v) for v in embed(", "[(v) for v in embed(")),
                              "pair_scores", []),  # bge's vectors already have length 1: passes, and that's fine
    "table_percent": (3, dict(T3, threshold_table=part("threshold_table", "sum(s >= t for s in same) / len(same)", "100 * sum(s >= t for s in same) / len(same)")),
                      "table", ["not a percentage"]),
    "table_over_all_pairs": (3, dict(T3, threshold_table=part("threshold_table", "/ len(same)", "/ len(scores)")),
                             "table", ["not all pairs"]),
    "table_strictly_above": (3, dict(T3, threshold_table=part("threshold_table", "sum(s >= t for s in same)", "sum(s > t for s in same)")
                                     .replace("sum(s >= t for s in different)", "sum(s > t for s in different)")),
                             "table", ["a score equal to the threshold is a hit"]),
    "lookup_strictly_above": (3, dict(T3, lookup=part("lookup", "best_score < self.threshold", "best_score <= self.threshold")),
                              "lookup", ["A score equal to the threshold is a hit"]),
    "pick_highest": (3, dict(T3, pick_threshold=part("pick_threshold", 'key=lambda row: row["threshold"])', 'key=lambda row: -row["threshold"])')),
                     "pick", ["LOWEST"]),
    "threshold_unset": (3, {k: v for k, v in T3.items() if k != "THRESHOLD"}, "tuned", ["THRESHOLD is still None"]),
    "threshold_too_low": (3, dict(T3, THRESHOLD="THRESHOLD = 0.92\n"), "tuned", ["THRESHOLD is 0.92"]),
    # Task 4
    "falls_back_on_400": (4, dict(T4, chat_with_fallback=part("chat_with_fallback", "        if not fallback or (err.status is not None and err.status not in RETRY_STATUSES):\n",
                                                              "        if not fallback:\n")),
                          "client_error", ["Raise the error when it has a status (not None) that isn't in RETRY_STATUSES"]),
    "fallback_forgets_no_answer": (4, dict(T4, chat_with_fallback=part("chat_with_fallback", "        if not fallback or (err.status is not None and err.status not in RETRY_STATUSES):\n",
                                                                       "        if not fallback or err.status not in RETRY_STATUSES:\n")),
                                   "no_answer", ["when the main model gave no answer at all"]),
    "fallback_400_401_only": (4, dict(T4, chat_with_fallback=part("chat_with_fallback", "        if not fallback or (err.status is not None and err.status not in RETRY_STATUSES):\n",
                                                                  "        if not fallback or err.status in (400, 401):\n")),
                              "client_error", ["after a 404"]),
    "fallback_no_options": (4, dict(T4, chat_with_fallback=part("chat_with_fallback", "return chat_with_retries(client, model, messages, **options), model",
                                                                "return chat_with_retries(client, model, messages, attempts=1, **{k: v for k, v in options.items() if k != 'attempts'}), model")),
                            "down", ["Give the main model its retries first"]),
    "fallback_wrong_model_named": (4, dict(T4, chat_with_fallback=part("chat_with_fallback", "**options), fallback\n", "**options), model\n")),
                                   "down", ["the model that really answered"]),
    "fallback_reply_only": (4, dict(T4, chat_with_fallback=part("chat_with_fallback", "**options), fallback\n", "**options)\n")),
                            "down", ["give back two things"]),
    "fallback_always": (4, dict(T4, chat_with_fallback="def chat_with_fallback(client, model, fallback, messages, **options):\n    return chat_with_retries(client, fallback, messages, **options), fallback\n\n\n"),
                        "down", ["its retries first", "times before the fallback"]),
    # Task 5
    "stream_no_usage": (5, dict(T5, stream_chat=part("stream_chat", ',\n            "stream_options": {"include_usage": True}}', "}")),
                        "streams", ["include_usage"]),
    "stream_with_post": (5, dict(T5, stream_chat=part("stream_chat", '        with client.stream("POST", "/chat/completions", json=body) as response:\n',
                                                      '        with contextlib.nullcontext(client.post("/chat/completions", json=body)) as response:\n')
                                 .replace("def stream_chat(", "import contextlib\n\n\ndef stream_chat(", 1)),
                         "streams", ["loses the head start"]),
    "stream_no_done_check": (5, dict(T5, stream_chat=part("stream_chat", '    if not done:\n        raise AssistantError(None, "the stream stopped before data: [DONE]: the answer may be cut off")\n', "")),
                             "cut_off", ["rather than give back half an answer"]),
    "stream_needs_space": (5, dict(T5, stream_chat=part("stream_chat", 'if not line.startswith("data:"):', 'if not line.startswith("data: "):')),
                           "cut_off", ["no space after the colon"]),
    "stream_no_error_check": (5, dict(T5, stream_chat=part("stream_chat", "            if response.is_error:\n                response.read()\n                raise AssistantError(response.status_code, assistant._error_message(response))\n", "")),
                              "error_status", ["An error is never streamed", "503"]),
    "stream_no_on_text": (5, dict(T5, stream_chat=part("stream_chat", "                        if on_text is not None:\n                            on_text(piece)\n", "")),
                          "streams", ["on_text was called 0 time(s)"]),
    "stream_catches_nothing": (5, dict(T5, stream_chat=part("stream_chat", "except httpx.TransportError as err:", "except httpx.HTTPStatusError as err:")),
                               "dropped", ["when the connection dropped"]),
    "stream_catches_connect_only": (5, dict(T5, stream_chat=part("stream_chat", "except httpx.TransportError as err:", "except httpx.ConnectError as err:")),
                                    "dropped", ["halfway through the answer"]),
    # Task 7 (optional)
    "percentile_max": (7, dict(P, percentile_95="def percentile_95(values):\n    return max(values)\n\n\n"),
                       "percentile", ["is the 19th smallest"]),
    "percentile_off_by_one": (7, dict(P, percentile_95=part("percentile_95", "ordered[math.ceil(0.95 * len(ordered)) - 1]",
                                                            "ordered[int(0.95 * len(ordered))]")),
                              "percentile", ["is the 19th smallest"]),
    "cost_ignores_prices": (7, dict(P, cost_of=part("cost_of", 'prices["input"]', 'PRICES["input"]').replace('prices["output"]', 'PRICES["output"]')),
                            "cost_of", ["Use the prices argument, not PRICES"]),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    task, parts, only, messages = MISTAKES[name]
    parts = dict(parts)
    gitignore = parts.pop("gitignore", sol.GITIGNORE if task >= 2 else None)
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**parts), tasks=(task,),
                         only=only, gitignore=gitignore)
    found = " ".join("\n".join(failures(results, task)).split())
    messages = [" ".join(m.split()) for m in messages]
    if not messages:  # a variant that's right too: it must pass
        assert found == "", found
        return
    assert found, f"task {task} passed"
    assert any(message in found for message in messages), found


BUDGET_MISTAKES = {
    "not_written": (sol.PARTS, None, "There's no work/llm-reliability/test_budget.py yet"),
    "percentile_unsorted": ({**sol.PARTS, "percentile_95": swap(sol.PERCENTILE_95, "sorted(values)", "list(values)")},
                            sol.BUDGET_TEST, "Sort the numbers first"),
    "cost_one_price": ({**sol.PARTS, "cost_of": swap(sol.COST_OF, 'usage["completion_tokens"] * prices["output"]', 'usage["completion_tokens"] * prices["input"]')},
                       sol.BUDGET_TEST, "at its own rate"),
    "no_cost_test": (sol.PARTS, swap(sol.BUDGET_TEST, "def test_cost_per_question_is_under_budget", "def check_cost"),
                     "one for the cost per question"),
    "no_slow_check": (sol.PARTS, swap(sol.BUDGET_TEST, "assert p95 < P95_SECONDS", "assert p95 < 60"),
                      "made the fake slow"),
    "fails_on_the_fake": (sol.PARTS, swap(sol.BUDGET_TEST, "P95_SECONDS = 1.0", "P95_SECONDS = 0.0001"), "fails on the fake model"),
}


@pytest.mark.parametrize("name", BUDGET_MISTAKES)
def test_budget_task_mistakes_are_explained(name, task_modules, workspace, monkeypatch):
    parts, budget, message = BUDGET_MISTAKES[name]
    results = run_checks(task_modules, workspace, monkeypatch, sol.build(**parts), tasks=(7,),
                         budget=budget)
    found = " ".join("\n".join(failures(results, 7)).split())
    assert " ".join(message.split()) in found, found


# Task 6: the live run's records, as `uv run course live` and live() write them (built here).
call, embed_call = sol.chat_call, sol.embed_call
LIVE_MISTAKES = {
    "no_record": (None, None, {}, f"There's no work/{SLUG}/live_run.json yet"),
    "not_committed": (sol.live_calls(), None, {"commit": False}, "isn't committed yet"),
    "fake_model": ([dict(c, model="course-model") if c["model"] else c for c in sol.live_calls()], None, {},
                   "from a run on the course's fake model"),
    "second_pass_asked": ([embed_call(), call()] * 2 + [embed_call()] * 2 + [embed_call(), call()]
                          + [embed_call(), call()] * 2 + [embed_call()] * 2, None, {},
                          "The second pass of your live run made 2 chat call(s)"),
    "stopped_early": (sol.live_calls()[:-4], None, {}, "embedded 5 question(s)"),
    "too_many_chats": (sol.live_calls(index=False)[:8] + [call()] * 4 + sol.live_calls(index=False)[8:], None, {},
                       "made 9 answered chat calls"),
    "results_missing": (sol.live_calls(), False, {}, "live_results.json isn't committed"),
    "no_model_calls": (sol.live_calls(), sol.live_results(first_pass={"model_calls": 0, "cache_hits": 0, "top_scores": [0.61, 0.6, 0.62, 0.59]}),
                       {}, "ASSISTANT_MIN_SCORE"),
    "second_pass_results": (sol.live_calls(), sol.live_results(second_pass={"model_calls": 2, "cache_hits": 2, "top_scores": []}),
                            {}, "the second pass made 2 model call(s)"),
    "bad_ttft": (sol.live_calls(), sol.live_results(stream={"ttft": 3.0, "seconds": 2.0}), {}, "no later than the end"),
    "other_run": (sol.live_calls(), sol.live_results(stream={"ttft": 0.1, "seconds": 0.2}), {}, "from the same run"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(name, task_modules, workspace, monkeypatch):
    calls, results, kwargs, message = LIVE_MISTAKES[name]
    if calls is not None:
        sol.write_live_run(workspace, calls, results=results, **kwargs)
    found = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(6,),
                       commit=kwargs.get("commit", True))
    assert any(message in " ".join(m.split()) for m in failures(found, 6)), failures(found, 6)


def test_live_run_with_a_429_and_cached_index_passes(task_modules, workspace, monkeypatch):
    """A later run (the index from the cache: no batch embeddings) with a 429 that was retried."""
    calls = sol.live_calls(index=False)
    calls.insert(3, sol.chat_call(status=429))
    sol.write_live_run(workspace, calls)
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(6,))
    assert failures(results, 6) == []


def test_live_run_on_ollama_passes(task_modules, workspace, monkeypatch):
    calls = [dict(c, path=c["path"].replace("/v1beta/openai", "/v1"),
                  reply_preview=c["reply_preview"].replace("3072", "768"),
                  model="llama3.2:3b" if c["model"] else None) for c in sol.live_calls()]
    sol.write_live_run(workspace, calls, upstream_host="localhost:11434")
    results = run_checks(task_modules, workspace, monkeypatch, sol.SOLUTION, tasks=(6,))
    assert failures(results, 6) == []
