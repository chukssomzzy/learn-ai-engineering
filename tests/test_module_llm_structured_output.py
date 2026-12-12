"""llm-structured-output: the module's checks, driven through the CLI, plus the lesson's examples.

Each mistake variant keeps every other part correct (via llm_structured_output.write), so the
check for the mistaken task is the one that fails and explains itself.
"""

import ast
import json
import os
import re
import subprocess
import sys

import httpx
import pytest
from helpers import ROOT, course, git, start
from solutions import llm_structured_output as ref
from solutions.llm_structured_output import (
    EMAIL_FIELDS_TASK2, EXTRACT_FIELDS_TASK2, EXTRACT_FIELDS_TASK3, PARTS, STUBS,
)

from course.fake_llm import strict_schema_problem
from course.testing import KEY_PATTERNS, fake_llm

SLUG = "llm-structured-output"
MODULE = ROOT / "modules" / SLUG
LESSON = (MODULE / "lesson.md").read_text()
SCRIPT = json.loads((MODULE / "fake_llm.json").read_text())
# What the fake model answers (as in the checks' _checks.EXPECTED).
EXPECTED_FIELDS = {
    "GRACE": {"sender_name": "Grace Hopper", "order_id": "B-2001", "category": "delivery", "urgent": True},
    "LINUS": {"sender_name": "Linus", "order_id": None, "category": "account", "urgent": False},
    "JOAN": {"sender_name": "Joan Clarke", "order_id": "A-1000", "category": "refund", "urgent": True},
}
OPTIONAL_TASK_FILES = [
    "test_task7_handle_missing_fields.py",
    "test_task8_send_the_same_schema_in_a_second_providers_shape.py",
]

ORDER = PARTS["extract_order_id"]
MODEL_ = PARTS["EmailFields"]
FIELDS = PARTS["extract_fields"]
FORMAT = PARTS["response_format_for"]
ERRORS = PARTS["errors"]
CONTENT = PARTS["content_of"]
RETRIES = PARTS["extract_with_retries"]
MISSING = PARTS["missing_fields"]
MESSAGES = PARTS["extract_via_messages"]


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def reference(name="reference"):
    namespace = {"__name__": name, "__file__": str(MODULE / "starter" / "solution.py")}
    exec(compile(ref.SOLUTION, "solution.py", "exec"), namespace)  # noqa: S102 - our own code
    return namespace


@pytest.fixture
def g():
    return reference()


@pytest.fixture
def llm():
    with fake_llm(MODULE / "fake_llm.json") as server:
        yield server


@pytest.fixture
def client(llm):
    with httpx.Client(base_url=llm.base_url, headers={"Authorization": "Bearer course-test-key"},
                      timeout=10) as c:
        yield c


# ---------------------------------------------------------------------------------------------
# The module's files


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 8
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == OPTIONAL_TASK_FILES


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_lesson_anchors_the_checks_link_to_exist():
    """Every lesson.md#anchor in the checks is a heading in the lesson."""
    def anchor(heading):
        text = heading.strip().lower()
        text = re.sub(r"[^\w\- ]", "", text)
        return text.replace(" ", "-")

    anchors = {anchor(h) for h in re.findall(r"^#+ (.+)$", LESSON, re.MULTILINE)}
    used = set()
    for f in (MODULE / "tests").glob("*.py"):
        used |= set(re.findall(r"lesson\.md#([\w\-]+)", f.read_text()))
    assert used, "no anchors found"
    assert not used - anchors, sorted(used - anchors)
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_starter_is_the_reference_header_plus_stubs():
    starter = (MODULE / "starter" / "solution.py").read_text()
    assert starter == ref.STARTER
    tree = ast.parse(starter)
    assert [n.name for n in tree.body if isinstance(n, ast.FunctionDef)] == [
        "make_client", "post_chat", "extract_order_id", "extract_fields", "response_format_for",
        "content_of", "extract_with_retries", "missing_fields", "extract_via_messages"]
    assert [n.name for n in tree.body if isinstance(n, ast.ClassDef)] == ["ModelAPIError"]
    for marker in ("A-1042", "B-2001", "yesterday's update", "out of office", "charged twice",
                   "C-3050", "neighbour's house"):
        # The fake tells emails apart by these: they may never appear in a prompt.
        assert marker.lower() not in (reference()["ORDER_ID_PROMPT"] + reference()["FIELDS_PROMPT"]).lower()


