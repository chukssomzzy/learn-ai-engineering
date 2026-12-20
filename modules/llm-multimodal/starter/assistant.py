"""Eyes and ears for the assistant: it reads a screenshot, hears a spoken question, and answers
it, using both.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-multimodal

Then, in your first terminal:

    uv run python work/llm-multimodal/assistant.py
"""

import base64
import os
import re
import sys
import time
import wave
from pathlib import Path

import httpx
import sherpa_onnx
from dotenv import load_dotenv
from faster_whisper import WhisperModel

from course.embeddings import load_tts  # the course's voice, for Task 5 (optional)

HERE = Path(__file__).parent  # work/llm-multimodal/
load_dotenv(HERE / ".env")  # this module's settings: the course's fake model
load_dotenv(HERE.parent.parent / ".env")  # the course folder's: your real model (Task 4)

SCREENSHOT = HERE / "screenshot.png"  # a terminal showing a Git error
QUESTION = HERE / "question.wav"  # a spoken question about it (16 kHz, mono)
SPOKEN_ANSWER = HERE / "answer.wav"  # Task 5 (optional): where the spoken answer goes

TRIES = 6  # how many times chat() sends a rate-limited (429) request before giving up

# Task 1: the image types the assistant sends, by file extension, and the biggest file it sends.
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
               ".webp": "image/webp"}
MAX_IMAGE_BYTES = 5_000_000  # 5 MB: far more than a screenshot needs, well under Gemini's 20 MB

# Task 2: Whisper tiny, converted for faster-whisper, at the exact version the course downloaded.
WHISPER = "Systran/faster-whisper-tiny"
WHISPER_REVISION = "d90ca5fe260221311c53c58e660288d3deb8d356"

DESCRIBE_SYSTEM = (
    "You describe screenshots for a beginner programmer. Copy any command and error message "
    "you can read exactly, then say in one or two plain sentences what went wrong.")
DESCRIBE_QUESTION = "What does this screenshot show?"

ANSWER_SYSTEM = (
    "You help beginners with Git and Python. Answer in two to four short sentences, in plain "
    "words, with the exact commands to run. If they describe a screenshot, use what it shows.")
# Task 3: the start of the message that carries the screenshot's description.
SCREENSHOT_NOTE = "Here is a description of the screenshot I'm asking about:\n"
# Task 5 (optional): the characters the voice can say. Anything else becomes a space.
UNSPEAKABLE = r"[^A-Za-z0-9\s.,?!':-]"


class AssistantError(Exception):
    """The settings are missing, or the model API said no."""


# ---------------------------------------------------------------------------------------------
# Talking to the model: given, ready to use


def settings():
    """LLM_BASE_URL, LLM_API_KEY and LLM_MODEL, from the environment (.env, see above)."""
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise AssistantError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                             "work/llm-multimodal/ (see the lesson).")
    return os.environ["LLM_BASE_URL"].rstrip("/"), os.environ["LLM_API_KEY"], os.environ["LLM_MODEL"]


def chat(messages):
    """Send the conversation to the model, and give back its reply's text. A rate-limited
    request (429) is sent again, after the wait the API asks for (Retry-After), or 2, 4, 8...
    seconds. It waits up to 4 minutes for an answer: a local model's first request loads the model
    into memory first, which on a CPU can take minutes."""
    base_url, key, model = settings()
    body = {"model": model, "messages": messages}
    for attempt in range(1, TRIES + 1):
        response = httpx.post(f"{base_url}/chat/completions", json=body, timeout=240,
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
        raise AssistantError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()["choices"][0]["message"]["content"] or ""


_whisper = None  # loaded the first time transcribe() needs it, then kept


def whisper_model():
    """Whisper tiny, on the CPU, with 8-bit weights (int8). Loaded once (a second or two)."""
    global _whisper
    if _whisper is None:
        _whisper = WhisperModel(WHISPER, revision=WHISPER_REVISION, device="cpu",
                                compute_type="int8")
    return _whisper


# ---------------------------------------------------------------------------------------------
# Your functions


def image_part(path, max_bytes=MAX_IMAGE_BYTES):
    """Task 1: the image file as a content part, {"type": "image_url", "image_url": {"url":
    "data:image/png;base64,..."}}. A missing file, a type not in IMAGE_TYPES, or a file bigger
    than max_bytes raises an error before anything is sent."""
    raise NotImplementedError


def describe_image(path, question=DESCRIBE_QUESTION):
    """Task 1: send the image with a question about it. Give back the model's description."""
    raise NotImplementedError


def transcribe(path):
    """Task 2: what is said in a WAV file, with Whisper. Give back a dictionary: "text", "language",
    "probability", "seconds" (how long the audio is) and "took" (how long Whisper took)."""
    raise NotImplementedError


def answer(question, description=None):
    """Task 3: ask the assistant the question, with the screenshot's description if there is
    one. Give back its answer."""
    raise NotImplementedError


def assist(image_path, audio_path):
    """Task 3: describe the image, transcribe the question, and answer it. Give back a dictionary:
    "description", "heard" (what transcribe() gave back) and "answer"."""
    raise NotImplementedError


def speak(text, path):
    """Task 5 (optional): say the text with the course's voice, into a WAV file at path, after
    taking out the characters it can't say (backticks, brackets...). Give back how many seconds of
    audio it wrote."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Running it: given


def main(args=None):
    """Read the screenshot, hear the question, answer it; with --speak, say the answer too."""
    args = sys.argv[1:] if args is None else args
    result = assist(SCREENSHOT, QUESTION)
    heard = result["heard"]
    print(f"Screenshot: {result['description']}")
    print(f"Heard: {heard['text']} ({heard['language']}, {heard['seconds']:.1f} s of audio, "
          f"transcribed in {heard['took']:.1f} s)")
    print(f"Answer: {result['answer']}")
    if "--speak" in args:
        seconds = speak(result["answer"], SPOKEN_ANSWER)
        print(f"Spoken: {SPOKEN_ANSWER.name} ({seconds:.1f} s)")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` only loads the file
    try:
        main()
    except AssistantError as err:
        sys.exit(f"AssistantError: {err}")
