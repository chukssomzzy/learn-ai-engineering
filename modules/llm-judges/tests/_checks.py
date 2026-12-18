"""Shared helpers for this module's task checks (not a test file itself).

The learner guards the course Q&A bot (work/llm-judges/bot.py, given code) with a judge in
judges.py and a regression gate in gate.py. Nothing here embeds: the bot answers from chunks
saved with each question (bot.answer), and bot.chunks_by_id() cuts the lessons without a model.
Anything that talks to a model talks to the course's fake model server (src/course/fake_llm.py,
with this module's fake_llm.json), on a free port. No real model is ever called.

The fake's verdicts are keyed on the answer being judged (and its question), never on the
learner's rubric, so any rubric gets the same recorded verdicts.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import math
import os
import re
import sys

from course.testing import (FriendlyFailure, expect, fail, fake_llm, load_solution, module_dir,
                            work_dir)

FILE = "judges.py"
GATE_FILE = "gate.py"
KEY = "course-test-key"
MODEL = "course-model"

# Lesson anchors
WHAT = "lesson.md#what-a-judge-is"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
BOT = "lesson.md#the-bot-and-its-answers"
RUBRICS = "lesson.md#a-rubric"
VERDICTS = "lesson.md#a-verdict-you-can-read"
TRUST = "lesson.md#checking-a-judge-against-people"
CONFUSION = "lesson.md#the-confusion-table"
KAPPA = "lesson.md#cohens-kappa"
BIASES = "lesson.md#how-judges-go-wrong"
AB = "lesson.md#ab-tests-with-a-judge"
SIGN = "lesson.md#the-sign-test"
GATES = "lesson.md#regression-gates"
WORKFLOW = "lesson.md#the-workflow"
LOGS = "lesson.md#learning-from-bad-answers"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-write-a-judge-prompt"
TASK2 = "lesson.md#task-2-check-it-against-30-human-labels"
TASK3 = "lesson.md#task-3-ab-test-two-prompts"
TASK4 = "lesson.md#task-4-fail-ci-on-a-regression"
TASK5 = "lesson.md#task-5-run-it-on-a-real-model"
TASK6 = "lesson.md#task-6-turn-logged-bad-answers-into-new-test-cases"

GIVEN = ("bot", "ANSWERS", "LIVE_SAMPLE", "VERDICT", "RETRY", "RUBRIC", "PROMPT_B", "DEV",
         "load_answers", "chunks_of", "CASE", "standard_error", "flips", "main")
FROZEN = ("VERDICT", "RETRY", "PROMPT_B", "DEV", "CASE", "LIVE_SAMPLE")
GATE_GIVEN = ("THRESHOLD", "BASELINE", "main")
RUBRIC_STUB = "Task 1: write your rubric here."


# ---------------------------------------------------------------------------------------------
# Loading the learner's files


_bot = None
_starter = None


def bot():
    """The learner's bot.py (given code), loaded once per check run as the module `bot`, so that
    `import bot` in judges.py finds it."""
    global _bot
    if _bot is not None:
        return _bot
    path = work_dir() / "bot.py"
    if not path.is_file():
        fail("I can't find work/llm-judges/bot.py, the ready-made Q&A bot. Copy it back from "
             "modules/llm-judges/starter/bot.py.", see=BOT)
    spec = importlib.util.spec_from_file_location("bot", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["bot"] = module
    try:
        spec.loader.exec_module(module)
    except Exception as err:  # noqa: BLE001 - explained to the learner
        del sys.modules["bot"]
        fail(f"work/llm-judges/bot.py crashed while loading: {type(err).__name__}: {err}. It's "
             "ready-made: copy it back from modules/llm-judges/starter/bot.py.", see=BOT)
    for name in ("answer", "chat", "chunks_by_id", "build_messages", "cite", "SYSTEM"):
        if not hasattr(module, name):
            fail(f"work/llm-judges/bot.py has no {name}. It's ready-made, and this module doesn't "
                 "change it: copy it back from modules/llm-judges/starter/bot.py.", see=BOT)
    _bot = module
    return module


def starter():
    """The starter's judges.py, for its ready-made values."""
    global _starter
    if _starter is None:
        bot()
        spec = importlib.util.spec_from_file_location("starter_judges",
                                                      module_dir() / "starter" / FILE)
        _starter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_starter)
    return _starter


