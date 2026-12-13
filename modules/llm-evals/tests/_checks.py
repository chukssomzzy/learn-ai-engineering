"""Shared helpers for this module's task checks (not a test file itself).

The learner grades the course Q&A bot (work/llm-evals/bot.py, given code). The checks load that
bot once per check run, with its embedding function swapped for the course's own
(course.embeddings.embed, which keeps every vector it has made), so the 256 chunks are embedded
only once however many checks search. Anything that talks to a model talks to the course's fake
model server (src/course/fake_llm.py, with this module's fake_llm.json), on a free port. No
real model is ever called.

Retrieval scores come from a real model and can differ in the last digits between computers, so
every check compares the learner's result with the reference computed here, in the same run,
never with numbers written down in advance.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import math
import os
import random
import re
import sys

from course.testing import FriendlyFailure, call, expect, fail, fake_llm, load_solution, work_dir

FILE = "evals.py"
KEY = "course-test-key"
MODEL = "course-model"
SEED = 42
DEV_SHARE = 0.5
SEARCH_K = 10
PREFIX_CHECK = "Represent this sentence for searching relevant passages: "

# Lesson anchors
WHAT = "lesson.md#what-an-eval-is"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
BOT = "lesson.md#the-bot-youre-grading"
TEST_SET = "lesson.md#a-test-set-from-real-questions"
LABELS = "lesson.md#labels-that-survive-re-chunking"
OUT_OF_SCOPE = "lesson.md#questions-it-shouldnt-answer"
LABELLING = "lesson.md#labelling-a-question"
SPLIT = "lesson.md#dev-and-held-out-sets"
ONCE = "lesson.md#look-at-the-held-out-set-once"
RETRIEVAL = "lesson.md#retrieval-metrics"
RECALL = "lesson.md#recallk"
MRR = "lesson.md#mrr"
NOISE = "lesson.md#the-noise-of-a-small-set"
SE = "lesson.md#standard-error"
FLIPS = "lesson.md#counting-flips"
VERSIONS = "lesson.md#comparing-two-versions"
ANSWERS = "lesson.md#answer-metrics"
STRINGS = "lesson.md#checks-with-strings-and-what-they-miss"
GENERATE = "lesson.md#generating-test-cases-with-a-model"
REAL = "lesson.md#real-models"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-build-the-test-set"
TASK2 = "lesson.md#task-2-split-it-into-dev-and-held-out"
TASK3 = "lesson.md#task-3-measure-retrieval-with-recallk-and-mrr"
TASK4 = "lesson.md#task-4-measure-the-noise-of-a-small-set"
TASK5 = "lesson.md#task-5-grade-the-answers"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-generate-extra-test-cases-with-a-model-and-check-them"

# The four test cases the learner labels in Task 1, and the chunks that answer each one.
TO_LABEL = ("q27", "q28", "q29", "q30")
EXPECTED_LESSON = {"q27": "python-testing", "q28": "git-undo", "q29": None, "q30": "python-errors"}
ANSWERING = {"q27": {"python-testing#19", "python-testing#20"},
             "q28": {"git-undo#8", "git-undo#9"},
             "q30": {"python-errors#14"}}
FIELDS = ("id", "question", "lesson", "phrase", "must_say")
METRICS = ("key_phrase", "cites_lesson", "dont_know")
GIVEN = ("bot", "TEST_SET", "SEED", "DEV_SHARE", "SEARCH_K", "PREFIX", "GENERATED", "share",
         "line", "main")


# ---------------------------------------------------------------------------------------------
# Loading the learner's files


_bot = None


def bot():
    """The learner's bot.py (given code), loaded once per check run as the module `bot`, so that
    `import bot` in evals.py finds it. Its embed() is the course's, which caches vectors."""
    global _bot
    if _bot is not None:
        return _bot
    path = work_dir() / "bot.py"
    if not path.is_file():
        fail("I can't find work/llm-evals/bot.py, the ready-made Q&A bot. Copy it back from "
             "modules/llm-evals/starter/bot.py.", see=BOT)
    from course.embeddings import embed

    spec = importlib.util.spec_from_file_location("bot", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["bot"] = module
    try:
        spec.loader.exec_module(module)
    except Exception as err:  # noqa: BLE001 - explained to the learner
        del sys.modules["bot"]
        fail(f"work/llm-evals/bot.py crashed while loading: {type(err).__name__}: {err}. It's "
             "ready-made: copy it back from modules/llm-evals/starter/bot.py.", see=BOT)
    for name in ("search", "ask", "chat", "chunk_lesson", "load_lessons", "index"):
        if not hasattr(module, name):
            fail(f"work/llm-evals/bot.py has no {name}(). It's ready-made, and this module doesn't "
                 "change it: copy it back from modules/llm-evals/starter/bot.py.", see=BOT)
    module.embed = embed
    _bot = module
    return module


def solution():
    """Load evals.py fresh (its `import bot` finds the bot loaded above)."""
    bot()
    if str(work_dir()) not in sys.path:
        sys.path.insert(0, str(work_dir()))
    module = load_solution(FILE)
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your evals.py has no {name}. It came with the starter file: keep it as it was. "
                 "(To get the starter back, copy it from modules/llm-evals/starter/evals.py.)",
                 see=PROJECT)
    if module.SEED != SEED or module.DEV_SHARE != DEV_SHARE or module.SEARCH_K != SEARCH_K:
        fail(f"Keep SEED = {SEED}, DEV_SHARE = {DEV_SHARE} and SEARCH_K = {SEARCH_K} as the starter "
             f"has them (yours: {module.SEED!r}, {module.DEV_SHARE!r}, {module.SEARCH_K!r}). A new "
             "seed makes a new split, and then your dev set has seen questions that were held out.",
             see=ONCE)
    return module


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        source = (work_dir() / FILE).read_text()
        if re.search(rf"^[ \t]+def {name}\(", source, re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                 f"code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your evals.py. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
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
             "prompt, `uv run python -i work/llm-evals/evals.py`, to see the whole traceback.",
             see=explain_crash(err) or see)


