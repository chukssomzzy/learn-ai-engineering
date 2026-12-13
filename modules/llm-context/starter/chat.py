"""Long-chat assistant: Sam, a study buddy that keeps a long chat inside a token budget,
summarises what it has to drop, remembers facts between sessions, and builds every request so
the provider can cache its start.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-context

Then, in your first terminal, chat with Sam (type bye to end the session):

    uv run python work/llm-context/chat.py

or watch the scripted demo, two short sessions (Task 5 runs it on a real model):

    uv run python work/llm-context/chat.py --demo
"""

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, ValidationError

from course.tokenizer import count_tokens

HERE = Path(__file__).parent  # work/llm-context/, where your .env is
MEMORY_FILE = HERE / "memory.json"  # Task 3: what Sam remembers between your sessions
DEMO_MEMORY_FILE = HERE / "demo_memory.json"  # the demo's own memory, emptied at each run
BUDGET = 280  # the most tokens one request should hold, counted with the course's tokenizer
TRIES = 6  # how many times chat() sends a request that is rate-limited (429) before giving up

SYSTEM = ("You are Sam, a friendly study buddy for someone learning to code. Answer in one to "
          "three short sentences, in plain words. Each user message starts with the time it was "
          "sent, in square brackets.")
MEMORY_HEADING = "What you remember about the user:"
SUMMARY_HEADING = "Summary of the conversation so far:"
SUMMARY_PROMPT = ("You summarise chats for Sam, a study buddy. Summarise the conversation you are "
                  "given in at most three sentences. Keep the user's name, facts about them, and "
                  "anything that was decided. Write only the summary.")
FACTS_PROMPT = ("You keep Sam's notes about a user. You get the facts you knew and a new "
                "conversation. Give back the whole updated list: keep the facts that are still "
                "true, add new lasting facts about the user, and drop any the user corrected. One "
                "short sentence per fact, at most 10 facts.")


# A short chat to try count() and trim() on (Task 1): the system prompt, three turns, and the
# newest user message.
EXAMPLE = [
    {"role": "system", "content": "You are Sam, a friendly study buddy."},
    {"role": "user", "content": "Hi! I'm Ada, and I'm learning Python."},
    {"role": "assistant", "content": "Nice to meet you, Ada!"},
    {"role": "user", "content": "What is a dictionary?"},
    {"role": "assistant", "content": "A dictionary maps keys to values, like a phone book maps "
                                     "names to numbers."},
    {"role": "user", "content": "How do I add a key?"},
    {"role": "assistant", "content": "Assign to it: ages[\"Ada\"] = 36."},
    {"role": "user", "content": "And how do I remove one?"},
]


class ChatError(Exception):
    """The model API said no, or the settings are missing."""


# ---------------------------------------------------------------------------------------------
# Given, ready to use


def connect():
    """A client and a model name, from .env: the one in this folder first (the fake model),
    then the one at the top of the course folder (your real model, Task 5). A setting that's
    already in the environment wins: `uv run course live` sets them itself."""
    load_dotenv(HERE / ".env")  # load_dotenv never replaces a setting that's already there
    load_dotenv(HERE.parent.parent / ".env")
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise ChatError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                        "work/llm-context/ (see the lesson).")
    key = os.environ["LLM_API_KEY"]
    client = httpx.Client(base_url=os.environ["LLM_BASE_URL"], timeout=60,
                          headers={"Authorization": f"Bearer {key}"})
    return client, os.environ["LLM_MODEL"]


def chat(client, model, messages, response_format=None):
    """Send the messages to the model. Give back its whole reply, a dictionary: the text is in
    reply["choices"][0]["message"]["content"], the token counts in reply["usage"].

    A 429 (too many requests) is sent again after the wait the API asks for (Retry-After), or
    2, 4, 8... seconds. Any other error status raises ChatError.
    """
    body = {"model": model, "messages": messages}
    if response_format is not None:
        body["response_format"] = response_format
    for attempt in range(1, TRIES + 1):
        response = client.post("/chat/completions", json=body)
        if response.status_code != 429 or attempt == TRIES:
            break
        try:
            wait = float(response.headers["Retry-After"])  # the seconds the API asks you to wait
        except (KeyError, ValueError):
            wait = 2 ** attempt  # no usable Retry-After: wait 2, 4, 8, 16, 32 seconds
        print(f"rate-limited (429): waiting {wait:g} seconds, then trying again", file=sys.stderr)
        time.sleep(wait)
    if response.is_error:
        raise ChatError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()


def now():
    """The time right now, like 'Sat 12 Dec 2026 14:03'. Task 4 puts it in each user message."""
    return datetime.now().strftime("%a %d %b %Y %H:%M")


def new_session(memory=None):
    """A fresh session: the facts Sam remembers, no summary yet, no turns yet, no usage yet."""
    return {"memory": list(memory or []), "summary": "", "history": [], "usage": []}


def transcript(messages):
    """Messages as plain text, one per line: 'user: ...' and 'assistant: ...'."""
    return "\n".join(f"{message['role']}: {message['content']}" for message in messages)


def facts_question(session):
    """Task 3: the text that asks for the updated facts: what Sam knew, then the session."""
    known = "\n".join(f"- {fact}" for fact in session["memory"]) or "(nothing yet)"
    talk = transcript(session["history"])
    if session["summary"]:
        talk = f"(earlier) {session['summary']}\n{talk}"
    return f"Facts you knew:\n{known}\n\nThe conversation:\n{talk}"


# ---------------------------------------------------------------------------------------------
# Your code


# Task 1
def count(messages):
    """How many tokens the contents of all the messages are, added up."""
    raise NotImplementedError