def solution():
    """Load judges.py fresh (its `import bot` finds the bot loaded above)."""
    bot()
    if str(work_dir()) not in sys.path:
        sys.path.insert(0, str(work_dir()))
    module = load_solution(FILE)
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your judges.py has no {name}. It came with the starter file: copy just the "
                 f"{name} definition from modules/llm-judges/starter/judges.py into your file, "
                 "and keep the rest of your work.", see=PROJECT)
    for name in FROZEN:
        if getattr(module, name) != getattr(starter(), name):
            fail(f"{name} in your judges.py isn't the one the starter has. It's ready-made, and "
                 "the checks (and the fake model's recorded replies) rely on it: copy just the "
                 f"{name} definition from modules/llm-judges/starter/judges.py into your file.",
                 see=PROJECT)
    return module


def gate():
    """Load gate.py fresh. Its `from judges import ...` imports your judges.py."""
    solution()
    sys.modules.pop("judges", None)
    module = load_solution(GATE_FILE)
    for name in GATE_GIVEN:
        if not hasattr(module, name):
            fail(f"Your gate.py has no {name}. It came with the starter file: keep it as it was. "
                 "(The starter is in modules/llm-judges/starter/gate.py.)", see=PROJECT)
    return module


def get_function(module, name, file=FILE):
    func = getattr(module, name, None)
    if func is None:
        source = (work_dir() / file).read_text()
        if re.search(rf"^[ \t]+def {name}\(", source, re.MULTILINE):
            fail(f"Your {file} has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your {file}. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def run(module, name, *args, task, see, file=FILE, **kwargs):
    """Call one of the learner's functions; "not written yet" and crashes become kind messages."""
    func = get_function(module, name, file)
    shown = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    try:
        return func(*args, **kwargs)
    except NotImplementedError as err:
        stub = getattr(err, "__traceback__", None)
        where = name
        while stub is not None:
            where = stub.tb_frame.f_code.co_name
            stub = stub.tb_next
        if where != name:
            fail(f"{name}() calls {where}(), which isn't written yet. Write {where}() first (see "
                 "the lesson's tasks, in order).", see=see)
        fail(f"{name}() isn't written yet. {task} asks you to replace its "
             "`raise NotImplementedError` line with your code.", see=see)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"{name}({shown}) crashed with {type(err).__name__}: {err}. Try the same call at the "
             f"prompt, `uv run python -i work/llm-judges/{file}`, to see the whole traceback.",
             see=see)


def short(value) -> str:
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


# ---------------------------------------------------------------------------------------------
# The labelled answers


def read_answers() -> list[dict]:
    """work/llm-judges/answers.jsonl, read here, and checked against the starter's copy."""
    path = work_dir() / "answers.jsonl"
    given = (module_dir() / "starter" / "answers.jsonl").read_text(encoding="utf-8")
    if not path.is_file():
        fail("I can't find work/llm-judges/answers.jsonl. Copy it back from "
             "modules/llm-judges/starter/answers.jsonl.", see=BOT)
    try:
        mine = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except ValueError:
        mine = None
    if mine != [json.loads(line) for line in given.splitlines() if line.strip()]:
        fail("work/llm-judges/answers.jsonl isn't the one the starter has. It holds the human "
             "labels you check your judge against: don't edit them, even where you disagree (the "
             "lesson explains why). Copy it back from modules/llm-judges/starter/answers.jsonl.",
             see=BOT)
    return mine


def human(entries) -> dict:
    return {entry["id"]: entry["human"] for entry in entries}


def by_id(entries, entry_id) -> dict:
    return next(entry for entry in entries if entry["id"] == entry_id)


def chunks_of(ids):
    every = bot().chunks_by_id()
    return [every[chunk_id] for chunk_id in ids]


