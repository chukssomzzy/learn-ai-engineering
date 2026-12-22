"""Your vector store: the lesson chunks and their vectors, in Postgres with pgvector.

The same table as in the Vector databases module, with one change: how many numbers a vector
holds comes from your settings (LLM_EMBED_DIMENSIONS), because the fake model's vectors have 384
and the ones you'll deploy with have 768.

app.py calls connect() and search() for every question. index.py calls the rest, once.
"""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

HERE = Path(__file__).resolve().parent  # work/llm-deployment/, where your .env is


def database_url():
    """DATABASE_URL, from the environment or from .env (this folder's first, as the assistant
    does). On Render it comes from the service's environment."""
    load_dotenv(HERE / ".env")
    load_dotenv(HERE.parent.parent / ".env")
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL isn't set. Copy .env.example to .env in "
                           "work/llm-deployment/ (see the lesson).")
    return url


def connect(url):
    """One connection to the database at `url`. autocommit: each statement is saved as soon as
    it runs. A database that's asleep (Neon's, after 5 idle minutes) wakes up for it."""
    return psycopg.connect(url, autocommit=True, connect_timeout=10)


def stored_dimensions(conn):
    """How many numbers the vectors in the chunks table hold, or None when there's no table or
    it's empty. index.py uses it to notice a table made for another embedding model."""
    if conn.execute("SELECT to_regclass('chunks')").fetchone()[0] is None:
        return None
    row = conn.execute("SELECT vector_dims(embedding) FROM chunks LIMIT 1").fetchone()
    return row[0] if row else None


# ---------------------------------------------------------------------------------------------
# Task 2: your code


def create_table(conn, dimensions):
    """Make the vector extension, the chunks table and its index, unless they're already there.
    The embedding column holds vectors of `dimensions` numbers: vector(<dimensions>).
    Running it a second time changes nothing."""
    raise NotImplementedError


def add_chunks(conn, chunks, vectors):
    """Insert each chunk (a dictionary with "id", "lesson", "title", "track" and "text") with
    its vector, in the same order. A chunk whose id is already in the table is left as it is."""
    raise NotImplementedError


def search(conn, vector, k=4):
    """The k chunks closest to `vector`, best first, ranked by cosine distance in SQL (<=>).
    Each is a dictionary: "id", "lesson", "title", "track", "text" and "score", the cosine
    similarity (1 minus the distance)."""
    raise NotImplementedError