def trim(messages, budget):
    """Drop the oldest turns until the messages fit in budget tokens.

    messages starts with the system prompt and ends with the newest user message. Keep both,
    always. Drop whole turns, a user message and the reply after it, oldest first. Give back
    two lists: (the messages you kept, the messages you dropped). Don't change messages itself.
    """
    raise NotImplementedError


def build_messages(session):
    """The messages to send: one system message, then the turns so far.

    Task 2: add the summary to the system message. Task 3: add the memory.
    Task 4: put them in the order that caches best.
    """
    return [{"role": "system", "content": SYSTEM}] + session["history"]


def send(client, model, session, text, budget=BUDGET):
    """Send the user's text, as one more turn of the session. Give back Sam's answer.

    Task 1: keep the request inside budget tokens.
    Task 2: summarise the turns you drop.
    Task 4: the time goes in the user's message; keep the reply's usage.
    """
    raise NotImplementedError


# Task 2
def summarise(client, model, summary, dropped):
    """Ask the model for a new summary: the old one (if any) plus the dropped messages."""
    raise NotImplementedError


# Task 3: write the Facts model here.


def remember(client, model, session, path=MEMORY_FILE):
    """Ask the model for the updated facts, as structured output. Save them to path, as a JSON
    list of strings, and give them back."""
    raise NotImplementedError


def load_memory(path=MEMORY_FILE):
    """The facts saved in path, a list of strings. No file yet: an empty list."""
    raise NotImplementedError


# Task 4
def cached_tokens(usage):
    """How many of the prompt tokens the provider read from its cache, from a reply's usage.
    None if the provider didn't say."""
    raise NotImplementedError


# Task 6 (optional)
def saving(usages, price, cached_price):
    """The dollars caching saved over these replies' usage: each cached token cost cached_price
    instead of price (both in dollars per million tokens)."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Running it: given, ready to use

DEMO_FIRST = [
    "Hi! I'm Ada. I'm learning Python in the evenings after work, about an hour a day.",
    "My goal is a small app that tracks my running times. Where should I start?",
    "Here's my first try. It crashes with a TypeError. Why?\n"
    "runs = {\"monday\": 31, \"wednesday\": 29, \"friday\": 33}\n"
    "fastest = None\n"
    "for day in runs:\n"
    "    if fastest is None or runs[day] < fastest:\n"
    "        fastest = day\n"
    "print(\"Fastest run:\", fastest)",
    "Thanks, that fixed it! Before I go: what's my name, and what am I building?",
]
DEMO_SECOND = [
    "Hello again! What do you remember about me?",
    "What should I study next, then?",
]


def show_reply(session, answer, summary_before):
    """Print Sam's answer, whether the turn was over budget, and the request's tokens."""
    if session["summary"] != summary_before:
        print("     [over budget: older turns were summarised]")
    print(f"Sam> {answer}")
    if session["usage"]:  # Task 4 keeps each reply's usage
        usage = session["usage"][-1]
        cached = cached_tokens(usage)
        if cached is None:
            print(f"     [{usage.get('prompt_tokens')} prompt tokens; cached: not reported]")
        else:
            print(f"     [{usage.get('prompt_tokens')} prompt tokens, {cached} cached]")


def save_facts(client, model, session, path):
    """remember(), then print the facts, or what went wrong."""
    try:
        facts = remember(client, model, session, path)
    except (ChatError, ValidationError) as err:
        print(f"Couldn't save the facts: {str(err)[:300]}")
        return
    print(f"Saved {len(facts)} fact(s) to {Path(path).name}:")
    for fact in facts:
        print(f"  - {fact}")


def demo(client, model, budget=BUDGET):
    """Two short sessions, with Sam's memory in between: about 8 model calls."""
    DEMO_MEMORY_FILE.unlink(missing_ok=True)  # start with no memory, so every run is the same
    usages = []
    for number, texts in ((1, DEMO_FIRST), (2, DEMO_SECOND)):
        session = new_session(load_memory(DEMO_MEMORY_FILE))
        print(f"--- Session {number}: Sam remembers {len(session['memory'])} fact(s)")
        for text in texts:
            lines = text.splitlines()
            more = f"  (+{len(lines) - 1} lines of code)" if len(lines) > 1 else ""
            print(f"you> {lines[0]}{more}")
            summary_before = session["summary"]
            answer = send(client, model, session, text, budget)
            show_reply(session, answer, summary_before)
        usages += session["usage"]
        if number == 1:
            print(f"Summary: {session['summary'] or '(none)'}")
            save_facts(client, model, session, DEMO_MEMORY_FILE)
    reported = [cached_tokens(usage) for usage in usages]
    if reported and all(cached is None for cached in reported):
        print("Your provider didn't report cached tokens.")
    elif reported and not any(reported):
        print("No cached tokens: these prompts are shorter than your provider's minimum for "
              "caching (512 to 4,096 tokens on real providers, depending on the model).")


def interactive(client, model):
    """Chat with Sam until you type bye. Then Sam saves what it learned in memory.json."""
    session = new_session(load_memory())
    print(f"Sam remembers {len(session['memory'])} fact(s). Type your message, or bye to end.")
    while True:
        try:
            text = input("you> ").strip()
        except EOFError:
            break
        if text.lower() in ("bye", "quit", "exit"):
            break
        if text:
            summary_before = session["summary"]
            answer = send(client, model, session, text)
            show_reply(session, answer, summary_before)
    if session["history"]:
        save_facts(client, model, session, MEMORY_FILE)


def main(args):
    client, model = connect()
    with client:
        if args == ["--demo"]:
            demo(client, model)
        elif not args:
            interactive(client, model)
        else:
            sys.exit("Run it with no arguments to chat, or with --demo for the demo.")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    try:
        main(sys.argv[1:])
    except ChatError as err:
        sys.exit(f"ChatError: {err}")