# ---------------------------------------------------------------------------------------------
# The reference, computed here in the same run


def ref_messages(question, chunks, answer):
    extracts = "\n\n".join(f'<chunk id="{c["id"]}">\n{c["text"]}\n</chunk>' for c in chunks)
    return [{"role": "system", "content": "Grade the answer: good or bad."},
            {"role": "user", "content": f"Question: {question}\n\n{extracts}\n\nAnswer: {answer}"}]


def ref_parse(text):
    try:
        reply = json.loads(text)
    except ValueError:
        return None
    if not isinstance(reply, dict) or reply.get("verdict") not in ("good", "bad"):
        return None
    if not isinstance(reply.get("reason"), str):
        return None
    return {"verdict": reply["verdict"], "reason": reply["reason"]}


def ref_judge(question, chunks, answer):
    messages = ref_messages(question, chunks, answer)
    text = bot().chat(messages, response_format=starter().VERDICT)
    verdict = ref_parse(text)
    if verdict is None:
        messages = messages + [{"role": "assistant", "content": text},
                               {"role": "user", "content": starter().RETRY}]
        verdict = ref_parse(bot().chat(messages, response_format=starter().VERDICT))
    return verdict or {"verdict": None, "reason": "unreadable"}


def ref_table(judged, labels):
    table = {"good": {"good": 0, "bad": 0}, "bad": {"good": 0, "bad": 0}}
    for entry_id, verdict in judged.items():
        table[verdict][labels[entry_id]] += 1
    return table


def ref_agreement(table):
    total = sum(table["good"].values()) + sum(table["bad"].values())
    return (table["good"]["good"] + table["bad"]["bad"]) / total


def ref_kappa(table):
    total = sum(table["good"].values()) + sum(table["bad"].values())
    observed = ref_agreement(table)
    judge_good = sum(table["good"].values()) / total
    human_good = (table["good"]["good"] + table["bad"]["good"]) / total
    expected = judge_good * human_good + (1 - judge_good) * (1 - human_good)
    return (observed - expected) / (1 - expected)


def ref_sign_test(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    k = max(wins, losses)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n)


def ref_ab(cases):
    """(good_a, good_b) on a fresh fake, from the reference judge."""
    b = bot()
    good_a, good_b = {}, {}
    with fake():
        for case in cases:
            chunks = chunks_of(case["chunks"])
            for system, good in ((b.SYSTEM, good_a), (starter().PROMPT_B, good_b)):
                reply = b.answer(case["question"], chunks, system=system)
                good[case["id"]] = ref_judge(case["question"], chunks, reply["answer"])["verdict"] == "good"
    return good_a, good_b


def ref_scores(cases):
    b = bot()
    good = cited = with_lesson = 0
    with fake():
        for case in cases:
            chunks = chunks_of(case["chunks"])
            reply = b.answer(case["question"], chunks)
            good += ref_judge(case["question"], chunks, reply["answer"])["verdict"] == "good"
            if case["lesson"] is not None:
                with_lesson += 1
                cited += case["lesson"] in [s.split("#")[0] for s in reply["sources"]]
    return {"good": good / len(cases), "cites": cited / with_lesson}


def close(a, b, tolerance=1e-9) -> bool:
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) <= tolerance


# ---------------------------------------------------------------------------------------------
# The fake model


@contextlib.contextmanager
def fake(script=None):
    """The course's fake model (this module's script, or another), with LLM_BASE_URL,
    LLM_API_KEY and LLM_MODEL pointing at it (as `uv run course live` sets them, they beat any
    .env)."""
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


def text_of(request) -> str:
    """Everything in a recorded request's messages, as one text."""
    body = request.get("body") or {}
    return "\n".join(str(m.get("content")) for m in body.get("messages") or [] if isinstance(m, dict))


def judge_requests(llm):
    return [r for r in llm.model_requests if (r["body"] or {}).get("response_format") is not None]


def bot_requests(llm):
    return [r for r in llm.model_requests if (r["body"] or {}).get("response_format") is None]


__all__ = ["expect", "fail"]
