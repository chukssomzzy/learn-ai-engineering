"""llm-context: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant keeps every other part right (via llm_context.build), so the check for the
mistaken task is the one that fails and explains itself.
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
from solutions import llm_context as sol

from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "llm-context"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
FLAT = "\n".join(line.strip() for line in LESSON.splitlines())  # indented blocks, flattened
KEY = "course-test-key"
STAMP = "Sat 12 Dec 2026 14:03"  # the time in the lesson's printed examples


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def load(text, name="chat"):
    namespace = {"__name__": name, "__file__": str(MODULE / "starter" / f"{name}.py")}
    exec(compile(text, f"{name}.py", "exec"), namespace)  # noqa: S102 - our own reference code
    namespace["now"] = lambda: STAMP
    return namespace


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


def client_for(server):
    return httpx.Client(base_url=server.base_url, headers={"Authorization": f"Bearer {KEY}"})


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
    assert optional == ["test_task6_measure_what_it_saves.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name, stub in sol.STUBS.items():
        assert sol.STARTER.count(stub) == 1, name
    tree = ast.parse(sol.STARTER)
    assert [n.name for n in tree.body if isinstance(n, ast.FunctionDef)] == [
        "connect", "chat", "now", "new_session", "transcript", "facts_question", "count", "trim",
        "build_messages", "send", "summarise", "remember", "load_memory", "cached_tokens",
        "saving", "show_reply", "save_facts", "demo", "interactive", "main"]
    assert "class Facts" not in sol.STARTER


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:  # .pyc files aren't text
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


def test_check_answers_match_the_script(checks):
    """The replies the checks expect are the fake model's."""
    script = load_script(SCRIPT)
    texts = {rule["name"]: rule["reply"].get("text") for rule in script["rules"]}
    assert checks.HELLO_ANSWER == texts["hello-ada"]
    assert checks.APP_ANSWER == texts["running-app"]
    assert checks.CRASH_ANSWER == texts["type-error"]
    assert checks.KNOWS_NAME == texts["knows-name"]
    assert checks.FORGOT_NAME == texts["forgot-name"]
    assert checks.REMEMBERS == texts["remembers-ada"]
    assert checks.SUMMARY_ADA == texts["summary-ada"]
    assert checks.SUMMARY_AGAIN == texts["summary-again"]
    facts = next(r for r in script["rules"] if r["name"] == "facts-ada")["reply"]["json"]["facts"]
    assert checks.ADA_FACTS == facts
    g = load(sol.SOLUTION)
    assert checks.SUMMARISER in g["SUMMARY_PROMPT"] and checks.NOTE_TAKER in g["FACTS_PROMPT"]
    assert g["SYSTEM"].startswith(checks.SYSTEM_START)
    assert [m["content"] for m in checks.CONVERSATION] == [m["content"] for m in g["EXAMPLE"]]
    # No trigger of the summary or facts rules can turn up in a chat request's system message.
    for text in (*filter(None, texts.values()), *facts, g["SYSTEM"]):
        assert checks.SUMMARISER not in text and checks.NOTE_TAKER not in text


def test_script_loads_and_every_rule_is_reached(tmp_path):
    """Every recorded reply is used by the demo, the lesson's examples or the checks."""
    script = load_script(SCRIPT)
    used = set()
    for parts, budget, extra in ((sol.PARTS, 280, []), (sol.TASK1, 200, []),
                                 (sol.PARTS, 200, ["What should I study next, then?",
                                                   "Can you give me another exercise?"])):
        g = load(sol.build(**parts))
        with fake_llm(SCRIPT) as server, client_for(server) as client:
            session = g["new_session"]()
            for text in g["DEMO_FIRST"] + extra:
                g["send"](client, "course-model", session, text, budget)
            used |= {r["rule"] for r in server.model_requests}
    g = load(sol.SOLUTION)
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        for memory in ([], ["Ada likes tea."]):
            session = g["new_session"](memory)
            for text in g["DEMO_SECOND"]:
                g["send"](client, "course-model", session, text)
            g["remember"](client, "course-model", session, tmp_path / "memory.json")
        session = g["new_session"]()
        g["send"](client, "course-model", session, "Hello!")
        g["summarise"](client, "course-model", "", [{"role": "user", "content": "Hello!"}])
        client.post("/chat/completions", json={"model": "course-model", "messages": [
            {"role": "system", "content": g["FACTS_PROMPT"]}, {"role": "user", "content": "Ada"}]})
        used |= {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in script["rules"]} | {"default"}
    assert names - used == set(), names - used


# ---------------------------------------------------------------------------------------------
# The lesson's examples are what the reference and the fake model really give


def test_lesson_examples_without_a_model():
    from course.tokenizer import count_tokens
    g = load(sol.SOLUTION)
    assert f'>>> count_tokens("What is a dictionary?")\n{count_tokens("What is a dictionary?")}\n' in LESSON
    assert LESSON.count(f">>> count(EXAMPLE)\n{g['count'](g['EXAMPLE'])}\n") == 2
    kept, dropped = g["trim"](g["EXAMPLE"], 40)
    assert f">>> [message[\"role\"] for message in kept]\n{[m['role'] for m in kept]!r}\n" in LESSON
    assert f">>> count(kept)\n{g['count'](kept)}\n" in LESSON
    assert f">>> [message[\"content\"] for message in dropped]\n{[m['content'] for m in dropped]!r}\n" in LESSON
    assert f">>> print(transcript(EXAMPLE[1:3]))\n{g['transcript'](g['EXAMPLE'][1:3])}\n" in LESSON
    facts = g["Facts"].model_validate_json('{"facts": ["The user\'s name is Ada."]}').facts
    assert f"...facts\n{facts!r}\n".replace("...", "").replace("facts\n", "") in LESSON
    usages = [{"prompt_tokens": 1500, "prompt_tokens_details": {"cached_tokens": 0}},
              {"prompt_tokens": 1700, "prompt_tokens_details": {"cached_tokens": 1408}},
              {"prompt_tokens": 1900, "prompt_tokens_details": {"cached_tokens": 1664}},
              {"prompt_tokens": 400}]
    shown = round(g["saving"](usages, 0.40, 0.04), 8)
    assert f">>> round(saving(usages, 0.40, 0.04), 8)\n{shown!r}\n" in LESSON
    assert f">>> 3072 * (0.40 - 0.04) / 1_000_000\n{3072 * (0.40 - 0.04) / 1_000_000!r}\n" in LESSON
    assert sol.FACTS.strip() in LESSON
    for line in sol.SUMMARISE.splitlines()[1:4]:
        assert line.strip() in LESSON, line
    assert LESSON.count(sol.TRIM.splitlines()[1].strip()) >= 1
    for line in sol.TRIM.splitlines()[1:]:
        assert line.strip().split("  #")[0] in LESSON, line


def lesson_session(parts, budget, texts):
    """What the lesson's prompt session shows for the first three texts, then the fourth."""
    g = load(sol.build(**parts))
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        session = g["new_session"]()
        printed = [g["send"](client, "course-model", session, t, budget) for t in texts[:3]]
        last = g["send"](client, "course-model", session, texts[3], budget)
        session["rules"] = [r["rule"] for r in server.model_requests]
    return g, session, printed, last


