"""llm-first-call: the module's checks, driven through the CLI.

Each mistake variant keeps every other part correct (via llm_first_call.write), so the check for
the mistaken task is the one that fails and explains itself.
"""

import ast
import json
import os
import re
import subprocess
import sys
import tomllib

import httpx
import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_first_call as ref
from solutions.llm_first_call import PARTS, SEND_TASK1, SEND_TASK2, STUBS

from course.testing import fake_llm

MODULE = ROOT / "modules/llm-first-call"
SLUG = "llm-first-call"
LESSON = (MODULE / "lesson.md").read_text()
SCRIPT = MODULE / "fake_llm.json"

SEND = PARTS["send"]
EXPLAIN = PARTS["explain"]
CHAT = PARTS["chat"]
SETTINGS = PARTS["settings"]
ANTHROPIC = PARTS["anthropic"]
STREAM = PARTS["stream"]
ERROR = "NameError: name 'prnt' is not defined. Did you mean: 'print'?"
FAKE_URL = "http://127.0.0.1:8100/v1"


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


@pytest.fixture
def reference(tmp_path, monkeypatch):
    """The reference solution, loaded with the fake model's settings in the environment."""
    def load(llm, **env):
        settings = {"LLM_BASE_URL": llm.base_url, "LLM_API_KEY": "course-test-key",
                    "LLM_MODEL": "course-model", **env}
        for k, v in settings.items():
            monkeypatch.setenv(k, v)
        namespace = {"__name__": "solution", "__file__": str(tmp_path / "solution.py")}
        exec(ref.SOLUTION, namespace)  # noqa: S102 - our own reference code
        namespace["BASE_URL"] = llm.base_url
        return namespace
    return load


# ---------------------------------------------------------------------------------------------
# The module's files


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 7
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task7_stream_the_reply.py"]
    # The live run is the last required task, and is checked only through its record.
    assert "expect_live_run(SLUG, min_calls=2" in (MODULE / "tests/test_task6_run_it_on_a_real_model.py").read_text()


def test_live_command_runs_the_starters_main_block():
    entry = tomllib.loads((ROOT / "curriculum.toml").read_text())
    module = next(m for m in entry["module"] if m["slug"] == SLUG)
    assert module["live"] == f"uv run python work/{SLUG}/solution.py"
    assert ref.STARTER.endswith(ref.MAIN) and ref.SOLUTION.endswith(ref.MAIN)
    assert "`uv run python work/llm-first-call/solution.py`" in LESSON


def test_main_block_makes_two_calls_as_a_program_and_none_when_loaded(tmp_path):
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "solution.py").write_text(ref.SOLUTION)
    with fake_llm(SCRIPT) as llm:
        env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
        env.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY="course-test-key", LLM_MODEL="course-model")
        r = subprocess.run([sys.executable, str(folder / "solution.py")], capture_output=True,
                           text=True, env=env, cwd=tmp_path, timeout=60)
        assert r.returncode == 0, r.stderr
        assert [m["rule"] for m in llm.model_requests] == ["name-error-explained", "follow-up"]
        llm.clear()
        r = subprocess.run([sys.executable, "-c", "import solution"], capture_output=True,
                           text=True, env=env, cwd=folder, timeout=60)
        assert r.returncode == 0, r.stderr
        assert llm.model_requests == []


