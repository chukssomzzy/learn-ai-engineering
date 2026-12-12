"""Explain-my-error helper: ask a model what a Python error means.

Start the course's fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-first-call
"""

import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).parent  # this file's folder: work/llm-first-call
BASE_URL = "http://127.0.0.1:8100/v1"  # the course's fake model (Task 4 reads it from .env instead)
MODEL = "course-model"  # the fake model's name (Task 4 reads it from .env instead)
TIMEOUT = 60  # seconds to wait for an answer: a model can take a while to write one
MAX_TOKENS = 1000  # the longest reply to ask for, in tokens (Task 2)
ANTHROPIC_VERSION = "2026-10-21"  # the version of Anthropic's API this code is written for (Task 5)

# Task 1: load this module's .env, then the course folder's .env, on the next two lines.


# Task 2: write your system prompt between the quotes.
SYSTEM_PROMPT = ""


# Task 4: write the LLMError class here.


def settings():
    """Task 4: give back the base URL, the key and the model, read from .env, in that order."""
    raise NotImplementedError


def send(messages):
    """Send messages (a list of dictionaries) to the model. Give back the text of its reply.

    Task 1: POST them to BASE_URL + "/chat/completions", with the key from LLM_API_KEY.
    Task 2: ask for at most MAX_TOKENS tokens.
    Task 4: use settings() instead of BASE_URL and MODEL. Raise LLMError when the API says no.
    """
    raise NotImplementedError


def explain(error):
    """Task 2: send the system prompt and the error. Give back the model's explanation."""
    raise NotImplementedError


def new_chat():
    """Task 3: a new conversation: a list holding only the system message."""
    raise NotImplementedError


def chat_turn(history, text):
    """Task 3: add text to history, send all of it, add the reply to history, give back the reply."""
    raise NotImplementedError


def send_anthropic(messages):
    """Task 5: the same as send(), through Anthropic's Messages API.

    It takes the same messages and gives back the same kind of text: the system message goes in
    the top-level "system" field, and the reply's text is in its "content" blocks.
    """
    raise NotImplementedError


def stream(messages):
    """Task 7 (optional): like send(), but yield the reply's text piece by piece, as it arrives."""
    raise NotImplementedError


# Task 6: `uv run course live llm-first-call` runs this file as a program, so the part below runs,
# against the model your .env names. It doesn't run when the checks load your file, or under
# `python -i` (sys.flags.interactive), where you try your functions yourself.
if __name__ == "__main__" and not sys.flags.interactive:
    error = "NameError: name 'prnt' is not defined. Did you mean: 'print'?"
    history = new_chat()
    print("You:  ", error)
    print("Model:", chat_turn(history, error))
    print()
    print("You:   How do I fix it?")
    print("Model:", chat_turn(history, "How do I fix it?"))
