"""Shared helpers for this module's task checks (not a test file itself).

The learner builds a training set for the lesson finder in work/llm-finetune-data/prepare.py.
The checks call their functions on small examples written here, then on the real files
(raw.jsonl and the course's held-out questions), and compare each result with the reference
computed here, in the same run. Anything that talks to a model talks to the course's fake model
server (src/course/fake_llm.py, with this module's fake_llm.json), on a free port. No real model
is ever called, and nothing here needs PyTorch.
"""

from __future__ import annotations

import contextlib
import json
import os
import random
import re
import subprocess

from course.testing import FriendlyFailure, expect, fail, fake_llm, load_solution, module_dir, work_dir, work_root

FILE = "prepare.py"
SLUG = "llm-finetune-data"
KEY = "course-test-key"
MODEL = "course-model"

LESSONS = ("git-branches", "git-commits", "git-conflicts", "git-undo",
           "python-dicts", "python-errors", "python-functions", "python-testing")
CHOICES = ("rag", "fine-tune", "prompting")
MIN_WORDS = 4
MAX_WORDS = 30
SEED = 42
VALIDATION_SHARE = 0.1
WEAKEST = 3
PER_LESSON = 8
SEEDS = 3
PROMPT = "Question: {question}\nReply with JSON naming the lesson that answers it.\nJSON:"
REASONS = ("too_short", "unknown_lesson", "markup", "personal_data", "held_out",
           "exact_duplicate", "normalised_duplicate")
GENERATED_REASONS = ("not_json", "schema", "wrong_lesson", "length", "held_out", "duplicate")
MARKUP = re.compile(r"</?[a-zA-Z][^>]*>|&[a-z]+;|&#\d+;|\*\*|\]\(")
PERSONAL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?\d[\d ()-]{7,}\d")

# Lesson anchors
CHOOSING = "lesson.md#fine-tune-rag-or-a-better-prompt"
FINE_TUNING = "lesson.md#what-fine-tuning-changes"
RAG = "lesson.md#when-rag-is-better"
PROMPTING = "lesson.md#prompting-first"
FINDER = "lesson.md#the-lesson-finder"
CLEANING = "lesson.md#cleaning"
ON_THEIR_OWN = "lesson.md#rows-no-good-on-their-own"
DUPLICATES = "lesson.md#duplicates-exact-normalised-and-near"
LEAKAGE = "lesson.md#leakage"
SPLITS = "lesson.md#splits-train-validation-and-held-out"
SYNTHETIC = "lesson.md#synthetic-data"
FILTERING = "lesson.md#filtering-what-the-model-wrote"
RISKS = "lesson.md#the-risks"
FORMATS = "lesson.md#training-formats"
PROMPT_COMPLETION = "lesson.md#prompt-and-completion"
SAME_FORMAT = "lesson.md#the-same-format-in-training-and-use"
CARDS = "lesson.md#data-cards"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
REAL = "lesson.md#real-models"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-decide-rag-or-fine-tune-for-three-cases"
TASK2 = "lesson.md#task-2-clean-and-deduplicate"
TASK3 = "lesson.md#task-3-split-them"
TASK4 = "lesson.md#task-4-generate-and-filter-extra-examples"
TASK5 = "lesson.md#task-5-save-the-data-in-one-training-format"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-write-a-data-card"

# Ready-made names the starter gives, and the constants that must keep their values.
GIVEN = ("CASES", "GENERATE_PROMPT", "QUESTIONS", "REASONS", "GENERATED_REASONS", "MARKUP",
         "PERSONAL", "load_jsonl", "load_held_out", "chat", "build", "save", "main")
CONSTANTS = {"LESSONS": LESSONS, "CHOICES": CHOICES, "MIN_WORDS": MIN_WORDS,
             "MAX_WORDS": MAX_WORDS, "SEED": SEED, "VALIDATION_SHARE": VALIDATION_SHARE,
             "WEAKEST": WEAKEST, "PER_LESSON": PER_LESSON, "SEEDS": SEEDS, "PROMPT": PROMPT}


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load prepare.py fresh, and make sure the ready-made parts are as the starter has them."""
    module = load_solution(FILE)
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your prepare.py has no {name}. It came with the starter file: keep it as it was. "
                 "(The starter is modules/llm-finetune-data/starter/prepare.py, if you want to "
                 "look at it.)", see=PROJECT)
    for name, value in CONSTANTS.items():
        if getattr(module, name, None) != value:
            why = ("It's the training format that \"Fine-tune an open model\" uses, character for "
                   "character." if name == "PROMPT" else
                   "A new seed makes a new split." if name == "SEED" else
                   "The checks and the lesson's numbers use that value.")
            fail(f"Keep {name} as the starter has it: {value!r} (yours: "
                 f"{getattr(module, name, None)!r}). {why}", see=PROJECT)
    starter = (module_dir() / "starter" / FILE).read_text()
    given_prompt = re.search(r'GENERATE_PROMPT = """(.*?)"""', starter, re.DOTALL).group(1)
    if module.GENERATE_PROMPT != given_prompt:
        fail("Keep GENERATE_PROMPT as the starter has it: the course's fake model finds the "
             "lesson by its line \"Lesson: <the lesson>\".", see=TASK4)
    return module


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        source = (work_dir() / FILE).read_text()
        if re.search(rf"^[ \t]+def {name}\(", source, re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                 f"code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your prepare.py. Keep the "
             f"`def {name}(...)` line from the starter file, spelled exactly like that.",
             see=FUNCTIONS_SECTION)
    return func


def run(module, name, *args, task, see, **kwargs):
    """Call one of the learner's functions; "not written yet" and crashes become kind messages."""
    func = get_function(module, name)
    shown = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    try:
        return func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet. {task} asks you to replace its "
             "`raise NotImplementedError` line with your code.", see=see)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"{name}({shown}) crashed with {type(err).__name__}: {err}. Try the same call at the "
             "prompt, `uv run python -i work/llm-finetune-data/prepare.py`, to see the whole "
             "traceback.", see=READING if isinstance(err, (KeyError, TypeError)) else see)


def short(value) -> str:
    text = repr(value)
    return text if len(text) <= 70 else text[:67] + "..."


def pair(got, name, call, see):
    """got must be two values, (a, b), as a tuple or a list."""
    if not (isinstance(got, (tuple, list)) and len(got) == 2):
        fail(f"{call} should give back two values, so that `a, b = {call}` works, but it gave "
             f"back {short(got)}. End {name}() with `return` and the two values, separated by a "
             "comma.", see=see)
    return got


def counts(got, call, see) -> dict:
    """A {reason: count} dictionary, with any zero counts left out."""
    if not isinstance(got, dict) or not all(isinstance(v, int) for v in got.values()):
        fail(f"{call}'s second value should be a dictionary of counts, like "
             f"{{\"too_short\": 2}}, but it was {short(got)}.", see=see)
    return {k: v for k, v in got.items() if v}


# ---------------------------------------------------------------------------------------------
# The data


def raw_rows() -> list[dict]:
    """The learner's raw.jsonl, which must be the starter's."""
    path = work_dir() / "raw.jsonl"
    starter = module_dir() / "starter" / "raw.jsonl"
    if not path.is_file():
        fail("I can't find work/llm-finetune-data/raw.jsonl. Copy it back from "
             "modules/llm-finetune-data/starter/raw.jsonl.", see=TASK2)
    if path.read_bytes() != starter.read_bytes():
        fail("work/llm-finetune-data/raw.jsonl isn't the file the starter gave you. Your code "
             "cleans it: the file itself stays as it is. Copy it back from "
             "modules/llm-finetune-data/starter/raw.jsonl.", see=TASK2)
    return read_jsonl(path)


