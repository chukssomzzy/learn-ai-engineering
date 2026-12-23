"""llm-tool-calling: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant keeps every other part right (via llm_tool_calling.build), so the check for
the mistaken task is the one that fails and explains itself.
"""

import ast
import json
import os
import re
import subprocess
import sys

import httpx
import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_tool_calling as sol

from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "llm-tool-calling"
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


def load(text, name="planner"):
    namespace = {"__name__": name, "__file__": str(MODULE / "starter" / f"{name}.py")}
    exec(compile(text, f"{name}.py", "exec"), namespace)  # noqa: S102 - our own reference code
    return namespace


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


@pytest.fixture
def llm():
    with fake_llm(SCRIPT) as server:
        yield server


def client_for(server):
    return httpx.Client(base_url=server.base_url, headers={"Authorization": f"Bearer {KEY}"})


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
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task7_refuse_unsafe_tool_calls.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name, stub in sol.STUBS.items():
        assert sol.STARTER.count(stub) == 1, name
    tree = ast.parse(sol.STARTER)
    assert [n.name for n in tree.body if isinstance(n, ast.FunctionDef)] == [
        "connect", "chat", "describe", "get_exam_date", "add_session", "run_tool", "ask", "main"]
    assert "def ask(client, model, question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES):" in sol.STARTER
    assert "class ExamDateArgs" not in sol.STARTER and "ARGS =" not in sol.STARTER


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file():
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


def test_script_loads_and_every_rule_is_reached(checks):
    """Every recorded reply is used by some question the reference solution is asked."""
    script = load_script(SCRIPT)
    questions = [v for k, v in vars(checks).items() if k.isupper() and isinstance(v, str)
                 and not k.endswith(("ANSWER", "ADDED", "REFUSED")) and not v.startswith("lesson")
                 and v[:1].isupper() and v.endswith(("?", ".", "!"))]
    used = set()
    task5 = sol.build(**sol.TASK5)  # no limits on hours yet: it reaches "long-added"
    for question in questions:
        for text, kwargs in ((sol.SOLUTION, {}), (sol.SOLUTION, {"read_only": True}), (task5, {})):
            g = load(text)
            with fake_llm(SCRIPT) as server, client_for(server) as client:
                try:
                    g["ask"](client, "course-model", question, **kwargs)
                except g["PlannerError"]:
                    pass
                used |= {r["rule"] for r in server.model_requests}
    # "no-tools" only answers a request with no tools: the lesson's learners meet it by mistake.
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        client.post("/chat/completions", json={"model": "m", "messages": [
            {"role": "user", "content": "When is my git exam?"}]})
        used |= {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in script["rules"]} | {"default"}
    assert names - used == set(), names - used


# ---------------------------------------------------------------------------------------------
# The lesson's examples are what the fake model and the reference really give


def test_lesson_prompt_session_is_what_the_fake_model_answers(llm):
    g = load(sol.SOLUTION)
    tool = g["EXAM_DATE_TOOL"]
    assert sol.EXAM_TOOL.strip() in LESSON  # the definition in "Defining a tool"
    with client_for(llm) as client:
        messages = [{"role": "user", "content": "When is my git exam?"}]
        body = {"model": "course-model", "messages": messages, "tools": [tool]}
        choice = client.post("/chat/completions", json=body).json()["choices"][0]
        assert f">>> choice[\"finish_reason\"]\n{choice['finish_reason']!r}\n" in LESSON
        message = choice["message"]
        assert message["content"] is None
        assert f">>> message[\"tool_calls\"]\n{message['tool_calls']!r}\n" in LESSON
        call = message["tool_calls"][0]
        args = json.loads(call["function"]["arguments"])
        assert f">>> args\n{args!r}\n" in LESSON
        result = {"course": args["course"], "exam": "2027-01-11"}
        assert f">>> result\n{result!r}\n" in LESSON
        messages.append(message)
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})
        choice = client.post("/chat/completions", json=body).json()["choices"][0]
        shown = (choice["finish_reason"], choice["message"]["content"])
        assert f"choice[\"message\"][\"content\"]\n{shown!r}\n" in LESSON
        response = client.post("/chat/completions", json={
            "model": "course-model", "messages": messages[:2], "tools": [tool]})
        assert response.status_code == 400
        assert f"[\"message\"])\n{response.json()['error']['message']}\n" in LESSON
        messages = [{"role": "user", "content": "When are my git and SQL exams?"}]
        message = client.post("/chat/completions", json={
            "model": "course-model", "messages": messages, "tools": [tool]}).json()["choices"][0]["message"]
        pairs = [(c["id"], c["function"]["arguments"]) for c in message["tool_calls"]]
        assert f"for c in message[\"tool_calls\"]]\n{pairs!r}\n" in LESSON


