"""Ask for lessons in plain words: a model turns your request into a search, and pgvector runs it.

Start the fake model in a second terminal, and the database (Task 1), then, in the course folder:

    uv run python work/llm-vector-db/ask.py "Python only, please: how do I catch an error?"

Task 4 runs it on a real model, with three fixed requests:

    uv run course live llm-vector-db
"""

import os
import sys
import time
from typing import Literal

import httpx
import psycopg
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, ValidationError

from search import HERE, connect, search

load_dotenv(HERE / ".env")  # first: this module's .env, the fake model's settings
load_dotenv(HERE.parents[1] / ".env")  # then the course folder's .env: your real model (Task 4)

TIMEOUT = 60  # seconds to wait for the model
TRIES = 4  # a 429 (too many requests) is tried again, up to this many tries in all

SYSTEM = (
    "You turn a request about the course's lessons into a search. Reply with JSON with two "
    "keys. \"query\": the request as a short search query, without the words that pick a track. "
    "\"track\": the one track the request limits itself to, or null if it doesn't name one. "
    "The tracks are \"Git essentials\" (commits, branches, merge conflicts), \"Git, going "
    "deeper\" (undoing things: reset, revert, the reflog, cherry-pick) and \"Python\" "
    "(functions, dictionaries, errors and exceptions, testing with pytest)."
)

# The three requests `ask.py --demo` sends, and so `uv run course live llm-vector-db` (Task 4).
DEMO = [
    "Python only, please: how do I catch an error?",
    "I'm stuck on a merge conflict. Just the Git essentials lessons.",
    "Where do the lessons explain how to undo a commit?",
]


class AskError(Exception):
    """The model API said no: an error status, like 400 or 401."""


# ---------------------------------------------------------------------------------------------
# Talking to the model: given, ready to use


def make_client():
    """An httpx client for the model API in your .env."""
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise AskError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                       "work/llm-vector-db/ (see the lesson).")
    return httpx.Client(base_url=os.environ["LLM_BASE_URL"], timeout=TIMEOUT,
                        headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"})


def retry_after(response):
    """The seconds a 429 asks us to wait (its Retry-After header), or None."""
    try:
        return min(float(response.headers.get("retry-after", "")), 60)
    except ValueError:
        return None


def post_chat(client, body):
    """Send body to /chat/completions, and give back the reply's JSON as a dictionary.

    A 429 (too many requests) waits and tries again: as long as the provider's Retry-After
    header says, or 2, 4, then 8 seconds. Any other error status raises AskError.
    """
    for attempt in range(TRIES):
        response = client.post("/chat/completions", json=body)
        if response.status_code == 429 and attempt < TRIES - 1:
            wait = retry_after(response) or 2 ** (attempt + 1)
            print(f"  (the model API said 429, too many requests: trying again in {wait:g} seconds)")
            time.sleep(wait)
            continue
        if response.is_error:
            raise AskError(f"the model API answered {response.status_code}: {response.text}")
        return response.json()


# ---------------------------------------------------------------------------------------------
# Your code


# Task 4: write the SearchPlan model here.


def plan_search(client, model, request):
    """Task 4: ask the model to turn request into a SearchPlan, with SearchPlan's schema as
    response_format. Give back the SearchPlan."""
    raise NotImplementedError


def ask(conn, client, model, request, k=3):
    """Task 4: plan the search, then run it. Give back (plan, rows)."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Running it: given


def open_database():
    """A connection to your database, or a clear message if it isn't running or isn't filled."""
    fill = "Fill it first: uv run python work/llm-vector-db/search.py index"
    try:
        conn = connect()
        count = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    except psycopg.errors.UndefinedTable:
        sys.exit(f"Your database has no chunks table yet. {fill}")
    except psycopg.OperationalError as err:
        sys.exit(f"I can't reach your database ({str(err).strip().splitlines()[0]}). Start it "
                 "first, in the course folder: "
                 "docker compose -f work/llm-vector-db/compose.yaml up -d --wait")
    if count == 0:
        sys.exit(f"Your chunks table is empty. {fill}")
    return conn


def main(args):
    requests = DEMO if args == ["--demo"] else [" ".join(args)]
    conn = open_database()  # before any model call, so a stopped database costs no requests
    with conn, make_client() as client:
        for request in requests:
            print(f"\n{request}")
            try:
                plan, rows = ask(conn, client, os.environ["LLM_MODEL"], request)
            except (AskError, ValidationError) as err:
                print(f"  {type(err).__name__}: {str(err)[:400]}")
                continue
            print(f"  query: {plan.query!r}, track: {plan.track!r}")
            for row in rows:
                print(f"  {row['similarity']:.2f}  {row['id']:<20}  {row['title']}")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    if len(sys.argv) < 2:
        sys.exit("Ask for something, in quotes: uv run python work/llm-vector-db/ask.py "
                 "\"Python only, please: how do I catch an error?\"")
    main(sys.argv[1:])