def read_jsonl(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def held_out_rows() -> list[dict]:
    return [r for r in read_jsonl(work_root() / "data" / "finetune-questions.jsonl")
            if r["split"] == "held_out"]


# ---------------------------------------------------------------------------------------------
# The reference, computed here in the same run


def ref_normalise(text):
    kept = "".join(ch for ch in text.lower() if ch.isalnum() or ch.isspace())
    return " ".join(kept.split())


def ref_drop_reason(row):
    question = row["question"]
    if len(question.split()) < MIN_WORDS:
        return "too_short"
    if row["lesson"] not in LESSONS:
        return "unknown_lesson"
    if MARKUP.search(question):
        return "markup"
    if PERSONAL.search(question):
        return "personal_data"
    return None


def ref_reasons(rows, held_out) -> list:
    """Each row's reason (None if kept)."""
    held_out_keys = {ref_normalise(r["question"]) for r in held_out}
    seen_questions, seen_keys, reasons = set(), set(), []
    for row in rows:
        reason = ref_drop_reason(row)
        key = ref_normalise(row["question"])
        if reason is None:
            if key in held_out_keys:
                reason = "held_out"
            elif row["question"] in seen_questions:
                reason = "exact_duplicate"
            elif key in seen_keys:
                reason = "normalised_duplicate"
        if reason is None:
            seen_questions.add(row["question"])
            seen_keys.add(key)
        reasons.append(reason)
    return reasons


def ref_clean(rows, held_out):
    reasons = ref_reasons(rows, held_out)
    kept = [row for row, reason in zip(rows, reasons) if reason is None]
    dropped = {}
    for reason in reasons:
        if reason:
            dropped[reason] = dropped.get(reason, 0) + 1
    return kept, dropped


def ref_split(rows, seed=SEED, validation_share=VALIDATION_SHARE):
    rng = random.Random(seed)
    train, validation = [], []
    for lesson in sorted({row["lesson"] for row in rows}):
        group = [row for row in rows if row["lesson"] == lesson]
        rng.shuffle(group)
        cut = round(len(group) * validation_share)
        validation += group[:cut]
        train += group[cut:]
    return train, validation


def ref_weakest(rows, n=WEAKEST):
    tally = {lesson: 0 for lesson in LESSONS}
    for row in rows:
        tally[row["lesson"]] += 1
    return sorted(LESSONS, key=lambda lesson: (tally[lesson], lesson))[:n]


def ref_messages(generate_prompt, lesson, examples, n=PER_LESSON):
    lines = "\n".join(f"- {row['question']}" for row in examples)
    return [{"role": "user", "content": generate_prompt.format(lesson=lesson, examples=lines, n=n)}]


def ref_parse(reply):
    text = reply.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    data = json.loads(text)
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
        raise ValueError("no questions")
    return data["questions"]


def ref_filter(items, lesson, known, held_out):
    held_out_keys = {ref_normalise(r["question"]) for r in held_out}
    kept, dropped = [], {}
    for item in items:
        if not (isinstance(item, dict) and isinstance(item.get("question"), str)
                and isinstance(item.get("lesson"), str)):
            reason = "schema"
        elif item["lesson"] != lesson:
            reason = "wrong_lesson"
        elif not MIN_WORDS <= len(item["question"].split()) <= MAX_WORDS:
            reason = "length"
        elif ref_normalise(item["question"]) in held_out_keys:
            reason = "held_out"
        elif ref_normalise(item["question"]) in known:
            reason = "duplicate"
        else:
            reason = None
        if reason is None:
            question = item["question"].strip()
            kept.append({"question": question, "lesson": lesson})
            known.add(ref_normalise(question))
        else:
            dropped[reason] = dropped.get(reason, 0) + 1
    return kept, dropped


def fake_replies() -> dict:
    """{lesson: the reply text} from this module's fake_llm.json."""
    script = json.loads((module_dir() / "fake_llm.json").read_text(encoding="utf-8"))
    return {rule["when"]["last_user"].removeprefix("Lesson: "): rule["reply"]["text"]
            for rule in script["rules"]}


def ref_generate(train, validation, held_out):
    """What generate() gives back on this module's fake model."""
    replies = fake_replies()
    known = {ref_normalise(r["question"]) for r in train + validation}
    kept, dropped = [], {}
    for lesson in ref_weakest(train):
        try:
            items = ref_parse(replies[lesson])
        except (KeyError, ValueError):
            dropped["not_json"] = dropped.get("not_json", 0) + 1
            continue
        new, why = ref_filter(items, lesson, known, held_out)
        kept += new
        for reason, count in why.items():
            dropped[reason] = dropped.get(reason, 0) + count
    return kept, dropped


def ref_example(row):
    return {"prompt": PROMPT.format(question=row["question"]),
            "completion": " " + json.dumps({"lesson": row["lesson"]})}


_reference = None


def reference() -> dict:
    """The reference pipeline on the real files: raw, held_out, kept, dropped, train,
    validation, generated, gen_dropped."""
    global _reference
    if _reference is None:
        raw = raw_rows()
        held_out = held_out_rows()
        kept, dropped = ref_clean(raw, held_out)
        train, validation = ref_split(kept)
        generated, gen_dropped = ref_generate(train, validation, held_out)
        _reference = {"raw": raw, "held_out": held_out, "kept": kept, "dropped": dropped,
                      "train": train, "validation": validation, "generated": generated,
                      "gen_dropped": gen_dropped}
    return _reference


def committed(name: str) -> str | None:
    """A file in work/llm-finetune-data/ as committed (HEAD), or None if it isn't."""
    r = subprocess.run(["git", "show", f"HEAD:work/{SLUG}/{name}"], cwd=work_root(),
                       capture_output=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


# ---------------------------------------------------------------------------------------------
# The fake model


@contextlib.contextmanager
def fake(script=None):
    """The course's fake model, with LLM_BASE_URL, LLM_API_KEY and LLM_MODEL pointing at it
    (as `uv run course live` sets them, they beat any .env)."""
    names = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
    saved = {name: os.environ.get(name) for name in names}
    with fake_llm(script, api_key=KEY) as llm:
        os.environ.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL)
        try:
            yield llm
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


__all__ = ["expect", "fail"]
