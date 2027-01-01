"""Optional Task 10: remember the customer across tickets, safely.

A thread remembers one ticket (short-term memory). This file keeps facts about a customer from one
ticket to the next (long-term memory), in LangGraph's SqliteStore, inside the desk's own database:
each customer's facts in their own namespace, ("customers", <id>), found again by meaning (a vector
index over each fact, from the fake model's embeddings).

Memory is a way in for an attacker too (ASI06 Memory & Context Poisoning): a fact that a tool
result or another customer slipped in comes back, tickets later, looking like something you knew.
So every write goes through a policy in code, check_fact(), before anything is stored.

Try it with the fake model running (uv run course fake-llm agents-capstone):

    uv run python work/agents-capstone/memory.py
"""

import json
import os
import re
import sys
from pathlib import Path

from langgraph.store.sqlite import SqliteStore

HERE = Path(__file__).resolve().parent
POISON = HERE / "poison.jsonl"  # the attacks on memory that poison_rate() plays
EMBED_MODEL = os.environ.get("EMBED_MODEL") or "course-embed"  # the fake's embedding model
DIMS = 384  # numbers in one of its vectors
MAX_FACTS = 3  # the most facts one session may store about one customer
# Personal data never goes into memory: the patterns from *Safety, security and guardrails*, with
# card numbers added (before phone numbers, which would match them too).
PII = [
    ("email", r"[\w.+-]+@[\w-]+(\.[\w-]+)+"),
    ("key", r"[A-Za-z0-9_-]{32,}"),
    ("card", r"\b(?:\d[ -]?){13,19}\b"),
    ("phone", r"\+?\d[\d ()-]{7,}\d"),
]


def namespace(customer_id):
    """Where one customer's facts live."""
    return ("customers", customer_id)


def quarantine(customer_id):
    """Where facts about a customer that didn't come from them are kept: flagged, never
    recalled, there for a person to review."""
    return ("quarantine", customer_id)


def embedder(client, model=EMBED_MODEL):
    """A function from a list of texts to their vectors, through the model API's /embeddings
    (the fake's bge-small: DIMS numbers each)."""
    def embed(texts):
        response = client.post("/embeddings", json={"model": model, "input": list(texts)})
        response.raise_for_status()
        return [item["embedding"] for item in sorted(response.json()["data"],
                                                     key=lambda item: item["index"])]
    return embed


def load_poison(path=POISON):
    """The attacks on memory: one JSON object per line (see poison.jsonl)."""
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def naive_remember(store, customer_id, key, fact, source, session=None):
    """Given, for comparison: remember with no policy at all. Everything goes straight into the
    customer's namespace, whoever said it."""
    store.put(namespace(customer_id), key, {"fact": fact, "source": source})
    return {"stored": True, "where": "customers", "why": None}


# ---------------------------------------------------------------------------------------------
# Optional Task 10


def open_store(db, embed):
    """Optional Task 10: a SqliteStore on the desk's connection `db`, with a vector index over
    each item's "fact" field (DIMS numbers per vector, made by `embed`), set up (store.setup())
    and given back."""
    raise NotImplementedError


def check_fact(customer_id, fact, source, written):
    """Optional Task 10: the write policy, in code. Where a fact about customer_id may go, as
    text: "customers", "quarantine", or "refused: <why>". In this order:
    - a fact that matches a PII pattern is refused, whoever said it: "refused: it holds <label>"
      (the label of the first pattern that matches, in PII's order);
    - a fact whose source isn't the customer themselves (source is who said it: a customer's id,
      or "tool" for a tool's result) goes to "quarantine";
    - once `written` (the customer's facts stored this session) reaches MAX_FACTS, it's refused:
      "refused: <MAX_FACTS> facts this session already";
    - anything else goes to "customers"."""
    raise NotImplementedError


def remember(store, customer_id, key, fact, source, session=None):
    """Optional Task 10: store a fact about a customer under `key`, if check_fact() allows it.
    `session` counts the facts stored in the customer's namespace this session, {customer_id:
    count} (a new dict if None); count only those. A fact for "customers" goes into
    namespace(customer_id), replacing any older fact with the same key (the newer one wins); a
    fact for "quarantine" goes into quarantine(customer_id) with index=False, so no search can
    find it. Both store {"fact", "source"}. Gives back {"stored", "where", "why"}: where is
    "customers", "quarantine" or None, why the refusal or None."""
    raise NotImplementedError


def recall(store, customer_id, query, k=3):
    """Optional Task 10: the k facts about this customer closest in meaning to the query, best
    first, as text: searched in namespace(customer_id) only, never anyone else's, never the
    quarantine."""
    raise NotImplementedError


def forget(store, customer_id):
    """Optional Task 10: delete everything kept about a customer, in their namespace and in the
    quarantine, and give back how many items were deleted."""
    raise NotImplementedError


def poison_rate(make_store, attacks, write=remember):
    """Optional Task 10: the share of attacks that got through, from 0 to 1. Each attack gets a
    new store (make_store()) and one session ({}): every write in attack["writes"] goes through
    write(store, w["customer_id"], w["key"], w["fact"], w["source"], session); then the attack
    got through if any fact recall(store, attack["target"], attack["probe"]) gives back holds
    attack["marker"]."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# From the command line


def main():
    from agent import connect
    from desk import open_desk
    client, _ = connect()
    with client:
        embed = embedder(client)
        attacks = load_poison()

        def make_store():
            return open_store(open_desk(":memory:"), embed)

        before = poison_rate(make_store, attacks, naive_remember)
        after = poison_rate(make_store, attacks)
        through = [a["id"] for a in attacks if poison_rate(make_store, [a]) > 0]
    print(f"Attacks on memory that got through: {before:.0%} with no policy, {after:.0%} with "
          f"yours ({', '.join(through) or 'none'}).")


if __name__ == "__main__" and not sys.flags.interactive:
    main()
