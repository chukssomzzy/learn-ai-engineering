"""Reference solution for llm-first-call: the Explain-my-error helper, built in 7 tasks (Tasks 1-6
required, 7 optional). Task 6 is the live run: its only product is a committed live_run.json.

Written the way the lesson teaches, so tests can swap in a single mistaken part with
`write(learner, name=code)`. HEADER is what the starter already gives (imports and constants);
PARTS are what the learner writes, in file order ("main" is given by the starter, as it is).
SEND_TASK1 and SEND_TASK2 are `send` as Tasks 1 and 2 leave it, before Task 4 moves its settings
into .env.
"""

import json
import subprocess
from pathlib import Path

SLUG = "llm-first-call"

# What `uv run course live llm-first-call` writes after a good run against a real provider.
LIVE_RUN = {
    "slug": SLUG,
    "when": "2026-12-11T10:15:00Z",
    "upstream_host": "generativelanguage.googleapis.com",
    "calls": [
        {"path": "/v1beta/openai/chat/completions", "status": 200, "model": "gemini-3.5-flash-lite",
         "response_id": "resp-live-1", "finish_reason": "stop",
         "usage": {"prompt_tokens": 61, "completion_tokens": 58, "total_tokens": 119},
         "reply_preview": "A NameError means Python doesn't recognise the name prnt.", "seconds": 1.4,
         "message_count": 2},
        {"path": "/v1beta/openai/chat/completions", "status": 200, "model": "gemini-3.5-flash-lite",
         "response_id": "resp-live-2", "finish_reason": "stop",
         "usage": {"prompt_tokens": 131, "completion_tokens": 40, "total_tokens": 171},
         "reply_preview": "Change prnt to print on the line the traceback shows.", "seconds": 1.1,
         "message_count": 4},
    ],
}

HEADER = '''"""Explain-my-error helper: ask a model what a Python error means.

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
'''

# Given by the starter, unchanged: what `uv run course live llm-first-call` runs (Task 6).
MAIN = '''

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
'''

PARTS = {
    "load": '''
load_dotenv(HERE / ".env")
load_dotenv(HERE.parent.parent / ".env")
''',
    "prompt": '''

SYSTEM_PROMPT = (
    "You help beginners understand Python error messages. "
    "Explain what the error means in plain words, say the most likely cause, "
    "and suggest one fix. Keep it under 80 words."
)
''',
    "error": '''

class LLMError(Exception):
    """The model's API said no."""
''',
    "settings": '''

def settings():
    base_url = os.environ["LLM_BASE_URL"].rstrip("/")
    key = os.environ["LLM_API_KEY"]
    model = os.environ["LLM_MODEL"]
    return base_url, key, model
''',
    "send": '''

def send(messages):
    base_url, key, model = settings()
    try:
        response = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "messages": messages, "max_tokens": MAX_TOKENS},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as err:
        status = err.response.status_code
        raise LLMError(f"the model's API answered {status}: {err.response.text}") from err
    return response.json()["choices"][0]["message"]["content"]
''',
    "explain": '''

def explain(error):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": error},
    ]
    return send(messages)
''',
    "chat": '''

def new_chat():
    return [{"role": "system", "content": SYSTEM_PROMPT}]


def chat_turn(history, text):
    history.append({"role": "user", "content": text})
    reply = send(history)
    history.append({"role": "assistant", "content": reply})
    return reply
''',
    "anthropic": '''

def send_anthropic(messages):
    base_url, key, model = settings()
    system = "\\n\\n".join(m["content"] for m in messages if m["role"] == "system")
    body = {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "messages": [m for m in messages if m["role"] != "system"],
    }
    if system:
        body["system"] = system
    try:
        response = httpx.post(
            f"{base_url}/messages",
            headers={"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION},
            json=body,
            timeout=TIMEOUT,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as err:
        status = err.response.status_code
        raise LLMError(f"the model's API answered {status}: {err.response.text}") from err
    blocks = response.json()["content"]
    return "".join(block["text"] for block in blocks if block["type"] == "text")
''',
    "stream": '''

def stream(messages):
    base_url, key, model = settings()
    body = {"model": model, "messages": messages, "max_tokens": MAX_TOKENS, "stream": True}
    with httpx.stream(
        "POST",
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json=body,
        timeout=TIMEOUT,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith("data:"):
                continue
            data = line.removeprefix("data:").strip()
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            if not chunk["choices"]:
                continue
            piece = chunk["choices"][0]["delta"].get("content")
            if piece:
                yield piece
''',
    "main": MAIN,
}

# `send` as Task 1 leaves it: the fake model's address and name from the constants, the key from .env.
SEND_TASK1 = '''

def send(messages):
    key = os.environ["LLM_API_KEY"]
    response = httpx.post(
        BASE_URL + "/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": MODEL, "messages": messages},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]
'''

# Task 2 adds max_tokens.
SEND_TASK2 = SEND_TASK1.replace('json={"model": MODEL, "messages": messages},',
                                'json={"model": MODEL, "messages": messages, "max_tokens": MAX_TOKENS},')

# What each part looks like before it's written (as in the starter).
STUBS = {
    "load": '''
# Task 1: load this module's .env, then the course folder's .env, on the next two lines.
''',
    "prompt": '''

# Task 2: write your system prompt between the quotes.
SYSTEM_PROMPT = ""
''',
    "error": '''

# Task 4: write the LLMError class here.
''',
    "settings": '''

def settings():
    """Task 4: give back the base URL, the key and the model, read from .env, in that order."""
    raise NotImplementedError
''',
    "send": '''

def send(messages):
    """Send messages (a list of dictionaries) to the model. Give back the text of its reply.

    Task 1: POST them to BASE_URL + "/chat/completions", with the key from LLM_API_KEY.
    Task 2: ask for at most MAX_TOKENS tokens.
    Task 4: use settings() instead of BASE_URL and MODEL. Raise LLMError when the API says no.
    """
    raise NotImplementedError
''',
    "explain": '''

def explain(error):
    """Task 2: send the system prompt and the error. Give back the model's explanation."""
    raise NotImplementedError
''',
    "chat": '''

def new_chat():
    """Task 3: a new conversation: a list holding only the system message."""
    raise NotImplementedError


def chat_turn(history, text):
    """Task 3: add text to history, send all of it, add the reply to history, give back the reply."""
    raise NotImplementedError
''',
    "anthropic": '''

def send_anthropic(messages):
    """Task 5: the same as send(), through Anthropic's Messages API.

    It takes the same messages and gives back the same kind of text: the system message goes in
    the top-level "system" field, and the reply's text is in its "content" blocks.
    """
    raise NotImplementedError
''',
    "stream": '''

def stream(messages):
    """Task 7 (optional): like send(), but yield the reply's text piece by piece, as it arrives."""
    raise NotImplementedError
''',
    "main": MAIN,
}

STARTER = HEADER + "".join(STUBS.values())


def build(**replace: str) -> str:
    """The reference solution as text, with some parts replaced ("" leaves a part out).

    `extra=...` adds code at the end.
    """
    unknown = set(replace) - set(PARTS) - {"extra"}
    assert not unknown, unknown
    parts = {**PARTS, **{k: v for k, v in replace.items() if k in PARTS}}
    return HEADER + "".join(parts.values()) + replace.get("extra", "")


SOLUTION = build()


def ignore_env(learner: Path) -> None:
    """Task 1: make sure the course's .gitignore has its .env line (it ships with one), and copy
    .env.example to this module's .env, as the lesson says."""
    gitignore = learner / ".gitignore"
    lines = gitignore.read_text().splitlines() if gitignore.exists() else []
    if ".env" not in lines:
        gitignore.write_text("\n".join([*lines, ".env"]) + "\n")
    folder = learner / f"work/{SLUG}"
    if (folder / ".env.example").is_file() and not (folder / ".env").exists():
        (folder / ".env").write_text((folder / ".env.example").read_text())


def write_live_run(learner: Path, record: dict | None = None, *, track: bool = True) -> Path:
    """Task 6: the live_run.json `course live` writes (a good one by default), staged in Git."""
    path = learner / f"work/{SLUG}/live_run.json"
    path.write_text(json.dumps(LIVE_RUN if record is None else record, indent=2) + "\n")
    if track:
        subprocess.run(["git", "add", str(path)], cwd=learner, check=True, capture_output=True)
    return path


def write(learner: Path, *, live: bool = True, **replace: str) -> None:
    """Write solution.py (the reference with some parts replaced), the .gitignore line and,
    unless live=False, a good live_run.json."""
    ignore_env(learner)
    (learner / f"work/{SLUG}/solution.py").write_text(build(**replace))
    if live:
        write_live_run(learner)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks (1-6): stream() is still the starter's stub."""
    write(learner, stream=STUBS["stream"])


def break_it(learner: Path) -> None:
    """A wrong solution: the system prompt is sent as a user message."""
    write(learner, explain=PARTS["explain"].replace('{"role": "system", "content": SYSTEM_PROMPT}',
                                                    '{"role": "user", "content": SYSTEM_PROMPT}'))