def test_env_example_holds_the_fakes_settings():
    """Copied to work/<slug>/.env: the fake's settings, never a key; the real provider is the root .env."""
    example = (MODULE / "starter" / ".env.example").read_text()
    values = dict(line.split("=", 1) for line in example.splitlines() if line.startswith("LLM_"))
    assert values == {"LLM_BASE_URL": "http://127.0.0.1:8100/v1", "LLM_API_KEY": "course-test-key",
                      "LLM_MODEL": "course-model"}
    assert not any(pattern.search(example) for _, pattern in KEY_PATTERNS)
    cp = f"cp work/{SLUG}/.env.example work/{SLUG}/.env"
    assert cp in example and cp in LESSON
    assert not (MODULE / "starter" / ".gitignore").exists()  # the root .gitignore's .env covers it
    assert any(line.strip() == ".env" for line in (ROOT / ".gitignore").read_text().splitlines())


def test_live_script_runs_against_both_kinds_of_model(llm, tmp_path):
    """live.py extracts with the schema, falls back to retries without one, and shows the fake's answers."""
    live = (MODULE / "starter" / "live.py").read_text()
    work = tmp_path / "work" / SLUG
    work.mkdir(parents=True)
    (work / "solution.py").write_text(ref.SOLUTION)
    (work / "live.py").write_text(live)
    expected = reference()
    for name in ("GRACE", "LINUS", "JOAN"):
        fields = expected["EmailFields"].model_validate(EXPECTED_FIELDS[name])
        assert f'"{name}": "{repr(fields)[len("EmailFields("):-1]}"' in live
    outputs = {}
    for model in ("course-model", "course-basic"):
        llm.clear()
        env = {**os.environ, "LLM_BASE_URL": llm.base_url, "LLM_API_KEY": "course-test-key",
               "LLM_MODEL": model}
        r = subprocess.run([sys.executable, "live.py"], cwd=work, env=env, capture_output=True,
                           text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        outputs[model] = r.stdout
        statuses = [q["status"] for q in llm.model_requests]
        assert statuses.count(200) >= 3, statuses
    assert "with the schema" in outputs["course-model"] and "Asking again" not in outputs["course-model"]
    basic = outputs["course-basic"]
    assert basic.count("The API said no to the schema") == 1  # then the rest go straight to retries
    assert basic.count("(with retries, ") == 3 and "Traceback" not in basic
    for name in ("GRACE", "LINUS", "JOAN"):
        fields = expected["EmailFields"].model_validate(EXPECTED_FIELDS[name])
        assert f"   real: {fields!r}" in basic


def test_live_script_survives_a_provider_that_ignores_the_schema_or_limits_the_rate(tmp_path):
    """A reply that doesn't fit falls back to retries; a 429 is reported and the run goes on."""
    work = tmp_path / "work" / SLUG
    work.mkdir(parents=True)
    (work / "solution.py").write_text(ref.SOLUTION)
    (work / "live.py").write_text((MODULE / "starter" / "live.py").read_text())
    grace = json.dumps(EXPECTED_FIELDS["GRACE"])
    script = {"models": ["real-ish"], "rules": [
        {"name": "rate-limited", "when": {"last_user": "charged twice"},
         "reply": {"error": {"status": 429, "message": "Too many requests"}}},
        {"name": "ignores-the-schema", "when": {"response_format_type": "json_schema"},
         "reply": {"text": "Sure! Here are the fields you asked for."}},
        {"name": "answers-without-one", "reply": {"text": grace}},
    ]}
    with fake_llm(script) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": "course-test-key",
               "LLM_MODEL": "real-ish"}
        r = subprocess.run([sys.executable, "live.py"], cwd=work, env=env, capture_output=True,
                           text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert "The reply didn't fit EmailFields" in r.stdout
    assert "429 is the free tier's rate limit" in r.stdout
    assert "Traceback" not in r.stdout + r.stderr


def test_every_scripted_answer_fits_the_reference_model(g):
    """The fake never checks its replies against the schema: the good ones must fit EmailFields."""
    four = set(g["EmailFields"].model_fields)
    seen = 0
    for rule in SCRIPT["rules"]:
        for reply in [rule["reply"]] if "reply" in rule else rule["replies"]:
            data = reply.get("json")
            if isinstance(data, dict) and set(data) == four and data.get("urgent") != "very":
                g["EmailFields"].model_validate(data)
                seen += 1
    assert seen == 7
    assert strict_schema_problem(g["EmailFields"].model_json_schema()) is None


def test_curriculum_entry():
    text = (ROOT / "curriculum.toml").read_text()
    entry = text.split(f'slug = "{SLUG}"', 1)[1].split("[[module]]", 1)[0]
    assert 'track = "LLM application engineering"' in entry
    assert 'requires = ["llm-prompting", "python-pydantic"]' in entry
    assert 'live = "uv run python work/llm-structured-output/live.py"' in entry


# ---------------------------------------------------------------------------------------------
# The lesson's examples, run for real


def test_lesson_task_examples_are_what_the_reference_gives(g, llm, client):
    assert f">>> extract_order_id(client, ADA)\n{g['extract_order_id'](client, g['ADA'])!r}\n" in LESSON
    for name in ("ADA", "LINUS", "AWAY"):
        got = g["extract_fields"](client, g[name])
        assert f">>> extract_fields(client, {name})\n{got!r}\n" in LESSON, name
    for name in ("MARGARET", "MALLORY"):
        with pytest.raises(g["ExtractionError"]) as info:
            g["extract_fields"](client, g[name])
        assert f"{type(info.value).__name__}: {info.value}" in LESSON, name
    got = g["extract_with_retries"](client, g["ADA"])
    assert f">>> extract_with_retries(client, ADA)\n{got!r}\n" in LESSON
    with pytest.raises(g["ExtractionError"]) as info:
        g["extract_with_retries"](client, g["AWAY"])
    assert f"ExtractionError: {info.value}" in LESSON
    fields = g["extract_fields"](client, g["JOAN"])
    assert f">>> fields = extract_fields(client, JOAN)\n>>> fields.order_id\n{fields.order_id!r}\n" in LESSON
    assert f">>> missing_fields(fields, JOAN)\n{g['missing_fields'](fields, g['JOAN'])!r}\n" in LESSON
    got = g["extract_via_messages"](llm.url, "course-test-key", g["ADA"])
    assert f"{got!r}\n" in LESSON


def test_lesson_schema_and_errors_are_what_pydantic_and_the_fake_say(g, llm, client):
    schema = g["EmailFields"].model_json_schema()
    assert f"\n{json.dumps(schema, indent=2)}\n" in LESSON
    # The two 400s the lesson shows, from the fake itself.
    loose = reference()
    exec(compile(EMAIL_FIELDS_TASK2, "x", "exec"), loose)  # noqa: S102 - our own code
    rf = g["response_format_for"](loose["EmailFields"])
    body = {"model": "course-model", "messages": [{"role": "user", "content": "hi"}],
            "response_format": rf}
    r = client.post("/chat/completions", json=body)
    assert r.status_code == 400
    assert r.json()["error"]["message"] in LESSON
    with_default = reference()
    exec(compile(MODEL_.replace("order_id: str | None", "order_id: str | None = None"), "x", "exec"),  # noqa: S102
         with_default)
    body["response_format"] = g["response_format_for"](with_default["EmailFields"])
    r = client.post("/chat/completions", json=body)
    assert r.status_code == 400 and r.json()["error"]["message"] in LESSON
    body = {"model": "course-basic", "messages": [{"role": "user", "content": "hi"}],
            "response_format": g["response_format_for"](g["EmailFields"])}
    r = client.post("/chat/completions", json=body)
    assert r.status_code == 400 and r.json()["error"]["message"] in LESSON
    # The validation errors the lesson quotes for course-basic's bad replies.
    for rule in ("basic-ada-in-a-code-fence", "basic-grace-not-a-bool"):
        reply = next(r["reply"] for r in SCRIPT["rules"] if r["name"] == rule)
        text = reply.get("text") or json.dumps(reply["json"])
        with pytest.raises(g["ValidationError"]) as info:
            g["EmailFields"].model_validate_json(text)
        first_problem = str(info.value).splitlines()[1:3]
        for line in first_problem:
            assert line.strip() in LESSON, line


def test_lesson_nested_model_example_is_what_pydantic_and_the_fake_say(g, client):
    """The Invoice/Item example: its $defs/$ref schema, and the 400 when Item isn't strict."""
    code = re.search(r"```python\n(class Item\(BaseModel\):.*?)```", LESSON, re.DOTALL).group(1)
    ns = dict(g)
    exec(code, ns)  # noqa: S102 - the lesson's own example
    schema = ns["Invoice"].model_json_schema()
    assert f'>>> schema["properties"]["items"]\n{schema["properties"]["items"]!r}\n' in LESSON
    assert (f'>>> schema["$defs"]["Item"]["additionalProperties"]\n'
            f'{schema["$defs"]["Item"]["additionalProperties"]!r}\n') in LESSON
    loose = dict(g)
    exec(code.replace('    model_config = ConfigDict(extra="forbid")\n    name: str',  # noqa: S102
                      "    name: str", 1), loose)
    body = {"model": "course-model", "messages": [{"role": "user", "content": "hi"}],
            "response_format": g["response_format_for"](loose["Invoice"])}
    r = client.post("/chat/completions", json=body)
    assert r.status_code == 400
    problem = r.json()["error"]["message"].split(": ", 1)[1]
    assert problem.startswith("In context=('$defs', 'Item')")
    assert f"\n{problem}\n" in LESSON


def test_lesson_reply_shapes_are_what_the_fake_sends(llm, client):
    body = {"model": "course-model", "messages": [
        {"role": "system", "content": reference()["ORDER_ID_PROMPT"]},
        {"role": "user", "content": reference()["ADA"]}]}
    reply = client.post("/chat/completions", json=body).json()
    message = reply["choices"][0]["message"]
    assert f">>> reply[\"choices\"][0][\"message\"][\"content\"]\n{message['content']!r}\n" in LESSON
    assert f">>> reply[\"choices\"][0][\"finish_reason\"]\n{reply['choices'][0]['finish_reason']!r}\n" in LESSON
    body["messages"][1]["content"] = reference()["MARGARET"]
    body["messages"][0]["content"] = reference()["FIELDS_PROMPT"]
    cut = client.post("/chat/completions", json=body).json()["choices"][0]
    assert repr(cut["message"]["content"]) in LESSON and "'length'" in LESSON
    body["messages"][1]["content"] = reference()["MALLORY"]
    refused = client.post("/chat/completions", json=body).json()["choices"][0]["message"]
    assert f"{{'role': 'assistant', 'content': None, 'refusal': {refused['refusal']!r}, 'annotations': []}}" in LESSON


def test_lesson_measuring_script_prints_what_it_says(g, llm, capsys):
    """measure.py, from the lesson, gives the counts the lesson shows."""
    code = re.search(r"```python\n(from solution import .*?)```", LESSON, re.DOTALL).group(1)
    first, rest = code.split("\n", 1)
    assert all(name in g for name in first.removeprefix("from solution import ").split(", "))
    g["make_client"] = lambda: httpx.Client(
        base_url=llm.base_url, headers={"Authorization": "Bearer course-test-key"}, timeout=10)
    exec(rest, g)  # noqa: S102 - the lesson's own example
    out = capsys.readouterr().out
    assert out and f"```\n{out}```" in LESSON


def test_lesson_code_is_the_reference_code(g):
    """The model, the error classes, the helpers and the prompt the lesson shows are the real ones."""
    for code in (PARTS["EmailFields"], PARTS["errors"]):
        assert code.strip() in LESSON
    header = ref.HEADER
    for name in ("make_client", "post_chat"):
        block = f"def {name}" + header.split(f"def {name}", 1)[1].split("\n\n\n", 1)[0].rstrip()
        assert block in LESSON, name
    dotenv = header[header.index("HERE = "):header.index("\n\nMODEL = ")]
    assert dotenv.count("load_dotenv(") == 2 and dotenv in LESSON
    assert f">>> print(ORDER_ID_PROMPT)\n{g['ORDER_ID_PROMPT']}\n" in LESSON
    assert repr(g["response_format_for"](g["EmailFields"])["json_schema"]["name"]) in LESSON
    example = (MODULE / "starter" / ".env.example").read_text()
    for line in example.splitlines():
        if line.startswith("LLM_"):
            assert f"\n{line}\n" in LESSON


# ---------------------------------------------------------------------------------------------
# Through the CLI


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "extract_order_id() isn't written yet. Replace its `raise NotImplementedError` line" in r.stdout
    assert "Task 1: Extract one field" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    ref.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 7 (optional): Handle missing fields" in r.stdout
    assert "Task 8 (optional): Send the same schema in a second provider's shape" in r.stdout


def test_optional_tasks_do_not_block_completion(learner):
    start(learner, SLUG)
    ref.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and "missing_fields() isn't written yet" in r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds EmailFields and extract_fields up task by task."""
    start(learner, SLUG)
    ref.write(learner, EmailFields=EMAIL_FIELDS_TASK2, extract_fields=EXTRACT_FIELDS_TASK2,
              response_format_for=STUBS["response_format_for"], errors=STUBS["errors"],
              content_of=STUBS["content_of"], extract_with_retries=STUBS["extract_with_retries"])
    r = check(learner)
    assert "✓ Task 1: Extract one field" in r.stdout, r.stdout
    assert "✓ Task 2: A full Pydantic model" in r.stdout, r.stdout
    ref.write(learner, extract_fields=EXTRACT_FIELDS_TASK3, errors=STUBS["errors"],
              content_of=STUBS["content_of"], extract_with_retries=STUBS["extract_with_retries"])
    r = check(learner)
    assert "✓ Task 3: Send the Pydantic schema as response_format" in r.stdout, r.stdout
    ref.write(learner, extract_with_retries=STUBS["extract_with_retries"])
    r = check(learner)
    assert "✓ Task 4: Detect a cut-off reply and a refusal" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_6(learner):
    start(learner, SLUG)
    ref.solve(learner)
    env = learner / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", ".env")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✓ Task 5: Retry on invalid JSON as the fallback" in r.stdout
    assert "✗ Task 6: Run it on a real model" in r.stdout
    assert "Git is tracking .env" in r.stdout and "git rm --cached .env" in r.stdout


def test_the_module_env_is_read_first_then_the_course_folders(learner):
    """Plain runs hit the fake even when the root .env names a real model; course live's own
    variables win over both."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    assert git(learner, "check-ignore", ".env", f"work/{SLUG}/.env").split() == [
        ".env", f"work/{SLUG}/.env"]
    (learner / ".env").write_text("LLM_MODEL=the-real-one\n")
    env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}

    def model(cwd, path, **extra):
        out = subprocess.run([sys.executable, "-c", f"import runpy; print(runpy.run_path({path!r})['MODEL'])"],
                             cwd=cwd, env={**env, **extra}, capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
        return out.stdout.strip()

    assert model(work, "solution.py") == "the-real-one"  # no module .env yet: the root one
    (work / ".env.example").rename(work / ".env")
    for cwd, path in ((work, "solution.py"), (learner, f"work/{SLUG}/solution.py")):
        assert model(cwd, path) == "course-model"  # the module's .env wins, wherever it's run from
    assert model(work, "solution.py", LLM_MODEL="set-first") == "set-first"  # as course live does


def test_a_learners_env_can_never_reach_a_real_provider(learner):
    """Checks pin LLM_* before the learner's file loads, so a .env naming a provider is ignored."""
    start(learner, SLUG)
    ref.solve(learner)
    (learner / ".env").write_text(
        "LLM_BASE_URL=https://example.invalid/v1\nLLM_API_KEY=not-a-real-key\nLLM_MODEL=some-model\n")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✓ Task 5: Retry on invalid JSON as the fallback" in r.stdout, r.stdout
    assert "✓ Task 8 (optional)" in r.stdout, r.stdout


def test_task_6_needs_a_committed_live_run_from_a_real_model(learner):
    start(learner, SLUG)
    ref.write(learner)
    rel = f"work/{SLUG}/live_run.json"

    def task_6_fails_with(message):
        r = check(learner)
        assert r.returncode == 1 and "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
        assert message in r.stdout, r.stdout
        return r

    r = task_6_fails_with(f"There's no {rel} yet")
    assert "✓ Task 5: Retry on invalid JSON as the fallback" in r.stdout
    assert "✓ Task 7 (optional)" in r.stdout and "✓ Task 8 (optional)" in r.stdout
    ref.record_live_run(learner, commit=False)
    task_6_fails_with(f"{rel} isn't committed yet")
    ref.record_live_run(learner, model="course-model")
    task_6_fails_with("from a run on the course's fake model (it was answered by course-model)")
    ref.record_live_run(learner, model="course-basic")
    task_6_fails_with("answered by course-basic")
    ref.record_live_run(learner, status=429)
    task_6_fails_with("429 is a free-tier rate limit")
    ref.record_live_run(learner, calls=2)
    task_6_fails_with("has 2 successful call(s) to the model, and this task needs at least 3")
    ref.record_live_run(learner)
    r = check(learner)
    assert r.returncode == 0 and "✓ Task 6: Run it on a real model" in r.stdout, r.stdout


# Each entry: (parts to replace, message(s) that must be shown).
MISTAKES = {
    # Task 1
    "order_no_json_loads": (dict(extract_order_id=swap(ORDER, 'return json.loads(content)["order_id"]',
                                                       "return content")),
                            ("that's JSON, still as text",)),
    "order_returns_dict": (dict(extract_order_id=swap(ORDER, 'json.loads(content)["order_id"]',
                                                      "json.loads(content)")),
                           ("gave back the dictionary",)),
    "order_wrong_prompt": (dict(extract_order_id=swap(ORDER, "ORDER_ID_PROMPT}", "FIELDS_PROMPT}")),
                           ("sent a system prompt that isn't ORDER_ID_PROMPT",)),
    "order_prompt_in_quotes": (dict(extract_order_id=swap(ORDER, "ORDER_ID_PROMPT}", '"ORDER_ID_PROMPT"}')),
                               ("as the system prompt, not the prompt itself",)),
    "order_no_system": (dict(extract_order_id=swap(
        ORDER, '            {"role": "system", "content": ORDER_ID_PROMPT},\n', "")),
                        ("Send two: the system prompt, then the email",)),
    "order_own_client": (dict(extract_order_id=swap(ORDER, "post_chat(client, body)",
                                                    "post_chat(make_client(), body)")),
                         ("tried to reach a server that isn't the one the checks gave it",)),
    "order_hard_coded_model": (dict(extract_order_id=swap(ORDER, '"model": MODEL', '"model": "gpt-4o"')),
                               ("Send \"model\": MODEL",)),
    "order_choices_not_indexed": (dict(extract_order_id=swap(ORDER, 'reply["choices"][0]["message"]',
                                                             'reply["choices"]["message"]')),
                                  ("\"choices\" is a list",)),
    # Task 2
    "model_urgent_str": (dict(EmailFields=swap(MODEL_, "urgent: bool", "urgent: str")),
                         ("EmailFields refused a good answer", "Write urgent: bool.")),
    "model_category_str": (dict(EmailFields=swap(
        MODEL_, 'category: Literal["refund", "delivery", "account", "other"]', "category: str")),
                           ("accepted the category \"billing\"",)),
    "model_order_not_nullable": (dict(EmailFields=swap(MODEL_, "order_id: str | None", "order_id: str")),
                                 ("refused order_id=None",)),
    "model_field_missing": (dict(EmailFields=swap(MODEL_, "    urgent: bool\n", "")),
                            ("It needs exactly these four", "Missing: ['urgent']")),
    "model_not_pydantic": (dict(EmailFields=swap(MODEL_, "class EmailFields(BaseModel):",
                                                 "class EmailFields:")),
                           ("EmailFields must be a Pydantic model",)),
    "fields_returns_dict": (dict(extract_fields=swap(FIELDS, "return EmailFields.model_validate_json(content_of(reply))",
                                                     "return json.loads(content_of(reply))")),
                            ("gave back the dictionary",)),
    "fields_wrong_prompt": (dict(extract_fields=swap(FIELDS, "FIELDS_PROMPT}", "ORDER_ID_PROMPT}")),
                            ("sent a system prompt that isn't FIELDS_PROMPT",)),
    # Task 3
    "strict_no_forbid": (dict(EmailFields=EMAIL_FIELDS_TASK2),
                         ("'additionalProperties' is required to be supplied and to be false",
                          "model_config = ConfigDict(extra=\"forbid\")")),
    "strict_default_none": (dict(EmailFields=swap(MODEL_, "order_id: str | None", "order_id: str | None = None")),
                            ("Missing 'order_id'", "Remove the default")),
    "format_not_strict": (dict(response_format_for=swap(FORMAT, '"strict": True,\n', "")),
                          ("Strict mode is off unless you turn it on",)),
    "format_json_object": (dict(response_format_for=swap(FORMAT, '"type": "json_schema"', '"type": "json_object"')),
                           ("that's JSON mode",)),
    "format_schema_is_class": (dict(response_format_for=swap(FORMAT, "model_class.model_json_schema()", "model_class")),
                               ("A Pydantic class can't go in a JSON body",)),
    "format_schema_no_brackets": (dict(response_format_for=swap(FORMAT, "model_class.model_json_schema()",
                                                                "model_class.model_json_schema")),
                                  ("You sent the method model_json_schema itself",)),
    "format_hard_coded": (dict(response_format_for=swap(FORMAT, "model_class.model_json_schema()",
                                                        "EmailFields.model_json_schema()")),
                          ("sent a schema that isn't Ticket's",)),
    "format_name_with_space": (dict(response_format_for=swap(FORMAT, "model_class.__name__", '"email fields"')),
                               ("may only use letters, digits, _ and -",)),
    "fields_no_response_format": (dict(extract_fields=swap(
        FIELDS, '        "response_format": response_format_for(EmailFields),\n', "")),
                                  ("sent no response_format",)),
    # Task 4
    "parse_before_checking": (dict(extract_fields=EXTRACT_FIELDS_TASK3),
                              ("Read the reply with content_of(reply) BEFORE you parse it",)),
    "refusal_key_test": (dict(content_of=swap(CONTENT, 'if message.get("refusal"):', 'if "refusal" in message:')),
                         ("The model didn't refuse this one",)),
    "refusal_square_brackets": (dict(content_of=swap(CONTENT, 'if message.get("refusal"):',
                                                     'if message["refusal"]:')),
                                ("Read it with message.get(\"refusal\")",)),
    "refusal_without_words": (dict(content_of=swap(CONTENT, "f\"the model refused: {message['refusal']}\"",
                                                   '"the model refused"')),
                              ("without the model's words",)),
    "cut_off_not_an_extraction_error": (dict(errors=swap(ERRORS, "class CutOffError(ExtractionError):",
                                                         "class CutOffError(Exception):")),
                                        ("CutOffError must be a kind of ExtractionError",)),
    # Task 5
    "retry_sends_response_format": (dict(extract_with_retries=swap(
        RETRIES, '{"model": model, "messages": messages}',
        '{"model": model, "messages": messages, "response_format": response_format_for(EmailFields)}')),
                                    ("This function is the fallback for models without schema support",)),
    "retry_never": (dict(extract_with_retries='''

def extract_with_retries(client, email, model=BASIC_MODEL, tries=3):
    messages = [
        {"role": "system", "content": FIELDS_PROMPT},
        {"role": "user", "content": email},
    ]
    reply = post_chat(client, {"model": model, "messages": messages})
    return EmailFields.model_validate_json(content_of(reply))
'''), ("crashed with the first reply's ValidationError",)),
    "retry_same_messages": (dict(extract_with_retries=swap(RETRIES, '''            messages.append({"role": "assistant", "content": content})
            messages.append({"role": "user", "content": f"That reply wasn't valid: {err}\\n"
                             "Reply again with only the JSON object."})''', "            pass")),
                            ("sent the same messages again",)),
    "retry_no_bad_reply": (dict(extract_with_retries=swap(
        RETRIES, '            messages.append({"role": "assistant", "content": content})\n', "")),
                           ("asked again without the model's bad reply",)),
    "retry_no_feedback": (dict(extract_with_retries=swap(RETRIES, '''            messages.append({"role": "user", "content": f"That reply wasn't valid: {err}\\n"
                             "Reply again with only the JSON object."})''', "")),
                          ("added the bad reply but no user message after it",)),
    "retry_vague_feedback": (dict(extract_with_retries=swap(RETRIES, 'f"That reply wasn\'t valid: {err}\\n"',
                                                            '"That reply wasn\'t valid.\\n"')),
                             ("which doesn't say what was wrong",)),
    "retry_hard_coded_three": (dict(extract_with_retries=swap(RETRIES, "range(tries)", "range(3)")),
                               ("sent 3 requests. It should ask exactly 2 times",)),
    "retry_returns_none": (dict(extract_with_retries=swap(
        RETRIES, '    raise ExtractionError(f"no valid answer after {tries} tries")', "    return None")),
                           ("gave back None instead of raising an error",)),
    "retry_wrong_model": (dict(extract_with_retries=swap(RETRIES, '{"model": model,', '{"model": MODEL,')),
                          ("Send the model you were given",)),
    "retry_hard_coded_basic": (dict(extract_with_retries=swap(RETRIES, '{"model": model,',
                                                              '{"model": BASIC_MODEL,')),
                               ("model='course-model') sent \"model\": 'course-basic'",
                                "Send the model you were given")),
    "retry_err_after_the_loop": (dict(extract_with_retries=swap(
        RETRIES, 'f"no valid answer after {tries} tries"', 'f"no valid answer after {tries} tries: {err}"')),
                                 ("UnboundLocalError", "use err only inside the except block")),
    "retry_catches_builtins_exception": (dict(extract_with_retries=swap(swap(
        RETRIES, "        except ValidationError as err:", "        except builtins.Exception as err:"),
        "    messages = [\n", "    import builtins\n\n    messages = [\n")),
                                         ("Your extract_with_retries catches too much",)),
    "retry_catches_everything": (dict(extract_with_retries=swap(RETRIES, '''        content = content_of(reply)
        try:
            return EmailFields.model_validate_json(content)
        except ValidationError as err:''', '''        try:
            content = content_of(reply)
            return EmailFields.model_validate_json(content)
        except Exception as err:
            content = str(err)''')),
                                 ("isn't a JSON mistake, and asking again won't fix it",)),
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


OPTIONAL_MISTAKES = {
    "missing_only_none": (dict(missing_fields=swap(MISSING, " or fields.order_id not in email", "").replace(
        " or fields.sender_name not in email", "")), ("the model made it up",), 7),
    "missing_returns_tuple": (dict(missing_fields=swap(MISSING, "    return missing", "    return tuple(missing)")),
                              ("Give back a list",), 7),
    "messages_bearer_key": (dict(extract_via_messages=swap(MESSAGES, '{"x-api-key": api_key,',
                                                           '{"Authorization": f"Bearer {api_key}",')),
                            ("sent the key as Authorization: Bearer",), 8),
    "messages_openai_shape": (dict(extract_via_messages=swap(
        MESSAGES, '''        "output_config": {
            "format": {"type": "json_schema", "schema": EmailFields.model_json_schema()},
        },''', '''        "response_format": response_format_for(EmailFields),''')),
                              ("sent response_format, the OpenAI-style field",), 8),
    "messages_system_in_messages": (dict(extract_via_messages=swap(
        MESSAGES, '''        "system": FIELDS_PROMPT,
        "messages": [{"role": "user", "content": email}],''',
        '''        "messages": [{"role": "system", "content": FIELDS_PROMPT}, {"role": "user", "content": email}],''')),
                                    ("sent a system message inside \"messages\"",), 8),
    "messages_no_stop_reason_check": (dict(extract_via_messages=swap(MESSAGES, '''    if reply["stop_reason"] == "refusal":
        raise RefusalError("the model refused (stop_reason 'refusal')")
    if reply["stop_reason"] == "max_tokens":
        raise CutOffError("the reply was cut off by the token limit (stop_reason 'max_tokens')")
''', "")), ("Check reply[\"stop_reason\"] before you read the content",), 8),
    "messages_wrong_path": (dict(extract_via_messages=swap(MESSAGES, '"/v1/messages"', '"/messages"')),
                            ("Post to \"/v1/messages\"",), 8),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    replace, messages, task = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    ref.write(learner, **replace)
    ref.record_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert f"✗ Task {task} (optional)" in r.stdout, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the parts must pass too.
    dict(content_of='''

def content_of(reply):
    choice = reply["choices"][0]
    if choice["finish_reason"] == "length":
        raise CutOffError("cut off")
    if choice["message"].get("refusal") is not None:
        raise RefusalError(choice["message"]["refusal"])
    return choice["message"]["content"]
'''),
    dict(extract_with_retries='''

def extract_with_retries(client, email, model=BASIC_MODEL, tries=3):
    messages = [{"role": "system", "content": FIELDS_PROMPT}, {"role": "user", "content": email}]
    for _ in range(tries):
        content = content_of(post_chat(client, {"model": model, "messages": messages}))
        try:
            return EmailFields.model_validate_json(content)
        except ValidationError as err:
            problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in err.errors())
            messages += [{"role": "assistant", "content": content},
                         {"role": "user", "content": f"Fix these problems: {problems}"}]
    raise ExtractionError("gave up")
'''),
    dict(missing_fields='''

def missing_fields(fields, email):
    return [name for name in ("sender_name", "order_id")
            if getattr(fields, name) is None or getattr(fields, name) not in email]
'''),
])
def test_other_correct_solutions_pass(learner, code):
    start(learner, SLUG)
    ref.write(learner, **code)
    ref.record_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
