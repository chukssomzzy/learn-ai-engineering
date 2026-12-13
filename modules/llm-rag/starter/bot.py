"""Course Q&A bot: answers questions about the course's lessons, from the lessons themselves.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-rag

Then, in your first terminal, ask a question:

    uv run python work/llm-rag/bot.py "How do I undo my last commit?"
"""

import os
import random
import re
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from index import build_index, search

HERE = Path(__file__).parent  # work/llm-rag/, where your .env is
K = 4  # how many chunks to retrieve for each question
NO_ANSWER = "I don't know: nothing in the lessons matches that question."

# Optional Task 5: questions to tune MIN_SCORE on. True means the lessons answer it.
EXAMPLES = [
    ("How do I undo my last commit?", True),
    ("What does a KeyError mean?", True),
    ("What does git status show?", True),
    ("How do I make a new branch?", True),
    ("What's a good recipe for pasta?", False),
    ("How do I deploy a website?", False),
    ("How do I train a neural network?", False),
    ("What is the capital of France?", False),
]


class BotError(Exception):
    """The model API said no, or the bot can't run."""


# ---------------------------------------------------------------------------------------------
# Talking to the model: given, ready to use


def connect():
    """A client and a model name, from .env: the one in this folder first (the fake model),
    then the one at the top of the course folder (your real model, Task 4). A setting that's
    already in the environment wins: `uv run course live` sets them itself."""
    load_dotenv(HERE / ".env")  # load_dotenv never replaces a setting that's already there
    load_dotenv(HERE.parent.parent / ".env")
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise BotError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                       "work/llm-rag/ (see the lesson).")
    key = os.environ["LLM_API_KEY"]
    client = httpx.Client(base_url=os.environ["LLM_BASE_URL"], timeout=60,
                          headers={"Authorization": f"Bearer {key}"})
    return client, os.environ["LLM_MODEL"]


def wait_seconds(response, attempt):
    """How long to wait before trying again: the Retry-After header if the API sent one as a
    number of seconds (at most 60), or else 1, 2, 4... seconds, plus a little randomness."""
    retry_after = response.headers.get("retry-after", "")
    if retry_after.strip().isdigit():
        return min(int(retry_after), 60)
    return 2 ** attempt + random.random()


def chat(client, model, messages, tries=4):
    """Send the messages to the model, and give back its answer as text. A 429 (too many
    requests) or 503 (busy) is tried again, up to `tries` times in all."""
    for attempt in range(tries):
        response = client.post("/chat/completions", json={"model": model, "messages": messages})
        if response.status_code in (429, 503) and attempt < tries - 1:
            seconds = wait_seconds(response, attempt)
            print(f"(the model API answered {response.status_code}: trying again in "
                  f"{seconds:.0f} s)", file=sys.stderr)
            time.sleep(seconds)
            continue
        if response.is_error:
            raise BotError(f"the model API answered {response.status_code}: {response.text}")
        return response.json()["choices"][0]["message"]["content"] or ""


# ---------------------------------------------------------------------------------------------
# Your code


def retrieve(index, question, k=K):
    """The k chunks closest to the question, best first: each one a copy of the chunk's
    dictionary, with its "score" added. (Task 1)"""
    raise NotImplementedError


# Task 2: the instructions for the model. Replace None with your system prompt.
SYSTEM = None


def build_messages(question, chunks):
    """The messages to send: the system prompt, then one user message with the chunks between
    delimiters, and the question last. (Task 2)"""
    raise NotImplementedError


def answer(client, model, question, chunks):
    """Ask the model the question, with the chunks as its context. Give back its answer, as
    text. (Task 2)"""
    raise NotImplementedError


def cite(text, chunks):
    """The ids of the chunks the answer cites, in the order it first cites them, each once.
    Only ids of chunks in `chunks` count. (Task 3)"""
    raise NotImplementedError


# Optional Task 5: the lowest top score worth asking the model about. None means no limit.
MIN_SCORE = None


def ask(client, model, index, question, k=K, min_score=MIN_SCORE):
    """Retrieve, answer and cite. Give back {"answer": ..., "sources": [...]}.

    Task 3: retrieve the chunks, answer from them, and cite the sources.
    Task 5 (optional): when even the best chunk scores under min_score, answer NO_ANSWER
    without asking the model.
    """
    raise NotImplementedError


def show(result, index):
    """Print an answer and its sources, with each source's lesson title."""
    titles = {chunk["id"]: chunk["title"] for chunk in index["chunks"]}
    print(result["answer"])
    if result["sources"]:
        print("Sources:")
        for source in result["sources"]:
            print(f"  {source}  {titles.get(source, '?')}")


def main(question):
    client, model = connect()
    print("Indexing the lessons...", file=sys.stderr, flush=True)
    index = build_index()
    with client:
        show(ask(client, model, index, question), index)


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    if len(sys.argv) < 2:
        sys.exit("Ask a question, in quotes: "
                 "uv run python work/llm-rag/bot.py \"How do I undo my last commit?\"")
    main(" ".join(sys.argv[1:]))
