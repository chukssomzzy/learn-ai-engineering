"""llm-finetune: the module's checks, the starters, the GPU notebook, and the lesson's examples.

Real training happens once per test run: the `artifacts` fixture runs the reference scripts with
short settings (sol.make_artifacts) under a file lock, so xdist workers share one set of results.
Mistake variants run the task checks in-process (`run_task`) on a workspace with those results,
each keeping every other part right, so the check for the mistaken task explains itself. The
GPU task is graded from the spike's real Colab T4 run (sol.gpu_record), since no GPU runs here.
"""

import ast
import importlib.util
import io
import json
import math
import re
import shutil
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
from filelock import FileLock
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_finetune as sol

from course.testing import FriendlyFailure

# Real models (PyTorch training here, embedding models in llm-retrieval-tuning) take a few GB
# each: run this file's tests on one worker, never beside the other heavy file's, or a 16 GB CI
# runner runs out of memory (platform.yml runs xdist with --dist loadgroup).
pytestmark = pytest.mark.xdist_group("heavy-models")

SLUG = "llm-finetune"
# The first test to need the short runs trains them when CI's cache of them is cold: about
# 10 minutes on CI, and a busy runner has run tests 2.4x slower, above the workflow's per-test cap.
TRAINING_TIMEOUT = 1800
MODULE = ROOT / "modules" / SLUG
LESSON = (MODULE / "lesson.md").read_text()
STARTER_NOTEBOOK = json.loads((MODULE / "starter/qlora.ipynb").read_text())
TITLES = ["Fine-tune a small classifier on the CPU",
          "LoRA on SmolLM2-135M, with loss on the completion only",
          "Evaluate base vs tuned on held-out data", "Save and merge the adapter",
          "QLoRA on a free GPU", "DPO on preference pairs"]


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


def quiet(func, *args, **kwargs):
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return func(*args, **kwargs)


# ---------------------------------------------------------------------------------------------
# Real training, once: the reference scripts with short settings


def artifacts_key() -> str:
    """Changes whenever the code that makes the artifacts, or the data, changes."""
    import hashlib
    import inspect

    parts = [*sol.SOLUTION.values(), inspect.getsource(sol.make_artifacts),
             (ROOT / "data/finetune-questions.jsonl").read_text()]
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:16]


@pytest.fixture(scope="session")
def artifacts():
    """A folder with what the reference scripts write and a learner commits (adapter/ and the
    JSON results), made once, whichever xdist worker gets there first. It's kept in the
    repo's .cache/ (ignored by Git), keyed on the code and the data, so a later run with the
    same code reuses it instead of training again."""
    shared = ROOT / ".cache" / "llm-finetune" / artifacts_key()
    done = shared / "work" / SLUG / "dpo_log.json"
    shared.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(shared) + ".lock"):
        if not done.is_file():
            import torch

            from course.embeddings import threads

            torch.set_num_threads(threads())
            shutil.rmtree(shared, ignore_errors=True)
            folder = shared / "work" / SLUG
            folder.mkdir(parents=True)
            (shared / "data").mkdir()
            shutil.copy(ROOT / "data/finetune-questions.jsonl", shared / "data")
            for name, text in sol.SOLUTION.items():
                (folder / name).write_text(text)
            quiet(sol.make_artifacts, folder)
    return shared / "work" / SLUG


# ---------------------------------------------------------------------------------------------
# Running the task checks in-process


@pytest.fixture(scope="module")
def module_dir_set():
    import os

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
def task_modules(checks):
    saved = sys.modules.get("_checks")
    sys.modules["_checks"] = checks
    try:
        modules = {}
        for f in sorted((MODULE / "tests").glob("test_task*.py")):
            spec = importlib.util.spec_from_file_location(f"llm_finetune_{f.stem}", f)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            modules[int(re.match(r"test_task(\d+)", f.stem).group(1))] = module
    finally:
        if saved is None:
            sys.modules.pop("_checks", None)
        else:
            sys.modules["_checks"] = saved
    return modules


@pytest.fixture
def workspace(tmp_path):
    """A learner's repo as far as the checks look: data/ and work/llm-finetune/ with the
    starters, committed."""
    shutil.copytree(MODULE / "starter", tmp_path / "work" / SLUG)
    (tmp_path / "data").mkdir()
    shutil.copy(ROOT / "data/finetune-questions.jsonl", tmp_path / "data")
    shutil.copy(ROOT / ".gitignore", tmp_path / ".gitignore")
    git(tmp_path, "init", "-q", "-b", "main")
    commit_all(tmp_path, "start")
    return tmp_path


def solved(workspace, artifacts, files=None, gpu=True, gitignore=sol.GITIGNORE,
           names=sol.ARTIFACTS):
    """Write the reference code (or the given versions), the .gitignore, the short runs' results
    and the GPU run into the workspace, and commit."""
    sol.write_code(workspace, files)
    (workspace / "work" / SLUG / ".gitignore").write_text(gitignore)
    sol.copy_artifacts(artifacts, workspace, names)
    if gpu:
        sol.write_gpu_run(workspace)
    commit_all(workspace, "solved")


def run_task(task_modules, workspace, monkeypatch, task, only=None):
    """Run one task's checks (or only the named ones). Returns [(test name, message or None)]."""
    monkeypatch.setenv("COURSE_WORK_ROOT", str(workspace))
    monkeypatch.setenv("COURSE_WORK_DIR", str(workspace / "work" / SLUG))
    monkeypatch.setenv("COURSE_MODULE_DIR", str(MODULE))
    results = []
    for name, func in vars(task_modules[task]).items():
        if not (name.startswith("test_") and callable(func)) or (only and name not in only):
            continue
        try:
            quiet(func)
            results.append((name, None))
        except FriendlyFailure as failure:
            results.append((name, failure.friendly))
    assert results, (task, only)
    return results


def messages(results):
    return [message for _, message in results if message is not None]


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE)
    assert [title for _, title in headings] == TITLES
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = int(re.match(r"test_task(\d+)_", f.name).group(1))
        assert ast.get_docstring(ast.parse(f.read_text())).strip() == TITLES[number - 1], f.name
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task6_dpo_on_preference_pairs.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):  # (skip_special_tokens is generate()'s, not pytest's)
        assert not re.search(r"pytest\.skip|mark\.skip|skipif|importorskip", f.read_text()), f.name


def test_starters_have_every_stub():
    want = {"classifier.py": ["load_classifier", "encode", "predict", "accuracy", "train_classifier"],
            "lora.py": ["load_base", "completion_for", "build_example", "add_lora", "train_lora"],
            "evaluate.py": ["few_shot_prefix", "parse_lesson", "score", "evaluate"],
            "merge.py": ["merge", "load_merged", "compare"],
            "dpo.py": ["sequence_logprob", "dpo_loss", "train_dpo"]}
    for name, functions in want.items():
        assert list(sol.STUBS[name]) == functions, name
        for stub in sol.STUBS[name].values():
            assert sol.STARTERS[name].count(stub) == 1
        assert "raise NotImplementedError" not in sol.SOLUTION[name]
        ast.parse(sol.SOLUTION[name])
    assert sorted(p.name for p in (MODULE / "starter").iterdir()) == sorted(
        [*sol.FILES, "qlora.ipynb"])


GUARD = 'if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file'


@pytest.mark.parametrize("name", sol.FILES)
def test_python_i_only_loads_the_file(name, workspace):
    """The lesson's `uv run python -i work/llm-finetune/<file>` opens the prompt without running
    main(): no NotImplementedError before the functions are written, and no training, scoring or
    merging (and no overwritten results) after."""
    import os
    import subprocess

    for text in (sol.STARTERS[name], sol.SOLUTION[name]):
        assert re.search(r"^import sys$", text, re.MULTILINE), name
        assert text.rstrip().endswith(f"{GUARD}\n    main()"), name
    env = {k: v for k, v in os.environ.items() if k != "PYTHONSTARTUP"}
    folder = workspace / "work" / SLUG
    r = subprocess.run([sys.executable, "-i", name], cwd=folder, stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    assert "Traceback" not in r.stderr and "NotImplementedError" not in r.stderr, r.stderr
    made = sorted(p.name for p in folder.iterdir() if p.name != "__pycache__")  # Python's own cache
    assert made == sorted([*sol.FILES, "qlora.ipynb"])


def test_starter_constants_match_the_course():
    """The training format, the models and the labels are the course's, character for character."""
    from course.embeddings import (SECOND_MODEL, SECOND_REVISION, SMOLLM2, SMOLLM2_REVISION,
                                   finetune_labels)

    authoring = (ROOT / "docs/AUTHORING.md").read_text()
    prompt = 'PROMPT = "Question: {question}\\nReply with JSON naming the lesson that answers it.\\nJSON:"'
    assert prompt in authoring
    lora, classifier = sol.STARTERS["lora.py"], sol.STARTERS["classifier.py"]
    assert prompt in lora
    assert f'MODEL = "{SMOLLM2}"' in lora and f'REVISION = "{SMOLLM2_REVISION}"' in lora
    assert f'MODEL = "{SECOND_MODEL}"' in classifier and f'REVISION = "{SECOND_REVISION}"' in classifier
    labels = next(node.value for node in ast.parse(classifier).body if isinstance(node, ast.Assign)
                  and getattr(node.targets[0], "id", "") == "LABELS")
    assert ast.literal_eval(labels) == finetune_labels()
    checks_text = (MODULE / "tests/_checks.py").read_text()
    assert prompt.split(" = ", 1)[1] in checks_text
    assert "dtype=torch.float32" in sol.CODE["lora.py"]["load_base"]


def test_notebook_pins_data_and_format():
    import hashlib

    code = "\n".join("".join(c["source"]) for c in STARTER_NOTEBOOK["cells"]
                     if c["cell_type"] == "code")
    assert ('%pip install -q transformers==5.27.1 peft==0.22.0 trl==1.20.0 bitsandbytes==0.51.0 '
            'accelerate==1.16.0 datasets==5.2.0') in code
    assert ('%pip install -q transformers==5.27.1 peft==0.22.0 trl==1.20.0 bitsandbytes==0.51.0 '
            'accelerate==1.16.0 datasets==5.2.0') in (ROOT / "docs/AUTHORING.md").read_text()
    digest = hashlib.sha256((ROOT / "data/finetune-questions.jsonl").read_bytes()).hexdigest()
    assert f'DATA_SHA256 = "{digest}"' in code
    assert 'REPO = "HuggingFaceTB/SmolLM2-1.7B"' in code
    assert 'REVISION = "effd688a12921b4cc83e3312b6feb579f70f9c71"' in code
    assert 'PROMPT = "Question: {question}\\nReply with JSON naming the lesson that answers it.\\nJSON:"' in code
    assert '" " + json.dumps({"lesson": row["lesson"]}) + tokenizer.eos_token' in code
    assert "fp16=True" not in code and "bf16" not in code  # the learner writes the config
    assert all(not c.get("outputs") for c in STARTER_NOTEBOOK["cells"] if c["cell_type"] == "code")


def test_filled_notebook_parses_and_prints_what_the_record_says():
    """Every TODO is filled by the reference; each cell's code parses; the outputs the test
    notebook carries are the cells' own print lines."""
    starter = "\n".join("".join(c["source"]) for c in STARTER_NOTEBOOK["cells"])
    for old, _ in sol.FILLED:
        assert starter.count(old) == 1, old
    notebook = sol.filled_notebook()
    code_cells = [c for c in notebook["cells"] if c["cell_type"] == "code"]
    assert len(code_cells) == 8
    for number, cell in enumerate(code_cells, 1):
        text = "".join(cell["source"])
        assert text.startswith(f"# {number}."), number
        ast.parse("\n".join(line for line in text.splitlines() if not line.startswith("%")))
    code = "\n".join("".join(c["source"]) for c in code_cells)
    assert " = ...  # TODO" not in code and "NotImplementedError" not in code
    for line in ('print("GPU:", torch.cuda.get_device_name(0), "| torch", torch.__version__)',
                 'print(f"{len(rows)} questions: {len(train)} train, {len(held_out)} held out")',
                 "print(f\"base, zero-shot: valid JSON {base_zero_shot['valid_json']:.1%}, right lesson {base_zero_shot['lesson_accuracy']:.1%}\")",
                 "print(f\"base, 3-shot:    valid JSON {base['valid_json']:.1%}, right lesson {base['lesson_accuracy']:.1%}\")",
                 'print(f"trained {steps} steps in {train_seconds} s; peak GPU memory {peak_gpu_gb} GB")',
                 'print("losses:", losses)', 'print(f"last loss: {losses[-1]}")',
                 "print(f\"tuned:           valid JSON {tuned['valid_json']:.1%}, right lesson {tuned['lesson_accuracy']:.1%}\")"):
        assert line in code, line


def test_lesson_headings_that_course_testing_links_to_exist():
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors

    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name


def test_lesson_links_only_released_modules():
    """Modules 40-44 are built at the same time: the lesson names them, never links them."""
    assert not re.search(r"\]\((?:\.\./)?(?:llm-open-models|llm-training-basics|llm-finetune-data"
                         r"|llm-multimodal)", LESSON)
    for number in range(40, 45):
        assert f"module {number}" not in LESSON.lower()


def test_curriculum_entry():
    import tomllib

    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert entry["requires"] == ["llm-finetune-data"]
    assert entry["track"] == "LLM application engineering"
    assert entry["needs_models"] == ["smollm2", "second-embedder"]
    assert entry["check_timeout"] >= 300
    assert "live" not in entry  # the GPU run is this module's real run (expect_gpu_run)


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS

    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"


def test_gitignore_keeps_weights_out_and_the_adapter_in(tmp_path):
    """The reference .gitignore and the course's root one: the folders of weights are ignored by
    the module's own file, the adapter by neither."""
    repo = tmp_path / "repo"
    (repo / "work" / SLUG).mkdir(parents=True)
    shutil.copy(ROOT / ".gitignore", repo / ".gitignore")
    (repo / "work" / SLUG / ".gitignore").write_text(sol.GITIGNORE)
    git(repo, "init", "-q")

    def rule(path):
        out = git(repo, "check-ignore", "-v", "--no-index", path, check=False).strip()
        return out.split("\t")[0] if out else None

    for folder in ("classifier", "merged"):
        for name in ("model.safetensors", "config.json", "tokenizer.json"):
            assert rule(f"work/{SLUG}/{folder}/{name}").startswith(f"work/{SLUG}/.gitignore:"), name
    adapter = rule(f"work/{SLUG}/adapter/adapter_model.safetensors")
    assert adapter is not None and adapter.split(":", 2)[2].startswith("!")
    assert rule(f"work/{SLUG}/adapter/adapter_config.json") is None
    for name in ("eval.json", "qlora.ipynb", "gpu_run.json", "lora.py"):
        assert rule(f"work/{SLUG}/{name}") is None


# ---------------------------------------------------------------------------------------------
# The GPU run (Task 5), from the spike's real T4 record: no models needed


def test_spikes_gpu_run_passes_task5(task_modules, workspace, monkeypatch):
    sol.write_gpu_run(workspace)
    commit_all(workspace, "gpu run")
    assert messages(run_task(task_modules, workspace, monkeypatch, 5)) == []


def test_gpu_notebook_written_with_spaces_passes_task5(task_modules, workspace, monkeypatch):
    """`load_in_4bit = True` and `LoraConfig (...)`, spaced out, are the same code."""
    fills = [(todo, code.replace("load_in_4bit=True", "load_in_4bit = True")
              .replace("LoraConfig(", "LoraConfig (")) for todo, code in sol.FILLED]
    assert any("load_in_4bit = True" in code for _, code in fills)
    sol.write_gpu_run(workspace, notebook=sol.ran_notebook(fills=fills))
    commit_all(workspace, "gpu run")
    assert messages(run_task(task_modules, workspace, monkeypatch, 5)) == []


GPU_MISTAKES = {
    "TODOs left in": (dict(notebook=lambda: sol.ran_notebook(fills=sol.FILLED[1:])),
                      "still has TODOs to fill in (quant)"),
    "saved without outputs": (dict(notebook=lambda: sol.filled_notebook()), "has no outputs"),
    "record typed by hand": (dict(record=lambda: sol.gpu_record(tuned={"valid_json": 1.0, "lesson_accuracy": 0.77}),
                                  notebook=lambda: sol.ran_notebook()),
                             "doesn't match the committed notebook's outputs"),
    "run on a CPU": (dict(record=lambda: sol.gpu_record(gpu="cpu")), "isn't an NVIDIA GPU"),
    "another model": (dict(record=lambda: sol.gpu_record(model="Qwen/Qwen2.5-1.5B-Instruct",
                                                         parameters=1543714304)),
                      "this task uses HuggingFaceTB/SmolLM2-1.7B"),
    "tuned barely beats base": (dict(record=lambda: sol.gpu_record(tuned={"valid_json": 0.99, "lesson_accuracy": 0.25})),
                                "beat the base by at least 20 points"),
    "another prompt": (dict(notebook=lambda: sol.ran_notebook(fills=[*sol.FILLED, (
        "Reply with JSON naming the lesson that answers it.", "Which lesson? Reply in JSON.")])),
        "doesn't use the course's PROMPT"),
}


@pytest.mark.parametrize("name", GPU_MISTAKES)
def test_gpu_run_mistakes_are_explained(name, task_modules, workspace, monkeypatch):
    parts, expected = GPU_MISTAKES[name]
    record = parts["record"]() if "record" in parts else sol.gpu_record()
    notebook = parts["notebook"]() if "notebook" in parts else sol.ran_notebook(record)
    sol.write_gpu_run(workspace, record, notebook)
    commit_all(workspace, "gpu run")
    found = messages(run_task(task_modules, workspace, monkeypatch, 5))
    assert any(expected in m for m in found), (name, found)


def test_gpu_files_on_disk_but_not_committed(task_modules, workspace, monkeypatch):
    sol.write_gpu_run(workspace)
    found = messages(run_task(task_modules, workspace, monkeypatch, 5))
    assert any("isn't committed yet" in m for m in found), found


# ---------------------------------------------------------------------------------------------
# Small checks that load models but train nothing


def test_unwritten_starter_is_explained(task_modules, workspace, monkeypatch):
    found = messages(run_task(task_modules, workspace, monkeypatch, 1, only=["test_load_classifier"]))
    assert any("load_classifier() isn't written yet (Task 1)" in m for m in found), found
    found = messages(run_task(task_modules, workspace, monkeypatch, 3, only=["test_parse_lesson"]))
    assert any("parse_lesson() isn't written yet (Task 3)" in m for m in found), found


def write_one(workspace, file, **parts):
    sol.write_code(workspace, {file: sol.build(file, **parts)})


SMALL_MISTAKES = {
    # Task 1
    "labels not named": (1, "test_load_classifier", "classifier.py", "load_classifier",
                         "id2label=dict(enumerate(LABELS)), label2id={label: i for i, label in enumerate(LABELS)})",
                         ")", "not after LABELS"),
    "no truncation": (1, "test_encode_and_predict", "classifier.py", "encode",
                      "truncation=True, max_length=MAX_LENGTH,", "", "cut it at MAX_LENGTH"),
    "accuracy as a count": (1, "test_accuracy", "classifier.py", "accuracy",
                            "return right / len(rows)", "return right", "the model picks"),
    "after scored on train": (1, "test_train_classifier_runs", "classifier.py", "train_classifier",
                              "after = accuracy(model, tokenizer, held_out)",
                              "after = accuracy(model, tokenizer, train)", "Measure both accuracies"),
    # Task 2
    "bfloat16 load": (2, "test_load_base", "lora.py", "load_base", ", dtype=torch.float32)", ")",
                      "Pass dtype=torch.float32"),
    "no end-of-text token": (2, "test_build_example_masks_the_prompt_and_the_padding", "lora.py",
                             "completion_for", " + tokenizer.eos_token", "", "end-of-text token"),
    "no space": (2, "test_build_example_masks_the_prompt_and_the_padding", "lora.py",
                 "completion_for", 'return " " + ', "return ", "starts with a space"),
    "prompt not masked": (2, "test_build_example_masks_the_prompt_and_the_padding", "lora.py",
                          "build_example", "labels = ([IGNORE] * len(prompt_ids) + completion_ids)[:max_length]",
                          "labels = (prompt_ids + completion_ids)[:max_length]", "labels the prompt's tokens"),
    "padding labelled": (2, "test_build_example_masks_the_prompt_and_the_padding", "lora.py",
                         "build_example", '"labels": labels + [IGNORE] * padding',
                         '"labels": labels + [tokenizer.pad_token_id] * padding', "labels the padding"),
    "no padding": (2, "test_build_example_masks_the_prompt_and_the_padding", "lora.py",
                   "build_example", "padding = max_length - len(input_ids)", "padding = 0",
                   "exactly max_length"),
    "default target modules": (2, "test_add_lora_trains_only_the_lora_matrices", "lora.py", "add_lora",
                               "target_modules=TARGET_MODULES, ", "", "not on TARGET_MODULES"),
    "no optimizer step": (2, "test_train_lora_runs_and_changes_only_lora", "lora.py", "train_lora",
                          "        optimizer.step()\n", "", "haven't changed"),
    "loss on the whole text": (2, "test_train_lora_runs_and_changes_only_lora", "lora.py", "train_lora",
                               "loss = model(**batch).loss",
                               'loss = model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"], '
                               'labels=batch["input_ids"]).loss', "the loss on the whole text"),
    # Task 3
    "one new line between examples": (3, "test_few_shot_prefix", "evaluate.py", "few_shot_prefix",
                                      'prefix += "\\n\\n"', 'prefix += "\\n"', "needs a blank line"),
    "eos in the examples": (3, "test_few_shot_prefix", "evaluate.py", "few_shot_prefix",
                            'prefix += "\\n\\n"', 'prefix += "<|endoftext|>\\n\\n"', "end-of-text token"),
    "parse the whole text": (3, "test_parse_lesson", "evaluate.py", "parse_lesson",
                             'line = text.strip().split("\\n")[0]', "line = text", "first line"),
    "score ignores the prompt": (3, "test_score_asks_in_the_training_format", "evaluate.py", "score",
                                 "prefix + prompt.format(", "prefix + PROMPT.format(",
                                 "didn't use the prompt it was given"),
    "score without the prefix": (3, "test_score_asks_in_the_training_format", "evaluate.py", "score",
                                 "[prefix + prompt.format(", "[prompt.format(", "prefix + prompt.format"),
    "evaluate without other prompt": (3, "test_evaluate_scores_four_ways", "evaluate.py", "evaluate",
                                      "prompt=OTHER_PROMPT)", ")", "OTHER_PROMPT"),
    "evaluate scores train": (3, "test_evaluate_scores_four_ways", "evaluate.py", "evaluate",
                              'results["tuned"] = score(tuned, tokenizer, held_out)',
                              'results["tuned"] = score(tuned, tokenizer, train)', "other rows than held_out"),
    # Task 6
    "dpo without beta": (6, "test_dpo_loss", "dpo.py", "dpo_loss",
                         "    chosen_reward = beta * (policy_chosen - ref_chosen)\n    rejected_reward = beta * (policy_rejected - ref_rejected)",
                         "    chosen_reward = policy_chosen - ref_chosen\n    rejected_reward = policy_rejected - ref_rejected",
                         "leave out beta"),
    "logprob not shifted": (6, "test_sequence_logprob", "dpo.py", "sequence_logprob",
                            "    logits = logits[:, :-1]  # the prediction at position i is for the token at i + 1\n    labels = batch[\"labels\"][:, 1:]",
                            "    labels = batch[\"labels\"]", "Shift by one"),
}


@pytest.mark.parametrize("name", SMALL_MISTAKES)
def test_likely_mistake_gets_its_own_message(name, task_modules, workspace, monkeypatch):
    task, test, file, function, old, new, expected = SMALL_MISTAKES[name]
    write_one(workspace, file, **{function: swap(sol.CODE[file][function], old, new)})
    found = messages(run_task(task_modules, workspace, monkeypatch, task, only=[test]))
    assert any(expected in m for m in found), (name, found)


def test_sequence_logprob_with_cross_entropy_passes(task_modules, workspace, monkeypatch):
    """The same sum through F.cross_entropy differs only by float rounding (about 0.001)."""
    code = swap(sol.CODE["dpo.py"]["sequence_logprob"],
                """    mask = labels != -100
    logprobs = torch.log_softmax(logits, dim=-1)
    picked = torch.gather(logprobs, 2, labels.clamp(min=0).unsqueeze(-1)).squeeze(-1)
    return (picked * mask).sum(dim=-1)""",
                """    losses = F.cross_entropy(logits.transpose(1, 2), labels, ignore_index=-100,
                             reduction="none")
    return -losses.sum(dim=-1)""")
    write_one(workspace, "dpo.py", sequence_logprob=code)
    assert messages(run_task(task_modules, workspace, monkeypatch, 6, only=["test_sequence_logprob"])) == []


def test_reference_functions_pass_their_small_checks(task_modules, workspace, monkeypatch):
    sol.write_code(workspace)
    for task, only in ((1, ["test_load_classifier", "test_encode_and_predict", "test_accuracy",
                            "test_train_classifier_runs"]),
                       (2, ["test_load_base", "test_build_example_masks_the_prompt_and_the_padding",
                            "test_add_lora_trains_only_the_lora_matrices",
                            "test_train_lora_runs_and_changes_only_lora"]),
                       (3, ["test_few_shot_prefix", "test_parse_lesson",
                            "test_score_asks_in_the_training_format", "test_evaluate_scores_four_ways"]),
                       (6, ["test_dpo_loss", "test_sequence_logprob"])):
        assert messages(run_task(task_modules, workspace, monkeypatch, task, only)) == [], task


# ---------------------------------------------------------------------------------------------
# With the short runs' results


@pytest.mark.timeout(TRAINING_TIMEOUT)
def test_reference_solution_passes_every_task(learner, artifacts):
    start(learner, SLUG)
    sol.solve(learner, artifacts)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 5: QLoRA on a free GPU" in r.stdout
    assert "Task 6 (optional): DPO on preference pairs" in r.stdout


TASK_FILES = {1: ("classifier.py",), 2: ("lora.py",), 3: ("evaluate.py",), 4: ("merge.py",)}
TASK_RESULTS = {1: ("classifier.json",), 2: ("adapter", "lora_config.json", "lora_log.json"),
                3: ("eval.json",), 4: ("merge.json",)}


@pytest.mark.timeout(TRAINING_TIMEOUT)
@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_each_task_version_passes_its_own_task(n, task_modules, workspace, monkeypatch, artifacts):
    """The project builds up task by task: tasks 1..n done pass; task n + 1 doesn't yet."""
    files = {name: sol.STARTERS[name] for task in range(n + 1, 7) for name in TASK_FILES.get(task, ())}
    names = [name for task in range(1, n + 1) for name in TASK_RESULTS[task]]
    gitignore = sol.GITIGNORE if n >= 4 else "classifier/\n"
    solved(workspace, artifacts, files=files, gpu=False, gitignore=gitignore, names=names)
    assert messages(run_task(task_modules, workspace, monkeypatch, n)) == [], n
    assert messages(run_task(task_modules, workspace, monkeypatch, n + 1)), n


@pytest.mark.timeout(TRAINING_TIMEOUT)
def test_reference_passes_task6_in_process(task_modules, workspace, monkeypatch, artifacts):
    solved(workspace, artifacts)
    assert messages(run_task(task_modules, workspace, monkeypatch, 6)) == []


def edit_json(workspace, name, change):
    path = workspace / "work" / SLUG / name
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))
    commit_all(workspace, f"edit {name}")


