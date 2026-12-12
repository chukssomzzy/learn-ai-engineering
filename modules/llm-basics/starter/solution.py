"""Cost estimator: count tokens, price a call and a whole chat, see how sampling picks a
token, and read what a call really cost from the model's usage.

Tasks 1 to 5 work offline: the course's tokenizer, a price table and recorded replies. Task 6
sends one real question to the model in your .env, with: uv run course live llm-basics

Each task in the lesson's "Your project" section adds to this file. Replace each
`raise NotImplementedError` with your own code, and keep the def lines as they are.
Try your code with:   uv run python -i work/llm-basics/solution.py
Run main() with:      uv run python work/llm-basics/solution.py
Check your work with: uv run course check llm-basics
"""

import json
import math
import os
import random
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel

from course.tokenizer import count_tokens, load_tokenizer

# EXAMPLE prices, in dollars per million tokens. They are made up for the course, but shaped
# like a real price list. Real prices change: read them on your provider's pricing page.
PRICES = {
    "example-mini": {"input": 0.15, "output": 0.60},
    "example-large": {"input": 2.50, "output": 10.00},
    "example-reasoner": {"input": 1.10, "output": 4.40},
}

# Task 3: a short chat. Each assistant message is the reply to one call to the model.
CHAT = [
    {"role": "system", "content": "You are a patient Python tutor. Keep answers short."},
    {"role": "user", "content": "What is a list in Python?"},
    {"role": "assistant", "content": "A list holds several values in order, like [1, 2, 3]. You can add to it and change it."},
    {"role": "user", "content": "How do I add an item to one?"},
    {"role": "assistant", "content": "Use append: numbers.append(4) puts 4 at the end of the list called numbers."},
    {"role": "user", "content": "And how do I remove the last item?"},
    {"role": "assistant", "content": "Use pop: numbers.pop() removes the last item and gives it back to you."},
]

# Task 4: a model's scores for the next token after "My favourite fruit is".
SCORES = {"mango": 2.0, "apple": 1.5, "banana": 1.0, "kiwi": 0.0, "durian": -1.5}

# Task 5: calls recorded from a provider's API, in the folder this file is in.
RECORDED = Path(__file__).parent / "recorded_calls.json"


def load_recorded():
    """The recorded calls (Task 5): a list of {"request": ..., "response": ...} dictionaries."""
    return json.loads(RECORDED.read_text())


def try_settings(scores, temperature, top_p, n=1000, seed=0):
    """Task 4 (already written): pick the next token n times with these settings, and count
    how often each token came up. The same seed always gives the same counts."""
    rng = random.Random(seed)
    probs = keep_top_p(softmax(scores, temperature), top_p)
    counts = {}
    for _ in range(n):
        token = sample(probs, rng)
        counts[token] = counts.get(token, 0) + 1
    return dict(sorted(counts.items(), key=lambda pair: pair[1], reverse=True))


def call_model(base_url, key, model, messages):
    """Task 6 (already written): send messages to a model and give back its reply, as a
    dictionary. You'll write a call like this yourself, piece by piece, in the next module."""
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "messages": messages},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()


# Task 6: the question main() sends to a model.
QUESTION = "In one sentence, why is the sky blue?"

# Task 6: two .env files. This module's own (work/llm-basics/.env) points at the course's fake
# model; the one at the top of the course folder holds your real provider's settings.
MODULE_ENV = Path(__file__).parent / ".env"
COURSE_ENV = Path(__file__).resolve().parents[2] / ".env"


def main():
    """Task 6 (already written): send QUESTION to a model, then compare its real usage with your
    tokenizer's estimate. A plain run asks the course's fake model (this module's .env);
    `uv run course live llm-basics` runs it on the real model in the course folder's .env.
    """
    load_dotenv(MODULE_ENV)  # first: a setting that's already there is never changed
    load_dotenv(COURSE_ENV)
    base_url = os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8100/v1")
    key = os.environ.get("LLM_API_KEY", "course-test-key")
    model = os.environ.get("LLM_MODEL", "course-model")
    messages = [{"role": "user", "content": QUESTION}]
    response = call_model(base_url, key, model, messages)
    print(f"{response['model']} says: {response['choices'][0]['message']['content']}")
    if not response.get("usage"):
        print("  The provider sent no usage, so there are no real counts to compare.")
        return
    for name, value in compare(messages, response).items():
        print(f"  {name}: {value}")
    details = response["usage"].get("completion_tokens_details") or {}
    if details.get("reasoning_tokens") is None:
        print("  (The provider didn't report reasoning tokens, so 0 means 'not reported'.)")


# Task 1
def count(text):
    """How many tokens text is, by the course's tokenizer.

    count("Hello, world!") -> 4
    """
    raise NotImplementedError


# Task 2
def call_cost(model, input_tokens, output_tokens):
    """What one call costs, in dollars, at the PRICES for model (dollars per MILLION tokens).

    Raise ValueError, naming the model, if PRICES has no price for it.

    call_cost("example-mini", 1_000_000, 0) -> 0.15
    """
    raise NotImplementedError


# Task 3
def count_messages(messages):
    """How many tokens the contents of all the messages are, added up."""
    raise NotImplementedError


def turn_tokens(messages):
    """One (input tokens, output tokens) pair for each assistant message, in order.

    The input is every message BEFORE that reply (the whole history is sent again each time),
    and the output is the reply itself.
    """
    raise NotImplementedError


def conversation_cost(model, messages):
    """What the whole chat cost, in dollars: the cost of every call, added up."""
    raise NotImplementedError


# Task 4
def softmax(scores, temperature):
    """Turn next-token scores into probabilities that add up to 1, at this temperature.

    Temperature 0 means: always the top-scoring token (probability 1.0, the others 0.0).
    """
    raise NotImplementedError


def keep_top_p(probs, top_p):
    """Keep the most likely tokens, highest first, until their probabilities add up to at least
    top_p. Give back the kept ones, highest first, scaled so they add up to 1 again."""
    raise NotImplementedError


def sample(probs, rng):
    """Pick one token at random, each as likely as its probability says, using rng
    (a random.Random) to draw."""
    raise NotImplementedError


# Task 5: write the CompletionTokensDetails and Usage models here.


def read_usage(response):
    """The response's "usage" block, as a Usage."""
    raise NotImplementedError


def actual_cost(response):
    """What the call really cost, in dollars, from the response's usage and model."""
    raise NotImplementedError


def reasoning_tokens(response):
    """How many of the output tokens were hidden reasoning (0 if the usage doesn't say, or
    says null)."""
    raise NotImplementedError


def estimated_cost(record):
    """What our tokenizer GUESSES the call cost: the request's messages as input, the visible
    reply as output, at the request model's prices."""
    raise NotImplementedError


# Task 6
def compare(messages, response):
    """Your tokenizer's estimate next to the provider's real count, as a dictionary with the
    keys estimated_input, real_input, estimated_output, real_output and reasoning_tokens.
    The reply's text may be None: count it as empty."""
    raise NotImplementedError


# Task 7 (optional)
def trim_history(messages, limit):
    """A new list of messages that fits in limit tokens: keep the system prompt (if the first
    message is one) and the newest message, and drop the oldest of the others until it fits.

    Raise ValueError if even the system prompt and the newest message don't fit.
    Don't change the list you were given.
    """
    raise NotImplementedError


# Run the file to call main(); `python -i` (to try your functions) doesn't call it.
if __name__ == "__main__" and not sys.flags.interactive:
    main()
