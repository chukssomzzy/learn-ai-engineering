"""llm-observability: the module's checks, driven through the CLI, and the lesson's model-free examples.

Each mistake keeps every other part right (sol.observe_code / sol.assistant_code give the finished
files; one swap plants the mistake), so the check for the mistaken task is the one that fails and
explains itself. Times on the fake are compared with margins, never exactly.
"""

import ast
import json
import os
import re
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_observability as sol

from course.fake_llm import load_script

SLUG = "llm-observability"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
TASK_TITLES = ["Log with levels", "Trace every request", "View traces in Phoenix",
               "Cost and tokens per step", "Find the slow step", "Run it on a real model"]


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 7
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = sorted(f.name for f in files if "OPTIONAL = True" in f.read_text())
    assert optional == ["test_task7_turn_a_bad_trace_into_an_eval_case.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_assistant_is_the_shared_one():
    assert (MODULE / "starter/assistant.py").read_bytes() == (ROOT / "tests/assistant_base/assistant.py").read_bytes()


def test_script_extends_the_shared_fragment():
    base = json.loads((ROOT / "tests/assistant_base/fake_llm.json").read_text())
    mine = load_script(SCRIPT)
    assert mine["model"] == base["model"] and mine["embedding_models"] == base["embedding_models"]
    names = [r["name"] for r in mine["rules"]]
    assert names[:len(base["rules"])] == [r["name"] for r in base["rules"]]
    assert mine["default"] == base["default"]
    asked = {r["when"]["last_user"] for r in mine["rules"]}
    starter = ast.literal_eval(re.search(r"^QUESTIONS = (\[.*?\])$", sol.STARTER, re.M | re.S).group(1))
    assert len(starter) == 10 and set(starter[:8]) == asked


def test_starter_stubs_and_solution():
    assert sol.STARTER.count("raise NotImplementedError") == 12
    assert sol.SOLUTION.count("raise NotImplementedError") == 1  # the docstring's mention
    compile(sol.SOLUTION, "observe", "exec")
    compile(sol.assistant_code(7), "assistant", "exec")
    assert "basicConfig" not in sol.assistant_code(7)
    for task in range(8):
        compile(sol.observe_code(task), f"observe {task}", "exec")


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    env = (MODULE / "starter/.env.example").read_text()
    assert "LLM_API_KEY=course-test-key" in env and "ASSISTANT_MIN_SCORE" not in env


def test_lesson_headings_that_course_testing_links_to_exist():
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name


def test_lesson_links_no_module_built_alongside():
    """Modules 46 to 50 are built side by side: the lesson names them by title, never links them."""
    for slug in ("llm-reliability", "llm-safety", "llm-api", "llm-model-serving", "llm-deployment"):
        assert slug not in LESSON, slug
    assert not re.search(r"\bmodule \d+\b", LESSON, re.IGNORECASE)


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/observe.py", "--live"]
    assert entry["requires"] == ["llm-finetune"] and entry["needs_models"] is True
    assert entry["live_needs"] == ["LLM_EMBED_MODEL"]
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON


def test_fake_llm_banner_in_the_lesson():
    r = subprocess.Popen([sys.executable, "-m", "course", "fake-llm", SLUG, "--port", "0"], cwd=ROOT,
                         stdout=subprocess.PIPE, text=True,
                         env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "HF_HUB_OFFLINE": "1"})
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


