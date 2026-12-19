"""Build a training set for the lesson finder: clean, deduplicate, split, add model-written
examples, and save it in the training format that "Fine-tune an open model" uses.

Start the fake model in a second terminal before you run it (see the lesson):

    uv run course fake-llm llm-finetune-data

Then, in your first terminal, build the data:

    uv run python work/llm-finetune-data/prepare.py
"""

import json
import os
import re
import random
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).parent  # work/llm-finetune-data/
ROOT = HERE.parent.parent  # the course folder
load_dotenv(HERE / ".env")  # this module's settings: the course's fake model
load_dotenv(ROOT / ".env")  # the course folder's: your real model (Task 6)

RAW = HERE / "raw.jsonl"  # the examples you start from, problems and all
COURSE_DATA = ROOT / "data" / "finetune-questions.jsonl"  # its "held_out" rows: the test set
LESSONS = ("git-branches", "git-commits", "git-conflicts", "git-undo",
           "python-dicts", "python-errors", "python-functions", "python-testing")

MIN_WORDS = 4  # Task 2: a question with fewer words is too short to learn from
MAX_WORDS = 30  # Task 4: a model-written question with more words is too long
SEED = 42  # Task 3: the split's seed. Once you've split, never change it
VALIDATION_SHARE = 0.1  # Task 3: the share of each lesson's rows that go to validation
WEAKEST = 3  # Task 4: how many lessons to write extra examples for
PER_LESSON = 8  # Task 4: how many new questions to ask the model for, per lesson
SEEDS = 3  # Task 4: how many of the lesson's own questions to show the model
TRIES = 6  # how many times chat() sends a rate-limited (429) request before giving up

# Task 2: what a row is dropped for, in the order the checks are made.
REASONS = ("too_short", "unknown_lesson", "markup", "personal_data", "held_out",
           "exact_duplicate", "normalised_duplicate")
# Task 4: what a model-written question is dropped for ("not_json" is a whole reply).
GENERATED_REASONS = ("not_json", "schema", "wrong_lesson", "length", "held_out", "duplicate")
# HTML tags (<p>, </div>), HTML entities (&amp;), Markdown bold (**) and links ([text](url)).
MARKUP = re.compile(r"</?[a-zA-Z][^>]*>|&[a-z]+;|&#\d+;|\*\*|\]\(")
# An email address, or a phone number: 9 or more digits, spaces, dashes or brackets.
PERSONAL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?\d[\d ()-]{7,}\d")

# Task 5: the training format, exactly as "Fine-tune an open model" trains and scores with it.
PROMPT = "Question: {question}\nReply with JSON naming the lesson that answers it.\nJSON:"

# Task 1: three plans. Is each one a job for RAG, for fine-tuning, or for a better prompt?
CHOICES = ("rag", "fine-tune", "prompting")
CASES = [
    {"id": "c1", "situation":
        "The course Q&A bot should answer questions with the facts in the lessons, and the "
        "lessons are edited every week. The plan: fine-tune SmolLM2-135M on 400 question and "
        "answer pairs, so that it knows the answers by heart."},
    {"id": "c2", "situation":
        "Every question learners ask must be sent to the one lesson that answers it, as "
        'JSON like {"lesson": "git-undo"}, thousands of times a day, by a small model on the '
        "course's own server. With three examples in the prompt, SmolLM2-135M picks the right "
        "lesson for about 1 question in 4. You have 348 labelled questions."},
    {"id": "c3", "situation":
        "The Q&A bot's answers are too long. They should be at most three sentences, with "
        "every command in backticks. Nobody has tried changing the system prompt yet."},
]

# Task 4: the request for new questions, and the shape the reply should have. Ready-made.
GENERATE_PROMPT = """You write practice data for a model that finds which lesson of a programming course answers a beginner's question.

Lesson: {lesson}

Here are questions this lesson answers:
{examples}

Write {n} new questions that a beginner might ask, which this lesson answers. Make each one different from the examples and from each other, in a beginner's own words.

Reply with JSON only, in this shape:
{{"questions": [{{"question": "...", "lesson": "{lesson}"}}]}}"""

QUESTIONS = {
    "type": "json_schema",
    "json_schema": {
        "name": "questions",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "questions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"question": {"type": "string"},
                                       "lesson": {"type": "string"}},
                        "required": ["question", "lesson"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["questions"],
            "additionalProperties": False,
        },
    },
}


class ModelError(Exception):
    """The settings are missing, or the model API said no."""


# ---------------------------------------------------------------------------------------------
# Ready-made: reading the data, and talking to the model


def load_jsonl(path):
    """Every row of a JSON Lines file, as a list of dictionaries, in file order."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_held_out():
    """The course's held-out questions: the test set "Fine-tune an open model" scores on."""
    return [row for row in load_jsonl(COURSE_DATA) if row["split"] == "held_out"]


def settings():
    """LLM_BASE_URL, LLM_API_KEY and LLM_MODEL, from the environment (.env, see above)."""
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise ModelError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                         "work/llm-finetune-data/ (see the lesson).")
    return os.environ["LLM_BASE_URL"].rstrip("/"), os.environ["LLM_API_KEY"], os.environ["LLM_MODEL"]


def chat(messages, response_format=None):
    """Send messages to the model; give back the reply's text. A rate-limited request (429) is
    sent again, after the wait the API asks for (Retry-After), or 2, 4, 8... seconds."""
    base_url, key, model = settings()
    body = {"model": model, "messages": messages}
    if response_format is not None:
        body["response_format"] = response_format
    for attempt in range(1, TRIES + 1):
        response = httpx.post(f"{base_url}/chat/completions", json=body, timeout=120,
                              headers={"Authorization": f"Bearer {key}"})
        if response.status_code != 429 or attempt == TRIES:
            break
        try:
            wait = float(response.headers["Retry-After"])
        except (KeyError, ValueError):
            wait = 2 ** attempt
        print(f"rate-limited (429): waiting {wait:g} seconds, then trying again", file=sys.stderr)
        time.sleep(wait)
    if response.is_error:
        raise ModelError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()["choices"][0]["message"]["content"] or ""


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def decisions():
    """Task 1: for each case in CASES, your choice (one of CHOICES) and your reason.
    Give back {case id: {"choice": ..., "reason": ...}}."""
    raise NotImplementedError


def normalise(text):
    """Task 2: text in lower case, with every character that isn't a letter, a digit or a
    space removed, and every run of spaces made one space."""
    raise NotImplementedError


def drop_reason(row):
    """Task 2: why one row is no good on its own: "too_short", "unknown_lesson", "markup" or
    "personal_data" (the first that applies, in that order), or None if it's fine."""
    raise NotImplementedError


def clean(rows, held_out):
    """Task 2: keep the good rows, in order. A row is dropped for its drop_reason(), else
    "held_out" (its question is a held-out one, once normalised), else "exact_duplicate" (the
    same question as a row already kept), else "normalised_duplicate" (the same once
    normalised). Give back (kept, dropped): the kept rows, and {reason: how many rows}."""
    raise NotImplementedError


def split(rows, seed=SEED, validation_share=VALIDATION_SHARE):
    """Task 3: a stratified split. With one random.Random(seed), for each lesson in sorted
    order: shuffle a copy of its rows, put the first round(len * validation_share) of them in
    validation and the rest in train. Give back (train, validation)."""
    raise NotImplementedError


def check_leakage(rows, others):
    """Task 3: raise ValueError, naming a question, if any row's question is also in others
    (the same once normalised). Give back None if there's none."""
    raise NotImplementedError


def weakest_lessons(rows, n=WEAKEST):
    """Task 4: the n lessons (from LESSONS) with the fewest rows, fewest first. A tie goes to
    the lesson whose name comes first."""
    raise NotImplementedError


def generation_messages(lesson, examples, n=PER_LESSON):
    """Task 4: the messages that ask the model for n new questions for this lesson: one user
    message, GENERATE_PROMPT filled in, with each example's question on a line of its own
    that starts with "- "."""
    raise NotImplementedError


def parse_questions(reply):
    """Task 4: the list under "questions" in the model's JSON reply, with any ``` fence around
    it removed first. Raise ValueError if there's no such list."""
    raise NotImplementedError


def filter_generated(items, lesson, known, held_out):
    """Task 4: keep the model's questions that pass every filter. An item is dropped for
    "schema" (not a dictionary with a text "question" and a text "lesson"), else
    "wrong_lesson", else "length" (fewer than MIN_WORDS or more than MAX_WORDS words), else
    "held_out", else "duplicate" (its normalised question is in known). Each kept question's
    normalised text is added to known. Give back (kept, dropped): rows {"question", "lesson"},
    and {reason: how many}."""
    raise NotImplementedError