@pytest.mark.parametrize("code", [ref.STARTER, ref.SOLUTION], ids=["starter", "reference"])
def test_main_block_stays_quiet_under_python_i(tmp_path, code):
    """`python -i solution.py` (Try your function) gives the prompt: no traceback, no request."""
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "solution.py").write_text(code)
    with fake_llm(SCRIPT) as llm:
        (folder / ".env").write_text(f"LLM_BASE_URL={llm.base_url}\nLLM_API_KEY=course-test-key\n"
                                     "LLM_MODEL=course-model\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
        r = subprocess.run([sys.executable, "-i", str(folder / "solution.py")],
                           input="print('at the prompt', HERE.name)\n", capture_output=True,
                           text=True, env=env, cwd=tmp_path, timeout=60)
        assert "Traceback" not in r.stderr, r.stderr
        assert f"at the prompt {SLUG}" in r.stdout, r.stdout + r.stderr
        assert llm.model_requests == []


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_is_the_reference_with_stubs():
    assert (MODULE / "starter/solution.py").read_text() == ref.STARTER
    tree = ast.parse(ref.STARTER)
    assert [n.name for n in tree.body if isinstance(n, ast.FunctionDef)] == [
        "settings", "send", "explain", "new_chat", "chat_turn", "send_anthropic", "stream"]
    assert "load_dotenv(" not in ref.STARTER.replace("from dotenv import load_dotenv", "")


def test_env_example_holds_the_fake_models_settings(checks):
    values = checks.env_file_values(MODULE / "starter/.env.example")
    assert values == {"LLM_BASE_URL": "http://127.0.0.1:8100/v1", "LLM_API_KEY": "course-test-key",
                      "LLM_MODEL": "course-model"}
    assert (MODULE / "starter/.env.example").read_text() in LESSON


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


def test_checks_know_the_fake_models_replies(checks):
    """The replies _checks.py expects are the ones in fake_llm.json."""
    texts = [r["reply"]["text"] for r in json.loads(SCRIPT.read_text())["rules"]]
    for name in ("DRY", "KEY_DRY", "EXPLAINED", "FIXED", "NO_HISTORY"):
        assert getattr(checks, name) in texts, name


# ---------------------------------------------------------------------------------------------
# The lesson's examples are what really happens


def lesson_block_after(marker):
    """The first ```python block after `marker` in the lesson."""
    start_at = LESSON.index(marker)
    m = re.compile(r"```python\n(.*?)```", re.DOTALL).search(LESSON, start_at)
    return m.group(1)


def run_script(code, tmp_path, env_lines):
    """Run a lesson program from <tmp>/work/llm-first-call/, next to the module's .env."""
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".env").write_text(env_lines)
    (folder / "first_call.py").write_text(code)
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
    return subprocess.run([sys.executable, str(folder / "first_call.py")], capture_output=True,
                          text=True, env=env, cwd=tmp_path, timeout=60)


def test_lesson_first_call_program_works(tmp_path):
    code = lesson_block_after("Save it as `work/llm-first-call/first_call.py`")
    with fake_llm(SCRIPT, api_key="course-test-key") as llm:
        code = swap(code, "http://127.0.0.1:8100", llm.url)
        r = run_script(code, tmp_path, (MODULE / "starter/.env.example").read_text())
        assert r.returncode == 0, r.stderr
        assert f"```bash\nuv run python work/llm-first-call/first_call.py\n```\n\n```\n{r.stdout}```" in LESSON
        assert llm.model_requests[-1]["auth_ok"]
        # the system-prompt version, as the lesson tells you to edit it
        system_code = lesson_block_after("Edit `first_call.py` so its messages are")
        edited = swap(code, '"messages": [{"role": "user", "content": question}]', '"messages": messages')
        edited = swap(edited, "response = httpx.post(", system_code + "response = httpx.post(")
        r = run_script(edited, tmp_path, (MODULE / "starter/.env.example").read_text())
        assert r.returncode == 0, r.stderr
        assert f"and send `\"messages\": messages`. Run it again:\n\n```\n{r.stdout}```" in LESSON
        # the reference's SYSTEM_PROMPT is the lesson's
        assert system_code.split("messages =")[0].replace("system = (", "SYSTEM_PROMPT = (") in PARTS["prompt"]


def test_lesson_api_examples_are_what_the_fake_model_answers():
    system = "You help beginners understand Python error messages."
    with fake_llm(SCRIPT) as llm:
        url = llm.base_url + "/chat/completions"
        auth = {"Authorization": "Bearer course-test-key"}

        def ask(messages, model="course-model"):
            return httpx.post(url, headers=auth, json={"model": model, "messages": messages})

        hello = ask([{"role": "user", "content": "hello"}]).json()["choices"][0]["message"]["content"]
        assert f'"content": "{hello}"' in LESSON
        no_key = httpx.post(url, json={"model": "course-model", "messages": [{"role": "user", "content": "hi"}]})
        assert no_key.status_code == 401
        lonely = ask([{"role": "user", "content": "How do I fix it?"}]).json()
        assert f"\n{lonely['choices'][0]['message']['content']}\n" in LESSON
        explained = ask([{"role": "system", "content": system}, {"role": "user", "content": ERROR}])
        explained = explained.json()["choices"][0]["message"]["content"]
        history = [{"role": "system", "content": system}, {"role": "user", "content": ERROR},
                   {"role": "assistant", "content": explained},
                   {"role": "user", "content": "How do I fix it?"}]
        assert f"\n{ask(history).json()['choices'][0]['message']['content']}\n" in LESSON
        missing = ask([{"role": "user", "content": "hi"}], model="gpt-9")
        assert missing.status_code == 404 and f"\n{missing.text}\n" in LESSON
        doubled = httpx.post(llm.base_url + "//chat/completions", headers=auth,
                             json={"model": "course-model", "messages": history})
        assert doubled.status_code == 404  # "the fake model does"
        # the Anthropic example
        reply = httpx.post(llm.url + "/v1/messages",
                           headers={"x-api-key": "course-test-key", "anthropic-version": "2026-10-21"},
                           json={"model": "course-model", "max_tokens": 1000, "system": system,
                                 "messages": [{"role": "user", "content": ERROR}]}).json()
        assert reply["content"][0]["type"] == "text" and reply["stop_reason"] == "end_turn"
        assert reply["content"][0]["text"] == explained
        # the streamed lines
        with httpx.stream("POST", url, headers=auth, json={
                "model": "course-model", "stream": True,
                "messages": [{"role": "user", "content": "hello"}]}) as response:
            lines = [line for line in response.iter_lines() if line]
        assert '"delta": {"role": "assistant", "content": ""}' in lines[0]
        assert '"delta": {"content": "Hello!"}' in lines[1] and '"delta": {"content": " Paste"}' in lines[2]
        assert lines[-1] == "data: [DONE]" and '"delta": {}, "logprobs": null, "finish_reason": "stop"' in lines[-2]
    # the generator example
    namespace = {}
    exec("def count_to(n):\n    for i in range(1, n + 1):\n        yield i\n", namespace)  # noqa: S102
    assert list(namespace["count_to"](3)) == [1, 2, 3]


def test_lesson_project_examples_are_what_the_reference_gives(reference):
    with fake_llm(SCRIPT) as llm:
        g = reference(llm)
        hello = g["send"]([{"role": "user", "content": "hello"}])
        assert f'>>> send([{{"role": "user", "content": "hello"}}])\n{hello!r}\n' in LESSON
        got = g["send"]([{"role": "user", "content": ERROR}])
        assert f'"content": "{ERROR}"}}])\n{got!r}\n' in LESSON
        got = g["explain"](ERROR)
        assert f'>>> explain("{ERROR}")\n{got!r}\n' in LESSON
        history = g["new_chat"]()
        first = g["chat_turn"](history, ERROR)
        second = g["chat_turn"](history, "How do I fix it?")
        assert f'>>> chat_turn(history, "{ERROR}")\n{first!r}\n' in LESSON
        assert f'>>> chat_turn(history, "How do I fix it?")\n{second!r}\n>>> len(history)\n{len(history)}\n' in LESSON
        shown = (FAKE_URL, *g["settings"]()[1:])
        assert g["settings"]()[0] == llm.base_url
        assert f">>> settings()\n{shown!r}\n" in LESSON
        adapted = g["send_anthropic"]([{"role": "system", "content": g["SYSTEM_PROMPT"]},
                                       {"role": "user", "content": ERROR}])
        assert f"\"content\": \"{ERROR}\"}}])\n{adapted!r}\n" in LESSON
        pieces = list(g["stream"]([{"role": "system", "content": g["SYSTEM_PROMPT"]},
                                   {"role": "user", "content": "NameError: name 'prnt' is not defined"}]))
        assert len(pieces) > 3 and f"...\n{''.join(pieces)}\n```" in LESSON
    with fake_llm(SCRIPT) as llm:
        g = reference(llm, LLM_MODEL="course-giant")
        with pytest.raises(g["LLMError"]) as info:
            g["send"]([{"role": "user", "content": "hello"}])
        assert f"LLMError: {info.value}\n" in LESSON


# ---------------------------------------------------------------------------------------------
# Through the CLI


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    ref.ignore_env(learner)
    r = check(learner)
    assert r.returncode == 1
    assert "send() isn't written yet. Replace its `raise NotImplementedError` line" in r.stdout, r.stdout
    assert "Task 1: Send one message" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    ref.solve(learner)
    commit_all(learner, "done")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "✓ Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): Stream the reply" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    ref.solve_required(learner)
    commit_all(learner, "required tasks")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and "stream() isn't written yet" in r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds send up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    stubs = {k: STUBS[k] for k in ("prompt", "error", "settings", "explain", "chat", "anthropic", "stream")}
    ref.write(learner, live=False, **{**stubs, "send": SEND_TASK1})
    r = check(learner)
    assert "✓ Task 1: Send one message" in r.stdout, r.stdout
    ref.write(learner, live=False, **{**stubs, "send": SEND_TASK2, "prompt": PARTS["prompt"],
                                      "explain": EXPLAIN})
    r = check(learner)
    assert "✓ Task 2: Add a system prompt" in r.stdout, r.stdout
    ref.write(learner, live=False, **{**stubs, "send": SEND_TASK2, "prompt": PARTS["prompt"],
                                      "explain": EXPLAIN, "chat": CHAT})
    r = check(learner)
    assert "✓ Task 3: Have a multi-turn chat" in r.stdout, r.stdout
    assert "✗ Task 4" in r.stdout and "settings() isn't written yet" in r.stdout, r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, SLUG)
    ref.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "Its role must be \"system\"" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# Task 1's Git setup: .env at the top of the course folder, ignored by the course's .gitignore


