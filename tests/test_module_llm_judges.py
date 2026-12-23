"""llm-judges: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant keeps every other part right (via llm_judges.write), so the check for the
mistaken task is the one that fails and explains itself. Nothing in this module embeds, so a
`course check` takes seconds: every task's checks talk to a fake model on a free port.
"""

import ast
import importlib.util
import json
import os
import re
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_evals
from solutions import llm_judges as sol

from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "llm-judges"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
TITLES = ["Write a judge prompt", "Check it against 30 human labels", "A/B test two prompts",
          "Fail CI on a regression", "Run it on a real model"]


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def answers():
    return [json.loads(line) for line in (MODULE / "starter/answers.jsonl").read_text().splitlines()]


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


@pytest.fixture(scope="module")
def starter_bot():
    """The starter's bot.py, reading the corpus from data/ (in work/llm-judges/, that's its path)."""
    spec = importlib.util.spec_from_file_location("llm_judges_bot", MODULE / "starter/bot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.load_lessons.__defaults__ = (ROOT / "data/course-lessons.jsonl",)
    return module


@pytest.fixture(scope="module")
def reference(starter_bot):
    """The reference judges.py's names, with the starter's bot as its `bot`."""
    saved = sys.modules.get("bot")
    sys.modules["bot"] = starter_bot
    try:
        g = {"__name__": "judges", "__file__": str(MODULE / "starter/judges.py")}
        exec(compile(sol.SOLUTION, "judges.py", "exec"), g)  # noqa: S102 - our own reference
    finally:
        if saved is None:
            sys.modules.pop("bot", None)
        else:
            sys.modules["bot"] = saved
    return g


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
    assert optional == ["test_task6_turn_logged_bad_answers_into_new_test_cases.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starters_have_every_stub():
    for name in sol.CODE:
        assert sol.JUDGES_STARTER.count(sol.JUDGES_STUBS[name]) == 1, name
    for name in sol.GATE_CODE:
        assert sol.GATE_STARTER.count(sol.GATE_STUBS[name]) == 1, name
    assert sol.JUDGES_STARTER.count(sol.RUBRIC_STUB) == 1
    defs = [n.name for n in ast.parse(sol.JUDGES_STARTER).body if isinstance(n, ast.FunctionDef)]
    assert defs == ["load_answers", "chunks_of", *sol.CODE, "standard_error", "flips",
                    "report_judge", "report_ab", "report_new_cases", "main"]
    defs = [n.name for n in ast.parse(sol.GATE_STARTER).body if isinstance(n, ast.FunctionDef)]
    assert defs == [*sol.GATE_CODE, "main"]
    assert "THRESHOLD = 0.05" in sol.GATE_STARTER and "LIVE_SAMPLE = 10" in sol.JUDGES_STARTER


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in [*MODULE.rglob("*"), ROOT / "tests/solutions/llm_judges.py"]:
        if f.is_file() and "__pycache__" not in f.parts:  # .pyc files aren't text
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    assert "LLM_API_KEY=course-test-key" in (MODULE / "starter/.env.example").read_text()
    assert "secrets." not in sol.WORKFLOW_YAML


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
        for anchor in re.findall(r'"lesson\.md#([\w-]+)"', f.read_text()):
            assert anchor in known, (f.name, anchor)


def test_lesson_links_no_later_module():
    """Modules 35 to 39 aren't released yet: the lesson names them by title, never links them."""
    for slug in ("llm-retrieval-tuning", "llm-judges", "llm-agents", "llm-mcp", "llm-frameworks"):
        assert f"]({slug}" not in LESSON and f"/{slug}/lesson" not in LESSON, slug
    assert "module 3" not in LESSON.lower()


def test_lesson_rubric_is_the_reference_one():
    rubric = re.search(r'RUBRIC = """(.*?)"""', sol.RUBRIC, re.DOTALL).group(1)
    assert f"```\n{rubric}\n```" in LESSON
    assert f"```yaml\n{sol.WORKFLOW_YAML}```" in LESSON  # the workflow the checks pass

# ---------------------------------------------------------------------------------------------
# The data


def test_answers_are_labelled_and_grounded(starter_bot):
    entries = answers()
    every = starter_bot.chunks_by_id()
    assert [e["id"] for e in entries] == [f"a{n:02d}" for n in range(1, 31)]
    assert sum(e["human"] == "bad" for e in entries) == 10
    for e in entries:
        assert set(e) == {"id", "question", "chunks", "answer", "human", "reason"}, e["id"]
        assert e["human"] in ("good", "bad") and e["reason"].strip(), e["id"]
        assert len(e["chunks"]) == 5 and all(c in every for c in e["chunks"]), e["id"]
        cited = re.findall(r"[a-z][a-z0-9-]*#\d+", e["answer"])
        assert set(cited) <= set(e["chunks"]), (e["id"], cited)
        if e["human"] == "good" and e["answer"] != "I don't know.":
            assert cited, e["id"]  # a good answer cites (or rightly says it doesn't know)


def test_dev_set_is_the_one_from_evals_1(reference, starter_bot):
    """DEV: Evals 1's dev split (seed 42), its questions and labels, with chunk ids that exist."""
    every = starter_bot.chunks_by_id()
    cases = {case["id"]: case for case in llm_evals.cases()}
    dev = reference["DEV"]
    assert len(dev) == 15 and len({case["id"] for case in dev}) == 15
    for case in dev:
        assert case["question"] == cases[case["id"]]["question"], case["id"]
        assert case["lesson"] == cases[case["id"]]["lesson"], case["id"]
        assert len(case["chunks"]) == 5 and all(c in every for c in case["chunks"]), case["id"]
    assert sum(case["lesson"] is None for case in dev) == 2
    a27 = next(e for e in answers() if e["id"] == "a27")
    assert a27["question"] in {case["question"] for case in dev}  # Task 6 skips it


def test_script_loads_and_every_rule_is_reached(starter_bot, reference):
    """Every recorded reply is used, by the reference, an unknown question and an unknown answer."""
    script = load_script(SCRIPT)
    g = reference
    with fake_llm(SCRIPT, api_key=KEY) as server:
        os.environ.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model")
        saved = sys.modules.get("bot")
        sys.modules["bot"] = starter_bot
        try:
            entries = answers()
            g["judge_all"](entries)
            g["ab_test"](g["DEV"])
            g["new_cases"](entries, {case["question"] for case in g["DEV"]})
            starter_bot.answer("How do I bake bread?", [])
            assert g["judge"]("How do I bake bread?", [], "Flour and water.")["verdict"] is None
        finally:
            for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
                os.environ.pop(name, None)
            if saved is None:
                sys.modules.pop("bot", None)
            else:
                sys.modules["bot"] = saved
        used = {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in script["rules"]} | {"default"}
    assert names - used == set(), names - used
    assert len(script["rules"]) == 101


def test_reference_numbers(reference, starter_bot):
    """The numbers the lesson and the checks rely on, from the reference on the fake."""
    g = reference
    with fake_llm(SCRIPT, api_key=KEY) as server:
        os.environ.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model")
        saved = sys.modules.get("bot")
        sys.modules["bot"] = starter_bot
        try:
            entries = answers()
            results = g["judge_all"](entries)
            judged = {i: r["verdict"] for i, r in results.items()}
            human = {e["id"]: e["human"] for e in entries}
            table = g["confusion"](judged, human)
            good_a, good_b = g["ab_test"](g["DEV"])
        finally:
            for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
                os.environ.pop(name, None)
            if saved is None:
                sys.modules.pop("bot", None)
            else:
                sys.modules["bot"] = saved
    assert table == {"good": {"good": 19, "bad": 3}, "bad": {"good": 1, "bad": 7}}
    assert round(g["kappa"](table), 2) == 0.68
    assert g["disagreements"](judged, human) == ["a07", "a12", "a19", "a24"]
    first = {i: judged[i] for i in list(judged)[:10]}
    assert g["agreement"](g["confusion"](first, human)) == 0.9  # Task 5's "agrees 9 times"
    assert (sum(good_a.values()), sum(good_b.values())) == (12, 5)
    assert g["flips"](good_a, good_b) == (["q11"], ["q06", "q07", "q12", "q15", "q17", "q22", "q23", "q30"])
    assert g["sign_test"](1, 8) == 0.0390625
    assert 1 / 15 > 0.05  # "one question lost is more than the threshold"


def test_report_without_any_verdict_explains_instead_of_crashing(reference, capsys):
    """A judge whose replies can never be read: the report says so, no ZeroDivisionError."""
    g = reference
    saved = g["judge_all"]
    g["judge_all"] = lambda entries: {e["id"]: {"verdict": None, "reason": "couldn't read it"} for e in entries}
    try:
        g["report_judge"](answers()[:10])
    finally:
        g["judge_all"] = saved
    out = capsys.readouterr().out
    assert "No verdict could be read for any answer" in out and "couldn't read it" in out, out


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


def test_lesson_pure_examples(reference):
    g = reference
    table = {"good": {"good": 19, "bad": 3}, "bad": {"good": 1, "bad": 7}}
    lazy = {"good": {"good": 20, "bad": 10}, "bad": {"good": 0, "bad": 0}}
    shown = repr((round(g["agreement"](table), 2), round(g["kappa"](table), 2)))
    assert f"\n   {shown}\n" in LESSON  # in Task 2's numbered steps: indented by 3
    shown = repr((round(g["agreement"](lazy), 2), round(g["kappa"](lazy), 2)))
    assert f"\n   {shown}\n" in LESSON
    assert f">>> sign_test(1, 8)\n   {g['sign_test'](1, 8)!r}\n" in LESSON
    assert f"\n   {(g['sign_test'](6, 0), g['sign_test'](5, 1))!r}\n" in LESSON
    assert 2 * (9 + 1) / 2 ** 9 == 0.0390625 and "\n0.0390625\n" in LESSON
    assert 2 / 32 == 0.0625 and "2/32 = 0.0625" in LESSON
    import math
    expected = (22 * 20 + 8 * 10) / 900
    assert f"{expected:.3f}" == "0.578" and f"{(26 / 30 - expected) / (1 - expected):.2f}" == "0.68"
    assert "expected = 0.578" in LESSON and math.isclose(260 / 380, g["kappa"](table))


# The lesson's examples that run the bot and the judge: computed in one process in a learner's
# work folder, with the fake model, then looked for in the lesson.
EXAMPLES = r'''
import contextlib, io, json, sys
sys.path.insert(0, "work/llm-judges")
import bot, judges, gate
from judges import *

out = {}
def shown(fn, *args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = fn(*args)
    return buffer.getvalue(), code

entries = load_answers()
out["first_question"] = repr(entries[0]["question"])
out["a07"] = json.dumps(entries[6], ensure_ascii=False)
e = entries[0]
out["judge_a01"] = repr(judge(e["question"], chunks_of(e["chunks"]), e["answer"]))
e = entries[16]
out["judge_a17"] = repr(judge(e["question"], chunks_of(e["chunks"]), e["answer"]))
case = DEV[6]
chunks = chunks_of(case["chunks"])
reply = bot.answer(case["question"], chunks, system=PROMPT_B)
out["b_answer"] = repr(reply["answer"])
out["b_verdict"] = repr(judge(case["question"], chunks, reply["answer"]))
good_a, good_b = ab_test(DEV)
out["flips"] = repr(flips(good_a, good_b))
out["report"] = shown(judges.main, [])[0]
out["save"] = shown(gate.main, ["--save", "--baseline", "work/llm-judges/baseline.json"])
out["pass"] = shown(gate.main, ["--baseline", "work/llm-judges/baseline.json"])
with open("work/llm-judges/worse.json", "w") as f:
    json.dump({"good": 0.9, "cites": gate.scores(DEV)["cites"]}, f)
out["fail"] = shown(gate.main, ["--baseline", "work/llm-judges/worse.json"])
print(json.dumps(out))
'''


def test_lesson_examples_are_what_the_bot_and_reference_give(learner):
    start(learner, SLUG)
    sol.write(learner, **sol.ALL, **sol.GATE_CODE)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model", "PYTHONPATH": str(ROOT / "src")}
        r = subprocess.run([sys.executable, "-c", EXAMPLES], cwd=learner, env=env,
                           capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert f">>> entries[0][\"question\"]\n{out['first_question']}\n" in LESSON
    assert f"```\n{out['a07']}\n```" in LESSON
    assert f"\n   {out['judge_a01']}\n" in LESSON and f"\n   {out['judge_a17']}\n" in LESSON
    assert f">>> reply[\"answer\"]\n{out['b_answer']}\n" in LESSON
    assert f"\n{out['b_verdict']}\n" in LESSON
    assert f"\n   {out['flips']}\n" in LESSON
    report = out["report"]
    top = report.split("\nNew test cases")[0]
    assert f"$ uv run python work/llm-judges/judges.py\n{top}```" in LESSON, report
    indent = lambda text: "\n".join("   " + line if line else line for line in text.splitlines())  # noqa: E731
    save, code = out["save"]
    assert code == 0 and indent(save.replace("work/llm-judges/", "")) in LESSON, save
    passed, code = out["pass"]
    assert code == 0 and indent(passed + "0") in LESSON, passed
    failed, code = out["fail"]
    assert code == 1 and indent(failed + "1") in LESSON, failed
    assert "8 kept" in report and "log-a19" not in report and "log-a27" not in report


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
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in f"\n{tracked}"
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


def test_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "✗ Task 1: Write a judge prompt" in r.stdout, r.stdout
    assert "RUBRIC still holds the starter's placeholder" in r.stdout, r.stdout


def test_starting_without_the_required_module_only_warns(learner):
    """`requires` names Retrieval tuning, built alongside: starting still works, with a heads-up."""
    r = course(learner, "start", SLUG)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "isn't complete yet" in r.stdout and "Traceback" not in r.stderr
    assert (learner / "work" / SLUG / "judges.py").is_file()


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 5: Run it on a real model" in r.stdout
    assert "Task 6 (optional): Turn logged bad answers into new test cases" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "grounded() isn't written yet" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds the files up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    for n in range(1, 5):
        sol.write(learner, **sol.upto(n))
        if n == 4:
            sol.write_gate_files(learner)
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {TITLES[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {TITLES[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/llm-judges/live_run.json yet" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_1(learner):
    start(learner, SLUG)
    sol.write(learner, **sol.upto(1))
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


C, G = sol.CODE, sol.GATE_CODE
T1, T2, T3, T4 = sol.upto(1), sol.upto(2), sol.upto(3), sol.upto(4)

# Each entry: (the files' parts, message(s) that must show).
MISTAKES = {
    # Task 1
    "rubric_stub": ({n: c for n, c in T1.items() if n != "RUBRIC"}, ("still holds the starter's placeholder",)),
    "rubric_only_good": (dict(T1, RUBRIC='RUBRIC = """' + "An answer is good when it is right, cites an "
                                         "extract, and uses only the extracts it was given, or says I "
                                         "don't know when they don't answer the question at all, as the "
                                         "bot was told to do in its own prompt."
                                         + '"""\n'), ("never says \"bad\"",)),
    "rubric_too_short": (dict(T1, RUBRIC='RUBRIC = "Say good or bad."\n'), ("is only 4 words",)),
    "rubric_as_user": (dict(T1, judge_messages=swap(C["judge_messages"], '{"role": "system", "content": RUBRIC}',
                                                    '{"role": "user", "content": RUBRIC}')),
                       ("should be the rubric, as the system message",)),
    "no_chunk_ids": (dict(T1, judge_messages=swap(C["judge_messages"], '<chunk id="{chunk["id"]}">', "<chunk>")),
                     ("but not their ids",)),
    "no_answer": (dict(T1, judge_messages=swap(C["judge_messages"], "<answer>\\n{answer}\\n</answer>", "")),
                  ("doesn't contain the answer to grade",)),
    "parse_without_try": (dict(T1, parse_verdict=swap(C["parse_verdict"],
                                                     "    try:\n        reply = json.loads(text)\n    except ValueError:\n        return None\n",
                                                     "    reply = json.loads(text)\n")),
                          ("Catch the ValueError",)),
    "parse_trusts_shape": (dict(T1, parse_verdict="def parse_verdict(text):\n    try:\n        return json.loads(text)\n"
                                                  "    except ValueError:\n        return None\n"),
                           ("isn't a verdict you can count",)),
    "no_response_format": (dict(T1, judge=swap(C["judge"], "text = bot.chat(messages, response_format=VERDICT)\n    verdict",
                                               "text = bot.chat(messages)\n    verdict")),
                           ("didn't send VERDICT as the response_format",)),
    "no_retry": (dict(T1, judge=swap(C["judge"], "    if verdict is None:\n        messages = messages",
                                     "    if False:\n        messages = messages")),
                 ("send the messages again with the reply and RETRY added",)),
    "retry_without_reply": (dict(T1, judge=swap(C["judge"], '[{"role": "assistant", "content": text},\n'
                                                            '                               {"role": "user", "content": RETRY}]',
                                                '[{"role": "user", "content": RETRY}]')),
                            ("plus two more: the model's reply",)),
    "retries_forever": (dict(T1, judge="""def judge(question, chunks, answer):
    messages = judge_messages(question, chunks, answer)
    for _ in range(3):
        text = bot.chat(messages, response_format=VERDICT)
        verdict = parse_verdict(text)
        if verdict is not None:
            return verdict
        messages = messages + [{"role": "assistant", "content": text}, {"role": "user", "content": RETRY}]
    return {"verdict": None, "reason": "unreadable"}
"""), ("It should ask twice",)),
    "gives_back_none": (dict(T1, judge=swap(C["judge"], '        return {"verdict": None, "reason": f"couldn\'t read the judge\'s reply: {text[:100]}"}',
                                            "        return None")),
                        ("Give back {\"verdict\": None, \"reason\": ...}",)),
    # Task 2
    "judge_all_without_chunks": (dict(T2, judge_all=swap(C["judge_all"], 'chunks_of(entry["chunks"])', "[]")),
                                 ("with the entry's own question, chunks",)),
    "human_first": (dict(T2, confusion=swap(C["confusion"], "table[verdict][human[entry_id]]",
                                            "table[human[entry_id]][verdict]")), ("put the human label first",)),
    "agreement_count": (dict(T2, agreement=swap(C["agreement"], ") / total", ")")), ("that's how many agree",)),
    "agreement_over_30": (dict(T2, agreement=swap(C["agreement"], ") / total", ") / 30")),
                          ("not by 30",)),
    "kappa_over_30": (dict(T2, kappa=swap(C["kappa"], 'total = sum(table["good"].values()) + sum(table["bad"].values())\n    observed',
                                          "total = 30\n    observed")), ("never a fixed 30",)),
    "kappa_no_divide": (dict(T2, kappa=swap(C["kappa"], "(observed - expected) / (1 - expected)",
                                            "observed - expected")), ("that's observed - expected",)),
    "kappa_good_only": (dict(T2, kappa=swap(C["kappa"], " + (1 - judge_good) * (1 - human_good)", "")),
                        ("left out the chance that both say \"bad\"",)),
    "disagreements_unsorted": (dict(T2, disagreements=swap(C["disagreements"], "return sorted(", "return list(")),
                               ("not sorted",)),
    # Task 3
    "ab_same_prompt": (dict(T3, ab_test=swap(C["ab_test"], "system=PROMPT_B", "system=bot.SYSTEM")),
                       ("with PROMPT_B",)),
    "ab_swapped": (dict(T3, ab_test=swap(C["ab_test"], "return good_a, good_b", "return good_b, good_a")),
                   ("gave back B's results first",)),
    "sign_one_sided": (dict(T3, sign_test=swap(C["sign_test"], "p = 2 * sum(", "p = sum(")), ("6 heads in a row",)),
    "sign_exact_only": (dict(T3, sign_test=swap(C["sign_test"], "sum(math.comb(n, i) for i in range(k, n + 1))",
                                                "math.comb(n, k)")), ("only the splits of exactly 8 to 1",)),
    "sign_uncapped": (dict(T3, sign_test=swap(C["sign_test"], "return min(1.0, p)", "return p")),
                      ("give back min(1.0, p)",)),
    # Task 4 (the gate files are written and committed as Task 4 asks, unless said otherwise)
    "regressions_upside_down": (dict(T4, regressions=swap(G["regressions"], "before[name] - now.get(name, 0)",
                                                          "now.get(name, 0) - before[name]")),
                                ("when both scores went up",)),
    "regressions_at_threshold": (dict(T4, regressions=swap(G["regressions"], "> threshold", ">= threshold")),
                                 ("use >, not >=",)),
    "regressions_constant": (dict(T4, regressions=swap(G["regressions"], "> threshold", "> THRESHOLD")),
                             ("use the parameter threshold",)),
    "cites_over_all": (dict(T4, scores=swap(G["scores"], "cited / with_lesson", "cited / len(cases)")),
                       ("you divided by every question",)),
    "scores_asks_twice": (dict(T4, scores=swap(G["scores"], "reply = bot.answer(case[\"question\"], chunks)",
                                               "bot.answer(case[\"question\"], chunks)\n        "
                                               "reply = bot.answer(case[\"question\"], chunks)")),
                          ("It should send 2 per question",)),
}

WORKFLOW = sol.WORKFLOW_YAML
START = "        run: uv run --no-sync course fake-llm llm-judges --background\n"
GATE_STEP = "        run: uv run --no-sync python work/llm-judges/gate.py\n"
# Each entry: (workflow text, or None for none; the baseline; commit?; message that must show).
GATE_MISTAKES = {
    "no_baseline_or_workflow": (None, None, False, "There's no work/llm-judges/baseline.json yet"),
    "not_committed": (WORKFLOW, None, False, "isn't committed yet"),
    "baseline_from_elsewhere": (WORKFLOW, {"good": 0.5, "cites": 11 / 13}, True, "says good is 0.50"),
    "no_background": (swap(WORKFLOW, " --background", ""), None, True, "without --background"),
    "saves_in_ci": (swap(WORKFLOW, "llm-judges/gate.py\n", "llm-judges/gate.py --save\n"), None, True,
                    "runs gate.py --save"),
    "ignores_failure": (swap(WORKFLOW, "llm-judges/gate.py\n", "llm-judges/gate.py || true\n"), None, True,
                        "ignores its failure"),
    "or_exit_zero": (swap(WORKFLOW, "llm-judges/gate.py\n", "llm-judges/gate.py || exit 0\n"), None, True,
                     "ignores its failure"),
    "piped": (swap(WORKFLOW, "llm-judges/gate.py\n", "llm-judges/gate.py | tee gate.log\n"), None, True,
              "goes through a pipe"),
    "exit_zero": (swap(WORKFLOW, "llm-judges/gate.py\n", "llm-judges/gate.py; exit 0\n"), None, True,
                  "runs `exit 0`"),
    "step_continue_on_error": (swap(WORKFLOW, GATE_STEP, GATE_STEP + "        continue-on-error: true\n"), None,
                               True, "step has `continue-on-error`"),
    "job_continue_on_error": (swap(WORKFLOW, "    timeout-minutes: 10\n",
                                   "    timeout-minutes: 10\n    continue-on-error: true\n"), None, True,
                              "job has `continue-on-error`"),
    "port_mismatch": (swap(WORKFLOW, "llm-judges --background\n", "llm-judges --background --port 8101\n"), None,
                      True, "starts the fake model on port 8101"),
    "secret_key": (swap(WORKFLOW, "LLM_API_KEY: course-test-key", "LLM_API_KEY: ${{ secrets.GEMINI_KEY }}"),
                   None, True, "uses a secret"),
    "no_env": (swap(WORKFLOW, "      LLM_BASE_URL: http://127.0.0.1:8100/v1\n", ""), None, True,
               "In CI there's no .env"),
    "not_on_push": (swap(WORKFLOW, "on:\n  push:\n", "on:\n  workflow_dispatch:\n"), None, True,
                    "doesn't run on push"),
    "gate_before_fake": (swap(swap(swap(WORKFLOW, START, "@@"), GATE_STEP, START), "@@", GATE_STEP), None, True,
                         "steps are in the wrong order"),
    "tabs": (WORKFLOW.replace("    runs-on", "\truns-on"), None, True, "isn't valid YAML"),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    parts, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, **parts)
    if "scores" in parts:
        sol.write_gate_files(learner)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


@pytest.mark.parametrize("name", GATE_MISTAKES)
def test_gate_and_workflow_mistakes_are_explained(learner, name):
    workflow, baseline, commit, message = GATE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, **T4)
    if workflow is not None:
        sol.write_gate_files(learner, workflow=workflow, baseline=baseline, commit=commit)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 4: Fail CI on a regression" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_gate_checks_accept_another_way_of_writing_the_workflow(learner):
    """`on: [push]`, localhost, the settings on the step, a newer setup-uv: all fine."""
    start(learner, SLUG)
    sol.write(learner, **T4)
    workflow = swap(WORKFLOW, "on:\n  push:\n  pull_request:\n", "on: [push, workflow_dispatch]\n")
    workflow = swap(workflow, "    env:\n      LLM_BASE_URL: http://127.0.0.1:8100/v1\n      LLM_API_KEY: "
                              "course-test-key\n      LLM_MODEL: course-model\n", "")
    workflow = swap(workflow, "        run: uv run --no-sync python work/llm-judges/gate.py\n",
                    "        run: uv run --no-sync python work/llm-judges/gate.py\n        env:\n"
                    "          LLM_BASE_URL: http://localhost:8100/v1/\n          LLM_API_KEY: course-test-key\n"
                    "          LLM_MODEL: course-model\n")
    workflow = swap(workflow, "setup-uv@v7", "setup-uv@v10.4.2")  # newer majors have only full tags
    sol.write_gate_files(learner, workflow=workflow)
    r = check(learner)
    assert "✓ Task 4: Fail CI on a regression" in r.stdout, r.stdout


def test_gate_checks_accept_one_run_block_a_port_and_a_comment(learner):
    """The fake model and the gate in one `run:` (start first), on another port, and the word
    "secrets." in comments: all fine."""
    start(learner, SLUG)
    sol.write(learner, **T4)
    workflow = swap(WORKFLOW, "name: Evals\n", "# Evals: this gate needs no secrets.API_KEY at all.\nname: Evals\n")
    workflow = swap(workflow, "127.0.0.1:8100", "127.0.0.1:8101")
    workflow = swap(workflow, "      - name: Start the fake model\n" + START + "\n      - name: Regression gate\n" + GATE_STEP,
                    "      - name: Start the fake model, then run the gate\n        run: |\n"
                    "          uv run --no-sync course fake-llm llm-judges --background --port 8101  # secrets.none\n"
                    "          uv run --no-sync python work/llm-judges/gate.py\n")
    sol.write_gate_files(learner, workflow=workflow)
    r = check(learner)
    assert "✓ Task 4: Fail CI on a regression" in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "keeps_made_up_phrases": (dict(sol.ALL, grounded=swap(C["grounded"], 'case["phrase"] in chunk["text"]', "True")),
                              ("removes it from the stash list",)),
    "asks_about_known": (dict(sol.ALL, new_cases=swap(C["new_cases"], ' or entry["question"] in known', "")),
                         ("ask about the other 9 only",)),
    "case_sensitive_must_say": (dict(sol.ALL, grounded=swap(C["grounded"], 'case["must_say"].lower() in chunk["text"].lower()',
                                                      'case["must_say"] in chunk["text"]')),
                                ("ignoring capitals",)),
    "no_case_schema": (dict(sol.ALL, propose_case=swap(C["propose_case"], ", response_format=CASE", "")),
                       ("didn't send CASE",)),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    parts, messages = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, **parts, **G)
    sol.write_gate_files(learner)
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


# Task 5: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-judges/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call('{"verdict": "good", "reason": "ok"}', model="course-model")] * 10, {},
                   "from a run on the course's fake model"),
    "rate_limited": ([call("error: quota exceeded", status=429)] * 3, {}, "429 is a free-tier rate limit"),
    "bad_gateway": ([call("couldn't reach localhost:11434: Connection refused", status=502)] * 10, {},
                    "502 means `course live` couldn't reach your provider"),
    "too_few": (sol.LIVE_CALLS[:5], {}, "this task needs at least 10"),
    "not_verdicts": ([call("This answer looks correct and well cited to me.")] * 10, {},
                     "look like a verdict"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, **sol.upto(4))
    sol.write_gate_files(learner)
    if calls is not None:
        sol.write_live_run(learner, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_live_run_accepts_long_or_fenced_verdicts(learner):
    """A real model may wrap its JSON in fences, or write a long reason: both count."""
    start(learner, SLUG)
    sol.write(learner, **sol.upto(4))
    sol.write_gate_files(learner)
    long = '{"verdict": "bad", "reason": "' + "It adds a claim no extract makes. " * 20 + '"}'
    calls = [call("```json\n" + sol.LIVE_CALLS[0]["reply_preview"] + "\n```")] * 5 + [call(long[:300])] * 5
    sol.write_live_run(learner, calls)
    r = check(learner)
    assert "✓ Task 5: Run it on a real model" in r.stdout, r.stdout


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/judges.py", "--live"]
    assert entry["requires"] == ["llm-retrieval-tuning"] and not entry.get("needs_models")
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON
