"""Shared helpers for this module's task checks (not a test file itself).

The checks never train for long. They read what the learner committed (the loss logs, the
configs, the results and the LoRA adapter), run the learner's functions on a few examples, and
re-score the committed adapter on a slice of the held-out questions with the course's own copy
of the scoring code, so a record that doesn't come from the adapter fails. Models load from the
course's pinned cache (SmolLM2-135M and MiniLM), on the CPU, in float32.
"""

from __future__ import annotations

import importlib
import json
import math
import sys
from dataclasses import dataclass

from course.testing import FriendlyFailure, fail, git, git_ok, load_solution, work_dir, work_root

SLUG = "llm-finetune"
FILES = ("classifier.py", "lora.py", "evaluate.py", "merge.py", "dpo.py")
SMOLLM2 = "HuggingFaceTB/SmolLM2-135M"
SMOLLM2_REVISION = "93efa2f097d58c2a74874c7e644dbc9b0cee75a2"
MINILM = "sentence-transformers/all-MiniLM-L6-v2"
MINILM_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
LABELS = ["git-branches", "git-commits", "git-conflicts", "git-undo",
          "python-dicts", "python-errors", "python-functions", "python-testing"]
PROMPT = "Question: {question}\nReply with JSON naming the lesson that answers it.\nJSON:"
IGNORE = -100
SLICE = 16  # held-out questions the checks re-score (one batch, as evaluate.py's first)
AGREE = 13  # of SLICE: answers that must match the record (a different CPU may flip a close call)

# Lesson anchors
THREE_WAYS = "lesson.md#three-ways-to-fine-tune"
CLASSIFIER = "lesson.md#a-classifier-the-small-fast-option"
WHAT_LORA = "lesson.md#what-lora-trains"
COMPLETION = "lesson.md#loss-on-the-completion-only"
FORMAT = "lesson.md#the-same-format-in-training-and-use"
LOOP = "lesson.md#the-training-loop"
LOSS = "lesson.md#reading-the-loss"
FAIR = "lesson.md#evaluating-fairly"
ADAPTERS = "lesson.md#adapters-small-swappable-merged-or-not"
COMMIT = "lesson.md#what-to-commit-and-where-weights-go"
NOTEBOOKS = "lesson.md#gpu-notebooks-colab-and-kaggle"
QLORA = "lesson.md#qlora-4-bit-weights"
DPO = "lesson.md#dpo-learning-from-preferences"
BFLOAT16 = "lesson.md#the-bfloat16-trap-on-a-cpu"
FUNCTIONS = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"

TASK1 = "lesson.md#task-1-fine-tune-a-small-classifier-on-the-cpu"
TASK2 = "lesson.md#task-2-lora-on-smollm2-135m-with-loss-on-the-completion-only"
TASK3 = "lesson.md#task-3-evaluate-base-vs-tuned-on-held-out-data"
TASK4 = "lesson.md#task-4-save-and-merge-the-adapter"
TASK5 = "lesson.md#task-5-qlora-on-a-free-gpu"
TASK6 = "lesson.md#task-6-dpo-on-preference-pairs"

# Which task each function belongs to, for "not written yet" messages.
OWNER = {
    "load_classifier": 1, "encode": 1, "predict": 1, "accuracy": 1, "train_classifier": 1,
    "load_base": 2, "completion_for": 2, "build_example": 2, "add_lora": 2, "train_lora": 2,
    "few_shot_prefix": 3, "parse_lesson": 3, "score": 3, "evaluate": 3,
    "merge": 4, "load_merged": 4, "compare": 4,
    "sequence_logprob": 6, "dpo_loss": 6, "train_dpo": 6,
}
TASK_ANCHOR = {1: TASK1, 2: TASK2, 3: TASK3, 4: TASK4, 5: TASK5, 6: TASK6}
HOW = {  # how each committed file is made
    "classifier.json": "uv run python work/llm-finetune/classifier.py",
    "lora_config.json": "uv run python work/llm-finetune/lora.py",
    "lora_log.json": "uv run python work/llm-finetune/lora.py",
    "eval.json": "uv run python work/llm-finetune/evaluate.py",
    "merge.json": "uv run python work/llm-finetune/merge.py",
    "dpo_log.json": "uv run python work/llm-finetune/dpo.py",
}


# ---------------------------------------------------------------------------------------------
# The learner's files


def torch():
    """torch, with the course's thread count (the learner's code never sets one)."""
    import torch as t

    from course.embeddings import threads

    t.set_num_threads(threads())
    return t


def learner(filename: str):
    """The learner's work/llm-finetune/<filename>, freshly loaded. Its folder goes first on the
    path, so `from lora import ...` in evaluate.py finds the learner's own lora.py."""
    folder = str(work_dir())
    if folder in sys.path:
        sys.path.remove(folder)
    sys.path.insert(0, folder)
    for name in ("classifier", "lora", "evaluate", "merge", "dpo"):
        sys.modules.pop(name, None)
    importlib.invalidate_caches()
    torch()
    return load_solution(filename)


def function(module, name: str):
    func = getattr(module, name, None)
    if not callable(func):
        task = OWNER.get(name)
        where = getattr(module, "__file__", None) or "file"
        fail(f"I can't find a function called {name} in your {where.rsplit('/', 1)[-1]}. Keep "
             f"the starter's `def {name}(...)` line, at the left edge.",
             see=TASK_ANCHOR.get(task, FUNCTIONS))
    return func


def run(func, what: str, *args, **kwargs):
    """Call a learner function; "not written yet" and crashes become friendly failures."""
    name = getattr(func, "__name__", "function")
    task = OWNER.get(name)
    try:
        return func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet (Task {task}). Replace its `raise NotImplementedError` "
             "line with your code.", see=TASK_ANCHOR.get(task, FUNCTIONS))
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's code: explain, don't crash
        fail(f"{what} crashed with {type(exc).__name__}: {str(exc)[:400]}\nTry it yourself with "
             f"`uv run python -i {file_of(func)}` to see the whole error.", see=READING)


def file_of(func) -> str:
    """The learner's file a function comes from (load_solution names it learner_<stem>_<id>)."""
    module = getattr(func, "__module__", "") or ""
    stem = module.split("_")[1] if module.startswith("learner_") else module
    return f"work/{SLUG}/{stem if stem + '.py' in FILES else 'lora'}.py"


# ---------------------------------------------------------------------------------------------
# What's committed


def rel(name: str) -> str:
    return f"work/{SLUG}/{name}"


def committed(name: str) -> bool:
    return git_ok("cat-file", "-e", f"HEAD:{rel(name)}")


def committed_json(name: str, see: str) -> dict:
    """A JSON file as committed, with a kind message when it isn't there or isn't JSON."""
    make = HOW.get(name, "your script")
    if not committed(name):
        if (work_dir() / name).is_file():
            fail(f"{rel(name)} isn't committed yet, and the check reads what you committed. Run: "
                 f"git add {rel(name)} && git commit -m \"{name}\"", see=see)
        fail(f"There's no {rel(name)} yet. Run `{make}`, then commit the file it writes.", see=see)
    try:
        data = json.loads(git("show", f"HEAD:{rel(name)}"))
    except ValueError:
        data = None
    if not isinstance(data, dict):
        fail(f"The committed {rel(name)} isn't the JSON your script writes. Run `{make}` again "
             "and commit the new file (don't edit it by hand).", see=see)
    return data


def need_keys(data: dict, name: str, keys: dict, see: str) -> None:
    """Fail unless data has each key, with a value of the type given."""
    bad = [k for k, kind in keys.items()
           if k not in data or not isinstance(data[k], kind) or isinstance(data[k], bool)]
    if bad:
        fail(f"The committed {rel(name)} is missing {', '.join(bad)} (or has the wrong kind of "
             f"value there). Keep main() as the starter has it, run `{HOW.get(name)}` again, and "
             "commit the new file.", see=see)


def committed_files(folder: str) -> list[str]:
    out = git("ls-tree", "-r", "--name-only", "HEAD", "--", rel(folder) + "/", check=False)
    return [line for line in out.splitlines() if line.strip()]


def ignore_rule(path: str) -> tuple[str, str] | None:
    """(the .gitignore file, the pattern) of the rule that decides `path`, or None if no rule
    matches. A pattern starting with ! un-ignores the path."""
    out = git("check-ignore", "-v", "--no-index", path, check=False).strip()
    if not out:
        return None
    source, _line, pattern = out.split("\t", 1)[0].split(":", 2)
    return source, pattern


def ignored(path: str) -> bool:
    rule = ignore_rule(path)
    return rule is not None and not rule[1].startswith("!")


def check_kept_out(folder: str, what: str, see: str) -> None:
    """work/llm-finetune/.gitignore ignores `folder`/, and nothing in it is committed."""
    gitignore = rel(".gitignore")
    if not (work_root() / gitignore).is_file():
        fail(f"There's no {gitignore} yet. Make it, with one line, {folder}/, so Git never "
             f"commits {what}.", see=see)
    if not git_ok("cat-file", "-e", f"HEAD:{gitignore}"):
        fail(f"{gitignore} isn't committed yet. Run: git add {gitignore} && git commit -m "
             "\"Keep model files out of Git\"", see=see)
    for inside in (f"{folder}/model.safetensors", f"{folder}/config.json"):
        rule = ignore_rule(rel(inside))
        if rule is None or rule[1].startswith("!") or rule[0] != gitignore:
            fail(f"Your {gitignore} doesn't ignore {rel(inside)}. Add a line {folder}/ to it: "
                 f"the whole folder holds {what}, and its config and tokenizer files go with "
                 "the weights.", see=see)
    inside = committed_files(folder)
    if inside:
        fail(f"{rel(folder)}/ is committed ({', '.join(inside[:3])}). It holds {what}, which "
             f"don't belong in Git: run git rm -r --cached {rel(folder)} and commit. Your "
             ".gitignore keeps it out from then on.", see=see)


# ---------------------------------------------------------------------------------------------
# Numbers


def mean(xs) -> float:
    return sum(xs) / len(xs)


def windows(losses: list) -> tuple[int, float, float]:
    """(window, mean of the first window, mean of the last window): a quarter, at least 3."""
    n = max(3, len(losses) // 4)
    return n, mean(losses[:n]), mean(losses[-n:])


def numbers(values) -> bool:
    return isinstance(values, list) and bool(values) and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values)


def share(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1


# ---------------------------------------------------------------------------------------------
# The data and the models (the course's own copies)


def questions(split: str) -> list[dict]:
    from course.embeddings import load_finetune_questions

    return load_finetune_questions(split)


def smollm2():
    """A fresh SmolLM2-135M from the course's cache: (tokenizer, model), float32."""
    torch()
    from course.embeddings import load_smollm2

    return load_smollm2()


def with_adapter(adapter=None):
    """SmolLM2-135M with the learner's adapter folder on top: (tokenizer, model)."""
    from peft import PeftModel

    tokenizer, base = smollm2()
    folder = adapter or work_dir() / "adapter"
    try:
        return tokenizer, PeftModel.from_pretrained(base, str(folder))
    except Exception as exc:  # noqa: BLE001
        fail(f"Your adapter in {rel('adapter')}/ wouldn't load onto SmolLM2-135M "
             f"({type(exc).__name__}: {str(exc)[:200]}). Run `{HOW['lora_config.json']}` again: "
             "it saves the adapter with model.save_pretrained(ADAPTER).", see=TASK2)


def reference_prefix(train: list[dict], shots: int = 3) -> str:
    prefix = ""
    for lesson in sorted({row["lesson"] for row in train})[:shots]:
        row = next(r for r in train if r["lesson"] == lesson)
        prefix += PROMPT.format(question=row["question"]) + " " + json.dumps({"lesson": lesson})
        prefix += "\n\n"
    return prefix


def reference_generate(model, tokenizer, prompts: list[str], max_new_tokens: int = 16) -> list[str]:
    """As the starter's generate(): greedy, left-padded batches of 16."""
    t = torch()
    model.eval()
    tokenizer.padding_side = "left"
    texts = []
    for start in range(0, len(prompts), 16):
        batch = tokenizer(prompts[start:start + 16], return_tensors="pt", padding=True)
        with t.no_grad():
            out = model.generate(**batch, max_new_tokens=max_new_tokens, do_sample=False,
                                 pad_token_id=tokenizer.pad_token_id)
        texts += tokenizer.batch_decode(out[:, batch["input_ids"].shape[1]:],
                                        skip_special_tokens=True)
    tokenizer.padding_side = "right"
    return texts


def reference_parse(text: str):
    try:
        answer = json.loads(text.strip().split("\n")[0])
    except json.JSONDecodeError:
        return None
    return answer["lesson"] if isinstance(answer, dict) and isinstance(answer.get("lesson"), str) else None


def reference_answers(model, tokenizer, rows: list[dict], prefix: str = "",
                      prompt: str = PROMPT) -> dict:
    texts = reference_generate(model, tokenizer,
                               [prefix + prompt.format(question=r["question"]) for r in rows])
    return {row["id"]: reference_parse(text) for row, text in zip(rows, texts)}


def reference_example(tokenizer, question: str, lesson: str, max_length: int = 128) -> dict:
    prompt_ids = tokenizer(PROMPT.format(question=question))["input_ids"]
    completion = " " + json.dumps({"lesson": lesson}) + tokenizer.eos_token
    completion_ids = tokenizer(completion)["input_ids"]
    input_ids = (prompt_ids + completion_ids)[:max_length]
    labels = ([IGNORE] * len(prompt_ids) + completion_ids)[:max_length]
    padding = max_length - len(input_ids)
    return {"input_ids": input_ids + [tokenizer.pad_token_id] * padding,
            "attention_mask": [1] * len(input_ids) + [0] * padding,
            "labels": labels + [IGNORE] * padding}


@dataclass
class Swap:
    """Replace names in a loaded module for one check, and put them back after."""
    module: object
    names: dict

    def __enter__(self):
        self.saved = {name: getattr(self.module, name, None) for name in self.names}
        for name, value in self.names.items():
            setattr(self.module, name, value)
        return self

    def __exit__(self, *exc):
        for name, value in self.saved.items():
            setattr(self.module, name, value)
        return False