def without_env_line(learner):
    gitignore = learner / ".gitignore"
    gitignore.write_text("".join(line + "\n" for line in gitignore.read_text().splitlines()
                                 if line != ".env"))


def test_lesson_check_ignore_output_is_real(learner):
    """The course's .gitignore already ignores every .env, as the lesson shows."""
    shown = git(learner, "check-ignore", "-v", f"work/{SLUG}/.env", ".env")
    assert f"```\n{shown}```" in LESSON, shown


def test_missing_gitignore_line_is_explained(learner):
    start(learner, SLUG)
    ref.write(learner)
    without_env_line(learner)
    r = check(learner)
    assert r.returncode == 1
    assert f"Git doesn't ignore work/{SLUG}/.env" in r.stdout and "next to curriculum.toml" in r.stdout, r.stdout


def test_gitignore_only_in_the_module_folder_is_explained(learner):
    """A .gitignore in work/llm-first-call covers the module's .env, not the course folder's."""
    start(learner, SLUG)
    ref.write(learner)
    without_env_line(learner)
    (learner / f"work/{SLUG}/.gitignore").write_text(".env\n")
    r = check(learner)
    assert r.returncode == 1 and "Git doesn't ignore .env, so" in r.stdout, r.stdout


def test_rule_only_on_this_computer_is_explained(learner):
    start(learner, SLUG)
    ref.write(learner)
    without_env_line(learner)
    with (learner / ".git/info/exclude").open("a") as f:
        f.write(".env\n")
    r = check(learner)
    assert r.returncode == 1 and "only because of a setting on your own computer" in r.stdout, r.stdout


def test_env_star_pattern_is_explained(learner):
    start(learner, SLUG)
    ref.write(learner)
    without_env_line(learner)
    with (learner / ".gitignore").open("a") as f:
        f.write(".env*\n")
    r = check(learner)
    assert r.returncode == 1 and "ignores .env.example too" in r.stdout, r.stdout


def test_committed_env_is_explained(learner):
    start(learner, SLUG)
    ref.write(learner)
    (learner / ".env").write_text((MODULE / "starter/.env.example").read_text())
    git(learner, "add", "-f", ".env")
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1 and "Git is tracking .env" in r.stdout, r.stdout


def test_learners_own_env_never_reaches_the_checks(learner):
    """A .env pointing at a real provider changes nothing: the checks use their own."""
    start(learner, SLUG)
    ref.solve(learner)
    commit_all(learner, "done")
    (learner / ".env").write_text("LLM_BASE_URL=http://127.0.0.1:9/v1\n"
                                  "LLM_API_KEY=my-own-key-for-a-provider\nLLM_MODEL=some-model\n")
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


def test_learners_key_written_in_the_code_is_found(learner):
    start(learner, SLUG)
    (learner / ".env").write_text("LLM_API_KEY=my-own-key-for-a-provider\n")
    ref.write(learner, extra='\n# my key: my-own-key-for-a-provider\n')
    r = check(learner)
    assert r.returncode == 1 and "The key from your .env is written in" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# Task 6: the live run, judged only from the live_run.json that `uv run course live` writes.
# These build the record by hand; nothing here calls a real provider or runs `course live`.


def call(**changes):
    return {**ref.LIVE_RUN["calls"][0], **changes}


BAD_LIVE_RUNS = {
    "one_call": {**ref.LIVE_RUN, "calls": [call()]},
    "rate_limited": {**ref.LIVE_RUN, "calls": [call(), call(status=429, model=None, usage=None,
                                                             finish_reason=None, reply_preview="")]},
    "the_fake_model": {**ref.LIVE_RUN, "upstream_host": "127.0.0.1:8100",
                       "calls": [call(model="course-model"), call(model="course-model")]},
    "marked_fake": {**ref.LIVE_RUN, "fake": True},
    "no_calls": {**ref.LIVE_RUN, "calls": []},
}


def test_live_run_committed_passes_task6(learner):
    start(learner, SLUG)
    ref.solve_required(learner)
    commit_all(learner, "done")
    r = check(learner)
    assert "✓ Task 6: Run it on a real model" in r.stdout, r.stdout


def test_no_live_run_fails_task6(learner):
    start(learner, SLUG)
    ref.write(learner, live=False)
    commit_all(learner, "no live run yet")
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert "live_run.json" in r.stdout, r.stdout


def test_live_run_not_committed_fails_task6(learner):
    start(learner, SLUG)
    ref.write(learner, live=False)
    commit_all(learner, "code")
    ref.write_live_run(learner, track=False)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 6: Run it on a real model" in r.stdout, r.stdout


def test_live_run_that_isnt_json_fails_task6(learner):
    start(learner, SLUG)
    ref.write(learner, live=False)
    (learner / f"work/{SLUG}/live_run.json").write_text("{not json")
    commit_all(learner, "broken record")
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 6: Run it on a real model" in r.stdout, r.stdout


