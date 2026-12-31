"""llm-evals: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant keeps every other part right (via llm_evals.build), so the check for the
mistaken task is the one that fails and explains itself. Every `course check` embeds the
corpus once (about 10 to 30 seconds), so a mistake in Tasks 1 or 2 is written with only the
tasks up to it (llm_evals.upto): Task 3's search, which embeds, is still a stub.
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
from solutions import llm_evals as sol

from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "llm-evals"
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


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


@pytest.fixture(scope="module")
def starter_bot():
    """The starter's bot.py, loaded without its model (chunking and messages only)."""
    spec = importlib.util.spec_from_file_location("llm_evals_bot", MODULE / "starter/bot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.CORPUS = ROOT / "data/course-lessons.jsonl"  # in work/llm-evals/, that's its path
    return module


@pytest.fixture(scope="module")
def reference(starter_bot):
    """The reference evals.py's names, with the starter's bot as its `bot`."""
    saved = sys.modules.get("bot")
    sys.modules["bot"] = starter_bot
    try:
        g = {"__name__": "evals", "__file__": str(MODULE / "starter/evals.py")}
        exec(compile(sol.SOLUTION, "evals.py", "exec"), g)  # noqa: S102 - our own reference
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
    assert len(files) == 7
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task7_generate_extra_test_cases_with_a_model_and_check_them.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name in sol.CODE:
        assert sol.STARTER.count(sol.STUBS[name]) == 1, name
    tree = ast.parse(sol.STARTER)
    defs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    assert defs[:len(sol.CODE)] == list(sol.CODE)
    assert defs[len(sol.CODE):] == ["share", "line", "report_retrieval", "report_answers", "main"]
    assert "SEED = 42" in sol.STARTER and "DEV_SHARE = 0.5" in sol.STARTER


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


def test_lesson_links_no_other_retrieval_module():
    """The retrieval modules are built side by side: the lesson names them, never links them."""
    for slug in ("llm-embeddings", "llm-vector-db", "llm-rag", "llm-retrieval-tuning"):
        assert f"]({slug}" not in LESSON and f"/{slug}/" not in LESSON, slug


def test_starter_bot_chunks_as_the_contract_says(starter_bot):
    """docs/AUTHORING.md: paragraphs packed up to 800 characters, 256 chunks, ids <slug>#<n>."""
    lessons = starter_bot.load_lessons(starter_bot.CORPUS)
    chunks = [c for lesson in lessons for c in starter_bot.chunk_lesson(lesson)]
    assert len(chunks) == 256
    for lesson in lessons:
        mine = [c for c in chunks if c["lesson"] == lesson["slug"]]
        assert "\n\n".join(c["text"] for c in mine) == lesson["text"]
        assert [c["id"] for c in mine] == [f"{lesson['slug']}#{n}" for n in range(len(mine))]
        for c in mine:
            assert len(c["text"]) <= 800 or "\n\n" not in c["text"], c["id"]
    assert starter_bot.EMBED_MODEL == "BAAI/bge-small-en-v1.5" and starter_bot.TOP_K == 5


def test_test_set_labels_each_point_at_one_chunk(starter_bot, checks):
    """Every label (the starter's 26 and the reference's 4) names one chunk, which answers it."""
    lessons = starter_bot.load_lessons(starter_bot.CORPUS)
    chunks = [c for lesson in lessons for c in starter_bot.chunk_lesson(lesson)]
    starter = [json.loads(line) for line in sol.STARTER_TEST_SET.splitlines()]
    assert len(starter) == 30 and len({c["id"] for c in starter}) == 30
    assert [c["id"] for c in starter if c["lesson"] == "?"] == list(checks.TO_LABEL)
    for case in sol.cases():
        assert set(case) == set(checks.FIELDS), case["id"]
        assert checks.EXPECTED_LESSON.get(case["id"], case["lesson"]) == case["lesson"]
        if case["lesson"] is None:
            assert case["phrase"] is None and case["must_say"] is None, case["id"]
            continue
        found = [c for c in chunks if c["lesson"] == case["lesson"] and case["phrase"] in c["text"]]
        assert len(found) == 1, (case["id"], [c["id"] for c in found])
        assert 3 <= len(case["phrase"].split()) <= 10 and "\n" not in case["phrase"], case["id"]
        assert case["must_say"].lower() in found[0]["text"].lower(), case["id"]
    assert sum(case["lesson"] is None for case in sol.cases()) == 4


def test_script_loads_and_every_rule_is_reached(starter_bot, reference):
    """Every recorded reply is used: one per question, the default, and Task 7's two."""
    script = load_script(SCRIPT)
    used = set()
    with fake_llm(SCRIPT, api_key=KEY) as server:
        os.environ.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model")
        try:
            for case in sol.cases():
                starter_bot.chat(starter_bot.build_messages(case["question"], []))
            starter_bot.chat(starter_bot.build_messages("How do I bake bread?", []))
            generate = reference["GENERATED"]
            for text in ("adds a new commit that reverses it", "Some other extract."):
                starter_bot.chat([{"role": "user", "content": text}], response_format=generate)
        finally:
            for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
                os.environ.pop(name, None)
        used = {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in script["rules"]} | {"default"}
    assert names - used == set(), names - used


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
    """The examples that need no model: the shuffle, recall@k, MRR and the standard error."""
    import math
    import random
    shuffled = list("abcdef")
    random.Random(42).shuffle(shuffled)
    assert f">>> shuffled\n{shuffled}\n" in LESSON
    assert f"{(shuffled[:3], shuffled[3:])}" in LESSON
    g = reference
    ranks = {"q01": 1, "q02": 3, "q03": None, "q04": 6}
    assert [g["recall_at_k"](ranks, k) for k in (1, 3, 5)] == [0.25, 0.5, 0.5]
    assert g["mean_reciprocal_rank"](ranks) == pytest.approx(0.375)
    assert "= 0.375" in LESSON
    assert f"{math.sqrt(0.85 * 0.15 / 13):.2f}" == "0.10"
    before = {"q01": True, "q02": False, "q03": True}
    after = {"q01": True, "q02": True, "q03": False}
    assert g["flips"](before, after) == (["q02"], ["q03"])
    import hashlib
    half = lambda case_id: hashlib.sha256(case_id.encode()).digest()[0] % 2  # noqa: E731
    six = [half(case_id) for case_id in ["q01", "q02", "q03", "q04", "q05", "q06"]]
    assert f"\n{six}\n" in LESSON
    test_set = [case["id"] for case in sol.cases()]
    assert f"{sum(half(case_id) == 0 for case_id in test_set)} of your 30 questions get" in LESSON
    dev, held_out = g["split"](test_set)
    dev31, held31 = g["split"](test_set + ["q31"])
    moved = sorted(set(held_out) & set(dev31))
    assert len(moved) == len(set(dev) & set(held31)) == 3
    assert f"(`{moved[0]}`, `{moved[1]}` and `{moved[2]}`) move into the dev set" in LESSON


# The lesson's examples that run the bot: computed in one process (one embedding of the corpus)
# in a learner's work folder, with the fake model, then looked for in the lesson.
EXAMPLES = r'''
import contextlib, io, json, sys
sys.path.insert(0, "work/llm-evals")
import bot, evals
from evals import *

out = {}
def shown(fn, *args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        fn(*args)
    return buffer.getvalue()

out["bot"] = shown(bot.main, ["How do I undo a commit I already pushed?"])
out["show_revert"] = shown(bot.show, bot.search("How do I undo a commit I already pushed?"))
results = bot.search("Where can I put my unfinished changes before switching branches?")
out["show_stash"] = shown(bot.show, results)
out["stash_text"] = results[4]["text"][:144]
chunks, vectors = bot.index()
out["one_chunk"] = repr([c["id"] for c in chunks if "saves them in a hidden shelf" in c["text"]])
out["stash_chunks"] = repr([c["id"] for c in chunks if "git stash" in c["text"]])
cases = load_test_set()
out["case10"] = repr(cases[10])
out["relevant"] = repr([is_relevant(c, cases[10]) for c in bot.search(cases[10]["question"])])
dev, held_out = split(cases)
out["dev5"] = repr([case["id"] for case in dev][:5])
answerable = [case for case in dev if case["lesson"]]
a = retrieval_ranks(answerable)
b = retrieval_ranks(answerable, prefix=PREFIX)
out["ranks"] = repr(a)
out["recall_mrr"] = repr((round(recall_at_k(a, 5), 2), round(mean_reciprocal_rank(a), 2)))
out["se"] = repr(round(standard_error(recall_at_k(a, 5), len(a)), 2))
found = lambda ranks, k: {i: r is not None and r <= k for i, r in ranks.items()}
out["ab3"] = repr((recall_at_k(a, 3), recall_at_k(b, 3)))
out["flips3"] = repr(flips(found(a, 3), found(b, 3)))
out["ab1"] = repr((recall_at_k(a, 1), recall_at_k(b, 1)))
out["flips1"] = repr(flips(found(a, 1), found(b, 1)))
out["dont_know"] = repr(grade_answers(dev)["dont_know"])
reply = bot.ask("What's the difference between a fast-forward and a merge commit?")
out["grade16"] = repr(grade_answer(cases[15], reply))
chunk = next(c for c in chunks if c["id"] == "git-undo#8")
out["generated"] = repr([case["phrase"] for case in generate_cases(chunk)])
out["report"] = shown(evals.main, [])
print(json.dumps(out))
'''


def test_lesson_examples_are_what_the_bot_and_reference_give(learner):
    start(learner, SLUG)
    sol.solve(learner)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model", "PYTHONPATH": str(ROOT / "src")}
        r = subprocess.run([sys.executable, "-c", EXAMPLES], cwd=learner, env=env,
                           capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["bot"] in LESSON
    assert out["show_revert"] in LESSON and out["show_stash"] in LESSON
    assert f"[:144])\n{out['stash_text']}\n```" in LESSON
    assert f"\n{out['one_chunk']}\n" in LESSON and f"\n{out['stash_chunks']}\n" in LESSON
    assert f">>> cases[10]\n{out['case10']}\n" in LESSON
    assert f"\n{out['relevant']}\n" in LESSON
    assert f"\n{out['dev5']}\n" in LESSON
    assert f">>> ranks\n{out['ranks']}\n" in LESSON
    assert f"\n{out['recall_mrr']}\n" in LESSON and f"\n{out['se']}\n" in LESSON
    assert f"\n{out['ab3']}\n" in LESSON and f"\n{out['flips3']}\n" in LESSON
    assert out["flips1"] == "(['q06'], [])"
    assert f" {out['ab1']}\n" in LESSON and f" {out['flips1']}\n" in LESSON
    assert f">>> results[\"dont_know\"]\n{out['dont_know']}\n" in LESSON
    assert f"\n{out['grade16']}\n" in LESSON
    assert f"\n{out['generated']}\n" in LESSON
    assert f"$ uv run python work/llm-evals/evals.py\n{out['report']}```" in LESSON, out["report"]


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


def test_unlabelled_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "✗ Task 1: Build the test set" in r.stdout, r.stdout
    assert "still has \"?\" as a label" in r.stdout, r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): Generate extra test cases with a model, and check them" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and "keep_grounded() isn't written yet" in r.stdout, r.stdout


# It runs course check once per task version, about 290 s on CI: too close to the
# workflow's 300 s cap, which killed its worker on a busy shard.
@pytest.mark.timeout(900)
def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds evals.py up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    titles = ["Build the test set", "Split it into dev and held-out",
              "Measure retrieval with recall@k and MRR", "Measure the noise of a small set",
              "Grade the answers", "Run it on a real model"]
    for n in range(1, 6):
        sol.write_only(learner, **sol.upto(n))
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {titles[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {titles[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/llm-evals/live_run.json yet" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_1(learner):
    start(learner, SLUG)
    sol.write_only(learner, **sol.upto(2))
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


C = sol.CODE
T1, T2, T3, T5 = sol.upto(1), sol.upto(2), sol.upto(3), sol.upto(5)
L = sol.LABELS


def labels(**changes):
    return {**L, **changes}


# Each entry: (the file's parts, the labels (None for the reference's), message(s) that must show).
MISTAKES = {
    # Task 1: the labels
    "wrong_lesson": (T1, labels(q28={"lesson": "git-commits", "phrase": "adds a new commit that reverses it",
                                     "must_say": "git revert"}), ("but its lesson is 'git-commits'",)),
    "null_as_text": (T1, labels(q29={"lesson": "null", "phrase": "null", "must_say": "null"}),
                     ("write JSON's null with no quotes",)),
    "answers_out_of_scope": (T1, labels(q29={"lesson": "python-functions", "phrase": "the #1 beginner mix-up",
                                             "must_say": "return"}), ("none of the eight lessons answers",)),
    "one_word_phrase": (T1, labels(q27={"lesson": "python-testing", "phrase": "tmp_path", "must_say": "tmp_path"}),
                        ("Use a phrase of 3 to 10 words",)),
    "phrase_not_in_lesson": (T1, labels(q27={"lesson": "python-testing", "phrase": "is a fresh empty folder",
                                             "must_say": "tmp_path"}), ("isn't in any chunk of python-testing",)),
    # Task 1: the functions
    "reads_test_set_constant": (dict(T1, load_test_set=swap(C["load_test_set"], "open(path,", "open(TEST_SET,")),
                                None, ("not TEST_SET",)),
    "phrase_first": (dict(T1, is_relevant=swap(C["is_relevant"],
                                               'chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]',
                                               'case["phrase"] in chunk["text"] and chunk["lesson"] == case["lesson"]')),
                     None, ("Compare the lessons FIRST",)),
    # Task 2
    "shuffles_in_place": (dict(T2, split=swap(C["split"], "shuffled = list(cases)", "shuffled = cases")),
                          None, ("changed the list it was given",)),
    "unseeded": (dict(T2, split=swap(C["split"], "random.Random(seed).shuffle(shuffled)", "random.shuffle(shuffled)")),
                 None, ("random.Random(seed).shuffle(shuffled)",)),
    "seed_constant": (dict(T2, split=swap(C["split"], "random.Random(seed)", "random.Random(SEED)")),
                      None, ("made from the seed parameter",)),
    "fixed_share": (dict(T2, split=swap(C["split"], "* dev_share", "* 0.5")), None, ("use the parameter dev_share",)),
    "no_shuffle": (dict(T2, split=swap(C["split"], "    random.Random(seed).shuffle(shuffled)\n", "")),
                   None, ("Shuffle first",)),
    # Task 3 (the search embeds the corpus: these checks take longer)
    "ranks_from_0": (dict(T3, first_relevant_rank=swap(C["first_relevant_rank"], ", start=1", "")),
                     None, ("relevant chunk is SECOND",)),
    "recall_below_k": (dict(T3, recall_at_k=swap(C["recall_at_k"], "rank <= k", "rank < k")),
                       None, ("rank 3 IS in the top 3",)),
    "recall_of_found": (dict(T3, recall_at_k=swap(C["recall_at_k"], "len(found) / len(ranks)",
                                                  "len(found) / len([r for r in ranks.values() if r is not None])")),
                        None, ("you divided by the cases that were found",)),
    "mrr_of_found": (dict(T3, mean_reciprocal_rank=swap(C["mean_reciprocal_rank"], "total / len(ranks)",
                                                        "total / len([r for r in ranks.values() if r is not None])")),
                     None, ("you divided by the 3 cases that were",)),
    "ignores_prefix": (dict(T3, retrieval_ranks=swap(C["retrieval_ranks"], "prefix + case", "case")),
                       None, ("Search for `prefix + case[\"question\"]`",)),
    # Task 4
    "no_sqrt": (dict(sol.upto(4), standard_error="def standard_error(p, n):\n    return p * (1 - p) / n\n"),
                None, ("before the square root",)),
    "flips_swapped": (dict(sol.upto(4), flips=swap(C["flips"], "return fixed, broken", "return broken, fixed")),
                      None, ("gave the broken cases first",)),
    # Task 5
    "straight_apostrophe_only": (dict(T5, says_dont_know=swap(C["says_dont_know"], '.replace("\\u2019", "\'")', "")),
                                 None, ("curly",)),
    "dont_know_only_at_the_start": (dict(T5, says_dont_know=swap(
        C["says_dont_know"], "return \"i don't know\" in text or \"i do not know\" in text",
        "return text.startswith(\"i don't know\") or text.startswith(\"i do not know\")")),
        None, ("in the middle of a sentence",)),
    "dont_know_whole_answer": (dict(T5, says_dont_know=swap(
        C["says_dont_know"], "return \"i don't know\" in text or \"i do not know\" in text",
        "return text.strip().rstrip(\".\") in (\"i don't know\", \"i do not know\")")),
        None, ("in the middle of a sentence",)),
    "cites_from_chunks": (dict(T5, grade_answer=swap(C["grade_answer"],
                                                     'source.split("#")[0] for source in reply["sources"]',
                                                     'chunk["lesson"] for chunk in reply["chunks"]')),
                          None, ("not reply[\"chunks\"]",)),
    "no_lesson_crash": (dict(T5, grade_answer=swap(C["grade_answer"],
                                                   '    if case["lesson"] is None:\n        return {"dont_know": dont_know}\n',
                                                   "")), None, ("crashed with AttributeError",)),
    "asks_twice": (dict(T5, grade_answers=swap(C["grade_answers"],
                                               "reply = bot.ask(case[\"question\"])",
                                               "bot.ask(case[\"question\"])\n        reply = bot.ask(case[\"question\"])")),
                   None, ("Ask each question once",)),
}


def test_two_values_in_a_list_pass_too(learner):
    """`return [dev, held_out]` unpacks like `return dev, held_out`: the checks accept both."""
    start(learner, SLUG)
    parts = dict(sol.upto(4),
                 split=swap(C["split"], "return shuffled[:cut], shuffled[cut:]",
                            "return [shuffled[:cut], shuffled[cut:]]"),
                 flips=swap(C["flips"], "return fixed, broken", "return [fixed, broken]"))
    sol.write_only(learner, **parts)
    r = check(learner)
    assert "✓ Task 2: Split it into dev and held-out" in r.stdout, r.stdout
    assert "✓ Task 4: Measure the noise of a small set" in r.stdout, r.stdout


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    parts, test_labels, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write_only(learner, test_labels, **parts)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "keeps_everything": (dict(C, keep_grounded=swap(C["keep_grounded"],
                                                    'if candidate["phrase"] and candidate["phrase"] in chunk["text"]:',
                                                    "if True:")), ("the model made it up",)),
    "numbers_every_candidate": (dict(C, keep_grounded=swap(
        swap(C["keep_grounded"], "kept = []", "kept = []\n    n = 0"),
        '    for candidate in candidates:\n', '    for candidate in candidates:\n        n += 1\n').replace(
        "gen{len(kept) + 1}", "gen{n}")), ("number only the ones you keep",)),
    "no_response_format": (dict(C, generate_cases=swap(C["generate_cases"], ", response_format=GENERATED", "")),
                           ("didn't send GENERATED",)),
}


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


# Task 6: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-evals/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call("I don't know.", model="course-model")] * 15, {},
                   "from a run on the course's fake model"),
    "rate_limited": ([call("error: quota exceeded", status=429)] * 3, {}, "429 is a free-tier rate limit"),
    "too_few": (sol.LIVE_CALLS[:5], {}, "this task needs at least 15"),
    "not_the_bot": ([call("Hello! How can I help?", message_count=1)] * 15, {},
                    "look like the bot's"),
    "no_citations": ([call("Git is a version control system.")] * 15, {}, "cite a chunk"),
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


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/evals.py"]
    assert entry["requires"] == ["llm-rag"] and entry.get("needs_models") is True
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON
