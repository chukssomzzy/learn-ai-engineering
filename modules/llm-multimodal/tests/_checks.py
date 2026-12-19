"""Shared helpers for this module's task checks (not a test file itself).

The learner builds an assistant with eyes and ears in work/llm-multimodal/assistant.py. Anything
that talks to a model talks to the course's fake model server (src/course/fake_llm.py, with this
module's fake_llm.json), on a free port, started afresh for each check. The fake checks every
image and audio part the way Gemini's OpenAI-compatible endpoint does, and records what each
request carried (`images`, `audio`), so the checks judge what was SENT. Speech runs on the real
local models: Whisper tiny (faster-whisper, int8 on the CPU) and the Kitten voice. Transcripts are
compared word by word, lowercased and without punctuation, never as exact strings: int8 maths
can differ a little from one CPU to another.
"""

from __future__ import annotations

import ast
import contextlib
import os
import re

from course.testing import FriendlyFailure, expect, fail, fake_llm, load_solution, module_dir, work_dir

KEY = "course-test-key"
MODEL = "course-model"
FILE = "assistant.py"

# Lesson anchors
SEEING = "lesson.md#how-a-model-sees-an-image"
SENDING = "lesson.md#sending-an-image"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
WHISPER = "lesson.md#speech-to-text-with-whisper"
WER = "lesson.md#word-error-rate"
TTS = "lesson.md#text-to-speech"
HOSTED = "lesson.md#hosted-audio-input"
PRIVACY = "lesson.md#privacy-images-and-voices"
REAL = "lesson.md#real-models"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-describe-an-image"
TASK2 = "lesson.md#task-2-transcribe-a-voice-question"
TASK3 = "lesson.md#task-3-answer-it"
TASK4 = "lesson.md#task-4-run-it-on-a-real-model"
TASK5 = "lesson.md#task-5-speak-the-answer-back"

GIVEN = ("SCREENSHOT", "QUESTION", "SPOKEN_ANSWER", "IMAGE_TYPES", "MAX_IMAGE_BYTES", "WHISPER",
         "WHISPER_REVISION", "DESCRIBE_SYSTEM", "DESCRIBE_QUESTION", "ANSWER_SYSTEM",
         "SCREENSHOT_NOTE", "UNSPEAKABLE", "AssistantError", "settings", "chat", "whisper_model",
         "main")
# Given values the fake model's recorded replies (and the checks) depend on.
PINNED = ("IMAGE_TYPES", "MAX_IMAGE_BYTES", "WHISPER", "WHISPER_REVISION", "DESCRIBE_SYSTEM",
          "DESCRIBE_QUESTION", "ANSWER_SYSTEM", "SCREENSHOT_NOTE", "UNSPEAKABLE")

# What the spoken question says, as words (question.wav).
QUESTION_WORDS = ["why", "was", "my", "push", "rejected", "and", "how", "do", "i", "fix", "it"]


def starter_values() -> dict:
    """The pinned constants, as the starter file has them."""
    tree = ast.parse((module_dir() / "starter" / FILE).read_text())
    values = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            name = getattr(node.targets[0], "id", None)
            if name in PINNED:
                values[name] = ast.literal_eval(node.value)
    return values


def assistant():
    """Load assistant.py fresh, and check the given parts are still there, as given."""
    module = load_solution(FILE)
    missing = [name for name in GIVEN if not hasattr(module, name)]
    if missing:
        fail(f"Your assistant.py has no {', '.join(missing)}. It came with the starter file, "
             "ready-made: copy that definition from modules/llm-multimodal/starter/assistant.py "
             "into your assistant.py, where it was, and keep your own code as it is.", see=PROJECT)
    for name, value in starter_values().items():
        if getattr(module, name) != value:
            fail(f"Keep {name} in assistant.py as the starter has it. The fake model's recorded "
                 "replies, and the checks, expect the starter's value: copy that one line (or "
                 f"block), `{name} = ...`, from modules/llm-multimodal/starter/assistant.py over "
                 "yours.", see=PROJECT)
    return module


def screenshot():
    return work_dir() / "screenshot.png"


def question():
    path = work_dir() / "question.wav"
    if not path.is_file():
        fail("I can't find work/llm-multimodal/question.wav, the spoken question. Copy it back from "
             "modules/llm-multimodal/starter/question.wav.", see=PROJECT)
    return path


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        source = (work_dir() / FILE).read_text()
        if f"\n    def {name}(" in source or f"\n\tdef {name}(" in source:
            fail(f"Your {FILE} has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your {FILE}. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def run(module, name, *args, task, see, **kwargs):
    """Call one of the learner's functions; "not written yet" and crashes become kind messages."""
    func = get_function(module, name)
    shown = ", ".join([short(a) for a in args] + [f"{k}={short(v)}" for k, v in kwargs.items()])
    try:
        return func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet. {task} asks you to replace its `raise "
             "NotImplementedError` line with your code. (If it is written, a function it calls "
             "isn't yet.)", see=see)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"{name}({shown}) crashed with {type(err).__name__}: {err}"[:900] + explain_crash(err)
             + f" Try the same call at the prompt, `uv run python -i work/llm-multimodal/{FILE}`, "
             "to see the whole traceback.", see=crash_anchor(err) or see)


def explain_crash(err) -> str:
    text = str(err)
    if "answered 400" in text and "system message's content parts" in text:
        return (" The fake model refused the image part, as Gemini would: images go in a user "
                "message, beside the question. A system message holds text only.")
    if "answered 400" in text and ("image" in text or "content[" in text):
        return (" The fake model refused the image part, as Gemini would: its message names the "
                "part (messages[i].content[j]) and says what was wrong.")
    if "answered 400" in text:
        return " The fake model refused the request: its message says what was wrong."
    if isinstance(err, UnicodeDecodeError):
        return (" An image or a sound is bytes, not text: read it with path.read_bytes() (or "
                "open(path, \"rb\")), never read_text().")
    if isinstance(err, KeyError):
        return " A dictionary didn't have that key."
    return ""


def crash_anchor(err) -> str | None:
    text = str(err)
    if "answered 400" in text:
        return READING
    if isinstance(err, UnicodeDecodeError):
        return SENDING
    return None


def short(value) -> str:
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


def raises(module, name, *args, **kwargs):
    """Call a learner function that should raise. Give back the error, or None if it didn't."""
    func = get_function(module, name)
    try:
        func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet.", see=PROJECT)
    except FriendlyFailure:
        raise
    except Exception as err:  # noqa: BLE001 - the error is what's checked
        return err
    return None


@contextlib.contextmanager
def fake(script=None):
    """The course's fake model, fresh, with LLM_BASE_URL, LLM_API_KEY and LLM_MODEL pointing at it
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


def words(text) -> list[str]:
    """The words in a text, lowercased, without punctuation."""
    return re.findall(r"[a-z0-9']+", str(text).lower())


def overlap(want: list[str], got: list[str]) -> float:
    """The share of the wanted words that are in got (each counted once)."""
    have = set(got)
    return sum(1 for w in want if w in have) / len(want)


def recorded(rule_name: str) -> str:
    import json

    script = json.loads((module_dir() / "fake_llm.json").read_text())
    return next(r["reply"]["text"] for r in script["rules"] if r["name"] == rule_name)


__all__ = ["expect", "fail"]
