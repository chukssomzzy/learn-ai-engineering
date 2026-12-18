"""Course Q&A bot, ready-made: the bot from "Retrieval-augmented generation", which answers
questions about eight of the course's lessons.

It finds the chunks of the lessons closest to the question (retrieve), sends them to the model
with the question (augment), and gives back the model's answer and the chunks it cited
(generate). In this module you guard it, in judges.py and gate.py, and you don't change it.

Two additions since "Evals 1": answer() answers from chunks you give it, with no search (so no
embedding model), and chunks_by_id() finds a chunk by its id. answer() takes the system prompt
to use, so you can try another one (Task 3).
"""

import json
import os
import re
import sys
import time
from functools import lru_cache
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).parent  # work/llm-judges/
ROOT = HERE.parent.parent  # the course folder
load_dotenv(HERE / ".env")  # this module's settings: the course's fake model
load_dotenv(ROOT / ".env")  # the course folder's: your real model (Task 5)

CORPUS = ROOT / "data" / "course-lessons.jsonl"
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"  # pinned, so scores never move
MAX_CHARS = 800  # the longest chunk, in characters (a longer paragraph is a chunk of its own)
TOP_K = 5  # how many chunks the model gets with each question
TRIES = 6  # how many times chat() sends a rate-limited (429) request before giving up

SYSTEM = (
    "You answer questions about a programming course, using ONLY the lesson extracts in "
    "<chunk> tags in the user's message. After each sentence, cite the chunk it came from by "
    "its id in square brackets, like [git-undo#8]. If the extracts don't answer the question, "
    "reply with exactly: I don't know.")


class BotError(Exception):
    """The settings are missing, or the model API said no."""


# ---------------------------------------------------------------------------------------------
# Retrieve: the lessons, cut into chunks, embedded once, searched in memory


def load_lessons(path=CORPUS):
    """The eight lessons in data/course-lessons.jsonl: dicts with slug, title, track, text."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def chunk_lesson(lesson, max_chars=MAX_CHARS):
    """One lesson, cut into chunks: its paragraphs (split on blank lines), packed together up
    to max_chars characters. Each chunk is a dict: id ("<slug>#<n>"), lesson, title, track, text."""
    pieces = []
    current = []
    for paragraph in lesson["text"].split("\n\n"):
        if current and len("\n\n".join(current + [paragraph])) > max_chars:
            pieces.append("\n\n".join(current))
            current = []
        current.append(paragraph)
    if current:
        pieces.append("\n\n".join(current))
    return [{"id": f"{lesson['slug']}#{n}", "lesson": lesson["slug"], "title": lesson["title"],
             "track": lesson["track"], "text": text} for n, text in enumerate(pieces)]


@lru_cache(maxsize=1)
def embedding_model():
    """The embedding model, loaded once (it takes a few seconds)."""
    from sentence_transformers import SentenceTransformer
    from transformers.utils import logging

    logging.disable_progress_bar()  # no "Loading weights" bar
    return SentenceTransformer(EMBED_MODEL, revision=REVISION, device="cpu")


def embed(texts):
    """One vector per text, each of length 1, as a numpy array of shape (len(texts), 384)."""
    return embedding_model().encode(list(texts), normalize_embeddings=True)


@lru_cache(maxsize=1)
def index():
    """Every chunk of every lesson, and their vectors: built once, the first time it's needed."""
    chunks = [chunk for lesson in load_lessons() for chunk in chunk_lesson(lesson)]
    return chunks, embed([chunk["text"] for chunk in chunks])


def search(question, k=TOP_K):
    """The k chunks most like the question, best first. Each is a chunk dict plus its "score",
    the cosine similarity (the vectors have length 1, so it's the dot product)."""
    import numpy as np

    chunks, vectors = index()
    scores = vectors @ embed([question])[0]
    best = np.argsort(-scores, kind="stable")[:k]
    return [{**chunks[i], "score": float(scores[i])} for i in best]


def show(chunks):
    """Print search results one per line: rank, score, id and the chunk's first line."""
    for rank, chunk in enumerate(chunks, start=1):
        first = chunk["text"].strip().splitlines()[0][:60]
        print(f"{rank}. {chunk['score']:.2f} {chunk['id']:<20} {first}")


# ---------------------------------------------------------------------------------------------
# Augment and generate: the prompt, the model call, the citations


def build_messages(question, chunks, system=SYSTEM):
    """The system prompt, then one user message: the chunks, each in tags with its id, then
    the question."""
    context = "\n\n".join(f'<chunk id="{chunk["id"]}">\n{chunk["text"]}\n</chunk>'
                          for chunk in chunks)
    return [{"role": "system", "content": system},
            {"role": "user", "content": f"{context}\n\nQuestion: {question}"}]


def settings():
    """LLM_BASE_URL, LLM_API_KEY and LLM_MODEL, from the environment (.env, see above)."""
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise BotError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                       "work/llm-judges/ (see the lesson).")
    return os.environ["LLM_BASE_URL"].rstrip("/"), os.environ["LLM_API_KEY"], os.environ["LLM_MODEL"]


def chat(messages, response_format=None):
    """Send messages to the model; give back the reply's text. A rate-limited request (429) is
    sent again, after the wait the API asks for (Retry-After), or 2, 4, 8... seconds."""
    base_url, key, model = settings()
    body = {"model": model, "messages": messages, "temperature": 0}
    if response_format is not None:
        body["response_format"] = response_format
    for attempt in range(1, TRIES + 1):
        response = httpx.post(f"{base_url}/chat/completions", json=body, timeout=60,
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
        raise BotError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()["choices"][0]["message"]["content"] or ""


def cite(answer, chunks):
    """The chunk ids the answer cites, in order, without repeats. Only ids of chunks the model
    was really given count: a made-up id is dropped."""
    given = [chunk["id"] for chunk in chunks]
    cited = []
    for chunk_id in re.findall(r"[a-z][a-z0-9-]*#\d+", answer):
        if chunk_id in given and chunk_id not in cited:
            cited.append(chunk_id)
    return cited


def answer(question, chunks, system=SYSTEM):
    """Answer one question from these chunks, with no search: ask the model, read its citations.
    Gives back {"question", "answer", "sources" (the cited chunk ids), "chunks"}."""
    text = chat(build_messages(question, chunks, system))
    return {"question": question, "answer": text, "sources": cite(text, chunks), "chunks": chunks}


def ask(question, k=TOP_K, system=SYSTEM):
    """The whole bot: search for the k closest chunks (this needs the embedding model), then
    answer() from them."""
    return answer(question, search(question, k), system)


@lru_cache(maxsize=1)
def chunks_by_id():
    """{chunk id: chunk dict}, for every chunk of every lesson. Cutting the lessons into chunks
    needs no embedding model, so this is quick."""
    return {chunk["id"]: chunk for lesson in load_lessons() for chunk in chunk_lesson(lesson)}
