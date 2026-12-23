"""llm-finetune-data: the module's data files, its checks driven through the CLI, and the lesson's
examples.

Each mistake variant keeps every other part right (via llm_finetune_data.build), so the check for
the mistaken task is the one that fails and explains itself. Nothing here needs PyTorch or a model
download: the module's data work is plain Python, and its model is the course's fake.
"""

import ast
import json
import os
import re
import shlex
import subprocess
import sys
import tomllib

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_finetune_data as sol

from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "llm-finetune-data"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
TITLES = ["Decide RAG or fine-tune for three cases", "Clean and deduplicate", "Split them",
          "Generate and filter extra examples", "Save the data in one training format",
          "Run it on a real model", "Write a data card"]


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
def reference():
    """The reference prepare.py's names, run as if it were in work/llm-finetune-data/."""
    g = {"__name__": "prepare", "__file__": str(ROOT / "work" / SLUG / "prepare.py")}
    exec(compile(sol.SOLUTION, "prepare.py", "exec"), g)  # noqa: S102 - our own reference
    g["RAW"] = MODULE / "starter" / "raw.jsonl"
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
        assert title == TITLES[int(number) - 1]
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task7_write_a_data_card.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    for name in sol.CODE:
        assert sol.STARTER.count(sol.STUBS[name]) == 1, name
    assert set(sol.STUBS) == set(sol.CODE)
    tree = ast.parse(sol.STARTER)
    defs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
    assert defs == ["load_jsonl", "load_held_out", "settings", "chat", *sol.CODE, "show_counts",
                    "build", "save", "main"]


def test_starter_constants_match_the_checks(checks, reference):
    for name, value in checks.CONSTANTS.items():
        assert reference[name] == value, name
    assert reference["REASONS"] == checks.REASONS
    assert reference["GENERATED_REASONS"] == checks.GENERATED_REASONS
    assert reference["MARKUP"].pattern == checks.MARKUP.pattern
    assert reference["PERSONAL"].pattern == checks.PERSONAL.pattern
    assert [case["id"] for case in reference["CASES"]] == ["c1", "c2", "c3"]


def test_the_training_format_is_the_shared_one(reference):
    """Module 43 copies this format character for character (the batch's shared spec)."""
    assert reference["PROMPT"] == ("Question: {question}\nReply with JSON naming the lesson that "
                                   "answers it.\nJSON:")
    example = reference["to_example"]({"question": "What is HEAD?", "lesson": "git-branches"})
    assert example == {"prompt": "Question: What is HEAD?\nReply with JSON naming the lesson that "
                                 "answers it.\nJSON:",
                       "completion": ' {"lesson": "git-branches"}'}
    assert 'PROMPT = "Question: {question}\\nReply with JSON naming the lesson that answers it.\\nJSON:"' in LESSON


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


def test_lesson_links_no_module_built_alongside():
    """Modules 40-44 are built side by side: the lesson names them by title, never links them."""
    for slug in ("llm-open-models", "llm-training-basics", "llm-finetune", "llm-multimodal"):
        assert f"]({slug}" not in LESSON and f"/{slug}/" not in LESSON and f"/{slug})" not in LESSON, slug
    assert "module 4" not in LESSON.lower()


# ---------------------------------------------------------------------------------------------
# The data files


def test_raw_jsonl_is_what_the_builder_makes():
    """starter/raw.jsonl is exactly raw_rows() (its docstring says how it was made)."""
    assert (MODULE / "starter/raw.jsonl").read_text(encoding="utf-8") == sol.raw_text()


def test_every_planted_row_trips_only_its_own_check(checks, reference):
    rows, planted = sol.raw_rows()
    held_out = sol.course_rows("held_out")
    assert checks.ref_reasons(rows, held_out) == planted
    kept, dropped = reference["clean"](rows, held_out)
    assert sorted((r["question"], r["lesson"]) for r in kept) == sorted(
        (r["question"], r["lesson"]) for r in sol.course_rows("train"))
    assert dropped == sol.COUNTS
    assert len(rows) == 593 and len({r["id"] for r in rows}) == 593
    assert all(re.fullmatch(r"r\d{3}", r["id"]) for r in rows)
    # The course's own train and held-out questions have no duplicates, once normalised.
    keys = [sol.normalise(r["question"]) for r in sol.course_rows("train") + held_out]
    assert len(keys) == len(set(keys))