def test_lesson_compose_and_prices_match_the_solution():
    assert sol.COMPOSE in LESSON
    for line in ('"gemini-3.5-flash-lite": (0.30, 2.50),', '"gemini-embedding-001": (0.15, 0.0),'):
        assert line in sol.STARTER and line in LESSON
    # The snippets the lesson teaches with are the solution's own lines.
    for line in ('    level = os.environ.get("LOG_LEVEL") or "INFO"',
                 '    for noisy in ("httpx", "httpcore"):',
                 '        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))',
                 '    resource = Resource.create({"service.name": SERVICE, "openinference.project.name": SERVICE})',
                 '            span.set_attribute("error.type", str(err.status))',
                 '        provider.shutdown()'):
        assert line in sol.SOLUTION and line.strip() in LESSON, line
    assert sol.CASE == json.loads(re.search(r'^\{"id": "t01".*$', LESSON, re.M).group(0))


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): Turn a bad trace into an eval case" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds the layer task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    for n in range(0, 6):
        sol.write(learner, n)
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {TASK_TITLES[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {TASK_TITLES[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/llm-observability/live_run.json yet" in r.stdout, r.stdout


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
    for name in ("assistant.py", "observe.py", ".env.example", "quiz.yaml"):
        assert f"work/{SLUG}/{name}" in tracked, name
    assert f"work/{SLUG}/.env\n" not in tracked
    r = subprocess.run(["git", "check-ignore", f"work/{SLUG}/traces.jsonl"], cwd=learner)
    assert r.returncode == 1  # traces.jsonl is committed in Task 6


def test_a_tracked_env_file_fails_task_1(learner):
    start(learner, SLUG)
    sol.write(learner, 6)
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


O = sol.observe_code(7)
A = sol.assistant_code(7)


def obs(old, new):
    return {"observe": swap(O, old, new)}


def asst(old, new):
    return {"assistant": swap(A, old, new)}


# Each entry: (files to write over the finished ones, message(s) that must show).
MISTAKES = {
    # Task 1
    "no_force": (obs("level=level.upper(), force=True,", "level=level.upper(),"), ("pass force=True",)),
    "level_ignored": (obs('level = os.environ.get("LOG_LEVEL") or "INFO"', 'level = "INFO"'),
                      ("With LOG_LEVEL=DEBUG",)),
    "root_logger": (obs('    log.info("Asked %r in %.2f s"', '    logging.info("Asked %r in %.2f s"'),
                    ("went through the root logger",)),
    "no_time": (obs('log.info("Asked %r in %.2f s", question, time.perf_counter() - start)',
                    'log.info("Asked %r", question)'), ("has no time in it",)),
    "debug_at_info": (obs('log.debug("Retrieved %s"', 'log.info("Retrieved %s"'), ("DEBUG line with the retrieved",)),
    "swallowed": (obs("""            log.error("The model API answered %s, after %.2f s", err.status,
                      time.perf_counter() - start)
            raise""", """            log.error("The model API answered %s, after %.2f s", err.status,
                      time.perf_counter() - start)
            return {"question": question, "answer": "", "citations": [], "chunks": [], "model": None, "usage": None}"""),
                  ("raise it again",)),
    "prompt_logged": (obs('log.info("Asked %r in %.2f s", question, time.perf_counter() - start)',
                          'log.info("Asked %r in %.2f s: %s", question, time.perf_counter() - start, chunks[0]["text"])'),
                      ("holds the whole prompt",)),
    "print_kept": (asst(sol.A_INFO, sol.A_PRINT), ("No log record says",)),
    "assistant_root_logger": (asst('    log.info("Indexed', '    logging.info("Indexed'), ("not assistant.py's own",)),
    # Task 2
    "other_tracer": (obs('with tracer.start_as_current_span("ask") as span:',
                         'with TracerProvider().get_tracer("mine").start_as_current_span("ask") as span:'),
                     ("one trace with one root span",)),
    "no_resource": (obs('    provider = TracerProvider(resource=resource)', '    provider = TracerProvider()'),
                    ("service.name is 'unknown_service",)),
    "not_client": (obs('with tracer.start_as_current_span(f"chat {model}", kind=SpanKind.CLIENT) as span:',
                       'with tracer.start_as_current_span(f"chat {model}") as span:'), ("is a CLIENT span",)),
    "chat_name": (obs('start_as_current_span(f"chat {model}"', 'start_as_current_span("chat"'), ("Under ask, I expected",)),
    "no_tokens": (obs('''        if usage.get("prompt_tokens") is not None:
            span.set_attribute("gen_ai.usage.input_tokens", usage["prompt_tokens"])
''', ""), ("gen_ai.usage.input_tokens",)),
    "question_always": (obs('''        if capture_content():
            span.set_attribute("assistant.question", question)''', '''        span.set_attribute("assistant.question", question)'''),
                        ("Questions can hold personal data",)),
    "no_error_type": (obs('''        except assistant.AssistantError as err:
            span.set_attribute("error.type", str(err.status))
            raise
        usage''', '''        except assistant.AssistantError as err:
            raise
        usage'''), ("should carry error.type",)),
    # Task 3
    "no_shutdown": (obs(sol.SHUTDOWN, sol.NO_SHUTDOWN), ("still waiting in the BatchSpanProcessor",)),
    "simple_otlp": (obs("BatchSpanProcessor(OTLPSpanExporter())", "SimpleSpanProcessor(OTLPSpanExporter())"),
                    ("one per span",)),
    "otlp_always": (obs('''    if os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"):
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))''',
                        '''    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))'''),
                    ("still adds an OTLP exporter",)),
    "no_project": (obs('{"service.name": SERVICE, "openinference.project.name": SERVICE}', '{"service.name": SERVICE}'),
                   ("openinference.project.name",)),
    "compose_latest": ({"compose": sol.COMPOSE.replace(":23.2.0", ":latest")}, ("a pinned version",)),
    "compose_auth": ({"compose": sol.COMPOSE.replace("    environment:\n      PHOENIX_ENABLE_AUTH: \"false\"  # no login: it only listens on this computer\n", "")},
                     ("PHOENIX_ENABLE_AUTH",)),
    "compose_open": ({"compose": sol.COMPOSE.replace('"127.0.0.1:6006:6006"', '"6006:6006"')}, ("127.0.0.1 only",)),
    # Task 4
    "overwrite": (obs('with open(self.path, "a", encoding="utf-8") as f:', 'with open(self.path, "w", encoding="utf-8") as f:'),
                  ("never overwrite it",)),
    "seconds": (obs('"ms": (span.end_time - span.start_time) / 1_000_000,', '"ms": span.end_time - span.start_time,'),
                ("in nanoseconds",)),
    "per_token": (obs("    return (input_tokens * per_input + output_tokens * per_output) / 1_000_000",
                      "    return input_tokens * per_input + output_tokens * per_output"), ("per MILLION tokens",)),
    "zero_unknown": (obs("        return None\n    per_input", "        return 0.0\n    per_input"), ("a made-up 0",)),
    "no_embed_tokens": (asst(sol.A_USAGE, sol.A_DATA), ("throws away",)),
    "no_cost_attr": (obs('            span.set_attribute("assistant.cost_usd", price)', '            pass'),
                     ("should carry assistant.cost_usd",)),
    # Task 5
    "sort_in_place": (obs("    ordered = sorted(values)", "    values.sort()\n    ordered = values"),
                      ("not values.sort()",)),
    "average": (obs("    ordered = sorted(values)\n    rank = math.ceil(p / 100 * len(ordered))\n    return ordered[max(rank, 1) - 1]",
                    "    return sum(values) / len(values)"), ("counting from 1",)),
    "hard_coded": (obs("    times = step_times(spans)\n    return max(times, key=lambda name: percentile(times[name], 50))",
                       '    return "chat course-model"'), ("A name\nwritten in by hand",)),
    "mean_step": (obs("max(times, key=lambda name: percentile(times[name], 50))",
                      "max(times, key=lambda name: sum(times[name]) / len(times[name]))"),
                  ("its mean is higher, but its p50 is 10",)),
    # Task 2: the retrieve span, and ask()'s own k (Task 7 says so too, before it blames passes())
    "constant_k": (obs("chunks = retrieve(index, vector, k, tracer)", "chunks = retrieve(index, vector, K, tracer)"),
                   ("ask(..., k=2) should retrieve 2 chunks", "not the constant K")),
    "k_written_in": (obs('span.set_attribute("assistant.k", k)', 'span.set_attribute("assistant.k", 4)'),
                     ("assistant.k, the k it was given",)),
    "worst_score": (obs('span.set_attribute("assistant.top_score", chunks[0]["score"])',
                        'span.set_attribute("assistant.top_score", chunks[-1]["score"])'),
                    ("should be the best chunk's score",)),
    # Task 4: only the chat call is priced
    "embed_priced": (obs('span.set_attributes(gen_ai_attributes("embeddings", model, settings["base_url"]))',
                         'span.set_attributes(gen_ai_attributes("embeddings", model, settings["base_url"]))\n'
                         '        span.set_attribute("assistant.cost_usd", 0.000001)'),
                     ("Only the chat span gets assistant.cost_usd",)),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    files, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, 6, observe=files.get("observe"), assistant=files.get("assistant"),
              compose=files.get("compose"))
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    flat = " ".join(r.stdout.split())
    for message in messages:
        assert " ".join(message.split()) in flat, r.stdout


# Task 6: the two records, as `course live` and observe.py --live write them (built here, never run).
LIVE_MISTAKES = {
    "no_record": ({"commit": False, "skip": True}, "There's no work/llm-observability/live_run.json yet"),
    "fake_traces": ({"spans": sol.live_spans(model="course-model")}, "from a run on the fake model"),
    "other_run": ({"spans": sol.live_spans(sol.LIVE_CHATS[:3])}, "chat span(s). They come from the same run"),
    "tokens_differ": ({"spans": sol.live_spans([(p + 300, c) for p, c in sol.LIVE_CHATS])}, "input tokens, but the record says"),
    "too_few": ({"calls": sol.live_calls(sol.LIVE_CHATS[:2]), "spans": sol.live_spans(sol.LIVE_CHATS[:2])},
                "answered chat call(s)"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    options, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, 6)
    if not options.get("skip"):
        sol.write_live_run(learner, calls=options.get("calls"), spans=options.get("spans"))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert message in " ".join(r.stdout.split()), r.stdout


def test_retried_429s_and_i_dont_know_still_pass_task_6(learner):
    """A 429 that ask_patiently() retried leaves an ERROR trace and an extra call; a question
    under min_score leaves no chat call at all; Gemini sends no embedding usage."""
    start(learner, SLUG)
    sol.write(learner, 6)
    calls = sol.live_calls(sol.LIVE_CHATS[:4])
    calls.insert(4, sol.chat_call(0, 0, status=429, preview="Resource exhausted"))
    error = [dict(s, status="ERROR") for s in sol.live_spans(sol.LIVE_CHATS[:1])]
    sol.write_live_run(learner, calls=calls, spans=error + sol.live_spans(sol.LIVE_CHATS[:4]))
    r = check(learner)
    assert "✓ Task 6: Run it on a real model" in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "no_cases": ({"cases": []}, "eval_cases.jsonl is empty"),
    "k_unchanged": ({"observe": sol.observe_code(7).replace(sol.K_6, sol.K_4)}, "K is still 4"),
    "wrong_lesson": ({"cases": [dict(sol.CASE, lesson="git-commits")]}, "The lesson that answers it is git-branches"),
    "python_none": ({"cases": None, "raw": '{"id": "t01", "question": "x", "lesson": None}\n'}, "isn't valid JSON"),
    "always_true": ({"observe": swap(sol.observe_code(7), "    return found and said and cited", "    return True")},
                    "passes() should give False"),
    # Task 2's k=2 check passes, but ask(k=4) still uses K: Task 7 says so before it blames passes()
    "k_ignored": ({"observe": swap(sol.observe_code(7), "chunks = retrieve(index, vector, k, tracer)",
                                   "chunks = retrieve(index, vector, K if k == 4 else k, tracer)")},
                  "ask(..., k=4) retrieved 6 chunks, not 4"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    options, message = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, 7, observe=options.get("observe"), cases=options.get("cases"))
    if "raw" in options:
        (learner / sol.WORK / "eval_cases.jsonl").write_text(options["raw"])
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and message in " ".join(r.stdout.split()), r.stdout


# ---------------------------------------------------------------------------------------------
# The lesson's examples that need no model: run against the reference solution


def test_lesson_examples_for_cost_and_percentile(tmp_path, monkeypatch):
    import importlib.util

    (tmp_path / "assistant.py").write_text(sol.assistant_code(7))
    (tmp_path / "observe.py").write_text(sol.SOLUTION)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "assistant", raising=False)
    spec = importlib.util.spec_from_file_location("observe_example", tmp_path / "observe.py")
    observe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(observe)
    times = [12.0, 3.0, 7.0, 40.0, 5.0, 9.0, 8.0, 6.0, 11.0, 4.0]
    shown = {
        'cost("course-model", 1180, 62)': observe.cost("course-model", 1180, 62),
        'cost("gemini-3.5-flash-lite", 1_000_000, 0)': observe.cost("gemini-3.5-flash-lite", 1_000_000, 0),
        f"percentile({times}, 50)": observe.percentile(times, 50),
        f"percentile({times}, 95)": observe.percentile(times, 95),
    }
    for call, value in shown.items():
        assert f">>> {call}\n{value!r}\n" in LESSON, call
    assert observe.cost("llama3.2:3b", 1180, 62) is None
    assert ">>> cost(\"llama3.2:3b\", 1180, 62)\n>>>\n" in LESSON
    mean = sum(times) / len(times)
    assert f"the mean is {mean} ms" in LESSON and sum(t < mean for t in times) == 7


# ---------------------------------------------------------------------------------------------
# Fixes from the 2026-12-22 evaluation


def task7_step5_commands():
    """The git lines of Task 7 step 5, as the lesson shows them (check and push left out)."""
    section = LESSON[LESSON.index("## Task 7"):]
    block = section[section.index("5. Commit, check and push"):]
    block = block[block.index("```bash\n") + len("```bash\n"):]
    block = block[:block.index("```")]
    return [line.split() for line in (raw.strip() for raw in block.splitlines())
            if line.startswith("git ") and line.split()[1] in ("add", "commit", "restore")]


def run_git_line(learner, argv):
    import shlex
    return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                           *shlex.split(" ".join(argv[1:]))], cwd=learner, capture_output=True, text=True)


def after_task7_runs(learner):
    """Tasks 1-6 done with a live run committed; then Task 7's code, and --all's fake traces."""
    start(learner, SLUG)
    sol.write(learner, 6)
    commit_all(learner, "Tasks 1-5")
    sol.write_live_run(learner)
    sol.write(learner, 7)
    fake = sol.live_spans(model="course-model")
    (learner / sol.WORK / "traces.jsonl").write_text("".join(json.dumps(s) + "\n" for s in fake))


def test_task7_step5_keeps_the_real_model_traces(learner):
    """Following Task 7 step 5 after --all leaves Task 6 green: the committed traces are the live run's."""
    commands = task7_step5_commands()
    assert [c[:2] for c in commands] == [["git", "add"], ["git", "commit"], ["git", "restore"]], commands
    after_task7_runs(learner)
    for argv in commands:
        r = run_git_line(learner, argv)
        assert r.returncode == 0, (argv, r.stderr)
    assert git(learner, "status", "--porcelain", sol.WORK) == ""
    r = check(learner)
    assert "✓ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert "✓ Task 7 (optional)" in r.stdout, r.stdout


def test_task7_old_step5_would_turn_task6_red(learner):
    """The planted mistake: the old step 5, `git add work/llm-observability`, commits the fake's traces."""
    after_task7_runs(learner)
    git(learner, "add", sol.WORK)
    git(learner, "commit", "-q", "-m", "Task 7")
    r = check(learner)
    assert "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert "from a run on the fake model" in " ".join(r.stdout.split()), r.stdout


def test_task7_step5_before_task6_says_what_the_lesson_says(learner):
    """Without Task 6, traces.jsonl was never committed: git restore complains, as the lesson warns."""
    start(learner, SLUG)
    sol.write(learner, 7)
    (learner / sol.WORK / "traces.jsonl").write_text("{}\n")
    results = [run_git_line(learner, argv) for argv in task7_step5_commands()]
    assert [r.returncode for r in results[:2]] == [0, 0], [r.stderr for r in results]
    assert results[2].returncode != 0 and "known to git" in results[2].stderr, results[2].stderr
    assert "says the file isn't known to Git" in " ".join(LESSON.split())


SIGTERM_SCRIPT = '''
import sys, time
from pathlib import Path
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult

class FileExporter(SpanExporter):
    def export(self, spans):
        with open(sys.argv[1], "a") as f:
            f.writelines(span.name + "\\n" for span in spans)
        return SpanExportResult.SUCCESS

provider = TracerProvider()
provider.add_span_processor(BatchSpanProcessor(FileExporter(), schedule_delay_millis=60_000))
{handler}
try:
    with provider.get_tracer("t").start_as_current_span("last request"):
        pass
    print("ready", flush=True)
    time.sleep(30)
finally:
    provider.shutdown()
'''


def test_sigterm_handler_lets_finally_flush_the_spans(tmp_path):
    """The starter's stop_on_sigterm() turns SIGTERM into an ordinary exit, so finally's
    provider.shutdown() sends the waiting spans; without it, SIGTERM loses them."""
    import signal

    tree = ast.parse(sol.STARTER)
    handler = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "stop_on_sigterm")
    main_block = next(n for n in tree.body if isinstance(n, ast.If) and "__main__" in ast.unparse(n.test))
    assert "signal.signal(signal.SIGTERM, stop_on_sigterm)" in ast.unparse(main_block.body[0])
    installed = "import signal\n" + ast.unparse(handler) + "\nsignal.signal(signal.SIGTERM, stop_on_sigterm)"
    outcomes = {}
    for name, code in (("handled", installed), ("unhandled", "")):
        out = tmp_path / f"{name}.txt"
        proc = subprocess.Popen([sys.executable, "-c", SIGTERM_SCRIPT.replace("{handler}", code), str(out)],
                                stdout=subprocess.PIPE, text=True)
        assert proc.stdout.readline().strip() == "ready"
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=30)
        outcomes[name] = (proc.returncode, out.read_text() if out.exists() else "")
    assert outcomes["handled"] == (143, "last request\n"), outcomes
    assert outcomes["unhandled"] == (-signal.SIGTERM, ""), outcomes
    assert "def stop_on_sigterm(signum, frame):\n    raise SystemExit(128 + signum)" in LESSON


def test_report_after_task4_ends_without_a_traceback(tmp_path, monkeypatch, capsys):
    """--report with Task 4 done prints the summary, then says the step table is Task 5's."""
    import importlib.util

    (tmp_path / "assistant.py").write_text(sol.assistant_code(4))
    (tmp_path / "observe.py").write_text(sol.observe_code(4))
    (tmp_path / "traces.jsonl").write_text("".join(json.dumps(s) + "\n" for s in sol.live_spans()))
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "assistant", raising=False)
    spec = importlib.util.spec_from_file_location("observe_task4", tmp_path / "observe.py")
    observe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(observe)
    observe.main(["--report"])
    out = capsys.readouterr().out
    assert "(The step table comes in Task 5.)" in out, out
    assert "`(The step table comes in Task 5.)`" in LESSON


def test_lesson_and_quiz_facts_from_the_evaluation():
    """What the evaluation found wrong stays fixed."""
    import yaml

    flat = " ".join(LESSON.split())
    assert "run the same command again: the model is loaded" not in flat
    assert "run it again once it's loaded" not in flat
    assert "ASSISTANT_EMBED_BATCH=10" in flat and "LLM_TIMEOUT=600" in flat
    assert "running it again carries on where it stopped" in flat
    for stale in ("running again doesn't help", "EMBED_BATCH = 10", "timeout=60", "timeout=300",
                  "nothing is saved until", "no vector is saved"):
        assert stale not in flat, stale
    assert "30 s to send a batch" not in flat
    assert "isn't enough on its own for SIGTERM" in flat
    assert "embedding should be the slowest" not in flat and "`retrieve` is often the slowest" in flat
    assert "max(times, key=lambda name: percentile(times[name], 50))" in flat
    assert 'attributes["gen_ai.operation.name"]' in flat
    assert "3 to 10 words" in flat
    for fixed in ("says which module it serves when it can tell",
                  "the only log line should be the WARNING",
                  "Task 1's `try:` goes **inside** the `with`",
                  "docker pull arizephoenix/phoenix:23.2.0",
                  "On the fake, only the stash question's tokens change",
                  '| `"parent_id"` |', "gen_ai.response.finish_reasons",
                  'log.info("Asked %r (trace %s)", question, trace_id)',
                  "`--all` rewrites `traces.jsonl` with the fake's traces",
                  "the checks pass `k=2`, `k=4` or `k=6`",
                  "only on the chat span: the embedding's cost is left out",
                  "smollm2:360m-instruct-q4_K_M", "OTEL_EXPORTER_OTLP_TIMEOUT"):
        assert fixed in flat, fixed
    # Gemini's quota counts every embedded text (the real-model run of 2026-12-22)
    assert "13 requests the first time" not in flat and "within any free tier's limits" not in flat
    assert "that's 256 of its 100 a minute and 1,000 a day" in flat
    assert "For Gemini, that's these six:" in flat
    gemini = LESSON[LESSON.index("For Gemini, that's these six:"):]
    gemini = gemini[gemini.index("```\n") + 4:]
    assert len(gemini[:gemini.index("```")].strip().splitlines()) == 6
    assert flat.count("If the message says **per day**") + flat.count('If the message says "per day"') == 2
    hints = " ".join((MODULE / "hints.md").read_text().split())
    assert "LLM_EMBED_DIMENSIONS=768" in hints and 'If the message says "per day"' in hints
    assert "httpx.ReadTimeout on Ollama" in hints and "ASSISTANT_EMBED_BATCH=10" in hints
    assert "LLM_TIMEOUT=600" in hints and "nothing is saved" not in hints
    assert "git restore work/llm-observability/traces.jsonl" in hints
    q4 = next(q for q in yaml.safe_load((MODULE / "quiz.yaml").read_text())["questions"] if q["id"] == "q4")
    assert "handle SIGTERM" in " ".join(q4["options"]["b"].split())
