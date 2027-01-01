"""Task 1: top-k cosine search.

A screen usually opens coding with something you can already do, so it can see how you work.
Top-k cosine search is that something: you've called it a hundred times (course.embeddings,
your RAG capstone); this time you write it, in plain Python, with no numpy.

Check your work with: uv run course check interview-coding
"""


def cosine(a: list[float], b: list[float]) -> float:
    """The cosine similarity of a and b: their dot product, divided by the product of their
    lengths. 0.0 if either vector is all zeros (a zero vector has no direction, so "similarity"
    isn't defined; 0.0 is the course's chosen answer, not a crash)."""
    raise NotImplementedError


def top_k(query: list[float], vectors: list[list[float]], k: int) -> list[int]:
    """The indices into `vectors` of the k closest to `query` by cosine similarity, best first.

    - Ties break by index: the earlier vector comes first.
    - k > len(vectors) returns every index, in the same best-first order (never an error, and
      never padding the list out to length k).
    - Every vector in `vectors`, and `query` itself, must be the same length; a mismatch raises
      ValueError.
    """
    raise NotImplementedError
