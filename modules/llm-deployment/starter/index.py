"""Put the lesson chunks and their vectors in the database, once. Run it again and it adds only
what's missing, so it never pays twice for the same embeddings.

    uv run python work/llm-deployment/index.py            the fake model, your local database
    uv run python work/llm-deployment/index.py --real     your real provider, a database you paste

With --real, the settings in the .env at the top of the course folder (your real provider) win
over this folder's (the fake), the vectors are shortened to REAL_DIMENSIONS numbers, and it asks
for the database's URL without showing it, so the password never lands in your terminal's history.
"""

import os
import sys
import time
from getpass import getpass
from urllib.parse import urlsplit

import psycopg
from dotenv import load_dotenv

import assistant
import store

REAL_DIMENSIONS = 768  # Gemini's vectors, shortened from 3072: render.yaml must say the same


# ---------------------------------------------------------------------------------------------
# Task 2: your code


def index(conn, client, settings):
    """Make the table (store.create_table, with settings["embed_dimensions"]), then add every
    chunk of the lessons that isn't in it yet, with its vector. Embed only those: a second run
    embeds nothing. Gives back how many chunks it added."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Running it


def main(real=False):
    if real:  # your real provider, from the course folder's .env, beats the fake in this folder's
        load_dotenv(assistant.ROOT / ".env", override=True)
        os.environ["LLM_EMBED_DIMENSIONS"] = str(REAL_DIMENSIONS)
    settings = assistant.load_settings()
    if not settings["embed_dimensions"]:
        sys.exit("LLM_EMBED_DIMENSIONS isn't set: the table needs to know how many numbers a "
                 "vector holds. Add LLM_EMBED_DIMENSIONS=384 to work/llm-deployment/.env.")
    url = ""
    if real:
        url = getpass("Paste the database URL, then Enter (it won't show; just Enter uses "
                      "DATABASE_URL from .env): ").strip()
    url = url or store.database_url()
    started = time.perf_counter()
    with store.connect(url) as conn, assistant.connect(settings) as client:
        stored = store.stored_dimensions(conn)
        if stored and stored != settings["embed_dimensions"]:
            print(f"The chunks table holds vectors of {stored} numbers, and this model gives "
                  f"{settings['embed_dimensions']}: making the table again.")
            conn.execute("DROP TABLE chunks")
        added = index(conn, client, settings)
        total = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    print(f"Added {added} chunks to {urlsplit(url).hostname} with {settings['embed_model']} "
          f"({settings['embed_dimensions']} numbers each): {total} in the table, "
          f"{time.perf_counter() - started:.1f} s.")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    try:
        main(real="--real" in sys.argv[1:])
    except (assistant.AssistantError, RuntimeError) as err:
        sys.exit(str(err))
    except psycopg.OperationalError as err:  # no database there, or the wrong password
        sys.exit(f"Couldn't reach the database: {str(err).strip().splitlines()[0]}")
