"""Ticket classifier: sort support tickets into labels with a prompt, and measure how well it does."""

import json
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).parent
load_dotenv(HERE / ".env")  # this module's settings: the course's fake model
load_dotenv(HERE.parent.parent / ".env")  # the course folder's: your real model (Task 5)

LABELS = ["billing", "bug", "account", "feature_request"]
EVAL_FILE = HERE / "eval_set.jsonl"
TRIES = 6  # how many times ask() sends a request that is rate-limited (429) before giving up


def ask(messages):
    """Ready-made: send messages to the model, and give back the reply's text.

    messages is a list of {"role": ..., "content": ...} dictionaries. The model is the one in
    LLM_BASE_URL, LLM_API_KEY and LLM_MODEL (from the .env files above), or the course's fake
    model if they aren't set.
    """
    base_url = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8100/v1").rstrip("/")
    key = os.environ.get("LLM_API_KEY", "course-test-key")
    model = os.environ.get("LLM_MODEL", "course-model")
    for attempt in range(1, TRIES + 1):
        response = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "messages": messages, "temperature": 0},
            timeout=60,
        )
        if response.status_code != 429 or attempt == TRIES:
            break
        try:
            wait = float(response.headers["Retry-After"])  # the seconds the API asks you to wait
        except (KeyError, ValueError):
            wait = 2 ** attempt  # no usable Retry-After: wait 2, 4, 8, 16, 32 seconds
        print(f"rate-limited (429): waiting {wait:g} seconds, then trying again", file=sys.stderr)
        time.sleep(wait)
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as err:
        raise RuntimeError(f"the model API answered {err.response.status_code}: "
                           f"{err.response.text}") from err
    return response.json()["choices"][0]["message"]["content"] or ""


def load_eval_set(path=EVAL_FILE):
    """Ready-made: the labelled tickets in eval_set.jsonl, as a list of
    {"ticket": ..., "label": ...} dictionaries."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def zero_shot_prompt(ticket):
    """Task 1: the prompt that asks the model to label one ticket, with no examples."""
    raise NotImplementedError


def get_label(prompt):
    """Task 1: send prompt to the model as one user message; give back its answer, cleaned."""
    raise NotImplementedError


# Task 2: your examples, as (ticket, label) pairs. At least one for each label.
EXAMPLES = []


def format_examples(examples):
    """Task 2: the examples as text: each ticket in <ticket> tags, then a Label: line."""
    raise NotImplementedError


def few_shot_prompt(ticket):
    """Task 2: the zero-shot prompt, plus your examples."""
    raise NotImplementedError


# Task 3: your prompt template, with {labels}, {examples} and {ticket} in it.
TEMPLATE = ""


def render(template, ticket):
    """Task 3: template with its variables filled in, for this ticket."""
    raise NotImplementedError


def score(template, items):
    """Task 4: label every item with template; give back (accuracy, misses)."""
    raise NotImplementedError


# Task 6 (optional): the Task 1 prompt, as a template with {labels} and {ticket} in it.
ZERO_SHOT_TEMPLATE = ""


def compare(template_a, template_b, items):
    """Task 6 (optional): score both templates on items, and list the tickets that changed."""
    raise NotImplementedError
