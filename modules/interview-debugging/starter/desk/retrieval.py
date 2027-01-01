"""Given code: the helpdesk's retrieval layer -- ingest, embed, search, and the nightly eval.

A deterministic, pure-Python stand-in for a real embedding model -- no download, no GPU, same
numbers on every machine. Don't replace embed() with a real model: the checks expect this one.
"""

from __future__ import annotations

import hashlib

VECTOR_SIZE = 64


def embed(text: str) -> list[float]:
    """A bag-of-words vector: each word hashes into one of VECTOR_SIZE buckets, which gets +1.
    Texts that share more words land closer together. Never trained, never real."""
    vector = [0.0] * VECTOR_SIZE
    for word in text.lower().split():
        bucket = int(hashlib.sha256(word.encode()).hexdigest(), 16) % VECTOR_SIZE
        vector[bucket] += 1.0
    return vector


def cosine(a: list[float], b: list[float]) -> float:
    """How similar two vectors are, in direction."""
    return sum(x * y for x, y in zip(a, b))


def chunk_text(text: str, max_words: int = 80, overlap: int = 20) -> list[str]:
    """Split `text` into chunks of at most `max_words` words, each overlapping the next by
    `overlap` words, so a sentence that falls on a seam still appears whole in one chunk."""
    if overlap >= max_words:
        raise ValueError("overlap must be smaller than max_words")
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + max_words, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - overlap + 1
    return chunks


def ingest(docs: list[tuple[str, str]], max_words: int = 80, overlap: int = 20
          ) -> list[tuple[str, str]]:
    """The real front door: turn raw documents into retrievable chunks. `docs` is
    [(source_id, text), ...]; a document longer than `max_words` becomes several chunks, each
    citing the same source_id. build_index() never sees a raw document, only what this hands it."""
    return [(source_id, chunk) for source_id, text in docs
            for chunk in chunk_text(text, max_words, overlap)]


def build_index(chunks: list[tuple[str, str]]) -> list[tuple[str, str, list[float]]]:
    """`chunks` is [(source_id, text), ...] -- normally ingest()'s output. Returns
    [(source_id, text, vector), ...]."""
    return [(source_id, text, embed(text)) for source_id, text in chunks]


def search(index: list[tuple[str, str, list[float]]], query: str, k: int = 3
          ) -> list[tuple[float, str, str]]:
    """The k chunks closest to `query`, best first: [(score, source_id, text), ...]."""
    q = embed(query)
    scored = [(cosine(q, vector), source_id, text) for source_id, text, vector in index]
    scored.sort(key=lambda row: row[0], reverse=True)
    return scored[:k]


def recall_at_k(retrieved_ids: list[str], gold_ids: list[str]) -> float:
    """What share of the gold (really relevant) ids showed up anywhere in `retrieved_ids`."""
    if not gold_ids:
        return 1.0
    hits = sum(1 for rid in retrieved_ids if rid in gold_ids)
    return hits / len(gold_ids)


def evaluate(index: list[tuple[str, str, list[float]]],
            cases: list[tuple[str, int, list[str]]]) -> dict:
    """Run recall@k for each (query, k, gold_ids) case in `cases`, through search() -- real
    retrieval, not a hand-built list of ids -- and return {"per_case": [...], "mean": ...}. This
    is what a nightly eval job would run against a fixed, known-answer question set."""
    per_case = []
    for query, k, gold_ids in cases:
        retrieved = [source_id for _, source_id, _ in search(index, query, k)]
        per_case.append({"query": query, "retrieved": retrieved,
                         "recall": recall_at_k(retrieved, gold_ids)})
    mean = sum(c["recall"] for c in per_case) / len(per_case) if per_case else 0.0
    return {"per_case": per_case, "mean": mean}


EVAL_DOCS = [
    ("kb-refund", "Refunds for digital orders are issued within five business days of "
                 "approval, back to the original payment method used at checkout. A physical "
                 "order also needs a return label before the refund starts, and international "
                 "orders add two to three extra days for customs processing on the way back."),
    ("kb-shipping", "Standard shipping takes three to five business days domestically."),
]
EVAL_CASES = [("refund policy", 3, ["kb-refund"])]


if __name__ == "__main__":
    # A tiny eval report, the way a nightly job would print one:
    #   uv run python work/interview-debugging/desk/retrieval.py
    report = evaluate(build_index(ingest(EVAL_DOCS, max_words=30, overlap=8)), EVAL_CASES)
    for case in report["per_case"]:
        print(f"recall@3 for {case['query']!r}: {case['recall']} (retrieved {case['retrieved']})")
    print(f"mean recall@3: {report['mean']}")
