"""Reference solution for llm-finetune-data: build a training set for the lesson finder, in 7
tasks (Tasks 1-6 required, 7 optional). Task 6 runs Task 4 on a real model: its record is
live_run.json.

The learner's prepare.py is the starter with each function written. `build(**parts)` swaps a
function for other code (a part is named after its function), so a module test can plant one
mistake and keep everything else right.

How starter/raw.jsonl was made: `raw_rows()` below, run once and written with `raw_text()`
(tests/test_module_llm_finetune_data.py checks the committed file still matches it byte for
byte). It takes the course dataset's 348 `train` rows and adds 245 rows, each with exactly one
planted problem, so that a right `clean()` keeps exactly the 348 train rows again:

- 65 exact duplicates and 65 normalised duplicates (case, punctuation, spacing) of train rows,
  each placed after the row it copies, so the original is the one kept;
- 20 questions too short to learn from (under 4 words, empty ones included);
- 20 copies of train questions with a label that isn't one of the eight lessons;
- 20 copies with HTML or Markdown left in, and 15 with an email address or a phone number
  (example.com addresses, and phone numbers reserved for fiction: +44 7700 900xxx, 555-01xx);
- 40 held-out questions (20 exact, 20 normalised): leakage.

Each planted row trips only the check it was made for, in the order clean() makes them
(`PLANTED` records it, and the module test compares it with the reference's reasons). The rows
are shuffled with random.Random(42) and numbered r001 to r593, so an id says nothing.
"""

import json
import random
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = "llm-finetune-data"
MODULE = ROOT / "modules" / SLUG
STARTER = (MODULE / "starter/prepare.py").read_text()
FILE = f"work/{SLUG}/prepare.py"
COURSE_DATA = ROOT / "data/finetune-questions.jsonl"

# Each function's stub in the starter: its def line, docstring and `raise NotImplementedError`.
STUBS = {m.group(1): m.group(0) for m in re.finditer(
    r"^def (\w+)\((?:(?!\ndef ).)*?\n    raise NotImplementedError\n", STARTER, re.MULTILINE | re.DOTALL)}

CODE = {
    "decisions": '''def decisions():
    """Task 1: for each case in CASES, your choice (one of CHOICES) and your reason."""
    return {
        "c1": {"choice": "rag",
               "reason": "The facts change every week, and a small model fine-tuned on answers "
                         "learns the format but makes the facts up. Retrieve the lesson text "
                         "instead, and cite it."},
        "c2": {"choice": "fine-tune",
               "reason": "A narrow task with a fixed JSON format, run thousands of times on a "
                         "small, cheap model, and 348 labelled examples to train on. Prompting "
                         "only gets 1 in 4 right."},
        "c3": {"choice": "prompting",
               "reason": "Length and style are easy to ask for: try a clear instruction in the "
                         "system prompt first, before any training."},
    }
''',
    "normalise": '''def normalise(text):
    """Task 2: lower case, only letters, digits and spaces, single spaces."""
    kept = "".join(ch for ch in text.lower() if ch.isalnum() or ch.isspace())
    return " ".join(kept.split())
''',
    "drop_reason": '''def drop_reason(row):
    """Task 2: why one row is no good on its own, or None."""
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
''',
    "clean": '''def clean(rows, held_out):
    """Task 2: (kept, dropped)."""
    held_out_keys = {normalise(row["question"]) for row in held_out}
    kept = []
    dropped = {}
    seen_questions = set()
    seen_keys = set()
    for row in rows:
        reason = drop_reason(row)
        if reason is None:
            key = normalise(row["question"])
            if key in held_out_keys:
                reason = "held_out"
            elif row["question"] in seen_questions:
                reason = "exact_duplicate"
            elif key in seen_keys:
                reason = "normalised_duplicate"
        if reason is None:
            kept.append(row)
            seen_questions.add(row["question"])
            seen_keys.add(key)
        else:
            dropped[reason] = dropped.get(reason, 0) + 1
    return kept, dropped
''',
    "split": '''def split(rows, seed=SEED, validation_share=VALIDATION_SHARE):
    """Task 3: (train, validation), stratified by lesson."""
    rng = random.Random(seed)
    train = []
    validation = []
    for lesson in sorted({row["lesson"] for row in rows}):
        group = [row for row in rows if row["lesson"] == lesson]
        rng.shuffle(group)
        cut = round(len(group) * validation_share)
        validation += group[:cut]
        train += group[cut:]
    return train, validation
''',
    "check_leakage": '''def check_leakage(rows, others):
    """Task 3: raise ValueError if any row's question is also in others."""
    other_keys = {normalise(row["question"]) for row in others}
    leaks = [row["question"] for row in rows if normalise(row["question"]) in other_keys]
    if leaks:
        raise ValueError(f"leakage: {len(leaks)} question(s) are in both sets, like {leaks[0]!r}")
''',
    "weakest_lessons": '''def weakest_lessons(rows, n=WEAKEST):
    """Task 4: the n lessons with the fewest rows, fewest first."""
    counts = {lesson: 0 for lesson in LESSONS}
    for row in rows:
        counts[row["lesson"]] += 1
    return sorted(LESSONS, key=lambda lesson: (counts[lesson], lesson))[:n]
''',
    "generation_messages": '''def generation_messages(lesson, examples, n=PER_LESSON):
    """Task 4: one user message, GENERATE_PROMPT filled in."""
    lines = "\\n".join(f"- {row['question']}" for row in examples)
    content = GENERATE_PROMPT.format(lesson=lesson, examples=lines, n=n)
    return [{"role": "user", "content": content}]
''',
    "parse_questions": '''def parse_questions(reply):
    """Task 4: the list under "questions" in the model's JSON reply."""
    text = reply.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    data = json.loads(text)
    if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
        raise ValueError("the reply has no list called questions")
    return data["questions"]
''',
    "filter_generated": '''def filter_generated(items, lesson, known, held_out):
    """Task 4: (kept, dropped)."""
    held_out_keys = {normalise(row["question"]) for row in held_out}
    kept = []
    dropped = {}
    for item in items:
        if not (isinstance(item, dict) and isinstance(item.get("question"), str)
                and isinstance(item.get("lesson"), str)):
            reason = "schema"
        elif item["lesson"] != lesson:
            reason = "wrong_lesson"
        elif not MIN_WORDS <= len(item["question"].split()) <= MAX_WORDS:
            reason = "length"
        elif normalise(item["question"]) in held_out_keys:
            reason = "held_out"
        elif normalise(item["question"]) in known:
            reason = "duplicate"
        else:
            reason = None
        if reason is None:
            question = item["question"].strip()
            kept.append({"question": question, "lesson": lesson})
            known.add(normalise(question))
        else:
            dropped[reason] = dropped.get(reason, 0) + 1
    return kept, dropped
''',
    "generate": '''def generate(train, validation, held_out):
    """Task 4: (kept, dropped) for the weakest lessons."""
    known = {normalise(row["question"]) for row in train + validation}
    kept = []
    dropped = {}
    for lesson in weakest_lessons(train):
        examples = [row for row in train if row["lesson"] == lesson][:SEEDS]
        reply = chat(generation_messages(lesson, examples), response_format=QUESTIONS)
        try:
            items = parse_questions(reply)
        except ValueError:
            dropped["not_json"] = dropped.get("not_json", 0) + 1
            continue
        new, why = filter_generated(items, lesson, known, held_out)
        kept += new
        for reason, count in why.items():
            dropped[reason] = dropped.get(reason, 0) + count
    return kept, dropped
''',
    "to_example": '''def to_example(row):
    """Task 5: one row as a training example."""
    return {"prompt": PROMPT.format(question=row["question"]),
            "completion": " " + json.dumps({"lesson": row["lesson"]})}
''',
    "save_jsonl": '''def save_jsonl(rows, path):
    """Task 5: rows as JSON Lines, in UTF-8."""
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\\n")
''',
}