def test_fake_script_is_what_the_builder_makes():
    assert SCRIPT.read_text(encoding="utf-8") == sol.fake_text()
    load_script(SCRIPT)


def test_fake_replies_plant_one_problem_per_filter(checks, reference):
    """Every filter drops something, and every good question is new to the data."""
    held_out = sol.course_rows("held_out")
    kept, _ = checks.ref_clean(sol.raw_rows()[0], held_out)
    train, validation = checks.ref_split(kept)
    assert checks.ref_weakest(train) == list(sol.GENERATED)
    known = {sol.normalise(r["question"]) for r in train + validation}
    real = set(known)
    total = {}
    for lesson in sol.GENERATED:
        items = reference["parse_questions"](sol.reply_text(lesson))
        good, dropped = checks.ref_filter(items, lesson, known, held_out)
        assert len(good) == 5, lesson
        assert not {sol.normalise(r["question"]) for r in good} & real
        for reason, n in dropped.items():
            total[reason] = total.get(reason, 0) + n
    assert total == sol.GENERATED_DROPPED
    assert sol.GENERATED["git-branches"]["fenced"]


def test_script_loads_and_every_rule_is_reached(reference):
    with fake_llm(SCRIPT, api_key=KEY) as server:
        os.environ.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model")
        try:
            for lesson in sol.GENERATED:
                reference["chat"](reference["generation_messages"](lesson, []))
            reference["chat"](reference["generation_messages"]("git-undo", []))
        finally:
            for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
                os.environ.pop(name, None)
        used = {r["rule"] for r in server.model_requests}
    assert used == set(sol.GENERATED) | {"default"}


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
# The lesson's examples, computed in one process in a learner's work folder, with the fake model


EXAMPLES = r'''
import contextlib, io, json, sys, traceback
sys.path.insert(0, "work/llm-finetune-data")
import prepare
from prepare import *
from course.tokenizer import count_tokens

out = {}
def shown(fn, *args):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        fn(*args)
    return buffer.getvalue()

out["norm1"] = repr(normalise("  What IS a   Tuple?? "))
out["norm2"] = repr(normalise("Don't stage it!"))
out["drop1"] = str(drop_reason({"question": "help", "lesson": "python-errors"}))
out["drop2"] = str(drop_reason({"question": "How do I undo a commit?", "lesson": "Git-Undo"}))
out["drop3"] = str(drop_reason({"question": "<p>What is a tuple?</p>", "lesson": "python-dicts"}))
out["drop4"] = str(drop_reason({"question": "What does HEAD@{5} mean?", "lesson": "git-undo"}))
out["drop5"] = str(drop_reason({"question": "Why does 2**10 give 1024?", "lesson": "python-functions"}))
out["drop6"] = str(drop_reason({"question": "I'm Sam Lee, 12 Mill Road, Leeds: how do I undo a commit?", "lesson": "git-undo"}))
raw = load_jsonl(RAW)
out["raw0"] = repr(raw[0])
held_out = load_held_out()
out["sizes"] = repr((len(raw), len(held_out)))
rows, dropped = clean(raw, held_out)
out["clean"] = repr(len(rows))
out["dropped"] = repr(dropped)
train, validation = split(rows)
out["split"] = repr((len(train), len(validation)))
out["val_lessons"] = repr([row["lesson"] for row in validation[:6]])
try:
    check_leakage([{"question": "what are the THREE places where Git keeps your work",
                    "lesson": "git-commits"}], held_out)
except ValueError as err:
    out["leak"] = f"ValueError: {err}"
out["weakest"] = repr(weakest_lessons(train))
examples = [row for row in train if row["lesson"] == "git-branches"][:SEEDS]
out["examples"] = repr([row["question"] for row in examples])
messages = generation_messages("git-branches", examples)
out["message"] = messages[0]["content"]
reply = chat(messages, response_format=QUESTIONS)
out["reply_start"] = reply[:120]
items = parse_questions(reply)
out["items"] = repr((len(items), items[0]))
known = {normalise(row["question"]) for row in train + validation}
kept, why = filter_generated(items, "git-branches", known, held_out)
out["filter"] = repr((len(kept), why))
generated, gen_dropped = generate(train, validation, held_out)
out["generate"] = repr((len(generated), gen_dropped))
example = to_example(train[0])
out["example"] = repr(example)
out["print_prompt"] = example["prompt"] + example["completion"]
out["tokens"] = repr(count_tokens(example["prompt"] + example["completion"]))
everything = [to_example(row) for row in train + generated + validation]
out["longest"] = repr(max(count_tokens(e["prompt"] + e["completion"]) for e in everything))
out["main"] = shown(prepare.main, [])
out["live"] = shown(prepare.main, ["--live"])
with open("work/llm-finetune-data/train.jsonl", encoding="utf-8") as f:
    out["head"] = f.readline()
print(json.dumps(out))
'''


@pytest.fixture(scope="module")
def examples(tmp_path_factory):
    """The examples' outputs, from the reference solution in a copy of the course."""
    import shutil
    course_dir = tmp_path_factory.mktemp("course")
    shutil.copytree(ROOT / "data", course_dir / "data")
    shutil.copytree(MODULE / "starter", course_dir / "work" / SLUG)
    (course_dir / "work" / SLUG / "prepare.py").write_text(sol.SOLUTION)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model", "PYTHONPATH": str(ROOT / "src")}
        r = subprocess.run([sys.executable, "-c", EXAMPLES], cwd=course_dir, env=env,
                           capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_lesson_examples_are_what_the_reference_gives(examples):
    out = examples
    lines = {line.strip() for line in LESSON.splitlines()}  # some examples sit in a list item
    for key in ("norm1", "norm2", "drop1", "drop2", "drop3", "drop4", "drop5", "drop6", "raw0",
                "sizes", "clean", "dropped", "split", "val_lessons", "weakest", "examples", "items", "filter",
                "generate", "example", "tokens"):
        assert out[key] in lines, (key, out[key])
    assert f"longest example is {out['longest']} tokens" in LESSON, out["longest"]
    assert f"\n{out['leak']}\n" in LESSON, out["leak"]
    assert out["message"] in LESSON, out["message"]
    assert out["reply_start"] in LESSON
    assert f"\n{out['print_prompt']}\n" in LESSON
    assert f"$ uv run python work/{SLUG}/prepare.py\n{out['main']}```" in LESSON, out["main"]
    live = out["live"].split("Three kept examples:")[1]
    in_list = "\n".join("   " + line if line else line for line in live.split("\n"))
    assert live in LESSON or in_list in LESSON, out["live"]
    assert out["head"] in LESSON, out["head"]


def test_lesson_data_card_template_is_the_reference_card():
    assert sol.DATA_CARD in LESSON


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
        shown = "\n".join("   " + line for line in r.stdout.strip().splitlines())
        assert f"\n{r.stdout.strip()}\n" in LESSON or f"\n{shown}\n" in LESSON, r.stdout
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


def test_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert f"✗ Task 1: {TITLES[0]}" in r.stdout, r.stdout
    assert "decisions() isn't written yet" in r.stdout, r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        sol.solve(learner, server.base_url)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6: Run it on a real model" in r.stdout
    assert "Task 7 (optional): Write a data card" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        sol.solve_required(learner, server.base_url)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout and "DATA_CARD.md isn't committed yet" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The lesson builds prepare.py up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    for n in range(1, 6):
        sol.write_only(learner, **sol.upto(n))
        if n == 5:
            with fake_llm(SCRIPT, api_key=KEY) as server:
                r = sol.run_pipeline(learner, server.base_url)
            assert r.returncode == 0, r.stdout + r.stderr
            sol.commit_data(learner)
        r = check(learner)
        for done in range(n):
            assert f"✓ Task {done + 1}: {TITLES[done]}" in r.stdout, (n, r.stdout)
        assert f"✗ Task {n + 1}: {TITLES[n]}" in r.stdout, (n, r.stdout)
    assert "There's no work/llm-finetune-data/live_run.json yet" in r.stdout, r.stdout


def test_task1_takes_sound_reasons_in_any_words(learner):
    """Task 1 grades the choices; a reason only needs 6+ words and to differ from the others.
    These two reasons were once rejected for missing a keyword."""
    decisions = '''def decisions():
    return {
        "c1": {"choice": "rag",
               "reason": "The lessons are modified frequently, so give them to it."},
        "c2": {"choice": "fine-tune",
               "reason": "Training on the 348 questions teaches the model the output shape much "
                         "better than a prompt."},
        "c3": {"choice": "prompting", "reason": "Nobody asked the bot for shorter replies yet."},
    }
'''
    start(learner, SLUG)
    sol.write_only(learner, **dict(sol.upto(1), decisions=decisions))
    r = check(learner)
    assert f"✓ Task 1: {TITLES[0]}" in r.stdout, r.stdout


def test_a_tracked_env_file_fails_task_4(learner):
    start(learner, SLUG)
    sol.write_only(learner, **sol.upto(4))
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert "✗ Task 4" in r.stdout and f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


def test_pipeline_explains_a_missing_fake_model(learner):
    start(learner, SLUG)
    sol.write_only(learner, **sol.upto(4))
    r = sol.run_pipeline(learner, "http://127.0.0.1:9/v1")
    assert r.returncode == 1
    assert "Is the model running? For the fake one: uv run course fake-llm llm-finetune-data" in r.stdout


C = sol.CODE
T1, T2, T3, T4, T5 = (sol.upto(n) for n in range(1, 6))


def with_code(parts, name, old, new):
    return dict(parts, **{name: swap(C[name], old, new)})


# Each entry: (the file's parts, message(s) that must show).
MISTAKES = {
    # Task 1
    "c1_fine_tune": (with_code(T1, "decisions", '"c1": {"choice": "rag"', '"c1": {"choice": "fine-tune"'),
                     ("learned the answers' format and made the facts up",)),
    "c3_fine_tune": (with_code(T1, "decisions", '"c3": {"choice": "prompting"', '"c3": {"choice": "fine-tune"'),
                     ("Always try a clear instruction first",)),
    "capital_rag": (with_code(T1, "decisions", '"c1": {"choice": "rag"', '"c1": {"choice": "RAG"'),
                    ("must be one of CHOICES",)),
    "short_reason": (with_code(T1, "decisions",
                               '"reason": "Length and style are easy to ask for: try a clear instruction in the "\n'
                               '                         "system prompt first, before any training."',
                               '"reason": "Prompt it."'), ("6 words or more",)),
    "same_reason": (with_code(T1, "decisions",
                              '"reason": "Length and style are easy to ask for: try a clear instruction in the "\n'
                              '                         "system prompt first, before any training."',
                              '"reason": "A narrow task with a fixed JSON format, run thousands of times on a "\n'
                              '                         "small, cheap model, and 348 labelled examples to train on. Prompting "\n'
                              '                         "only gets 1 in 4 right."'),
                    ("The reasons for c2 and c3 are the same text",)),
    # Task 2
    "keeps_punctuation": (with_code(T2, "normalise", "if ch.isalnum() or ch.isspace()", "if True"),
                          ("the punctuation is still there",)),
    "punctuation_to_space": (with_code(T2, "normalise", 'kept = "".join(ch for ch in text.lower() if ch.isalnum() or ch.isspace())',
                                       'kept = "".join(ch if ch.isalnum() or ch.isspace() else " " for ch in text.lower())'),
                             ("don't put a space in its place",)),
    "four_words_too_short": (with_code(T2, "drop_reason", "< MIN_WORDS", "<= MIN_WORDS"),
                             ("A question of exactly MIN_WORDS words is long enough",)),
    "markup_before_label": (with_code(T2, "drop_reason",
                                      '    if row["lesson"] not in LESSONS:\n        return "unknown_lesson"\n    if MARKUP.search(question):\n        return "markup"\n',
                                      '    if MARKUP.search(question):\n        return "markup"\n    if row["lesson"] not in LESSONS:\n        return "unknown_lesson"\n'),
                            ("give the first that applies",)),
    "held_out_not_normalised": (with_code(T2, "clean",
                                          'held_out_keys = {normalise(row["question"]) for row in held_out}',
                                          'held_out_keys = {row["question"] for row in held_out}'),
                                ("held-out questions' normalised text",)),
    "normalised_before_exact": (with_code(T2, "clean",
                                          '            elif row["question"] in seen_questions:\n                reason = "exact_duplicate"\n            elif key in seen_keys:\n                reason = "normalised_duplicate"\n',
                                          '            elif key in seen_keys:\n                reason = "normalised_duplicate"\n            elif row["question"] in seen_questions:\n                reason = "exact_duplicate"\n'),
                                ("split them wrongly between",)),
    "dropped_rows_count_as_seen": (with_code(T2, "clean",
                                             "        if reason is None:\n            kept.append(row)\n            seen_questions.add(row[\"question\"])\n            seen_keys.add(key)\n",
                                             "        seen_questions.add(row[\"question\"])\n        seen_keys.add(normalise(row[\"question\"]))\n        if reason is None:\n            kept.append(row)\n"),
                                   ("only rows you KEEP count as seen",)),
    # Task 3
    "generator_per_lesson": (with_code(T3, "split", "        rng.shuffle(group)", "        random.Random(seed).shuffle(group)"),
                             ("Make ONE random generator",)),
    "seed_constant": (with_code(T3, "split", "rng = random.Random(seed)", "rng = random.Random(SEED)"),
                      ("Make ONE random generator from the seed parameter",)),
    "not_stratified": (dict(T3, split='''def split(rows, seed=SEED, validation_share=VALIDATION_SHARE):
    shuffled = list(rows)
    random.Random(seed).shuffle(shuffled)
    cut = round(len(shuffled) * validation_share)
    return shuffled[cut:], shuffled[:cut]
'''), ("that's what stratified means",)),
    "unsorted_lessons": (with_code(T3, "split", 'sorted({row["lesson"] for row in rows})',
                                   'dict.fromkeys(row["lesson"] for row in rows)'), ("sorted order",)),
    "leakage_exact_only": (with_code(T3, "check_leakage",
                                     'other_keys = {normalise(row["question"]) for row in others}\n    leaks = [row["question"] for row in rows if normalise(row["question"]) in other_keys]',
                                     'other_keys = {row["question"] for row in others}\n    leaks = [row["question"] for row in rows if row["question"] in other_keys]'),
                           ("didn't raise for a normalised copy",)),
    "leakage_returns": (dict(T3, check_leakage='''def check_leakage(rows, others):
    other_keys = {normalise(row["question"]) for row in others}
    return any(normalise(row["question"]) in other_keys for row in rows)
'''), ("RAISES ValueError when there is",)),
    # Task 4
    "weakest_skips_empty_lessons": (dict(T4, weakest_lessons='''def weakest_lessons(rows, n=WEAKEST):
    counts = {}
    for row in rows:
        counts[row["lesson"]] = counts.get(row["lesson"], 0) + 1
    return sorted(counts, key=lambda lesson: (counts[lesson], lesson))[:n]
'''), ("has NO rows at all",)),
    "no_dash": (with_code(T4, "generation_messages", 'f"- {row[\'question\']}"', 'row["question"]'),
                ("starting with \"- \"",)),
    "keeps_fence": (with_code(T4, "parse_questions",
                              '.removeprefix("```json").removeprefix("```").removesuffix("```")', ""),
                    ("Remove the fence",)),
    "known_not_updated": (with_code(T4, "filter_generated", "            known.add(normalise(question))\n", ""),
                          ("known.add(normalise(question))",)),
    "known_from_train_only": (with_code(T4, "generate", "for row in train + validation}", "for row in train}"),
                              ("BOTH train and validation",)),
    "no_response_format": (with_code(T4, "generate", ", response_format=QUESTIONS", ""),
                           ("didn't send QUESTIONS as the response_format",)),
    "crashes_on_not_json": (with_code(T4, "generate",
                                      "        try:\n            items = parse_questions(reply)\n        except ValueError:\n            dropped[\"not_json\"] = dropped.get(\"not_json\", 0) + 1\n            continue\n",
                                      "        items = parse_questions(reply)\n"),
                            ("Wrap parse_questions(reply) in try/except ValueError",)),
    # Task 5
    "no_space": (with_code(T5, "to_example", '"completion": " " + json.dumps', '"completion": json.dumps'),
                 ("ONE space, then the JSON",)),
    "with_eos": (with_code(T5, "to_example", 'json.dumps({"lesson": row["lesson"]})}',
                           'json.dumps({"lesson": row["lesson"]}) + "<|endoftext|>"}'),
                 ("The end-of-text token is added",)),
    "str_not_json": (with_code(T5, "to_example", 'json.dumps({"lesson": row["lesson"]})', 'str({"lesson": row["lesson"]})'),
                     ("str() of a dictionary isn't JSON",)),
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


def test_files_not_committed_are_explained(learner):
    start(learner, SLUG)
    sol.write_only(learner, **T5)
    r = check(learner)
    assert "✗ Task 5" in r.stdout and "train.jsonl isn't committed yet" in r.stdout, r.stdout


def test_stale_files_are_explained(learner):
    """Files saved before Task 4 was right (no generated rows) are explained, not just rejected."""
    start(learner, SLUG)
    sol.write_only(learner, **T5)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        sol.run_pipeline(learner, server.base_url)
    train = learner / "work" / SLUG / "train.jsonl"
    train.write_text("".join(train.read_text(encoding="utf-8").splitlines(keepends=True)[:316]),
                     encoding="utf-8")
    sol.commit_data(learner)
    r = check(learner)
    assert "✗ Task 5" in r.stdout and "run `uv run python work/llm-finetune-data/prepare.py` again" in r.stdout, r.stdout


# Task 6: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-finetune-data/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call(model="course-model")] * 3, {}, "from a run on the course's fake model"),
    "rate_limited": ([call("error: quota exceeded", status=429)] * 3, {}, "429 is a free-tier rate limit"),
    "too_few": (sol.LIVE_CALLS[:2], {}, "this task needs at least 3"),
    "not_generate": ([call(message_count=2)] * 3, {}, "look like generate()'s"),
    "not_json": ([call("Here are some great questions for you to think about!")] * 3, {},
                 "look like the JSON"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        sol.solve_required(learner, server.base_url)
    git(learner, "rm", "-q", sol.LIVE)
    commit_all(learner, "No live run")
    if calls is not None:
        sol.write_live_run(learner, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


CARD_MISTAKES = {
    "no_section": (sol.DATA_CARD.replace("## Intended use", "## Uses"), "no \"## Intended use\" section"),
    "wrong_size": (sol.DATA_CARD.replace("| git-undo | 41 | 4 |", "| git-undo | 45 | 4 |"),
                   "your committed files have [41, 4]"),
    "wrong_cleaning": (sol.DATA_CARD.replace("| markup | 20 |", "| markup | 2 |"), "`| markup | 20 |`"),
    "wrong_synthetic": (sol.DATA_CARD.replace("15 of the 331", "15 of the 348"), "15 generated rows out of 331"),
}


@pytest.mark.parametrize("name", CARD_MISTAKES)
def test_data_card_mistakes_are_explained_without_failing_the_module(learner, name):
    card, message = CARD_MISTAKES[name]
    start(learner, SLUG)
    with fake_llm(SCRIPT, api_key=KEY) as server:
        sol.solve_required(learner, server.base_url)
    (learner / f"work/{SLUG}/DATA_CARD.md").write_text(card)
    sol.commit_data(learner, "Card")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 7 (optional)" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_live_command_in_curriculum():
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/prepare.py", "--live"]
    assert entry["requires"] == ["llm-training-basics"]
    assert "needs_models" not in entry and "needs_groups" not in entry
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON
