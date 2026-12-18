"""Given code: an in-memory search index over the course's lessons. You don't change this file.

It's the search you'd build in module 31 (Embeddings and search):

- load_lessons() reads the eight lessons in data/course-lessons.jsonl;
- chunk_lesson() cuts one lesson into chunks of about 800 characters (a longer paragraph stays
  whole);
- embed() turns texts into vectors with a small embedding model, on your computer;
- build_index() chunks and embeds every lesson, once;
- search() gives back the chunks closest in meaning to a question, best first.

    >>> index = build_index()
    >>> search(index, "How do I undo my last commit?", k=2)
    [(0.7959..., {'id': 'git-undo#8', ...}), (0.7744..., {'id': 'git-undo#9', ...})]
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # the course folder
CORPUS = ROOT / "data" / "course-lessons.jsonl"
CHUNK_SIZE = 800  # the most characters in one chunk, unless one paragraph is longer

# The embedding model, pinned to one revision (one commit on Hugging Face), so its vectors, and
# so every score in the lesson, never change under you.
MODEL = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"

_model = None  # loaded the first time embed() needs it, then kept


def load_lessons(path=None):
    """The lessons, as dictionaries with "slug", "title", "track" and "text"."""
    with open(path or CORPUS, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def chunk_lesson(lesson, size=CHUNK_SIZE):
    """Cut a lesson into chunks: its paragraphs (split on blank lines), packed in order into
    chunks of about `size` characters: at most `size`, unless one paragraph is longer than that.
    That paragraph stays whole, as a chunk on its own."""
    texts = []
    current = ""
    for paragraph in lesson["text"].split("\n\n"):
        if current and len(current) + 2 + len(paragraph) > size:
            texts.append(current)
            current = paragraph
        elif current:
            current = current + "\n\n" + paragraph
        else:
            current = paragraph
    if current:
        texts.append(current)
    return [{"id": f"{lesson['slug']}#{n}", "lesson": lesson["slug"], "title": lesson["title"],
             "track": lesson["track"], "text": text} for n, text in enumerate(texts)]


def load_model():
    """The embedding model, on the CPU. It downloads once (about 130 MB), then loads from disk."""
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            sys.exit("sentence-transformers isn't installed. In the course folder, run "
                     "`uv sync --group retrieval`, then try again.")
        try:  # no "Loading weights" progress bar
            from transformers.utils import logging as transformers_logging

            transformers_logging.disable_progress_bar()
        except ImportError:
            pass
        _model = SentenceTransformer(MODEL, revision=REVISION, device="cpu")
    return _model


def embed(texts):
    """One vector per text, as a numpy array of shape (len(texts), 384). Each vector has length
    1 ("normalised"), so the dot product of two of them is their cosine similarity."""
    return load_model().encode(list(texts), batch_size=32, normalize_embeddings=True,
                               convert_to_numpy=True, show_progress_bar=False)


def build_index(lessons=None):
    """Chunk and embed the lessons (all eight unless you pass some). It takes a few seconds:
    build it once, and keep it."""
    lessons = load_lessons() if lessons is None else lessons
    chunks = [chunk for lesson in lessons for chunk in chunk_lesson(lesson)]
    vectors = embed([chunk["text"] for chunk in chunks])
    return {"chunks": chunks, "vectors": vectors}


def search(index, query, k=4):
    """The k chunks closest in meaning to `query`, best first, as (score, chunk) pairs. The score
    is the cosine similarity: higher is closer."""
    import numpy as np

    query_vector = embed([query])[0]
    scores = index["vectors"] @ query_vector
    best = np.argsort(-scores, kind="stable")[:k]
    return [(float(scores[i]), index["chunks"][i]) for i in best]


# Did module 32 (Vector databases)? The same chunks and vectors are in your pgvector table. To
# search there instead, write pg_search(index, query, k) in a file of your own: same inputs, same
# (score, chunk) pairs out, with `1 - (embedding <=> %s)` as the score and
# `ORDER BY embedding <=> %s LIMIT %s`. Then uncomment the line below. The checks always use the
# in-memory search above, so keep it working.
# from pg_search import pg_search as search