TASKS = {1: ["decisions"], 2: ["normalise", "drop_reason", "clean"],
         3: ["split", "check_leakage"],
         4: ["weakest_lessons", "generation_messages", "parse_questions", "filter_generated",
             "generate"],
         5: ["to_example", "save_jsonl"]}


def build(**parts: str) -> str:
    """The learner's prepare.py: the starter, with these functions written (stubs for the rest)."""
    unknown = set(parts) - set(STUBS)
    assert not unknown, unknown
    text = STARTER
    for name, code in parts.items():
        assert STUBS[name] in text, name
        text = text.replace(STUBS[name], code, 1)
    return text


SOLUTION = build(**CODE)


def upto(task: int) -> dict:
    """The functions written by the end of this task."""
    return {name: CODE[name] for n, names in TASKS.items() if n <= task for name in names}


# ---------------------------------------------------------------------------------------------
# The learner's repo


def git(learner: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                   cwd=learner, check=True, capture_output=True)


def env(llm_base_url: str) -> str:
    return f"LLM_BASE_URL={llm_base_url}\nLLM_API_KEY=course-test-key\nLLM_MODEL=course-model\n"


def write_only(learner: Path, **parts: str) -> None:
    """Write prepare.py with only these functions written."""
    (learner / FILE).write_text(build(**parts))


def write(learner: Path, **parts: str) -> None:
    """Write prepare.py: the whole solution, with some functions replaced."""
    write_only(learner, **{**CODE, **parts})


def run_pipeline(learner: Path, base_url: str, *args: str) -> subprocess.CompletedProcess:
    """Run the learner's prepare.py against a fake model at base_url, as they would."""
    import os
    import sys
    environment = {**os.environ, "LLM_BASE_URL": base_url, "LLM_API_KEY": "course-test-key",
                   "LLM_MODEL": "course-model"}
    return subprocess.run([sys.executable, FILE, *args], cwd=learner, env=environment,
                          capture_output=True, text=True, timeout=120)


def commit_data(learner: Path, message: str = "Training data") -> None:
    git(learner, "add", f"work/{SLUG}")
    git(learner, "commit", "-q", "-m", message)


LIVE = f"work/{SLUG}/live_run.json"
LIVE_CALLS_NEEDED = 3

LIVE_PREVIEW = ('```json\n{"questions": [{"question": "How do I see which branch I am on right '
                'now?", "lesson": "git-branches"}, {"question": "Can I switch branches if I have '
                'changes I have not committed?", "lesson": "git-branches"}')


def live_call(preview: str = LIVE_PREVIEW, *, status: int = 200,
              model: str = "gemini-3.5-flash-lite", message_count: int = 1) -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "stop" if status == 200 else None,
            "usage": {"prompt_tokens": 210, "completion_tokens": 260, "total_tokens": 470},
            "reply_preview": preview, "seconds": 2.1, "message_count": message_count}


LIVE_CALLS = [live_call() for _ in range(LIVE_CALLS_NEEDED)]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": SLUG, "when": "2026-12-19T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        git(learner, "add", LIVE)
        git(learner, "commit", "-q", "-m", "Live run")


def solve_required(learner: Path, base_url: str) -> None:
    """Tasks 1-6: the whole prepare.py, run once on the fake to save the data, committed, and a
    live run's record."""
    write(learner)
    (learner / f"work/{SLUG}/.env").write_text(env(base_url))
    r = run_pipeline(learner, base_url)
    assert r.returncode == 0, r.stdout + r.stderr
    commit_data(learner)
    write_live_run(learner)


def solve(learner: Path, base_url: str) -> None:
    """Every task, the data card included."""
    solve_required(learner, base_url)
    (learner / f"work/{SLUG}/DATA_CARD.md").write_text(data_card())
    commit_data(learner, "Data card")


# ---------------------------------------------------------------------------------------------
# starter/raw.jsonl: how it was made (see the module docstring)

