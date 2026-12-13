"""Search the course lessons by meaning: embeddings, cosine similarity and chunks.

Once Task 3 is done, search every lesson from the terminal, in the course folder:

    uv run python work/llm-embeddings/search.py "How do I undo a commit?"

Before that, try your functions at the prompt (see "Try your function" in the lesson):

    uv run python -i work/llm-embeddings/search.py
"""

import json
import os
import sys
import time
from functools import cache
from pathlib import Path

import httpx
import numpy as np
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

HERE = Path(__file__).parent  # work/llm-embeddings/, where your .env is
LESSONS_FILE = HERE.parent.parent / "data" / "course-lessons.jsonl"  # the course's own lessons
MODEL_NAME = "BAAI/bge-small-en-v1.5"  # the embedding model, on Hugging Face
MAX_CHARS = 800  # Task 3: the longest a chunk may be (unless one paragraph is longer)
TRIES = 6  # Task 4: how many times post() sends a rate-limited (429) request before giving up

# Task 2: five short chunks to try your search on, before Task 3 makes real ones.
SAMPLE_CHUNKS = [
    {"id": "sample#0", "lesson": "sample", "title": "Samples", "track": "Samples",
     "text": "git revert makes a new commit that undoes an old one. Your history keeps both."},
    {"id": "sample#1", "lesson": "sample", "title": "Samples", "track": "Samples",
     "text": "A merge conflict happens when two branches change the same lines. Git stops and "
             "asks you to choose."},
    {"id": "sample#2", "lesson": "sample", "title": "Samples", "track": "Samples",
     "text": "A dictionary maps keys to values. Look a value up with ages[\"Ada\"]."},
    {"id": "sample#3", "lesson": "sample", "title": "Samples", "track": "Samples",
     "text": "pytest runs every function whose name starts with test_, and reports the ones "
             "that fail."},
    {"id": "sample#4", "lesson": "sample", "title": "Samples", "track": "Samples",
     "text": "return sends a value back to the code that called the function. Without it, the "
             "function gives back None."},
]


class SearchError(Exception):
    """The embeddings API said no."""


# ---------------------------------------------------------------------------------------------
# Given: ready to use


def load_lessons(path=LESSONS_FILE):
    """The course's lessons, as a list of dictionaries with slug, title, track and text."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def preview(text, width=60):
    """The start of a text on one line, for printing."""
    line = " ".join(text.split())
    return line if len(line) <= width else line[:width - 3] + "..."


def connect():
    """Task 4: a client for the embeddings API, and the embedding model's name, from .env: the
    one in this folder first (the fake model), then the one at the top of the course folder
    (your real model). A setting already in the environment wins: `uv run course live` sets
    them itself."""
    load_dotenv(HERE / ".env")  # load_dotenv never replaces a setting that's already there
    load_dotenv(HERE.parent.parent / ".env")
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_EMBED_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise SearchError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                          "work/llm-embeddings/ (see the lesson).")
    key = os.environ["LLM_API_KEY"]
    client = httpx.Client(base_url=os.environ["LLM_BASE_URL"], timeout=60,
                          headers={"Authorization": f"Bearer {key}"})
    return client, os.environ["LLM_EMBED_MODEL"]


def post(client, path, body):
    """Task 4: send body to the API at path, and give back the reply's JSON (a dictionary).

    A 429 means "too many requests": it waits as long as the API's Retry-After header says
    (or 2, 4, 8... seconds if it doesn't say), then tries again. Any other error status
    raises SearchError, with the API's message in it."""
    for attempt in range(1, TRIES + 1):
        response = client.post(path, json=body)
        if response.status_code != 429 or attempt == TRIES:
            break
        try:
            wait = float(response.headers["Retry-After"])
        except (KeyError, ValueError):
            wait = 2 ** attempt
        print(f"rate-limited (429): waiting {wait:g} seconds, then trying again", file=sys.stderr)
        time.sleep(wait)
    if response.is_error:
        raise SearchError(f"the embeddings API answered {response.status_code}: {response.text}")
    return response.json()


# ---------------------------------------------------------------------------------------------
# Your code. Replace each None, and each `raise NotImplementedError`, with your own.


# Task 1: the model's revision on Hugging Face, so it never changes under you.
REVISION = None


@cache
def load_model():
    """Task 1: the embedding model, on the CPU, at REVISION. (@cache: loaded once.)"""
    raise NotImplementedError


def embed(texts):
    """Task 1: a vector for each text in texts (a list of strings): a numpy array with one row
    per text, each row of length 1."""
    raise NotImplementedError


def cosine(a, b):
    """Task 2: the cosine similarity of vectors a and b, as a float."""
    raise NotImplementedError


def rank(query_vector, chunks, vectors, k=3):
    """Task 2: the k chunks whose vectors are most like query_vector, best first, as
    (score, chunk) pairs. vectors has one row per chunk, in the same order."""
    raise NotImplementedError


def search(query, chunks, vectors, k=3):
    """Task 2: the k chunks most like the text query, best first, as (score, chunk) pairs."""
    raise NotImplementedError


def chunk_lesson(lesson, max_chars=MAX_CHARS):
    """Task 3: a lesson's text in chunks of at most max_chars characters, as chunk dictionaries
    with id, lesson, title, track and text."""
    raise NotImplementedError


def embed_hosted(client, model, texts):
    """Task 4: vectors for texts from the hosted embeddings API, in one request: a numpy array
    with one row per text, in the same order, each row of length 1."""
    raise NotImplementedError


def related_lessons(slug, chunks, vectors, k=2):
    """Task 5 (optional): the k other lessons most like lesson slug, best first, as
    (score, slug) pairs."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Given: searching from the terminal


def main(query):
    chunks = [chunk for lesson in load_lessons() for chunk in chunk_lesson(lesson)]
    started = time.perf_counter()
    vectors = embed([chunk["text"] for chunk in chunks])
    seconds = time.perf_counter() - started
    print(f"Embedded {len(chunks)} chunks in {seconds:.0f} seconds.", file=sys.stderr)
    for score, chunk in search(query, chunks, vectors):
        print(f"{score:.2f}  {chunk['id']:<20} {preview(chunk['text'])}")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    if len(sys.argv) < 2:
        sys.exit("Ask a question, in quotes: "
                 "uv run python work/llm-embeddings/search.py \"How do I undo a commit?\"")
    main(" ".join(sys.argv[1:]))