@pytest.mark.timeout(TRAINING_TIMEOUT)
def test_classifier_mistakes(task_modules, workspace, monkeypatch, artifacts):
    solved(workspace, artifacts, gitignore="merged/\n")
    found = messages(run_task(task_modules, workspace, monkeypatch, 1,
                              only=["test_weights_stay_out_of_git"]))
    assert any("doesn't ignore work/llm-finetune/classifier/model.safetensors" in m for m in found), found
    (workspace / "work" / SLUG / ".gitignore").write_text(sol.GITIGNORE)
    commit_all(workspace, "gitignore")
    edit_json(workspace, "classifier.json", lambda d: d.update(after=d["before"] + 0.05))
    found = messages(run_task(task_modules, workspace, monkeypatch, 1, only=["test_results_are_committed"]))
    assert any("it should reach at least 40%" in m for m in found), found
    edit_json(workspace, "classifier.json", lambda d: d.update(loss_log=[2.0] * d["steps"]))
    found = messages(run_task(task_modules, workspace, monkeypatch, 1, only=["test_results_are_committed"]))
    assert any("the loss didn't fall" in m for m in found), found


@pytest.mark.timeout(TRAINING_TIMEOUT)
def test_lora_artifact_mistakes(task_modules, workspace, monkeypatch, artifacts):
    solved(workspace, artifacts, gitignore=sol.GITIGNORE + "*.safetensors\n")
    found = messages(run_task(task_modules, workspace, monkeypatch, 2,
                              only=["test_adapter_is_committed_and_not_ignored"]))
    assert any("!adapter/adapter_model.safetensors" in m for m in found), found
    (workspace / "work" / SLUG / ".gitignore").write_text(sol.GITIGNORE)
    commit_all(workspace, "gitignore")
    edit_json(workspace, "lora_config.json", lambda d: d.update(r=16))
    found = messages(run_task(task_modules, workspace, monkeypatch, 2,
                              only=["test_config_and_loss_log_are_committed"]))
    assert any("wasn't made with the settings in lora_config.json" in m for m in found), found


@pytest.mark.timeout(TRAINING_TIMEOUT)
def test_eval_record_mistakes(task_modules, workspace, monkeypatch, artifacts):
    solved(workspace, artifacts)
    ids = json.loads((artifacts / "eval.json").read_text())["held_out_ids"]

    def rewrite(d):  # a hand-edited score: the answers no longer add up to it
        d["tuned"]["lesson_accuracy"] = 0.9

    edit_json(workspace, "eval.json", rewrite)
    found = messages(run_task(task_modules, workspace, monkeypatch, 3,
                              only=["test_eval_record_is_committed_and_tuned_beats_base"]))
    assert any("don't match its own answers" in m for m in found), found

    def other_adapter(d):  # answers that didn't come from the committed adapter
        d["tuned"] = dict(d["base_three_shot"])

    shutil.copy(artifacts / "eval.json", workspace / "work" / SLUG / "eval.json")
    edit_json(workspace, "eval.json", other_adapter)
    found = messages(run_task(task_modules, workspace, monkeypatch, 3,
                              only=["test_the_committed_adapter_gives_the_recorded_answers"]))
    assert any("didn't come from this adapter" in m for m in found), found
    assert len(ids) == 87


@pytest.mark.timeout(TRAINING_TIMEOUT)
def test_merge_mistakes(task_modules, workspace, monkeypatch, artifacts):
    unmerged = swap(sol.CODE["merge.py"]["merge"], "merged = tuned.merge_and_unload()", "merged = tuned")
    solved(workspace, artifacts, files={"merge.py": sol.build("merge.py", merge=unmerged)},
           gitignore="classifier/\n")
    found = messages(run_task(task_modules, workspace, monkeypatch, 4))
    assert any("doesn't ignore work/llm-finetune/merged/model.safetensors" in m for m in found), found
    assert any("still has LoRA layers" in m for m in found), found


@pytest.mark.timeout(TRAINING_TIMEOUT)
def test_dpo_log_that_never_learned(task_modules, workspace, monkeypatch, artifacts):
    solved(workspace, artifacts)
    edit_json(workspace, "dpo_log.json", lambda d: d.update(loss_log=[0.6931] * d["steps"]))
    found = messages(run_task(task_modules, workspace, monkeypatch, 6, only=["test_dpo_log_is_committed"]))
    assert any("not below log 2" in m for m in found), found


@pytest.mark.timeout(TRAINING_TIMEOUT)
def test_short_runs_clear_the_thresholds_with_room(artifacts):
    """The short settings the tests train with still clear every threshold comfortably, so a
    slower or different CPU won't flip them."""
    classifier = json.loads((artifacts / "classifier.json").read_text())
    assert classifier["after"] >= 0.5 and classifier["after"] - classifier["before"] >= 0.35
    scores = json.loads((artifacts / "eval.json").read_text())
    assert scores["tuned"]["lesson_accuracy"] >= scores["base_three_shot"]["lesson_accuracy"] + 0.3
    dpo = json.loads((artifacts / "dpo_log.json").read_text())
    n = max(3, len(dpo["loss_log"]) // 4)
    assert sum(dpo["reward_accuracy_log"][-n:]) / n > 0.6
    assert sum(dpo["loss_log"][-n:]) / n < math.log(2) - 0.01 - 0.02  # Task 6's bar, with room


# ---------------------------------------------------------------------------------------------
# The lesson's examples


def lesson_session(workspace):
    """The names a learner has at the prompt: the reference files, loaded from the workspace."""
    folder = workspace / "work" / SLUG
    env = {}
    saved = list(sys.path)
    sys.path.insert(0, str(folder))
    try:
        for name in ("classifier", "lora", "evaluate", "dpo"):
            sys.modules.pop(name, None)
        for name in ("lora.py", "evaluate.py", "dpo.py"):
            module = {"__name__": f"lesson_{name[:-3]}", "__file__": str(folder / name)}
            exec(compile((folder / name).read_text(), name, "exec"), module)  # noqa: S102
            env.update({k: v for k, v in module.items() if not k.startswith("__")})
    finally:
        sys.path[:] = saved
        for name in ("classifier", "lora", "evaluate", "dpo"):
            sys.modules.pop(name, None)
    return env


def test_lesson_examples(workspace):
    """Every `>>>` block of the lesson, run against the reference code, prints what the lesson shows."""
    import torch

    from course.embeddings import threads

    torch.set_num_threads(threads())
    sol.write_code(workspace)
    blocks = []  # every ```python block that starts with >>>, indented ones (in a list) too
    for indent, body in re.findall(r"^( *)```python\n(.*?)^\1```", LESSON, re.DOTALL | re.MULTILINE):
        lines = [line[len(indent):] for line in body.splitlines()]
        if lines and lines[0].startswith(">>> "):
            blocks.append("\n".join(lines) + "\n")
    assert len(blocks) >= 7, len(blocks)
    env = lesson_session(workspace)
    for block in blocks:
        statements, shown = [], []
        for line in block.splitlines():
            if line.startswith(">>> ") or line == ">>>":
                statements.append([line[4:]])
            elif line.startswith("... ") or line == "...":
                statements[-1].append(line[4:])
            else:
                shown.append(line)
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            for lines in statements:
                code = "\n".join(lines)
                try:
                    value = eval(compile(code, "<lesson>", "eval"), env)  # noqa: S307 - our lesson
                    if value is not None:
                        print(repr(value))
                except SyntaxError:
                    exec(compile(code + "\n", "<lesson>", "exec"), env)  # noqa: S102 - our lesson
        assert out.getvalue().rstrip("\n") == "\n".join(shown).rstrip("\n"), block


def test_lesson_numbers_match_the_records():
    """The lesson's headline numbers are the full-length runs' (recorded here when they ran)."""
    for text in ("9.2 % (a random head", "**65.5 %**", "921,600", "95 seconds", "0.0%           0.0%",
                 "79.3%           6.9%", "100.0%          65.5%", "65.5%          40.2%",
                 "538 MB", "3.7 MB", "67.8 %", "48.3 %", "8.0 % right"):
        assert text in LESSON, text
