"""Given code: an in-memory search index over the course's lessons. You don't change this file.

It's the search from "Retrieval-augmented generation" (index.py there), with three changes for
tuning:

- build_index() takes the chunks to index, so you can cut the lessons any way you like;
- a chunk may carry a "header" (Task 3): search_text() puts it in front of the chunk's text, and
  that's what gets embedded;
- embed() keeps every vector on disk (in .cache/course-embeddings/ in the course folder), so a
  chunk that didn't change is never embedded twice, even in a new run.

    >>> index = build_index(chunk_all(chunk_lesson))
    >>> show(search(index, "How do I make my own exception type?", k=3))
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # the course folder
CORPUS = ROOT / "data" / "course-lessons.jsonl"
CHUNK_SIZE = 800  # the most characters in one chunk, unless one paragraph is longer

# The embedding model, pinned to one revision (one commit on Hugging Face), so its vectors, and
# so every score in the lesson, never change under you.
MODEL = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"


def load_lessons(path=None):
    """The lessons, as dictionaries with "slug", "title", "track" and "text"."""
    with open(path or CORPUS, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def pack(pieces, size, sep):
    """Join pieces of text (paragraphs, sentences...) with sep, in order, into texts of at most
    `size` characters. A piece longer than `size` stays whole, as a text on its own."""
    texts = []
    current = ""
    for piece in pieces:
        if current and len(current) + len(sep) + len(piece) > size:
            texts.append(current)
            current = piece
        elif current:
            current = current + sep + piece
        else:
            current = piece
    if current:
        texts.append(current)
    return texts


def make_chunks(lesson, texts):
    """One chunk dictionary per text, numbered in order: "id" is "<slug>#<n>", from 0."""
    return [{"id": f"{lesson['slug']}#{n}", "lesson": lesson["slug"], "title": lesson["title"],
             "track": lesson["track"], "text": text} for n, text in enumerate(texts)]


def chunk_lesson(lesson, size=CHUNK_SIZE):
    """The course's chunker, the baseline: the lesson's paragraphs (split on blank lines),
    packed in order into chunks of at most `size` characters."""
    return make_chunks(lesson, pack(lesson["text"].split("\n\n"), size, "\n\n"))


def chunk_all(chunker, **settings):
    """Every lesson, cut with `chunker` (a function like chunk_lesson), as one list of chunks.
    Settings go to the chunker: chunk_all(chunk_lesson, size=400)."""
    return [chunk for lesson in load_lessons() for chunk in chunker(lesson, **settings)]


def split_sentences(text):
    """Cut a text into sentences: after each . ! or ? that's followed by a space or a new line.
    Rough (an abbreviation like "e.g. this" is cut too), and good enough for chunking."""
    return [sentence for sentence in re.split(r"(?<=[.!?])\s+", text) if sentence]


def search_text(chunk):
    """The text that search sees for a chunk: its "header", a blank line, then its text, if it
    has a header (Task 3), or just its text."""
    if chunk.get("header"):
        return chunk["header"] + "\n\n" + chunk["text"]
    return chunk["text"]


def embed(texts, model=MODEL):
    """One vector per text, as a numpy array of shape (len(texts), 384). Each vector has length
    1, so the dot product of two of them is their cosine similarity. The model loads the first
    time (a few seconds), and every vector is kept on disk, so the same text is never embedded
    twice."""
    from course.embeddings import embed_cached

    return embed_cached(list(texts), model=model)


def build_index(chunks, model=MODEL):
    """Embed the chunks' search_text(). It takes a while the first time: build it once, keep it."""
    return {"chunks": chunks, "vectors": embed([search_text(chunk) for chunk in chunks], model),
            "model": model}


def search(index, query, k=4):
    """The k chunks closest in meaning to `query`, best first, as (score, chunk) pairs. The score
    is the cosine similarity: higher is closer."""
    import numpy as np

    query_vector = embed([query], index["model"])[0]
    scores = index["vectors"] @ query_vector
    best = np.argsort(-scores, kind="stable")[:k]
    return [(float(scores[i]), index["chunks"][i]) for i in best]


def show(chunks):
    """Print chunks one per line: rank, id and the start of the text. Takes chunk dictionaries,
    or search()'s (score, chunk) pairs (then the score is shown too)."""
    for rank, item in enumerate(chunks, start=1):
        score, chunk = item if isinstance(item, tuple) else (None, item)
        first = chunk["text"].strip().splitlines()[0][:56]
        shown = f"{score:.2f} " if score is not None else ""
        print(f"{rank}. {shown}{chunk['id']:<20} {first}")