@pytest.mark.parametrize("name", BAD_LIVE_RUNS)
def test_bad_live_run_fails_task6(learner, name):
    start(learner, SLUG)
    ref.write(learner, live=False)
    ref.write_live_run(learner, BAD_LIVE_RUNS[name])
    commit_all(learner, name)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 6: Run it on a real model" in r.stdout, r.stdout


def test_live_run_without_chat_calls_is_explained(learner):
    """Two good calls, but not from this module's helper (say, a run of send_anthropic)."""
    start(learner, SLUG)
    ref.write(learner, live=False)
    ref.write_live_run(learner, {**ref.LIVE_RUN, "calls": [call(path="/v1/messages"),
                                                           call(path="/v1/messages")]})
    commit_all(learner, "anthropic run")
    r = check(learner)
    assert r.returncode == 1 and "answered call(s) to /chat/completions" in r.stdout, r.stdout


# Each entry: (parts to replace, message(s) that must be shown).
MISTAKES = {
    # Task 1
    "no_load_dotenv": (dict(load=""), ("isn't in the environment. Does your file load both .env files",)),
    "load_dotenv_with_a_bare_path": (dict(load='\nload_dotenv(".env")\n'),
                                     ("isn't in the environment. Does your file load both .env files",)),
    "only_the_module_env": (dict(load='\nload_dotenv()\n'), ("Your code reads only work/llm-first-call/.env",)),
    "root_env_first": (dict(load='\nload_dotenv(HERE.parent.parent / ".env")\nload_dotenv(HERE / ".env")\n'),
                       ("sent the course folder's key. Load this module's .env FIRST",)),
    "module_env_overrides": (dict(load='\nload_dotenv(HERE / ".env", override=True)\n'
                                       'load_dotenv(HERE.parent.parent / ".env")\n'),
                             ("must win over .env",)),
    "load_dotenv_override": (dict(load='\nload_dotenv(HERE / ".env", override=True)\n'
                                       'load_dotenv(HERE.parent.parent / ".env", override=True)\n'),
                             ("with override=True, the second .env overwrites the first",)),
    "settings_read_at_import": (dict(load='\nKEY = os.environ["LLM_API_KEY"]\nload_dotenv(HERE / ".env")\n'),
                                ("It reads os.environ[\"LLM_API_KEY\"] at the top of the file, before",)),
    "key_written_in_code": (dict(settings=swap(SETTINGS, 'key = os.environ["LLM_API_KEY"]', 'key = "course-test-key"')),
                            ("sent the key course-test-key", "Your key is written in your code")),
    "key_with_a_default": (dict(settings=swap(SETTINGS, 'os.environ["LLM_API_KEY"]',
                                              'os.environ.get("LLM_API_KEY", "course-test-key")')),
                           ("still sent a key", "maybe as a default")),
    "no_bearer": (dict(send=swap(SEND, 'f"Bearer {key}"', "key")), ("It must be the word Bearer",)),
    "no_key_header": (dict(send=swap(SEND, 'headers={"Authorization": f"Bearer {key}"},\n', "")),
                      ("sent no key: the request had no Authorization header",)),
    "data_not_json": (dict(send=swap(SEND, "json={", "data={")), ("not as JSON", "not data=")),
    "returns_the_json": (dict(send=swap(SEND, 'return response.json()["choices"][0]["message"]["content"]',
                                        "return response.json()")), ("gave back a dictionary",)),
    "returns_the_response": (dict(send=swap(SEND, 'return response.json()["choices"][0]["message"]["content"]',
                                            "return response")), ("gave back the response itself",)),
    "choices_not_indexed": (dict(send=swap(SEND, '["choices"][0]["message"]', '["choices"]["message"]')),
                            ("is a LIST of choices",)),
    "wrong_path": (dict(send=swap(SEND, '/chat/completions"', '/chat/completion"')),
                   ("sent POST /v1/chat/completion, which isn't the model's address",)),
    "no_timeout": (dict(send=swap(SEND, "            timeout=TIMEOUT,\n", "")),
                   ("waited at most 5 seconds for the answer", "Add timeout=TIMEOUT")),
    "key_from_getenv": (dict(settings=swap(SETTINGS, 'os.environ["LLM_API_KEY"]', 'os.getenv("LLM_API_KEY")')),
                        ("with the key None",)),
    "sends_its_own_messages": (dict(send=swap(SEND, '"messages": messages', '"messages": [messages[-1]]'),
                                    explain=EXPLAIN), ("Send the list it was given, as it is",)),
    # Task 2
    "system_as_user": (dict(explain=swap(EXPLAIN, '{"role": "system", "content": SYSTEM_PROMPT}',
                                         '{"role": "user", "content": SYSTEM_PROMPT}')),
                       ("Its role must be \"system\"",)),
    "no_system_message": (dict(explain=swap(EXPLAIN, '        {"role": "system", "content": SYSTEM_PROMPT},\n', "")),
                          ("sent no system message",)),
    "system_second": (dict(explain='''

def explain(error):
    return send([{"role": "user", "content": error}, {"role": "system", "content": SYSTEM_PROMPT}])
'''), ("the system message must come first",)),
    "developer_role": (dict(explain=swap(EXPLAIN, '"role": "system"', '"role": "developer"')),
                       ("with the role \"developer\"",)),
    "empty_prompt": (dict(prompt=STUBS["prompt"]), ("SYSTEM_PROMPT is still empty",)),
    "short_prompt": (dict(prompt='\n\nSYSTEM_PROMPT = "Be nice."\n'), ("too short to tell the model much",)),
    "no_max_tokens": (dict(send=swap(SEND, ', "max_tokens": MAX_TOKENS', "")), ("sent no max_tokens",)),
    "max_completion_tokens": (dict(send=swap(SEND, '"max_tokens": MAX_TOKENS', '"max_completion_tokens": MAX_TOKENS')),
                              ("sent max_completion_tokens",)),
    "max_tokens_number": (dict(send=swap(SEND, '"max_tokens": MAX_TOKENS', '"max_tokens": 50')),
                          ("sent max_tokens 50",)),
    "explain_prints": (dict(explain=swap(EXPLAIN, "return send(messages)", "print(send(messages))")),
                       ("printed", "and gave back None")),
    # Task 3
    "no_assistant_message": (dict(chat=swap(CHAT, '    history.append({"role": "assistant", "content": reply})\n', "")),
                             ("history has the question but not the reply",)),
    "sends_only_the_new_message": (dict(chat=swap(CHAT, "reply = send(history)", "reply = send([history[0], history[-1]])")),
                                   ("sent only",)),
    "shared_chat_list": (dict(chat=swap(CHAT, 'def new_chat():\n    return [{"role": "system", "content": SYSTEM_PROMPT}]',
                                        'CHAT = [{"role": "system", "content": SYSTEM_PROMPT}]\n\n\n'
                                        'def new_chat():\n    return CHAT')),
                         ("the two conversations share one list",)),
    "reply_saved_as_user": (dict(chat=swap(CHAT, '"role": "assistant"', '"role": "user"')),
                            ("the reply is in history with the role 'user'",)),
    "new_list_in_chat_turn": (dict(chat=swap(CHAT, '    history.append({"role": "user", "content": text})\n',
                                             '    history = history + [{"role": "user", "content": text}]\n')),
                              ("history still holds only 1 message(s), as before",
                               "rather than making a new list")),
    "sent_before_adding_the_question": (dict(chat='''

def new_chat():
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def chat_turn(history, text):
    reply = send(history)
    history.append({"role": "user", "content": text})
    history.append({"role": "assistant", "content": reply})
    return reply
'''), ("append it BEFORE you send",)),
    # Task 4
    "still_uses_the_constants": (dict(send=SEND_TASK2), ("still sent its request to BASE_URL",
                                                         "(same problem as above)")),
    "no_rstrip": (dict(settings=swap(SETTINGS, '.rstrip("/")', "")), ("with two slashes",)),
    "model_default": (dict(settings=swap(SETTINGS, 'os.environ["LLM_MODEL"]',
                                         'os.environ.get("LLM_MODEL", "course-model")')),
                      ("has a default for LLM_MODEL",)),
    "settings_in_the_wrong_order": (dict(settings=swap(SETTINGS, "return base_url, key, model", "return key, base_url, model"),
                                         send=swap(SEND, "base_url, key, model = settings()",
                                                   "key, base_url, model = settings()"),
                                         anthropic=swap(ANTHROPIC, "base_url, key, model = settings()",
                                                        "key, base_url, model = settings()"),
                                         stream=swap(STREAM, "base_url, key, model = settings()",
                                                     "key, base_url, model = settings()")),
                                    ("in the wrong order",)),
    "settings_from_the_constants": (dict(settings='''

def settings():
    return BASE_URL, os.environ["LLM_API_KEY"], MODEL
'''), ("that's BASE_URL or MODEL from the starter",)),
    "http_error_escapes": (dict(send=swap(SEND, "except httpx.HTTPStatusError as err:", "except httpx.ConnectError as err:")),
                           ("crashed with httpx's own error",)),
    "error_without_the_reason": (dict(send=swap(SEND, ": {err.response.text}", "")),
                                 ("but not the API's reason",)),
    "error_without_the_status": (dict(send=swap(SEND, "answered {status}: ", "said no: ")),
                                 ("with no status in it",)),
    "error_repeats_the_key": (dict(send=swap(SEND, "{err.response.text}\")", "{err.response.text} (key {key})\")")),
                              ("repeats the key",)),
    "no_error_class": (dict(error=""), ("I can't find a class called LLMError",)),
    # Task 5
    "anthropic_with_bearer": (dict(anthropic=swap(ANTHROPIC, '"x-api-key": key', '"Authorization": f"Bearer {key}"')),
                              ("sent the key as Authorization: Bearer",)),
    "anthropic_without_version": (dict(anthropic=swap(ANTHROPIC, ', "anthropic-version": ANTHROPIC_VERSION', "")),
                                  ("sent no anthropic-version header",)),
    "anthropic_system_in_messages": (dict(anthropic=swap(ANTHROPIC, '[m for m in messages if m["role"] != "system"]', "messages")),
                                     ("has no system role",)),
    "anthropic_without_max_tokens": (dict(anthropic=swap(ANTHROPIC, '        "max_tokens": MAX_TOKENS,\n', "")),
                                     ("it isn't optional",)),
    "anthropic_reads_choices": (dict(anthropic=swap(ANTHROPIC, '''    blocks = response.json()["content"]
    return "".join(block["text"] for block in blocks if block["type"] == "text")''',
                                                    '    return response.json()["choices"][0]["message"]["content"]')),
                                ("crashed with KeyError: 'choices'",)),
    "anthropic_returns_blocks": (dict(anthropic=swap(ANTHROPIC, '''    return "".join(block["text"] for block in blocks if block["type"] == "text")''',
                                                     "    return blocks")),
                                 ("gave back the list of content blocks",)),
    "anthropic_v1_twice": (dict(anthropic=swap(ANTHROPIC, 'f"{base_url}/messages"', 'f"{base_url}/v1/messages"')),
                           ("/v1 twice",)),
    "anthropic_chat_completions_url": (dict(anthropic=swap(ANTHROPIC, 'f"{base_url}/messages"', 'f"{base_url}/chat/completions"')),
                                       ("the OpenAI-compatible address",)),
    "anthropic_no_system_field": (dict(anthropic=swap(ANTHROPIC, '    if system:\n        body["system"] = system\n', "")),
                                  ("sent no top-level \"system\" field",)),
    "anthropic_system_from_the_first_message": (
        dict(anthropic=swap(ANTHROPIC, '"\\n\\n".join(m["content"] for m in messages if m["role"] == "system")',
                            'messages[0]["content"]')),
        ("but there was no system message",)),
    "anthropic_other_version": (dict(anthropic=swap(ANTHROPIC, '"anthropic-version": ANTHROPIC_VERSION',
                                                    '"anthropic-version": "2023-06-01"')),
                                ("sent the header anthropic-version: 2023-06-01",)),
    "anthropic_temperature": (dict(anthropic=swap(ANTHROPIC, '"max_tokens": MAX_TOKENS,\n',
                                                  '"max_tokens": MAX_TOKENS,\n        "temperature": 0.2,\n')),
                              ("sent a temperature",)),
    "anthropic_no_timeout": (dict(anthropic=swap(ANTHROPIC, "            timeout=TIMEOUT,\n", "")),
                             ("waited at most 5 seconds for the answer",)),
    "anthropic_error_escapes": (dict(anthropic=swap(ANTHROPIC, "except httpx.HTTPStatusError as err:", "except httpx.ConnectError as err:")),
                                ("crashed with httpx's own error",)),
}