def explain_crash(err) -> str | None:
    text = str(err)
    if isinstance(err, TypeError) and "NoneType" in text:
        return READING
    return None


def short(value) -> str:
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


# ---------------------------------------------------------------------------------------------
# The test set


def read_test_set() -> list[dict]:
    """work/llm-evals/test_set.jsonl, read here (not with the learner's code), with kind messages
    for a line that isn't JSON."""
    path = work_dir() / "test_set.jsonl"
    if not path.is_file():
        fail("I can't find work/llm-evals/test_set.jsonl. Copy it back from "
             "modules/llm-evals/starter/test_set.jsonl, and label it again (Task 1).", see=TASK1)
    cases = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            case = json.loads(line)
        except ValueError as err:
            hint = ""
            if re.search(r":\s*(None|none|NULL|Null)\b", line):
                hint = " JSON writes \"nothing\" as null, lower case, with no quotes (not None)."
            elif "'" in line and '"' not in line.split(":")[0]:
                hint = " JSON needs double quotes \" around every text, not single quotes '."
            fail(f"Line {number} of test_set.jsonl isn't valid JSON ({err}).{hint} Each line is "
                 'one JSON object, like {"id": "q01", "question": "...", "lesson": "git-commits", '
                 '"phrase": "...", "must_say": "..."}.', see=LABELLING)
        if not isinstance(case, dict) or set(case) != set(FIELDS):
            keys = sorted(case) if isinstance(case, dict) else case
            fail(f"Line {number} of test_set.jsonl has the keys {keys}, but every test case has "
                 f"exactly these five: {', '.join(FIELDS)}.", see=TEST_SET)
        cases.append(case)
    return cases


def chunks_of_corpus() -> list[dict]:
    """The contract's chunks of the corpus, from the bot's own chunker (given code)."""
    b = bot()
    return [chunk for lesson in b.load_lessons() for chunk in b.chunk_lesson(lesson)]


def answerable(cases):
    return [case for case in cases if case["lesson"]]


# ---------------------------------------------------------------------------------------------
# The reference, computed here in the same run


def ref_is_relevant(chunk, case) -> bool:
    return chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]


def ref_split(cases, seed=SEED, dev_share=DEV_SHARE):
    shuffled = list(cases)
    random.Random(seed).shuffle(shuffled)
    cut = round(len(shuffled) * dev_share)
    return shuffled[:cut], shuffled[cut:]


def ref_rank(chunks, case):
    for rank, chunk in enumerate(chunks, start=1):
        if ref_is_relevant(chunk, case):
            return rank
    return None


def ref_ranks(cases, k=SEARCH_K, prefix=""):
    return {case["id"]: ref_rank(bot().search(prefix + case["question"], k), case) for case in cases}


def ref_says_dont_know(answer) -> bool:
    text = answer.replace("’", "'").lower()
    return "i don't know" in text or "i do not know" in text


def ref_grade(case, reply) -> dict:
    dont_know = ref_says_dont_know(reply["answer"])
    if case["lesson"] is None:
        return {"dont_know": dont_know}
    return {"key_phrase": case["must_say"].lower() in reply["answer"].lower(),
            "cites_lesson": case["lesson"] in [s.split("#")[0] for s in reply["sources"]],
            "dont_know": not dont_know}


def ref_standard_error(p, n):
    return math.sqrt(p * (1 - p) / n)


def close(a, b, tolerance=1e-9) -> bool:
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) <= tolerance


# ---------------------------------------------------------------------------------------------
# The fake model


@contextlib.contextmanager
def fake():
    """The course's fake model, with LLM_BASE_URL, LLM_API_KEY and LLM_MODEL pointing at it
    (as `uv run course live` sets them, they beat any .env)."""
    names = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
    saved = {name: os.environ.get(name) for name in names}
    with fake_llm(api_key=KEY) as llm:
        os.environ.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL)
        try:
            yield llm
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


def ref_replies(cases) -> dict:
    """What the bot answers each case on a fresh fake model: {case id: reply}."""
    with fake():
        return {case["id"]: bot().ask(case["question"]) for case in cases}


__all__ = ["call", "expect", "fail"]
