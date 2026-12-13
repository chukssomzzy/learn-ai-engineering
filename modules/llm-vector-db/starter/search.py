"""Search the course lessons in Postgres, with pgvector.

Start the database first (Task 1), in the course folder:

    docker compose -f work/llm-vector-db/compose.yaml up -d --wait

Then fill it (Task 2) and search it (Task 3):

    uv run python work/llm-vector-db/search.py index
    uv run python work/llm-vector-db/search.py "How do I undo a commit?"
    uv run python work/llm-vector-db/search.py "How do I undo a commit?" --track Python
"""

import json
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

HERE = Path(__file__).resolve().parent  # work/llm-vector-db/, where your .env is
load_dotenv(HERE / ".env")  # DATABASE_URL, and the fake model's settings for ask.py

CORPUS = HERE.parents[1] / "data" / "course-lessons.jsonl"  # the lessons you search
CHUNK_SIZE = 800  # the most characters in one chunk
# The embedding model, pinned to one revision so its vectors never change under you.
MODEL_NAME = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"

_model = None  # the embedding model, loaded the first time embed() needs it


# ---------------------------------------------------------------------------------------------
# Given: your search code from Embeddings and search, ready to use


def load_lessons():
    """The eight lessons in data/course-lessons.jsonl: dicts with slug, title, track and text."""
    with open(CORPUS, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def chunk_lesson(lesson, size=CHUNK_SIZE):
    """Split one lesson into chunks of at most `size` characters, on blank lines.

    Paragraphs are packed into a chunk until the next one would push it past `size`. A paragraph
    longer than `size` is a chunk on its own. Each chunk is a dict:
    {"id": "git-undo#3", "lesson": "git-undo", "title": ..., "track": ..., "text": ...}
    """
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
             "track": lesson["track"], "text": text}
            for n, text in enumerate(texts)]


def embed(texts):
    """Vectors for a list of texts: a numpy array with one row of 384 numbers per text, each
    row of length 1. For one string (not in a list), one row of 384 numbers."""
    global _model
    if _model is None:
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")  # no "Loading weights" bar
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(MODEL_NAME, revision=REVISION, device="cpu")
    return _model.encode(texts, normalize_embeddings=True)


def database_url():
    """DATABASE_URL, from work/llm-vector-db/.env."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL isn't set. Copy .env.example to .env in work/llm-vector-db/ "
                 "(see the lesson).")
    return url


# ---------------------------------------------------------------------------------------------
# Your code


def connect():
    """Task 2: connect to the database, make sure the vector extension is there, and teach
    psycopg about vectors. Give back the connection."""
    raise NotImplementedError


def create_table(conn):
    """Task 2: create the chunks table and its HNSW index."""
    raise NotImplementedError


def index_chunks(conn, chunks):
    """Task 2: embed the chunks' texts, all at once, and insert one row per chunk."""
    raise NotImplementedError


def search(conn, query, k=5, track=None):
    """Task 3: the k chunks most similar to query, most similar first, as dicts with the
    chunk's id, lesson, title, track and text, and its similarity. With a track, only chunks
    from that track."""
    raise NotImplementedError


def update_lesson(conn, lesson):
    """Task 5 (optional): replace one lesson's chunks with fresh ones, in one transaction.
    Give back how many chunks it has now."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Running it: given


def main(args):
    if args == ["index"]:
        lessons = load_lessons()
        chunks = [chunk for lesson in lessons for chunk in chunk_lesson(lesson)]
        with connect() as conn:
            conn.execute("DROP TABLE IF EXISTS chunks")  # start again from an empty table
            create_table(conn)
            index_chunks(conn, chunks)
            count = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
        print(f"Indexed {count} chunks from {len(lessons)} lessons.")
        return
    track = None
    if "--track" in args:
        at = args.index("--track")
        track = " ".join(args[at + 1:])
        args = args[:at]
    with connect() as conn:
        rows = search(conn, " ".join(args), track=track)
    for row in rows:
        print(f"{row['similarity']:.2f}  {row['id']:<20}  {row['title']}")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    if len(sys.argv) < 2:
        sys.exit("Say what to do: index, or a search in quotes, like "
                 "uv run python work/llm-vector-db/search.py \"How do I undo a commit?\"")
    main(sys.argv[1:])