def generate(train, validation, held_out):
    """Task 4: ask the model for PER_LESSON new questions for each of the weakest lessons in
    train, and filter them. A reply that isn't the JSON asked for counts once as "not_json".
    Give back (kept, dropped)."""
    raise NotImplementedError


def to_example(row):
    """Task 5: one row as a training example: {"prompt": ..., "completion": ...}."""
    raise NotImplementedError


def save_jsonl(rows, path):
    """Task 5: write rows to path as JSON Lines: one JSON object per line, in UTF-8."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# The pipeline: ready-made. Each step runs once the task before it is written.


def show_counts(counts, total=None):
    for reason, count in counts.items():
        print(f"  {reason:<22}{count:>5}")
    if total is not None:
        print(f"  {'kept':<22}{total:>5}")


def build(live=False):
    """Every step, in order. Gives back (train, validation, generated), or None once it
    reaches a task that isn't written yet."""
    try:
        chosen = decisions()
        print("Task 1: " + ", ".join(f"{case_id} {d['choice']}" for case_id, d in chosen.items()))
    except NotImplementedError:
        print("Task 1 isn't written yet: write decisions() first.")
        return None

    raw = load_jsonl(RAW)
    held_out = load_held_out()
    try:
        rows, dropped = clean(raw, held_out)
    except NotImplementedError:
        print(f"\nraw.jsonl has {len(raw)} rows. Task 2 isn't written yet: write normalise(), "
              "drop_reason() and clean() next.")
        return None
    print(f"\nCleaning raw.jsonl: {len(raw)} rows")
    show_counts({reason: dropped[reason] for reason in REASONS if reason in dropped}, len(rows))

    try:
        train, validation = split(rows)
        check_leakage(train, held_out)
        check_leakage(validation, held_out)
        check_leakage(train, validation)
    except NotImplementedError:
        print(f"\n{len(rows)} rows. Task 3 isn't written yet: write split() and check_leakage() next.")
        return None
    print(f"\nSplitting: {len(train)} train, {len(validation)} validation (seed {SEED})")
    print("  no leakage between train, validation and the held-out set")

    try:
        lessons = weakest_lessons(train)
        print(f"\nGenerating for {', '.join(lessons)}: {len(lessons)} requests")
        generated, gen_dropped = generate(train, validation, held_out)
    except NotImplementedError:
        print("\nTask 4 isn't written yet: write weakest_lessons(), generation_messages(), "
              "parse_questions(), filter_generated() and generate() next.")
        return None
    asked = len(generated) + sum(gen_dropped.values())
    show_counts({reason: gen_dropped[reason] for reason in GENERATED_REASONS
                 if reason in gen_dropped})
    print(f"  kept {len(generated)} of {asked} ({len(generated) / max(asked, 1):.0%})")
    check_leakage(generated, held_out)
    check_leakage(generated, validation)
    return train, validation, generated


def save(train, validation, generated):
    """Task 5: write train.jsonl (real and generated rows) and validation.jsonl (real only)."""
    everything = train + generated
    try:
        save_jsonl([to_example(row) for row in everything], HERE / "train.jsonl")
        save_jsonl([to_example(row) for row in validation], HERE / "validation.jsonl")
    except NotImplementedError:
        print("\nTask 5 isn't written yet: write to_example() and save_jsonl() next.")
        return
    print(f"\nSaved train.jsonl ({len(everything)} rows, {len(generated)} of them generated) "
          f"and validation.jsonl ({len(validation)} rows)")
    print(f"  {'lesson':<20}{'train':>6}{'validation':>12}")
    for lesson in LESSONS:
        in_train = sum(row["lesson"] == lesson for row in everything)
        in_validation = sum(row["lesson"] == lesson for row in validation)
        print(f"  {lesson:<20}{in_train:>6}{in_validation:>12}")


def main(args):
    live = "--live" in args
    try:
        built = build(live)
    except (ModelError, httpx.HTTPError) as err:
        print(f"\nThe model call failed: {err}")
        if isinstance(err, httpx.ConnectError):
            print("Is the model running? For the fake one: uv run course fake-llm llm-finetune-data")
        return 1
    if built is None:
        return 1
    train, validation, generated = built
    if live:
        print("\nThree kept examples:")
        for row in generated[:3]:
            print(f"  {row['lesson']:<18}{row['question']}")
        print("\nNothing saved: train.jsonl and validation.jsonl stay as the fake model made them.")
        return 0
    save(train, validation, generated)
    return 0


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    sys.exit(main(sys.argv[1:]))