LESSONS = ("git-branches", "git-commits", "git-conflicts", "git-undo",
           "python-dicts", "python-errors", "python-functions", "python-testing")
COUNTS = {"exact_duplicate": 65, "normalised_duplicate": 65, "too_short": 20,
          "unknown_lesson": 20, "markup": 20, "personal_data": 15, "held_out": 40}

TOO_SHORT = [("", "git-commits"), ("   ", "python-errors"), ("git?", "git-commits"),
             ("help", "python-functions"), ("merge", "git-branches"), ("branches??", "git-branches"),
             ("what is git", "git-commits"), ("pytest not working", "python-testing"),
             ("KeyError help", "python-dicts"), ("undo", "git-undo"), ("?", "git-undo"),
             ("dict vs set", "python-dicts"), ("commit message", "git-commits"),
             ("stash", "git-branches"), ("tests", "python-testing"), ("fix my code", "python-errors"),
             ("conflict!!", "git-conflicts"), ("def", "python-functions"),
             ("reflog???", "git-undo"), ("raise error", "python-errors")]
BAD_LABELS = ["git-commit", "Git-Commits", "python_dicts", "git", "", "python-lists", "git-undo ",
              "docker", "python-functions-2", "GIT-BRANCHES", "python-error", "testing", None,
              "git-merge", "unknown", "python-dict", "git_conflicts", "functions",
              "python-testing.md", "lesson-3"]
MARKUPS = [lambda q: f"<p>{q}</p>", lambda q: f"{q}<br>", lambda q: f"**{q}**",
           lambda q: f"{q} [docs](https://example.com/help)", lambda q: f'<div class="q">{q}</div>',
           lambda q: f"{q} &nbsp;", lambda q: f"<b>Question:</b> {q}"]
PERSONALS = [lambda q, n: f"Hi, I'm Sam (sam.lee{n}@example.com). {q}",
             lambda q, n: f"{q} My email is ada.l{n}@example.org if you need it.",
             lambda q, n: f"{q} Call me on +44 7700 900{100 + n}.",
             lambda q, n: f"{q} Text me on 555-01{10 + n} 4477.",
             lambda q, n: f"From jo{n}@example.net: {q}"]
# Ways to change a question's spelling but not its normalised text.
SPELLINGS = [str.lower, lambda q: q.rstrip("?") if q.endswith("?") else q + "?",
             lambda q: "  ".join(q.split()), str.upper, lambda q: f" {q}  ",
             lambda q: q.replace("?", " ?"), lambda q: q + "??"]


def normalise(text: str) -> str:
    kept = "".join(ch for ch in text.lower() if ch.isalnum() or ch.isspace())
    return " ".join(kept.split())


def respell(question: str, n: int) -> str:
    """Another spelling of the question with the same normalised text (the n-th way that works)."""
    ways = SPELLINGS[n % len(SPELLINGS):] + SPELLINGS[:n % len(SPELLINGS)]
    for way in ways:
        new = way(question)
        if new != question and normalise(new) == normalise(question):
            return new
    raise AssertionError(question)


def course_rows(split: str) -> list[dict]:
    rows = [json.loads(line) for line in COURSE_DATA.read_text(encoding="utf-8").splitlines()]
    return [row for row in rows if row["split"] == split]


def raw_rows() -> tuple[list[dict], list]:
    """(the rows of raw.jsonl, PLANTED: each row's planted reason, or None for a train row)."""
    rng = random.Random(42)
    train = course_rows("train")
    held_out = course_rows("held_out")
    entries = [{"question": r["question"], "lesson": r["lesson"], "reason": None, "of": i}
               for i, r in enumerate(train)]
    picks = iter(rng.sample(range(len(train)), sum(COUNTS[k] for k in COUNTS if k not in
                                                   ("too_short", "held_out"))))

    def add(question, lesson, reason, of=None):
        entries.append({"question": question, "lesson": lesson, "reason": reason, "of": of,
                        "copy": of is not None})

    for _ in range(COUNTS["exact_duplicate"]):
        i = next(picks)
        add(train[i]["question"], train[i]["lesson"], "exact_duplicate", i)
    for n in range(COUNTS["normalised_duplicate"]):
        i = next(picks)
        add(respell(train[i]["question"], n), train[i]["lesson"], "normalised_duplicate", i)
    for question, lesson in TOO_SHORT:
        add(question, lesson, "too_short")
    for label in BAD_LABELS:
        add(train[next(picks)]["question"], label, "unknown_lesson")
    for n in range(COUNTS["markup"]):
        i = next(picks)
        add(MARKUPS[n % len(MARKUPS)](train[i]["question"]), train[i]["lesson"], "markup")
    for n in range(COUNTS["personal_data"]):
        i = next(picks)
        add(PERSONALS[n % len(PERSONALS)](train[i]["question"], n), train[i]["lesson"],
            "personal_data")
    for n, row in enumerate(rng.sample(held_out, COUNTS["held_out"])):
        question = row["question"] if n < COUNTS["held_out"] // 2 else respell(row["question"], n)
        add(question, row["lesson"], "held_out")

    rng.shuffle(entries)
    # A duplicate must come after the train row it copies, so the original is the one kept.
    position = {e["of"]: k for k, e in enumerate(entries) if e["reason"] is None}
    for k, e in enumerate(entries):
        if e.get("copy"):
            original = position[e["of"]]
            if original > k:
                entries[k], entries[original] = entries[original], entries[k]
                position[e["of"]] = k
    rows = [{"id": f"r{k:03d}", "question": e["question"], "lesson": e["lesson"]}
            for k, e in enumerate(entries, start=1)]
    return rows, [e["reason"] for e in entries]


def raw_text() -> str:
    rows, _ = raw_rows()
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


# ---------------------------------------------------------------------------------------------
# The fake model's replies for Task 4: one per weakest lesson, each with planted problems

GENERATED = {
    "git-branches": {"fenced": True, "items": [
        {"question": "Is a branch just a pointer to a commit, or a copy of the whole project?",
         "lesson": "git-branches"},
        {"question": "How can I go back to the branch I was on a minute ago?",
         "lesson": "git-branches"},
        {"question": "Why should I check git status before switching to another branch?",
         "lesson": "git-branches"},
        {"question": "Can I commit on a new branch without changing main at all?",
         "lesson": "git-branches"},
        {"question": "How do I keep the side branch visible in the graph after merging it?",
         "lesson": "git-branches"},
        {"question": "How do I undo my last commit but keep my changes?", "lesson": "git-undo"},
        {"question": "Branch names?", "lesson": "git-branches"},
        {"question": "what is a git branch", "lesson": "git-branches"},
    ]},
    "git-commits": {"fenced": False, "items": [
        {"question": "What is the difference between the working folder and the staging area?",
         "lesson": "git-commits"},
        {"question": "How do I write a commit message with a short summary and a longer body?",
         "lesson": "git-commits"},
        {"question": "Can I commit only one of the two files I changed?", "lesson": "git-commits"},
        {"question": "How do I find the commit that deleted a line from my file?",
         "lesson": "git-commits"},
        {"question": "Why does my .tmp file still show up in git status after I added it to "
                     ".gitignore?", "lesson": "git-commits"},
        {"text": "How do I see the history of just one file?", "lesson": "git-commits"},
        {"question": "how can I see exact lines that I changed but have not staged yet",
         "lesson": "git-commits"},
        {"question": "can i commit only one of the two files i changed", "lesson": "git-commits"},
    ]},
    "python-testing": {"fenced": False, "items": [
        {"question": "Why does pytest not find my test when the function is called check_total?",
         "lesson": "python-testing"},
        {"question": "How do I test that my function raises a TypeError when it gets text?",
         "lesson": "python-testing"},
        {"question": "What is a good edge case to test for a function that takes a list?",
         "lesson": "python-testing"},
        {"question": "How do I give a test a temporary folder to write files in?",
         "lesson": "python-testing"},
        {"question": "Why should a new test fail before I fix the bug?", "lesson": "python-testing"},
        {"question": "I am writing tests for my shop project and I would like to know whether it "
                     "is better to write one big test function with many asserts in it or lots "
                     "of small test functions that each check just one thing, and why?",
         "lesson": "python-testing"},
        {"question": ["What does pytest -v show?"], "lesson": "python-testing"},
        {"question": "What error does Python raise when an assert condition fails?",
         "lesson": "python-testing"},
    ]},
}
GENERATED_DROPPED = {"wrong_lesson": 1, "length": 2, "duplicate": 2, "schema": 2, "held_out": 2}

DEFAULT_REPLY = ("The fake model has new questions recorded only for git-branches, git-commits "
                 "and python-testing: the three lessons with the fewest training rows. Your "
                 "request named none of them. Check weakest_lessons(), and that your message is "
                 "GENERATE_PROMPT filled in, with its line \"Lesson: <the lesson>\".")


def reply_text(lesson: str) -> str:
    text = json.dumps({"questions": GENERATED[lesson]["items"]}, ensure_ascii=False, indent=2)
    return f"```json\n{text}\n```" if GENERATED[lesson]["fenced"] else text


def fake_script() -> dict:
    """modules/llm-finetune-data/fake_llm.json."""
    rules = [{"name": lesson, "when": {"last_user": f"Lesson: {lesson}"},
              "reply": {"text": reply_text(lesson)}} for lesson in GENERATED]
    return {"description": "Lesson-finder training data: new questions for the three weakest "
                           "lessons, with planted problems for the filters (module 42). Made by "
                           "tests/solutions/llm_finetune_data.py, fake_script().",
            "model": "course-model", "rules": rules, "default": {"text": DEFAULT_REPLY}}


def fake_text() -> str:
    return json.dumps(fake_script(), indent=2, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------------------------------------
# Task 7: the data card, as the lesson's template shows it filled in


def data_card() -> str:
    return DATA_CARD


DATA_CARD = """# Data card: lesson-finder training data

## Source

Beginner questions about eight of the course's lessons, each labelled with the lesson that
answers it. They come from raw.jsonl, which was built from the course's own fine-tuning
questions (data/finetune-questions.jsonl): questions Gemini wrote from the lessons.

## Size

| Lesson | train | validation |
|---|---:|---:|
| git-branches | 42 | 4 |
| git-commits | 43 | 4 |
| git-conflicts | 41 | 4 |
| git-undo | 41 | 4 |
| python-dicts | 41 | 4 |
| python-errors | 40 | 4 |
| python-functions | 40 | 4 |
| python-testing | 43 | 4 |
| All | 331 | 32 |

The test set is the course's 87 held-out questions, kept out of both files.

## Cleaning

raw.jsonl had 593 rows. Each dropped row was dropped for one reason, checked in this order:

| Reason | Rows |
|---|---:|
| too_short | 20 |
| unknown_lesson | 20 |
| markup | 20 |
| personal_data | 15 |
| held_out | 40 |
| exact_duplicate | 65 |
| normalised_duplicate | 65 |
| kept | 348 |

The 348 rows were split by lesson, 10 % of each lesson to validation, with seed 42.

## Synthetic data

15 of the 331 train rows were written by a model (the course's fake model here), for the three
lessons with the fewest rows: git-branches, git-commits and python-testing. Each passed the
schema, lesson, length, held-out and duplicate filters. Validation has no synthetic rows.

## Known issues

The labels are somewhat noisy: the Git lessons overlap, so some questions could fairly carry
another label. Duplicates are found only exactly and after normalising, so questions that ask
the same thing in other words can still be in the data, even one close to a held-out question.

## Licence

The questions were written from the course's lessons, which are under CC BY-SA 4.0. Rows a
model writes also fall under that model provider's terms.

## Intended use

Training and checking a model that names the lesson answering a beginner's question, in the
prompt and completion format of "Fine-tune an open model". Not for answering the questions.
"""