def test_lesson_task_examples_on_the_fake(tmp_path):
    g = load(sol.SOLUTION)
    texts = g["DEMO_FIRST"]
    for parts in (sol.TASK1, sol.TASK2):
        g, session, printed, last = lesson_session(parts, 200, texts)
        block = ("...     print(send(client, model, session, text, budget=200))\n...\n"
                 + "\n".join(printed)
                 + f"\n>>> send(client, model, session, DEMO_FIRST[3], budget=200)\n{last!r}\n")
        assert "\n".join(line.strip() for line in block.splitlines()) in FLAT, block
        if parts is sol.TASK1:
            roles = [m["role"] for m in session["history"]]
            assert f">>> [message[\"role\"] for message in session[\"history\"]]\n{roles!r}\n" in FLAT
        else:
            assert f'>>> session["summary"]\n{session["summary"]!r}\n' in FLAT
            # The lesson says: one request per message, plus one summary-ada-code before the fourth answer.
            rules = session["rules"]
            assert len(rules) == 5 and rules[3] == "summary-ada-code", rules
            assert "plus one `summary-ada-code` before the fourth answer" in FLAT.replace("\n", " ")
    # Task 3: remember the Task 2 session, then a new session with its memory.
    g = load(sol.build(**sol.TASK3))
    with fake_llm(SCRIPT) as server, client_for(server) as client:
        session = g["new_session"]()
        for t in texts:
            g["send"](client, "course-model", session, t, 200)
        facts = g["remember"](client, "course-model", session, tmp_path / "memory.json")
        session = g["new_session"](g["load_memory"](tmp_path / "memory.json"))
        answer = g["send"](client, "course-model", session, g["DEMO_SECOND"][0])
    assert f'>>> remember(client, model, session, "work/llm-context/memory.json")\n{facts!r}\n' in LESSON
    assert f'"Hello again! What do you remember about me?")\n{answer!r}\n' in LESSON


def test_lesson_demo_output(tmp_path):
    g = load(sol.SOLUTION)
    g["DEMO_MEMORY_FILE"] = tmp_path / "demo_memory.json"
    import contextlib
    import io
    out = io.StringIO()
    with fake_llm(SCRIPT) as server, client_for(server) as client, contextlib.redirect_stdout(out):
        g["demo"](client, "course-model")
    assert f"$ uv run python work/llm-context/chat.py --demo\n{out.getvalue()}```" in LESSON
    head = out.getvalue().splitlines()
    for line in (head[0], head[1], head[2], head[-6], head[-5], head[-4]):
        assert line in LESSON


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


def test_root_gitignore_covers_both_env_files(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner,
                           capture_output=True, text=True)
        assert r.returncode == 0, path
        shown = "\n".join("   " + line for line in r.stdout.strip().splitlines())
        assert f"\n{r.stdout.strip()}\n" in LESSON or f"\n{shown}\n" in LESSON, r.stdout
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "count(<8 messages>) uses count(), which isn't written yet" in r.stdout, r.stdout
    assert "Task 1: Keep a conversation inside a token budget" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 5: Run it on a real model" in r.stdout
    assert "Task 6 (optional): Measure what it saves" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "saving()" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds the chat up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    titles = ["Keep a conversation inside a token budget", "Summarise old turns",
              "Remember facts across sessions", "Use prompt caching", "Run it on a real model"]
    for n in range(1, 5):
        sol.write_only(learner, **getattr(sol, f"TASK{n}"))
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {titles[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {titles[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/llm-context/live_run.json yet" in r.stdout, r.stdout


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


def test_memory_files_stay_out_of_git(learner):
    """The starter's own .gitignore keeps Sam's memory (personal data) out of Git."""
    start(learner, SLUG)
    folder = learner / "work" / SLUG
    (folder / "memory.json").write_text("[]")
    (folder / "demo_memory.json").write_text("[]")
    git(learner, "add", "-A")
    tracked = git(learner, "ls-files")
    assert f"work/{SLUG}/.gitignore" in tracked
    assert "memory.json" not in tracked


C, T = sol.COUNT, sol.TRIM
S1, S2, S = sol.SEND_TASK1, sol.SEND_TASK2, sol.SEND
B2, B3, B = sol.BUILD_TASK2, sol.BUILD_TASK3, sol.BUILD
SUM, F, REM, LOAD, CACHED = sol.SUMMARISE, sol.FACTS, sol.REMEMBER, sol.LOAD_MEMORY, sol.CACHED

MUTATING_TRIM = '''def trim(messages, budget):
    dropped = []
    while len(messages) > 2 and count(messages) > budget:
        dropped += messages[1:3]
        del messages[1:3]
    return messages, dropped


'''

# Each entry: (the file's parts, message(s) that must be shown).
MISTAKES = {
    # Task 1
    "count_characters": (dict(sol.TASK1, count=swap(C, 'count_tokens(message["content"])', 'len(message["content"])')),
                         ("that's characters, not tokens",)),
    "count_messages": (dict(sol.TASK1, count=swap(C, 'sum(count_tokens(message["content"]) for message in messages)', "len(messages)")),
                       ("the number of messages",)),
    "trim_drops_the_system_prompt": (dict(sol.TASK1, trim=swap(T, "system, rest = messages[:1], messages[1:]", "system, rest = [], messages")),
                                     ("always keep it, first",)),
    "trim_one_message_at_a_time": (dict(sol.TASK1, trim=swap(swap(T, "dropped += rest[:2]", "dropped += rest[:1]"), "rest = rest[2:]", "rest = rest[1:]")),
                                   ("Drop whole turns",)),
    "trim_gives_one_list": (dict(sol.TASK1, trim=swap(T, "return system + rest, dropped", "return system + rest")),
                            ("gave back one list",)),
    "trim_changes_its_input": (dict(sol.TASK1, trim=MUTATING_TRIM), ("messages itself had changed",)),
    "trim_exact_fit_drops": (dict(sol.TASK1, trim=swap(T, "count(system + rest) > budget", "count(system + rest) >= budget")),
                             ("exactly the budget fits",)),
    "send_without_history": (dict(sol.TASK1, send=swap(S1, "    messages = build_messages(session)\n",
                                                       '    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]\n')),
                             ("The model remembers nothing between requests",)),
    "send_forgets_the_answer": (dict(sol.TASK1, send=swap(S1, '    session["history"].append({"role": "assistant", "content": answer})\n', "")),
                                ("The model remembers nothing between requests",)),
    "send_keeps_untrimmed_history": (dict(sol.TASK1, send=swap(S1, '        session["history"] = messages[1:]\n', "")),
                                     ("session[\"history\"] = kept[1:]",)),
    "send_returns_the_reply": (dict(sol.TASK1, send=swap(S1, "    return answer\n", "    return response\n")),
                               ("gave back the whole reply",)),
    "send_ignores_the_budget": (dict(sol.TASK1, send=swap(S1, "    if count(messages) > budget:\n", "    if False:\n")),
                                ("more than the budget of 200",)),
    # Task 2
    "summarise_every_turn": (dict(sol.TASK2, send=swap(S2, "    if count(messages) > budget:\n", "    if True:\n")),
                             ("Summarise only when count(messages) > budget",)),
    "compact_to_the_full_budget": (dict(sol.TASK2, send=swap(S2, "trim(messages, budget // 2)", "trim(messages, budget)")),
                                   ("Trim to HALF the budget",)),
    "summary_not_in_build_messages": (dict(sol.TASK2, build=sol.BUILD_TASK1),
                                      ("add it after SYSTEM, under its heading",)),
    "summary_as_a_message": (dict(sol.TASK2, build='''def build_messages(session):
    extra = [{"role": "assistant", "content": session["summary"]}] if session["summary"] else []
    return [{"role": "system", "content": SYSTEM}] + extra + session["history"]


'''), ("the summary went into the conversation as a message",)),
    "summarise_with_sams_prompt": (dict(sol.TASK2, summarise=swap(SUM, '"content": SUMMARY_PROMPT', '"content": SYSTEM')),
                                   ("Start with the summariser's instructions",)),
    "summarise_forgets_the_old_summary": (dict(sol.TASK2, summarise=swap(SUM, "    if summary:\n        text = f\"Summary so far: {summary}\\n\\n{text}\"\n", "")),
                                          ("doesn't hold the summary so far",)),
    "summary_not_kept": (dict(sol.TASK2, send=swap(S2, 'session["summary"] = summarise(', 'summarise(')),
                         ("without the summary the model wrote",)),
    # Task 3
    "no_response_format": (dict(sol.TASK3, remember=swap(REM, "chat(client, model, messages, FACTS_FORMAT)", "chat(client, model, messages)")),
                           ("sent no response_format",)),
    "not_strict": (dict(sol.TASK3, facts=swap(F, '"strict": True, ', "")), ('no "strict": True',)),
    "no_forbid": (dict(sol.TASK3, facts=swap(F, '    model_config = ConfigDict(extra="forbid")\n', "")),
                  ('ConfigDict(extra="forbid")',)),
    "saves_the_object": (dict(sol.TASK3, remember=swap(REM, "json.dumps(facts, indent=2)", 'json.dumps({"facts": facts})')),
                         ('holds {"facts": [...]}',)),
    "saves_to_memory_file": (dict(sol.TASK3, remember=swap(REM, "Path(path).write_text", "MEMORY_FILE.write_text")),
                             ("didn't write the facts to the file at path",)),
    "returns_the_model": (dict(sol.TASK3, remember=swap(REM, "    return facts\n", "    return Facts(facts=facts)\n")),
                          ("gave back a Facts object",)),
    "load_memory_without_a_file": (dict(sol.TASK3, load_memory=swap(LOAD, "    if not Path(path).exists():\n        return []\n", "")),
                                   ("With no memory file yet",)),
    "memory_not_in_build_messages": (dict(sol.TASK3, build=B2), ("add them under MEMORY_HEADING",)),
    # Task 4
    "summary_before_memory": (dict(sol.TASK4, build=B3), ("Put the memory first",)),
    "time_in_the_system_prompt": (dict(sol.TASK4, build=swap(B, "    system = SYSTEM\n", '    system = f"{SYSTEM} It is now {now()}."\n'),
                                       send=swap(S, 'f"[{now()}] {text}"', "text")),
                                  ("the system message holds the time",)),
    "no_time": (dict(sol.TASK4, send=swap(S, 'f"[{now()}] {text}"', "text")), ("doesn't hold the time",)),
    "cached_zero_when_unreported": (dict(sol.TASK4, cached=swap(CACHED, 'details.get("cached_tokens")', 'details.get("cached_tokens", 0)')),
                                    ("isn't saying 0",)),
    "usage_not_kept": (dict(sol.TASK4, send=swap(S, '    session["usage"].append(response.get("usage") or {})\n', "")),
                       ("Keep each reply's usage",)),
    # The time put only on the request, not in the history: the Task 1 and Task 2 checks would
    # otherwise blame trimming or the summary.
    "time_only_in_the_request": (dict(sol.TASK4, send=swap(swap(S, 'f"[{now()}] {text}"', "text"),
                                                           "    response = chat(client, model, messages)\n",
                                                           '    messages = messages[:-1] + [{"role": "user", "content": f"[{now()}] {text}"}]\n'
                                                           "    response = chat(client, model, messages)\n")),
                                 ("Fix the time stamp in the user message first",)),
    "time_stamped_again_each_request": (dict(sol.TASK4, send=swap(swap(S, 'f"[{now()}] {text}"', "text"),
                                                                  "    response = chat(client, model, messages)\n",
                                                                  '    messages = [{"role": "user", "content": f"[{now()}] {m[\'content\']}"} if m["role"] == "user" else m for m in messages]\n'
                                                                  "    response = chat(client, model, messages)\n")),
                                        ("Fix the time stamp in the user message first",)),
    # Stamps stored right, but the constant BUDGET used: the stamps aren't to blame.
    "stamped_but_uses_the_constant": (dict(sol.TASK4, send=swap(S, "count(messages) > budget", "count(messages) > BUDGET")),
                                      ("When count(messages) > budget, trim",)),
    "time_stamped_before_counting": (dict(sol.TASK4, send=swap(swap(S, 'f"[{now()}] {text}"', "text"),
                                                               "    messages = build_messages(session)\n    if count",
                                                               "    messages = build_messages(session)\n"
                                                               '    messages = messages[:-1] + [{"role": "user", "content": f"[{now()}] {text}"}]\n'
                                                               "    if count")),
                                     ("Fix the time stamp in the user message first",)),
}

# Optional Task 6: explained, but the module still passes.
OPTIONAL_MISTAKES = {
    "no_million": (dict(sol.PARTS, saving=swap(sol.SAVING, " / 1_000_000", "")), ("per MILLION tokens",)),
    "full_price": (dict(sol.PARTS, saving=swap(sol.SAVING, "(price - cached_price)", "price")),
                   ("Cached tokens aren't free",)),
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
    assert "✗ Task 6 (optional)" in r.stdout, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


OTHER_TRIM = '''def trim(messages, budget):
    kept = list(messages)
    dropped = []
    while count(kept) > budget and len(kept) > 2:
        dropped.extend(kept[1:3])
        del kept[1:3]
    return kept, dropped


'''

OTHER_BUILD = '''def build_messages(session):
    parts = [SYSTEM]
    if session["memory"]:
        parts.append(MEMORY_HEADING + "\\n" + "\\n".join("- " + fact for fact in session["memory"]))
    if session["summary"]:
        parts.append(SUMMARY_HEADING + " " + session["summary"])
    return [{"role": "system", "content": "\\n\\n".join(parts)}, *session["history"]]


'''

# send() as the lesson wrote it before `if dropped:` guarded the summary call.
OLD_SEND = swap(S, "        if dropped:\n            session[\"summary\"]", "        session[\"summary\"]")

OTHER_REMEMBER = '''def remember(client, model, session, path=MEMORY_FILE):
    reply = chat(client, model, [{"role": "system", "content": FACTS_PROMPT},
                                 {"role": "user", "content": facts_question(session)}],
                 response_format={"type": "json_schema", "json_schema": {
                     "name": "facts", "strict": True, "schema": Facts.model_json_schema()}})
    data = json.loads(reply["choices"][0]["message"]["content"])
    facts = Facts(**data).facts
    with open(path, "w") as f:
        json.dump(facts, f)
    return facts


'''


@pytest.mark.parametrize("parts", [
    dict(send=OLD_SEND),
    dict(trim=OTHER_TRIM),
    dict(build=OTHER_BUILD),
    dict(remember=OTHER_REMEMBER),
])
def test_other_correct_solutions_pass(learner, parts):
    start(learner, SLUG)
    sol.write(learner, **parts)
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


# Task 5: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-context/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call("Hi", 2, model="course-model")] * 8, {},
                   "from a run on the course's fake model"),
    "rate_limited": ([call("Hi", 2)] * 3 + [call("quota exceeded", 4, status=429)] * 5, {},
                     "429 is a free-tier rate limit"),
    "one_message_at_a_time": ([call("Hi", 2)] * 8, {}, "the model never saw an earlier turn"),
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
    assert "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_live_run_with_every_turn_summarised_passes(learner):
    """Long real answers can send every turn over the budget: the summaries show the history was sent."""
    start(learner, SLUG)
    sol.write(learner)
    turns = [call("A long answer.", 2)] * 6
    summaries = [call("Ada is learning Python.", 2)] * 4
    sol.write_live_run(learner, turns[:1] + summaries[:3] + turns[1:4] + [call('{"facts": []}', 2)]
                       + turns[4:5] + summaries[3:] + turns[5:])
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


def test_live_run_without_cached_tokens_passes(learner):
    """Caching depends on the provider: a run that reports none (Ollama) still passes."""
    start(learner, SLUG)
    sol.write(learner)
    sol.write_live_run(learner, [call("Hi", n, model="llama3.2:3b", cached=None)
                                 for n in (2, 4, 2, 2, 4, 2, 2, 4)],
                       upstream_host="localhost:11434")
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/chat.py", "--demo"]
    assert entry["requires"] == ["llm-tool-calling"]
    assert f"uv run course live {SLUG}" in LESSON
    assert "uv run python work/llm-context/chat.py --demo" in LESSON


# ---------------------------------------------------------------------------------------------
# The program itself


def test_demo_runs_on_the_fake_and_makes_about_8_calls(tmp_path):
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "chat.py").write_text(sol.SOLUTION)
    with fake_llm(SCRIPT) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model"}
        r = subprocess.run([sys.executable, str(folder / "chat.py"), "--demo"], env=env,
                           capture_output=True, text=True, timeout=60)
        rules = [q["rule"] for q in server.model_requests]
    assert r.returncode == 0, r.stderr
    assert len(rules) == 8, rules
    assert rules.count("summary-ada-code") == 1 and "facts-ada" in rules
    assert "remembers-ada" in rules and "knows-name" in rules
    assert not (folder / "memory.json").exists()  # the demo has its own memory file
    assert json.loads((folder / "demo_memory.json").read_text())[0] == "The user's name is Ada."


def test_demo_survives_a_refused_schema_and_empty_content(tmp_path):
    """On a real model, a 400 for the schema and a None content mustn't stop the demo."""
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "chat.py").write_text(sol.SOLUTION)
    script = {"rules": [
        {"name": "schema", "when": {"has_response_format": True},
         "reply": {"error": {"status": 400, "message": "response_format isn't supported"}}},
        {"name": "empty", "when": {"last_user": "TypeError"}, "reply": {"tool_calls": [
            {"name": "nothing", "arguments": {}}]}},
    ], "default": {"text": "A real model's long answer. " * 8}}
    with fake_llm(script) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "m"}
        r = subprocess.run([sys.executable, str(folder / "chat.py"), "--demo"], env=env,
                           capture_output=True, text=True, timeout=60)
        n = len(server.model_requests)
    assert r.returncode == 0, r.stderr
    assert "Couldn't save the facts: the model API answered 400" in r.stdout, r.stdout
    assert "--- Session 2: Sam remembers 0 fact(s)" in r.stdout
    assert 8 <= n <= 12, n


def test_chat_retries_a_429_with_retry_after():
    g = load(sol.SOLUTION)
    script = {"rules": [{"name": "busy", "replies": [
        {"error": {"status": 429, "message": "Slow down.", "retry_after": 0}},
        {"text": "Done."}]}]}
    with fake_llm(script) as server, client_for(server) as client:
        reply = g["chat"](client, "m", [{"role": "user", "content": "Hi"}])
        assert [q["status"] for q in server.model_requests] == [429, 200]
    assert reply["choices"][0]["message"]["content"] == "Done."


def test_interactive_chat_saves_memory(tmp_path):
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "chat.py").write_text(sol.SOLUTION)
    with fake_llm(SCRIPT) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model"}
        r = subprocess.run([sys.executable, str(folder / "chat.py")], env=env, text=True,
                           input="Hi! I'm Ada. I'm learning Python.\nbye\n", capture_output=True,
                           timeout=60)
    assert r.returncode == 0, r.stderr
    assert "Sam> Nice to meet you, Ada!" in r.stdout
    assert json.loads((folder / "memory.json").read_text())[0] == "The user's name is Ada."


def test_connect_reads_the_module_env_then_the_root_one(tmp_path):
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "chat.py").write_text(sol.SOLUTION)
    (tmp_path / ".env").write_text("LLM_BASE_URL=https://real.example/v1\nLLM_API_KEY=real\nLLM_MODEL=real-model\n")
    show = "import chat; c, m = chat.connect(); print(c.base_url, c.headers['authorization'], m)"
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
    (tmp_path / ".env").unlink()
    (folder / ".env").unlink()
    r = subprocess.run([sys.executable, str(folder / "chat.py"), "--demo"], env=env,
                       capture_output=True, text=True)
    assert r.returncode == 1 and "Copy .env.example to .env" in r.stderr
