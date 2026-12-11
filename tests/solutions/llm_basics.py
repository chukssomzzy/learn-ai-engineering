"""Reference solution for llm-basics: a cost estimator built in 7 tasks (Tasks 1-6 required, 7 optional).

Written the way the lesson teaches, so tests can swap in a single mistaken part with
`write(learner, name=code)`. HEADER is what the starter already gives (imports, the price table,
the chat, the scores, load_recorded, try_settings, call_model and main); PARTS are what the learner writes,
in file order, and TRAILER ends the file. STUBS are the same parts as the starter has them, and `starter()` builds the whole starter
file, so the module test can check that modules/llm-basics/starter/solution.py is exactly that.
"""

from pathlib import Path

DOC = '''"""Cost estimator: count tokens, price a call and a whole chat, see how sampling picks a
token, and read what a call really cost from the model's usage.

Tasks 1 to 5 work offline: the course's tokenizer, a price table and recorded replies. Task 6
sends one real question to the model in your .env, with: uv run course live llm-basics
'''

STARTER_DOC = DOC + '''
Each task in the lesson's "Your project" section adds to this file. Replace each
`raise NotImplementedError` with your own code, and keep the def lines as they are.
Try your code with:   uv run python -i work/llm-basics/solution.py
Run main() with:      uv run python work/llm-basics/solution.py
Check your work with: uv run course check llm-basics
"""
'''

GIVEN = '''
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
'''

HEADER = DOC + '"""\n' + GIVEN

PARTS = {
    "count": '''

def count(text):
    return count_tokens(text)
''',
    "call_cost": '''

def call_cost(model, input_tokens, output_tokens):
    if model not in PRICES:
        raise ValueError(f"no price for model {model!r}")
    price = PRICES[model]
    return (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000
''',
    "conversation": '''

def count_messages(messages):
    total = 0
    for message in messages:
        total += count(message["content"])
    return total


def turn_tokens(messages):
    turns = []
    for i, message in enumerate(messages):
        if message["role"] == "assistant":
            turns.append((count_messages(messages[:i]), count(message["content"])))
    return turns


def conversation_cost(model, messages):
    total = 0
    for input_tokens, output_tokens in turn_tokens(messages):
        total += call_cost(model, input_tokens, output_tokens)
    return total
''',
    "softmax": '''

def softmax(scores, temperature):
    if temperature == 0:
        best = max(scores, key=scores.get)
        return {token: 1.0 if token == best else 0.0 for token in scores}
    weights = {token: math.exp(score / temperature) for token, score in scores.items()}
    total = sum(weights.values())
    return {token: weight / total for token, weight in weights.items()}
''',
    "keep_top_p": '''

def keep_top_p(probs, top_p):
    kept = {}
    total = 0
    for token, p in sorted(probs.items(), key=lambda pair: pair[1], reverse=True):
        kept[token] = p
        total += p
        if total >= top_p:
            break
    return {token: p / total for token, p in kept.items()}
''',
    "sample": '''

def sample(probs, rng):
    return rng.choices(list(probs), weights=list(probs.values()))[0]
''',
    "models": '''

class CompletionTokensDetails(BaseModel):
    reasoning_tokens: int | None = None


class Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int | None = None
    completion_tokens_details: CompletionTokensDetails | None = None
''',
    "usage": '''

def read_usage(response):
    return Usage.model_validate(response["usage"])


def actual_cost(response):
    usage = read_usage(response)
    return call_cost(response["model"], usage.prompt_tokens, usage.completion_tokens)


def reasoning_tokens(response):
    details = read_usage(response).completion_tokens_details
    if details is None or details.reasoning_tokens is None:
        return 0
    return details.reasoning_tokens
''',
    "estimated_cost": '''

def estimated_cost(record):
    request = record["request"]
    reply = record["response"]["choices"][0]["message"]["content"]
    return call_cost(request["model"], count_messages(request["messages"]), count(reply))
''',
    "live": '''

def compare(messages, response):
    reply = response["choices"][0]["message"]["content"] or ""
    usage = read_usage(response)
    return {
        "estimated_input": count_messages(messages),
        "real_input": usage.prompt_tokens,
        "estimated_output": count(reply),
        "real_output": usage.completion_tokens,
        "reasoning_tokens": reasoning_tokens(response),
    }
''',
    "trim_history": '''

def trim_history(messages, limit):
    system = []
    rest = list(messages)
    if rest and rest[0]["role"] == "system":
        system = [rest.pop(0)]
    while len(rest) > 1 and count_messages(system + rest) > limit:
        rest.pop(0)
    if count_messages(system + rest) > limit:
        raise ValueError(f"the system prompt and the newest message are {count_messages(system + rest)} "
                         f"tokens, more than the limit of {limit}")
    return system + rest
''',
}

# What each part looks like in the starter, before the learner writes it.
STUBS = {
    "count": '''

# Task 1
def count(text):
    """How many tokens text is, by the course's tokenizer.

    count("Hello, world!") -> 4
    """
    raise NotImplementedError
''',
    "call_cost": '''

# Task 2
def call_cost(model, input_tokens, output_tokens):
    """What one call costs, in dollars, at the PRICES for model (dollars per MILLION tokens).

    Raise ValueError, naming the model, if PRICES has no price for it.

    call_cost("example-mini", 1_000_000, 0) -> 0.15
    """
    raise NotImplementedError
''',
    "conversation": '''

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
''',
    "softmax": '''

# Task 4
def softmax(scores, temperature):
    """Turn next-token scores into probabilities that add up to 1, at this temperature.

    Temperature 0 means: always the top-scoring token (probability 1.0, the others 0.0).
    """
    raise NotImplementedError
''',
    "keep_top_p": '''

def keep_top_p(probs, top_p):
    """Keep the most likely tokens, highest first, until their probabilities add up to at least
    top_p. Give back the kept ones, highest first, scaled so they add up to 1 again."""
    raise NotImplementedError
''',
    "sample": '''

def sample(probs, rng):
    """Pick one token at random, each as likely as its probability says, using rng
    (a random.Random) to draw."""
    raise NotImplementedError
''',
    "models": '''

# Task 5: write the CompletionTokensDetails and Usage models here.
''',
    "usage": '''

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
''',
    "estimated_cost": '''

def estimated_cost(record):
    """What our tokenizer GUESSES the call cost: the request's messages as input, the visible
    reply as output, at the request model's prices."""
    raise NotImplementedError
''',
    "live": '''

# Task 6
def compare(messages, response):
    """Your tokenizer's estimate next to the provider's real count, as a dictionary with the
    keys estimated_input, real_input, estimated_output, real_output and reasoning_tokens.
    The reply's text may be None: count it as empty."""
    raise NotImplementedError
''',
    "trim_history": '''

# Task 7 (optional)
def trim_history(messages, limit):
    """A new list of messages that fits in limit tokens: keep the system prompt (if the first
    message is one) and the newest message, and drop the oldest of the others until it fits.

    Raise ValueError if even the system prompt and the newest message don't fit.
    Don't change the list you were given.
    """
    raise NotImplementedError
''',
}

assert list(STUBS) == list(PARTS)

# The end of the file: `python work/llm-basics/solution.py` (and `uv run course live`) runs main().
TRAILER = '''

# Run the file to call main(); `python -i` (to try your functions) doesn't call it.
if __name__ == "__main__" and not sys.flags.interactive:
    main()
'''

# Lesson-numbered versions of a part, and common mistakes, are built by the module test.


def build(**replace: str) -> str:
    """The reference solution as text, with some parts replaced ("" leaves a part out).

    `extra=...` adds code at the end; `header=...` replaces the given part.
    """
    unknown = set(replace) - set(PARTS) - {"extra", "header"}
    assert not unknown, unknown
    parts = {**PARTS, **{k: v for k, v in replace.items() if k in PARTS}}
    return (replace.get("header", HEADER) + "".join(parts.values()) + replace.get("extra", "")
            + TRAILER)


def starter() -> str:
    """The starter file, word for word."""
    return STARTER_DOC + GIVEN + "".join(STUBS.values()) + TRAILER


SOLUTION = build()


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some parts replaced."""
    (learner / "work/llm-basics/solution.py").write_text(build(**replace))


def live_record(**changes) -> dict:
    """A live_run.json as `uv run course live llm-basics` writes it, after one real call."""
    call = {
        "path": "/v1beta/openai/chat/completions",
        "status": 200,
        "model": "gemini-3.5-flash-lite",
        "response_id": "resp-live-1",
        "finish_reason": "stop",
        "usage": {"prompt_tokens": 11, "completion_tokens": 29, "total_tokens": 40},
        "reply_preview": "Sunlight scatters off the gases in the air, and blue light scatters most.",
        "seconds": 2.4,
        "message_count": 1,
    }
    call.update(changes)
    return {"slug": "llm-basics", "when": "2026-12-11T10:00:00Z",
            "upstream_host": "generativelanguage.googleapis.com", "calls": [call]}


def commit_live_run(learner: Path, record: dict | None = None, *, commit: bool = True) -> None:
    """Make sure .env is ignored, write work/llm-basics/live_run.json and commit both."""
    import json
    import subprocess

    gitignore = learner / ".gitignore"
    text = gitignore.read_text() if gitignore.exists() else ""
    if ".env" not in text.splitlines():
        gitignore.write_text(text + ("" if text.endswith("\n") or not text else "\n") + ".env\n")
    (learner / "work/llm-basics/live_run.json").write_text(json.dumps(record or live_record(), indent=2))
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", "-A"], cwd=learner, check=True, capture_output=True)
        subprocess.run([*git, "commit", "-q", "-m", "llm-basics: live run"], cwd=learner, check=True,
                       capture_output=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    commit_live_run(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks (1-6): Task 7 is still the starter's stub."""
    write(learner, trim_history=STUBS["trim_history"])
    commit_live_run(learner)