# Optional Task 7: explained, but the module still passes.
OPTIONAL_MISTAKES = {
    "stream_without_the_flag": (dict(stream=swap(STREAM, ', "stream": True', "")), ("didn't ask for a stream",)),
    "stream_parses_done": (dict(stream=swap(STREAM, '            if data == "[DONE]":\n                break\n', "")),
                           ("Not every line of the stream is JSON",)),
    "stream_parses_blank_lines": (dict(stream=swap(STREAM, '            if not line.startswith("data:"):\n                continue\n', "")),
                                  ("Not every line of the stream is JSON",)),
    "stream_without_a_timeout": (dict(stream=swap(STREAM, "        timeout=TIMEOUT,\n", "")),
                                 ("waited at most 5 seconds for the answer",)),
    "stream_yields_none": (dict(stream=swap(STREAM, "            if piece:\n                yield piece", "            yield piece")),
                           ("yielded None",)),
    "stream_waits_for_everything": (dict(stream='''

def stream(messages):
    base_url, key, model = settings()
    body = {"model": model, "messages": messages, "max_tokens": MAX_TOKENS, "stream": True}
    response = httpx.post(f"{base_url}/chat/completions", headers={"Authorization": f"Bearer {key}"},
                          json=body, timeout=TIMEOUT)
    for line in response.iter_lines():
        if line.startswith("data: ") and line != "data: [DONE]":
            piece = json.loads(line[6:])["choices"][0]["delta"].get("content")
            if piece:
                yield piece
'''), ("yielded every piece at once",)),
    "stream_returns_a_list": (dict(stream='''

def stream(messages):
    base_url, key, model = settings()
    body = {"model": model, "messages": messages, "max_tokens": MAX_TOKENS, "stream": True}
    pieces = []
    with httpx.stream("POST", f"{base_url}/chat/completions", headers={"Authorization": f"Bearer {key}"},
                      json=body, timeout=TIMEOUT) as response:
        for line in response.iter_lines():
            if line.startswith("data: ") and line != "data: [DONE]":
                piece = json.loads(line[6:])["choices"][0]["delta"].get("content")
                if piece:
                    pieces.append(piece)
    return pieces
'''), ("has no yield in it",)),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, messages = MISTAKES[name]
    start(learner, SLUG)
    ref.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    replace, messages = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    ref.write(learner, **replace)
    commit_all(learner, name)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the parts must pass too.
    dict(load="", settings='''

def settings():
    load_dotenv(Path(__file__).parent / ".env")  # here instead of at the top, and its own Path
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    return os.environ["LLM_BASE_URL"], os.environ["LLM_API_KEY"], os.environ["LLM_MODEL"]
''', send='''

def send(messages):
    base_url, key, model = settings()
    # A client with the base URL joins the path itself, trailing slash or not.
    with httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {key}"},
                      timeout=TIMEOUT) as client:
        response = client.post("/chat/completions",
                               json={"model": model, "messages": messages, "max_tokens": MAX_TOKENS})
    if response.status_code != 200:
        raise LLMError(f"{response.status_code} from the model's API: {response.text}")
    data = response.json()
    return data["choices"][0]["message"]["content"]
''', anthropic='''

def send_anthropic(messages):
    base_url, key, model = settings()
    system = [{"type": "text", "text": m["content"]} for m in messages if m["role"] == "system"]
    turns = [{"role": m["role"], "content": [{"type": "text", "text": m["content"]}]}
             for m in messages if m["role"] != "system"]
    body = {"model": model, "max_tokens": MAX_TOKENS, "messages": turns}
    if system:
        body["system"] = system
    response = httpx.post(base_url.rstrip("/") + "/messages", json=body, timeout=TIMEOUT,
                          headers={"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION})
    if response.is_error:
        raise LLMError(f"Anthropic said {response.status_code}: {response.text}")
    text = ""
    for block in response.json()["content"]:
        if block["type"] == "text":
            text += block["text"]
    return text
''', stream='''

def stream(messages):
    base_url, key, model = settings()
    with httpx.stream("POST", base_url.rstrip("/") + "/chat/completions",
                      headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT,
                      json={"model": model, "messages": messages, "stream": True,
                            "max_tokens": MAX_TOKENS}) as response:
        for line in response.iter_lines():
            if line == "data: [DONE]":
                return
            if line.startswith("data: "):
                for choice in json.loads(line[6:])["choices"]:
                    text = choice["delta"].get("content") or ""
                    if text:
                        yield text
'''),
    dict(explain='''

def explain(error):
    return chat_turn(new_chat(), error)
''', chat='''

def new_chat():
    history = []
    history.append({"role": "system", "content": SYSTEM_PROMPT})
    return history


def chat_turn(history, text):
    history.append({"role": "user", "content": text})
    answer = send(history)
    history.append({"role": "assistant", "content": answer})
    return answer
''', stream='''

def pieces_of(response):
    try:
        for line in response.iter_lines():
            if line.startswith("data: ") and line != "data: [DONE]":
                chunk = json.loads(line[6:])
                if chunk["choices"] and chunk["choices"][0]["delta"].get("content"):
                    yield chunk["choices"][0]["delta"]["content"]
    finally:
        response.close()


def stream(messages):
    # Not a generator itself: it gives back the generator a helper makes.
    base_url, key, model = settings()
    body = {"model": model, "messages": messages, "max_tokens": MAX_TOKENS, "stream": True}
    client = httpx.Client(timeout=httpx.Timeout(TIMEOUT))
    request = client.build_request("POST", f"{base_url}/chat/completions", json=body,
                                   headers={"Authorization": f"Bearer {key}"})
    response = client.send(request, stream=True)
    response.raise_for_status()
    return pieces_of(response)
'''),
])
def test_other_correct_solutions_pass(learner, code):
    start(learner, SLUG)
    ref.write(learner, **code)
    commit_all(learner, "another way")
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout
