"""llm-training-basics: the module's checks, driven through the CLI, and the lesson's examples.

Each mistake variant keeps every other part right (via llm_training_basics.build), so the check
for the mistaken task is the one that fails and explains itself. Training numbers differ a little
between computers, so the lesson's printed numbers are compared with a margin.
"""

import ast
import json
import os
import re
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_training_basics as sol

from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "llm-training-basics"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"
THREADS = os.environ.get("COURSE_TORCH_THREADS", "2")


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
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task6_save_and_reload_a_checkpoint.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starter_has_every_stub():
    assert set(sol.STUBS) == set(sol.CODE)
    for name in sol.CODE:
        assert sol.STARTER.count(sol.STUBS[name]) == 1, name
    for old in sol.SETTINGS:
        assert sol.STARTER.count(old) == 1, old
    assert "PATIENCE = None" in sol.STARTER and "SEED = 0" in sol.STARTER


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


def test_lesson_links_no_module_being_built_alongside():
    """Modules 40-44 are built side by side: the lesson names them by title, never links them."""
    for slug in ("llm-open-models", "llm-finetune-data", "llm-finetune", "llm-multimodal"):
        assert f"]({slug}" not in LESSON and f"/{slug}/" not in LESSON and f"`{slug}`" not in LESSON, slug


def test_new_questions_are_new_and_checked(checks):
    """The 20 questions: ids n01-n20, a checked lesson each, none a near-copy of the dataset's."""
    import difflib

    from course.embeddings import load_finetune_questions
    rows = [json.loads(line) for line in (MODULE / "starter/new_questions.jsonl").read_text().splitlines()]
    assert [r["id"] for r in rows] == [f"n{i:02d}" for i in range(1, 21)]
    assert all(set(r) == {"id", "question"} for r in rows)
    assert list(checks.CHECKED) == [r["id"] for r in rows]
    assert set(checks.CHECKED.values()) == set(checks.LABELS)

    def norm(text):
        return re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()

    for r in rows:
        for d in load_finetune_questions():
            a, b = norm(r["question"]), norm(d["question"])
            jaccard = len(set(a) & set(b)) / len(set(a) | set(b))
            ratio = difflib.SequenceMatcher(None, " ".join(a), " ".join(b)).ratio()
            assert jaccard < 0.6 and ratio < 0.8, (r["id"], d["id"])


def test_script_loads_and_every_rule_is_reached(checks):
    """The fake labels the two batches of the reference's requests; labels are valid slugs or the
    one planted mistake."""
    script = load_script(SCRIPT)
    questions = [json.loads(line) for line in (MODULE / "starter/new_questions.jsonl").read_text().splitlines()]
    g = {"__name__": "train", "__file__": str(MODULE / "starter/train.py")}
    exec(compile(sol.SOLUTION, "train.py", "exec"), g)  # noqa: S102 - our own reference
    with fake_llm(SCRIPT, api_key=KEY) as server:
        os.environ.update(LLM_BASE_URL=server.base_url, LLM_API_KEY=KEY, LLM_MODEL="course-model")
        try:
            got = g["label_with_model"](questions)
        finally:
            for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
                os.environ.pop(name, None)
        used = [r["rule"] for r in server.model_requests]
    assert used == [rule["name"] for rule in script["rules"]]
    assert got == checks.FAKE_LABELS
    wrong = {i for i, lesson in checks.FAKE_LABELS.items() if lesson != checks.CHECKED[i]}
    assert wrong == {"n08", "n14"}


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


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/train.py", "--label"]
    assert entry["requires"] == ["llm-open-models"] and entry["needs_groups"] == ["retrieval"]
    assert "needs_models" not in entry
    assert f"It runs `{entry['live']}`" in LESSON
    assert f"uv run course live {SLUG}" in LESSON


# ---------------------------------------------------------------------------------------------
# The lesson's examples


TIMING = re.compile(r"in \d+\.\d+ seconds")
ROW = re.compile(r"^\s*(\d+)\s+(\d+\.\d+)")


def parse(text):
    """A run's printed numbers: {epoch: its row's numbers} for the table, and the numbers of every
    other line, in order. Timings are left out: they depend on the computer."""
    rows, other = {}, []
    for line in TIMING.sub("", text).splitlines():
        found = [float(n) for n in re.findall(r"-?\d+\.\d+", line.split("|")[0])]
        match = ROW.match(line)
        if match and "|" in line:
            rows[int(match.group(1))] = found
        else:
            other += found
    return rows, other


def close_numbers(got, lesson_text, tolerance=0.05):
    """The run printed about what the lesson shows: the same summary numbers, and the same table
    rows where both show the epoch. Another computer may stop an epoch or two apart, and past 60
    epochs the table shows every 4th epoch rather than every 3rd, so only a few rows (epoch 1 at
    least) need to line up."""
    (got_rows, got_other), (want_rows, want_other) = parse(got), parse(lesson_text)
    shared = set(got_rows) & set(want_rows)
    if len(shared) < min(3, len(want_rows)) or len(got_other) != len(want_other):
        return False
    pairs = list(zip(got_other, want_other)) + [p for e in shared for p in zip(got_rows[e], want_rows[e])]
    return all(abs(a - b) <= tolerance for a, b in pairs)


def lesson_block(after):
    """The printed run (a block starting with `$ `) that comes first after the line `after`."""
    begin = LESSON.index("```\n$ ", LESSON.index(after)) + 4
    return LESSON[begin:LESSON.index("```", begin)]


EXAMPLES = r'''
import contextlib, io, json, sys
import torch
from torch import nn
sys.path.insert(0, "work/llm-training-basics")
import train
from train import *
out = {}
rows = load_questions("train")
vocab = build_vocab(rows)
out["vocab"] = len(vocab)
x = bag_of_words([row["question"] for row in rows], vocab)
y = encode_labels(rows)
out["shapes"] = repr((x.shape, x.dtype, y.shape, y.dtype))
out["first"] = repr(rows[0]["question"])
out["first_words"] = repr(words(rows[0]["question"]))
out["first_count"] = repr(x[0].sum().item())
out["first_label"] = repr((rows[0]["lesson"], y[0].item()))
torch.manual_seed(0)
layer = nn.Linear(len(vocab), 8)
out["allclose"] = repr(torch.allclose(linear_by_hand(x, layer.weight, layer.bias), layer(x)))
out["weight_shape"] = repr(layer.weight.shape)
train_rows, val_rows = stratified_split(rows)
out["split"] = repr((len(train_rows), len(val_rows)))
print(json.dumps(out))
'''


def test_lesson_examples(learner):
    start(learner, SLUG)
    sol.write_file(learner, sol.SOLUTION)
    env = {**os.environ, "OMP_NUM_THREADS": THREADS, "PYTHONPATH": str(ROOT / "src")}
    r = subprocess.run([sys.executable, "-c", EXAMPLES], cwd=learner, env=env, capture_output=True,
                       text=True, timeout=600)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert f">>> len(vocab)\n{out['vocab']}\n" in LESSON
    assert f"\n{out['shapes']}\n" in LESSON
    assert f"\n{out['first']}\n" in LESSON and f"\n{out['first_words']}\n" in LESSON
    assert f"\n{out['first_count']}\n" in LESSON and f"\n{out['first_label']}\n" in LESSON
    assert f"\n{out['allclose']}\n" in LESSON and f"\n{out['weight_shape']}\n" in LESSON
    assert f"\n{out['split']}\n" in LESSON


PURE = r'''
import json, torch
out = {}
out["third"] = repr(torch.tensor(1 / 3))
out["third_bf16"] = repr(torch.tensor(1 / 3).to(torch.bfloat16))
out["big_bf16"] = repr(torch.tensor(1000.5).to(torch.bfloat16))
x = torch.tensor([[1.0, 0.0, 2.0]])
W = torch.tensor([[0.5, -1.0, 0.25], [1.0, 1.0, 1.0]])
b = torch.tensor([0.1, -0.2])
out["by_hand"] = repr(x @ W.T + b)
out["shape"] = repr((x.shape, W.shape, b.shape))
scores = torch.tensor([[2.0, 0.5, -1.0]])
out["probs"] = repr(torch.softmax(scores, dim=1))
out["loss_right"] = repr(round(torch.nn.functional.cross_entropy(scores, torch.tensor([0])).item(), 2))
out["loss_wrong"] = repr(round(torch.nn.functional.cross_entropy(scores, torch.tensor([2])).item(), 2))
w = torch.tensor(3.0, requires_grad=True)
loss = (w * 2 - 10) ** 2
loss.backward()
out["grad"] = repr((loss.item(), w.grad.item()))
print(json.dumps(out))
'''


def test_lesson_pure_examples():
    """The examples that need only torch: dtypes, a layer by hand, softmax and loss, a gradient."""
    env = {**os.environ, "OMP_NUM_THREADS": THREADS}
    r = subprocess.run([sys.executable, "-c", PURE], env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    for key, value in out.items():
        assert f"\n{value}\n" in LESSON, (key, value)


def test_lesson_training_runs_match(learner):
    """The runs the lesson prints, with the reference: the same shape, numbers within a margin."""
    start(learner, SLUG)
    sol.write_file(learner, sol.build(False, **sol.upto(2)))
    r = sol.run_script(learner)
    assert r.returncode == 0, r.stderr
    assert close_numbers(r.stdout, lesson_block("### What Task 2 prints")), r.stdout
    sol.write_file(learner, sol.build(False, **sol.upto(3)))
    r = sol.run_script(learner)
    assert r.returncode == 0, r.stderr
    assert close_numbers(r.stdout, lesson_block("### What Task 3 prints")), r.stdout
    r = sol.run_script(learner, "--hidden", "256", "--epochs", "100")
    assert r.returncode == 0, r.stderr
    assert close_numbers(r.stdout, lesson_block("### Seeing it overfit")), r.stdout
    sol.write_file(learner, sol.SOLUTION)
    r = sol.run_script(learner, "--final")
    assert r.returncode == 0, r.stderr
    assert close_numbers(r.stdout, lesson_block("### What --final prints")), r.stdout
    r = sol.run_script(learner, "--save")
    assert r.returncode == 0, r.stderr
    assert "the same predictions for the 20 new questions: True" in r.stdout
    shape = re.compile(r"Saved a checkpoint after epoch \d+ to work/llm-training-basics/checkpoints/"
                       r"lesson_finder\.pt \(\d+ KB\)\.")
    assert shape.search(r.stdout) and shape.search(LESSON), r.stdout
    with fake_llm(SCRIPT, api_key=KEY) as server:
        r = sol.run_script(learner, "--label", env={"LLM_BASE_URL": server.base_url,
                                                    "LLM_API_KEY": KEY, "LLM_MODEL": "course-model"})
    assert r.returncode == 0, r.stderr
    # one prediction more or less moves the agreement by 1/19: allow two
    assert close_numbers(r.stdout, lesson_block("### What --label prints"), 0.11), r.stdout


def test_main_says_which_task_is_next(learner):
    start(learner, SLUG)
    r = sol.run_script(learner)
    assert "build_vocab() isn't written yet (Task 1)." in r.stdout, r.stdout
    sol.write_file(learner, sol.build(False, **sol.upto(1)))
    r = sol.run_script(learner)
    assert "LessonFinder isn't written yet (Task 2)." in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# Through the CLI, as a learner


def test_root_gitignore_covers_both_env_files(learner):
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner, capture_output=True, text=True)
        assert r.returncode == 0, path
        # the line may be indented, inside a numbered step
        assert re.search(rf"\n *{re.escape(r.stdout.strip())}\n", LESSON), r.stdout
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


def test_gitignore_example_in_the_lesson(learner):
    start(learner, SLUG)
    (learner / sol.GITIGNORE).write_text(sol.GITIGNORE_TEXT)
    assert sol.GITIGNORE_TEXT in LESSON
    path = f"work/{SLUG}/checkpoints/lesson_finder.pt"
    r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner, capture_output=True, text=True)
    assert f"\n{r.stdout.strip()}\n" in LESSON, r.stdout


def test_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "✗ Task 1: Tensors" in r.stdout, r.stdout
    assert "build_vocab() isn't written yet" in r.stdout, r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 5: Run it on a real model" in r.stdout
    assert "Task 6 (optional): Save and reload a checkpoint" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "save_checkpoint() isn't written yet" in r.stdout, r.stdout


TITLES = ["Tensors", "A training loop", "A validation split and loss curves",
          "Spot and fix overfitting", "Run it on a real model"]


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_each_task_version_passes_its_own_task(learner, n):
    """The lesson builds train.py up task by task: each version passes the tasks so far."""
    start(learner, SLUG)
    sol.write_only(learner, n)
    r = check(learner)
    for done in range(n):
        assert f"✓ Task {done + 1}: {TITLES[done]}" in r.stdout, (n, r.stdout)
    assert f"✗ Task {n + 1}: {TITLES[n]}" in r.stdout, (n, r.stdout)


def test_a_tracked_env_file_fails_task_1(learner):
    start(learner, SLUG)
    sol.write_only(learner, 1)
    env = learner / "work" / SLUG / ".env"
    env.write_text("LLM_API_KEY=course-test-key\n")
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


C = sol.CODE
T1 = sol.upto(1)


def test_a_variable_named_linear_passes_task_1(learner):
    """Only PyTorch's own linear layer is refused, not a local variable that shares its name."""
    start(learner, SLUG)
    by_hand = swap(C["linear_by_hand"], "return x @ weight.T + bias",
                   "linear = x @ weight.T + bias\n    return linear")
    sol.write_mistake(learner, 1, linear_by_hand=by_hand)
    r = check(learner)
    assert "✓ Task 1: Tensors" in r.stdout, r.stdout

# Each entry: (the task the train.py is written up to, its parts swapped in, message(s) that must
# show). Tasks 1 to 3 run without --final, so they stay quick.
MISTAKES = {
    # Task 1
    "vocab_split": (1, dict(build_vocab=swap(C["build_vocab"], 'words(row["question"])', 'row["question"].lower().split()')),
                    ("not .split()",)),
    "vocab_unsorted": (1, dict(build_vocab=swap(C["build_vocab"], "enumerate(sorted(found))", "enumerate(found)")),
                       ("numbered in sorted order",)),
    "vocab_from_1": (1, dict(build_vocab=swap(C["build_vocab"], "enumerate(sorted(found))", "enumerate(sorted(found), start=1)")),
                     ("enumerate(...), which counts from 0",)),
    "bag_ones": (1, dict(bag_of_words=swap(C["bag_of_words"], "+= 1", "= 1")), ("rather than setting it to 1",)),
    "bag_int": (1, dict(bag_of_words=swap(C["bag_of_words"], "torch.zeros(len(texts), len(vocab))",
                                          "torch.zeros(len(texts), len(vocab), dtype=torch.int64)")), ("float32",)),
    "bag_unknown": (1, dict(bag_of_words=swap(C["bag_of_words"], "            if word in vocab:\n                x[i, vocab[word]] += 1",
                                              "            x[i, vocab[word]] += 1")), ("crashed with KeyError",)),
    "labels_float": (1, dict(encode_labels=swap(C["encode_labels"], "for row in rows])", "for row in rows], dtype=torch.float32)")),
                     ("int64",)),
    "linear_no_transpose": (1, dict(linear_by_hand=swap(C["linear_by_hand"], "weight.T", "weight")), ("x @ weight.T",)),
    "linear_builtin": (1, dict(linear_by_hand=swap(C["linear_by_hand"], "return x @ weight.T + bias",
                                                   "return torch.nn.functional.linear(x, weight, bias)")),
                       ("write it by hand",)),
    # Task 2
    "hard_coded_hidden": (2, dict(LessonFinder=swap(sol.LESSON_FINDER_2, "nn.Linear(vocab_size, hidden)", "nn.Linear(vocab_size, HIDDEN)")
                                  .replace("nn.Linear(hidden, len(LABELS))", "nn.Linear(HIDDEN, len(LABELS))")),
                          ("(not HIDDEN)",)),
    "no_relu": (2, dict(LessonFinder=swap(sol.LESSON_FINDER_2, "torch.relu(self.hidden(x))", "self.hidden(x)")),
                ("torch.relu",)),
    "softmax_out": (2, dict(LessonFinder=swap(sol.LESSON_FINDER_2, "return self.output(torch.relu(self.hidden(x)))",
                                              "return torch.softmax(self.output(torch.relu(self.hidden(x))), dim=1)")),
                    ("does the softmax itself",)),
    "adam_ignores_lr": (2, dict(make_optimizer=swap(C["make_optimizer"], "lr=lr, weight_decay=weight_decay", "lr=LR")),
                        ("Pass the parameters on",)),
    "no_shuffle": (2, dict(train_epoch=swap(C["train_epoch"], "torch.randperm(len(x))", "torch.arange(len(x))")),
                   ("Shuffle each epoch",)),
    "no_zero_grad": (2, dict(train_epoch=swap(C["train_epoch"], "        optimizer.zero_grad()\n", "")),
                     ("adds new gradients to the old ones",)),
    "no_train_mode": (2, dict(train_epoch=swap(C["train_epoch"], "    model.train()\n", "")), ("Start with model.train()",)),
    "returns_tensor": (2, dict(train_epoch=swap(C["train_epoch"], "return total / len(x)", "return loss")),
                                     ("as a number",)),
    "unseeded_fit": (2, dict(fit=swap(sol.FIT_2, "    torch.manual_seed(seed)\n", "")), ("torch.manual_seed(seed)",)),
    "fit_seed_constant": (2, dict(fit=swap(sol.FIT_2, "torch.manual_seed(seed)", "torch.manual_seed(SEED)")),
                          ("not SEED",)),
    # Task 3
    "split_one_shuffle": (3, dict(stratified_split=swap(C["stratified_split"], "    rng = random.Random(seed)\n", "")
                                  .replace("        rng.shuffle(mine)", "        random.Random(seed).shuffle(mine)")),
                          ("Make ONE",)),
    "split_constant_share": (3, dict(stratified_split=swap(C["stratified_split"], "* val_share", "* VAL_SHARE")),
                             ("Use the parameter val_share",)),
    "evaluate_no_eval": (3, dict(evaluate=swap(C["evaluate"], "    model.eval()\n", "")), ("Start evaluate with model.eval()",)),
    "evaluate_tensor": (3, dict(evaluate=swap(C["evaluate"], "(scores, y).item()", "(scores, y)")), ("plain numbers",)),
    # Task 4 (these run --final, so they take longer)
    "keeps_last_weights": (4, dict(fit=swap(C["fit"], "                best_state = copy.deepcopy(model.state_dict())",
                                            "                best_state = model.state_dict()")),
                           ("Without deepcopy",)),
    "no_reset": (4, dict(fit=swap(C["fit"], "                waited = 0\n            else:", "            else:")),
                 ("Reset the count to 0",)),
    "fixed_dropout": (4, dict(LessonFinder=swap(C["LessonFinder"], "nn.Dropout(dropout)", "nn.Dropout(0.5)")),
                      ("nn.Dropout(dropout)",)),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    task, parts, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write_mistake(learner, task, **parts)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


def test_task4_needs_results_from_early_stopping(learner):
    start(learner, SLUG)
    sol.write_only(learner, 4, run=True)
    results = json.loads((learner / "work" / SLUG / "results.json").read_text())
    results["epochs_run"] = results["config"]["epochs"]
    (learner / "work" / SLUG / "results.json").write_text(json.dumps(results))
    commit_all(learner, "edited")
    r = check(learner)
    assert "the epoch limit stopped it, not early" in r.stdout, r.stdout


def test_final_runs_once(learner):
    start(learner, SLUG)
    sol.write_only(learner, 4, run=True)
    r = sol.run_script(learner, "--final")
    assert r.returncode == 1 and "already holds a held-out score" in r.stdout, r.stdout


TASK5_MISTAKES = {
    "keeps_invalid": dict(label_with_model=swap(C["label_with_model"],
                                                ' and item.get("id") in ids and item.get("lesson") in LABELS', "")),
    "one_per_question": dict(label_with_model=swap(C["label_with_model"], "range(0, len(questions), batch_size)",
                                                   "range(0, len(questions), 1)")
                             .replace("questions[start:start + batch_size]", "questions[start:start + 1]")),
    "no_schema": dict(label_with_model=swap(C["label_with_model"], ", response_format=LABEL_SCHEMA", "")),
    "json_loads": dict(label_with_model=swap(C["label_with_model"], "parse_json(reply)", "json.loads(reply)")),
    "agreement_over_ours": dict(agreement=swap(C["agreement"], "len(same) / len(shared)", "len(same) / len(ours)")),
    "mutates_rows": dict(add_labelled=swap(C["add_labelled"], "return rows + new_rows", "rows.extend(new_rows)\n    return rows")),
}
TASK5_MESSAGES = {"keeps_invalid": "isn't one of the eight", "one_per_question": "10 at a time",
                  "no_schema": "didn't send LABEL_SCHEMA", "json_loads": "parse_json(reply)",
                  "agreement_over_ours": "1 of 2, 0.5", "mutates_rows": "changed the rows it was given"}


@pytest.mark.parametrize("name", TASK5_MISTAKES)
def test_task5_mistakes_are_explained(learner, name):
    start(learner, SLUG)
    sol.write_mistake(learner, 5, **TASK5_MISTAKES[name])
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert TASK5_MESSAGES[name] in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "saves_objects": (dict(save_checkpoint=swap(C["save_checkpoint"], '"model": model.state_dict(), "optimizer": optimizer.state_dict()',
                                                '"model": model, "optimizer": optimizer')), "weights_only=True"),
    "no_optimizer_state": (dict(load_checkpoint=swap(C["load_checkpoint"], '    optimizer.load_state_dict(checkpoint["optimizer"])\n', "")),
                           "optimizer.load_state_dict"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    parts, message = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    sol.write_mistake(learner, 6, **parts)
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 6 (optional)" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-training-basics/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit_it": False}, "isn't committed yet"),
    "fake_model": ([call(model="course-model")] * 2, {}, "from a run on the course's fake model"),
    "rate_limited": ([call("error: quota exceeded", status=429)] * 3, {}, "429 is a free-tier rate limit"),
    "too_few": (sol.LIVE_CALLS[:1], {}, "this task needs at least 2"),
    "not_labels": ([call("Hello! How can I help?")] * 2, {}, "names a lesson"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write_only(learner, 5, run=True)
    if calls is not None:
        sol.write_live_run(learner, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_live_run_after_the_schema_fallback_passes(learner):
    """A model that refuses the JSON schema answers 400; chat() asks again without it. That run's
    record (400, 200, 400, 200: 4 calls) passes, with long fenced replies, as real models send."""
    long_reply = "```json\n" + json.dumps({"labels": [{"id": f"n{i:02d}", "lesson": "git-commits"}
                                                     for i in range(1, 11)]}) + "\n```"
    calls = [call("error: response_format not supported", status=400), call(long_reply[:300])] * 2
    start(learner, SLUG)
    sol.write_only(learner, 5, run=True)
    sol.write_live_run(learner, calls)
    r = check(learner)
    assert "✓ Task 5: Run it on a real model" in r.stdout, r.stdout