def test_lesson_pydantic_examples():
    from typing import Literal

    from pydantic import BaseModel, ValidationError

    class AddSessionArgs(BaseModel):
        course: str
        day: Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        hours: int

    args = AddSessionArgs.model_validate_json('{"course": "sql", "day": "saturday", "hours": 2}')
    assert f">>> args\n{args!r}\n>>> args.model_dump()\n{args.model_dump()!r}\n" in LESSON
    with pytest.raises(ValidationError) as info:
        AddSessionArgs.model_validate_json('{"course": "sql", "day": "saturday", "hours": "lots"}')
    msg = info.value.errors(include_url=False)[0]["msg"]
    assert f"...\n{msg}\n" in LESSON
    g = load(sol.SOLUTION)
    assert f"`{g['describe'](info.value)}`" in LESSON
    with pytest.raises(g["ToolError"]) as tool_error:
        g["get_exam_date"]("chemistry")
    assert json.dumps({"error": str(tool_error.value)}) in LESSON


def test_lesson_project_examples_are_what_the_reference_gives():
    """Every ask(...) example in the project section, run for real against the fake model."""
    project = LESSON.split("## Your project", 1)[1]
    examples = re.findall(r">>> ask\(client, model, (\"[^\"]+\")((?:, \w+=\w+)*)\)\n(.+?)\n\s*(?=>>>|```)",
                          project, re.DOTALL)
    assert len(examples) >= 12, examples

    def tidy(text):
        return "\n".join(line.strip() for line in text.strip().splitlines())

    for question, kwargs, shown in examples:
        # The Task 4 example of the problem is what Task 3's code gives.
        before_task4 = "PlannerError: the model API answered 400" in shown
        g = load(sol.build(**sol.TASK3) if before_task4 else sol.SOLUTION)
        kw = eval(f"dict({kwargs.lstrip(', ')})")  # noqa: S307 - our own lesson text
        with fake_llm(SCRIPT) as server, client_for(server) as client:
            try:
                got = repr(g["ask"](client, "course-model", json.loads(question), **kw))
            except g["PlannerError"] as err:
                got = f"Traceback (most recent call last):\n  ...\nPlannerError: {err}"
        assert tidy(shown) == tidy(got), (question, shown, got)


def test_lesson_command_line_examples(tmp_path):
    """The planner.py runs at the top of the lesson and in "Try your function"."""
    planner = tmp_path / "planner.py"
    planner.write_text(sol.SOLUTION)
    with fake_llm(SCRIPT) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model"}
        for question in ("Book 3 hours of python the day before my exam.", "When is my git exam?"):
            r = subprocess.run([sys.executable, str(planner), question], env=env,
                               capture_output=True, text=True, timeout=60)
            assert r.returncode == 0, r.stderr
            assert f'planner.py "{question}"\n```\n\n```\n{r.stdout}```' in LESSON or \
                f'planner.py "{question}"\n{r.stdout}```' in LESSON, r.stdout
        r = subprocess.run([sys.executable, str(planner)], env=env, capture_output=True, text=True)
        assert r.returncode == 1 and "Ask a question" in r.stderr
        r = subprocess.run([sys.executable, "-i", str(planner)], env=env, capture_output=True,
                           text=True, input="client, model = connect()\nprint(ask(client, model, 'When is my git exam?'))\n")
        assert "Your git exam is on Monday 11 January 2027." in r.stdout, r.stderr
        assert "Traceback" not in r.stderr, r.stderr


def test_connect_without_env_explains(tmp_path):
    planner = tmp_path / "planner.py"
    planner.write_text(sol.SOLUTION)
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
    r = subprocess.run([sys.executable, str(planner), "Hi"], env=env, capture_output=True, text=True)
    assert r.returncode == 1 and "Copy .env.example to .env" in r.stderr
    (tmp_path / ".env").write_text("LLM_BASE_URL=http://127.0.0.1:9/v1\nLLM_API_KEY=x\nLLM_MODEL=m\n")
    r = subprocess.run([sys.executable, "-c", "import planner; c, m = planner.connect(); print(c.base_url, m)"],
                       env=env, cwd=tmp_path, capture_output=True, text=True)
    assert r.stdout.strip() == "http://127.0.0.1:9/v1/ m", r.stderr


def test_connect_reads_the_module_env_then_the_root_one(tmp_path):
    """The module's .env (the fake) wins for trying code; the root .env (the real model) fills
    in what's missing; settings already in the environment (`course live`) beat both."""
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "planner.py").write_text(sol.SOLUTION)
    (tmp_path / ".env").write_text("LLM_BASE_URL=https://real.example/v1\nLLM_API_KEY=real\nLLM_MODEL=real-model\n")
    show = "import planner; c, m = planner.connect(); print(c.base_url, c.headers['authorization'], m)"
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}

    def run(extra):
        r = subprocess.run([sys.executable, "-c", show], env={**env, **extra}, cwd=folder,
                           capture_output=True, text=True)
        return r.stdout.strip() or r.stderr

    assert run({}) == "https://real.example/v1/ Bearer real real-model"
    (folder / ".env").write_text((MODULE / "starter/.env.example").read_text())
    assert run({}) == f"http://127.0.0.1:8100/v1/ Bearer {KEY} course-model"
    live = {"LLM_BASE_URL": "http://127.0.0.1:5555/v1beta/openai", "LLM_API_KEY": "real",
            "LLM_MODEL": "real-model"}
    assert run(live) == "http://127.0.0.1:5555/v1beta/openai/ Bearer real real-model"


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
    """The module's .env (the fake) and the root .env (the real key): the lesson shows both."""
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner,
                           capture_output=True, text=True)
        assert r.returncode == 0, path
        shown = "\n".join("   " + line for line in r.stdout.strip().splitlines())
        assert f"\n{r.stdout.strip()}\n" in LESSON or f"\n{shown}\n" in LESSON, r.stdout
    git(learner, "add", "-A")
    tracked = git(learner, "ls-files")
    assert f"work/{SLUG}/.env.example" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and not tracked.startswith(".env\n")
    assert "\n.env\n" not in tracked
    assert "cp work/llm-tool-calling/.env.example work/llm-tool-calling/.env" in LESSON


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "EXAM_DATE_TOOL is still None. Task 1 asks you to replace None" in r.stdout, r.stdout
    assert "Task 1: Answer with one tool" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): Refuse unsafe tool calls" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and "Add read_only=False" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds ask() up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    titles = ["Answer with one tool", "Let the model pick between two tools",
              "Loop until the model answers", "Answer several tool calls in one turn",
              "Send failures back as error results", "Run it on a real model"]
    for n in range(1, 6):
        sol.write_only(learner, **getattr(sol, f"TASK{n}"))
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {titles[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {titles[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/llm-tool-calling/live_run.json yet" in r.stdout, r.stdout
    # Task 3's code meets the real 400 in Task 4, and is told why.
    sol.write_only(learner, **sol.TASK3)
    r = check(learner)
    assert "the model API refused your conversation with 400" in r.stdout
    assert "your code answered only call_x7" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_1(learner):
    start(learner, SLUG)
    sol.solve(learner)
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


E1, T1 = sol.EXAM_TOOL, sol.ASK_TASK1
S2, R2, A2 = sol.SESSION_TOOLS, sol.RUN_TOOL_TASK2, sol.ASK_TASK2
A3, A4, A5 = sol.ASK_TASK3, sol.ASK_TASK4, sol.ASK_TASK5
R5, M5 = sol.RUN_TOOL, sol.MODELS_TASK5

# Each entry: (the file's parts, message(s) that must be shown).
MISTAKES = {
    # Task 1
    "tool_not_written": (dict(sol.TASK1, exam_tool=sol.STUBS["exam_tool"]),
                         ("EXAM_DATE_TOOL is still None",)),
    "flat_tool": (dict(sol.TASK1, exam_tool='''EXAM_DATE_TOOL = {
    "type": "function",
    "name": "get_exam_date",
    "description": "Look up the date of the exam for one course.",
    "parameters": {"type": "object", "properties": {"course": {"type": "string"}}, "required": ["course"]},
}
'''), ("EXAM_DATE_TOOL has \"name\" at the top", "Responses")),
    "python_type": (dict(sol.TASK1, exam_tool=swap(E1, '{"type": "string", "description"', '{"type": str, "description"')),
                    ("not Python's str",)),
    "no_required": (dict(sol.TASK1, exam_tool=swap(E1, '"required": ["course"],', "")),
                    ('"required": ["course"]',)),
    "no_description": (dict(sol.TASK1, exam_tool=swap(E1, '"description": "Look up the date of the exam for one course.",', "")),
                       ('EXAM_DATE_TOOL has no "description"',)),
    "no_json_loads": (dict(sol.TASK1, ask=swap(T1, 'json.loads(call["function"]["arguments"])', 'call["function"]["arguments"]')),
                      ("is JSON TEXT, not a dictionary",)),
    "no_assistant_message": (dict(sol.TASK1, ask=swap(T1, "    messages.append(message)\n", "")),
                             ("no assistant message with tool_calls before it",)),
    "wrong_id": (dict(sol.TASK1, ask=swap(T1, '"tool_call_id": call["id"]', '"tool_call_id": "call_1"')),
                 ("but the model's call had the id call_git_exam",)),
    "no_tool_message": (dict(sol.TASK1, ask=swap(T1, '    messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})\n', "")),
                        ("but no tool message answering call_git_exam",)),
    "dict_content": (dict(sol.TASK1, ask=swap(T1, '"content": json.dumps(result)', '"content": result')),
                     ("Content must be TEXT",)),
    "str_content": (dict(sol.TASK1, ask=swap(T1, '"content": json.dumps(result)', '"content": str(result)')),
                    ("which isn't JSON",)),
    "no_tools_sent": (dict(sol.TASK1, ask=T1.replace("[EXAM_DATE_TOOL])", "[])")),
                      ("offered no tools", "couldn't ask for get_exam_date")),
    "returns_message": (dict(sol.TASK1, ask=swap(T1, '    message = chat(client, model, messages, [EXAM_DATE_TOOL])\n    return message["content"]',
                                                  '    return chat(client, model, messages, [EXAM_DATE_TOOL])')),
                        ("gave back the whole message",)),
    "no_text_check": (dict(sol.TASK1, ask=swap(T1, '    if not message.get("tool_calls"):\n        return message["content"]\n', "")),
                      ("The model answered with text",)),
    "nothing_appended": (dict(sol.TASK1, ask=swap(swap(T1, "    messages.append(message)\n", ""),
                                                  '    messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})\n', "")),
                         ("ended with your question again",)),
    # Task 2
    "functions_strings": (dict(sol.TASK2, session_tools=swap(S2, '"get_exam_date": get_exam_date,', '"get_exam_date": "get_exam_date",')),
                          ("FUNCTIONS holds a name in quotes where the function should be",)),
    "tools_one": (dict(sol.TASK2, session_tools=swap(S2, "TOOLS = [EXAM_DATE_TOOL, ADD_SESSION_TOOL]", "TOOLS = [EXAM_DATE_TOOL]")),
                  ("TOOLS should hold both definitions",)),
    "hours_number": (dict(sol.TASK2, session_tools=swap(S2, '"hours": {"type": "integer"', '"hours": {"type": "number"')),
                     ("Hours are whole numbers here",)),
    "no_enum": (dict(sol.TASK2, session_tools=swap(S2, '"day": {"type": "string", "enum": DAYS}', '"day": {"type": "string"}')),
                ('"enum": monday',)),
    "run_tool_no_return": (dict(sol.TASK2, run_tool=swap(R2, '    return {"role"', '    reply = {"role"')),
                           ("Does run_tool return the tool message?",)),
    "ask_offers_one_tool": (dict(sol.TASK2, ask=A2.replace("messages, TOOLS)", "messages, [EXAM_DATE_TOOL])")),
                            ("couldn't ask for add_session",)),
    # Task 3
    "no_loop": (dict(sol.TASK3, ask=A2), ("gave back None after 2 requests",)),
    "while_true": (dict(sol.TASK3, ask=swap(A3, "for step in range(max_steps):", "while True:")),
                   ("sent more than 15 requests",)),
    "constant_steps": (dict(sol.TASK3, ask=swap(A3, "range(max_steps)", "range(MAX_STEPS)")),
                       ("sent 8 request(s) to the model, but it should send 3",)),
    "no_raise_after_loop": (dict(sol.TASK3, ask=swap(A3, '    raise PlannerError(f"no answer after {max_steps} model calls")', "")),
                            ("When the loop runs out of steps, raise",)),
    # Task 4
    "reversed_calls": (dict(sol.TASK4, ask=swap(A4, 'for call in message["tool_calls"]:', 'for call in reversed(message["tool_calls"]):')),
                       ("in that order, and your tool messages answer call_b2, call_x7",)),
    "tools_before_assistant": (dict(sol.TASK4, ask=swap(swap(A4, "        messages.append(message)\n", ""),
                                                        "            messages.append(run_tool(call))\n",
                                                        "            messages.append(run_tool(call))\n        messages.append(message)\n")),
                               ("no assistant message with tool_calls before it",)),
    # Task 5
    "no_error_handling": (dict(sol.TASK5, run_tool=R2), ("A bad call must not crash your program",)),
    "only_tool_error": (dict(sol.TASK5, run_tool=swap(R5, "    except ValidationError as err:\n        result = {\"error\": f\"bad arguments for {name}: {describe(err)}\"}\n", "")),
                        ("crashed with ValidationError",)),
    "no_unknown_check": (dict(sol.TASK5, run_tool=swap(R5, "        if name not in FUNCTIONS:\n            raise ToolError(f\"there is no tool called {name!r}\")\n", "")),
                         ("crashed with KeyError",)),
    "error_as_plain_text": (dict(sol.TASK5, run_tool=swap(swap(R5, 'result = {"error": str(err)}', 'result = "error: " + str(err)'),
                                                          'result = {"error": f"bad arguments for {name}: {describe(err)}"}',
                                                          'result = "error: " + describe(err)')),
                            ("answer with an error result",)),
    "never_resets": (dict(sol.TASK5, ask=swap(A5, "            else:\n                failures = 0\n", "")),
                     ("never 3 IN A ROW",)),
    "constant_failures": (dict(sol.TASK5, ask=swap(A5, "if failures >= max_failures:", "if failures >= MAX_FAILURES:")),
                          ("sent 3 request(s) to the model, but it should send 2",)),
    "globals_lookup": (dict(sol.TASK5, run_tool=swap(swap(R5, "if name not in FUNCTIONS:", "if name not in globals():"),
                                                     "FUNCTIONS[name](", "globals()[name](")),
                       ("a name in your file that isn't a tool", "never with globals()")),
    "raw_args_after_check": (dict(sol.TASK5, run_tool=swap(R5, "FUNCTIONS[name](**args.model_dump())",
                                                           'FUNCTIONS[name](**json.loads(call["function"]["arguments"]))')),
                             ("Run the tool with the checked arguments",)),
    "never_gives_up": (dict(sol.TASK5, ask=swap(A5, "        if failures >= max_failures:\n            raise PlannerError(f\"gave up after {failures} failed tool calls in a row\")\n", "")),
                       ("but it should send 3",)),
}

# Optional Task 7: explained, but the module still passes.
OPTIONAL_MISTAKES = {
    "runs_anyway": (dict(sol.PARTS, ask=swap(sol.ASK, "            if name in allowed:", "            if True:")),
                    ("You never offered add_session",)),
    "no_limits": (dict(sol.PARTS, models=sol.MODELS_TASK5), ("added 12 hours of python in one day",)),
    "hours_below_8": (dict(sol.PARTS, models=swap(sol.MODELS, "le=8", "lt=8")), ("8 hours is allowed",)),
    "offers_everything": (dict(sol.PARTS, ask=swap(sol.ASK, "tools = [EXAM_DATE_TOOL] if read_only else TOOLS", "tools = TOOLS")),
                          ("In read-only mode, offer only",)),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    parts, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write_only(learner, **parts)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    parts, messages = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    sol.write_only(learner, **parts)
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


HAND_VALIDATION = '''def run_tool(call):
    # json.loads and checks by hand, no Pydantic: just as good.
    name = call["function"]["name"]
    try:
        function = FUNCTIONS.get(name)
        if function is None:
            raise ToolError(f"unknown tool: {name}")
        args = json.loads(call["function"]["arguments"])
        if not isinstance(args, dict):
            raise ToolError("the arguments must be a JSON object")
        if name == "add_session":
            if args.get("day") not in DAYS:
                raise ToolError(f"day must be one of {DAYS}")
            hours = args.get("hours")
            if not isinstance(hours, int) or not 0 < hours <= 8:
                raise ToolError("hours must be a whole number from 1 to 8")
        content = json.dumps(function(**args))
    except json.JSONDecodeError as err:
        content = json.dumps({"error": f"the arguments aren't valid JSON: {err}"})
    except ToolError as err:
        content = json.dumps({"error": str(err)})
    return {"role": "tool", "tool_call_id": call["id"], "content": content}


'''

WHILE_LOOP = '''def ask(client, model, question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES, read_only=False):
    tools = [EXAM_DATE_TOOL] if read_only else TOOLS
    names = {t["function"]["name"] for t in tools}
    messages = [{"role": "user", "content": question}]   # no system message: fine too
    steps = 0
    in_a_row = 0
    while steps < max_steps:
        steps += 1
        reply = chat(client, model, messages, tools)
        calls = reply.get("tool_calls") or []
        if not calls:
            return reply["content"]
        answers = []
        for call in calls:
            if call["function"]["name"] in names:
                answer = run_tool(call)
            else:
                answer = {"role": "tool", "tool_call_id": call["id"],
                          "content": json.dumps({"error": "that tool is not allowed: " + call["function"]["name"]})}
            answers.append(answer)
            failed = "error" in json.loads(answer["content"])
            in_a_row = in_a_row + 1 if failed else 0
        messages += [reply] + answers
        if in_a_row >= max_failures:
            raise PlannerError("too many failures in a row")
    raise PlannerError("out of steps")


'''


@pytest.mark.parametrize("parts", [
    dict(run_tool=HAND_VALIDATION),
    dict(ask=WHILE_LOOP),
    dict(run_tool=HAND_VALIDATION, ask=WHILE_LOOP),
])
def test_other_correct_solutions_pass(learner, parts):
    start(learner, SLUG)
    sol.write(learner, **parts)
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


# Task 6: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-tool-calling/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call("tool_calls", 'get_exam_date({"course": "python"})', model="course-model"),
                    call("stop", "Booked.", model="course-model")], {},
                   "from a run on the course's fake model"),
    "marked_fake": (sol.LIVE_CALLS, {"fake": True}, "from a run on the course's fake model"),
    "rate_limited": ([call(None, "error: quota exceeded", status=429)] * 2, {},
                     "429 is a free-tier rate limit"),
    "one_call": ([call("tool_calls", 'get_exam_date({"course":"python"})')], {},
                 "has 1 successful call(s) to the model, and this task needs at least 2"),
    "no_tool_call": ([call("stop", "I can't look up exam dates."), call("stop", "Sorry.")], {},
                     "the model never asked for a tool"),
    "result_refused": ([call("stop", "Hi!"), call("tool_calls", 'get_exam_date({"course":"python"})'),
                        call(None, "error: missing thought signature", status=400)], {},
                       "the tool's result never got back to it"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner)
    if calls is not None:
        sol.write_live_run(learner, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_live_run_with_tool_calls_only_in_the_preview_passes(learner):
    """Some providers say "stop" even for a reply with tool calls: the preview still shows them."""
    start(learner, SLUG)
    sol.write(learner)
    sol.write_live_run(learner, [call("stop", 'get_exam_date({"course": "python"})', model="llama3.2:3b"),
                                 call("stop", "Your python exam is on 15 January 2027.", model="llama3.2:3b")],
                       upstream_host="localhost:11434")
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    args = shlex.split(entry["live"])
    assert args[:4] == ["uv", "run", "python", f"work/{SLUG}/planner.py"]
    question = args[4]
    assert f'planner.py "{question}"' in LESSON  # the same question the lesson runs on the fake
    assert f"uv run course live {SLUG}" in LESSON
