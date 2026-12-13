"""Rank chunks by similarity"""

import math

import numpy as np
from _checks import (
    COSINE, RANKING, TASK2, as_float, call_learner, check_pairs, explain_crash, get_function,
    get_model, learner_embed, solution,
)

from course.testing import fail

# Hand-made chunks and vectors (length 1, two numbers each), so the right order is known exactly.
ANGLES = {"a#0": 80, "a#1": 10, "a#2": 45, "a#3": 170, "a#4": 30}
CHUNKS = [{"id": cid, "lesson": "a", "title": "A", "track": "T", "text": f"chunk {cid}"}
          for cid in ANGLES]
VECTORS = np.array([[math.cos(math.radians(a)), math.sin(math.radians(a))] for a in ANGLES.values()],
                   dtype=np.float32)
QUERY = np.array([1.0, 0.0], dtype=np.float32)  # angle 0: a#1 (10°) is nearest, then a#4, a#2...
BEST = ["a#1", "a#4", "a#2", "a#0", "a#3"]

QUESTION = "How do I take back a commit I made?"


def test_cosine():
    """cosine(a, b) divides the dot product by both vectors' lengths"""
    cosine = get_function(solution(), "cosine")
    for a, b, want in (([3.0, 4.0], [4.0, 3.0], 0.96), ([1.0, 0.0], [5.0, 0.0], 1.0),
                       ([2.0, 0.0], [0.0, 3.0], 0.0)):
        what = f"cosine(np.array({a}), np.array({b}))"
        got, error = call_learner(what, cosine, np.array(a), np.array(b))
        if error is not None:
            explain_crash(what, error, COSINE)
        number = as_float(got)
        if number is None:
            fail(f"{what} gave back {got!r:.80}, but it should be one number: float(...).",
                 see=COSINE)
        if math.isclose(number, float(np.array(a) @ np.array(b)), abs_tol=1e-6) and want != 1.0 \
                and want != 0.0:
            fail(f"{what} gave back {number:g}: that's the dot product, a @ b. Cosine divides it by "
                 f"both lengths: a @ b / (np.linalg.norm(a) * np.linalg.norm(b)), which gives "
                 f"{want}.", see=COSINE)
        if not math.isclose(number, want, abs_tol=1e-6):
            fail(f"{what} gave back {number:g}, but it should be {want}: "
                 "a @ b / (np.linalg.norm(a) * np.linalg.norm(b)).", see=COSINE)


def test_rank_best_first():
    """rank() gives the k chunks with the highest scores, best first, as (score, chunk) pairs"""
    rank = get_function(solution(), "rank")
    for k in (3, 2, 5):
        what = f"rank(query_vector, chunks, vectors, k={k})"
        got, error = call_learner(what, rank, QUERY, CHUNKS, VECTORS, k)
        if error is not None:
            explain_crash(what, error, RANKING)
        pairs = check_pairs(what, got, CHUNKS, k, RANKING)
        ids = [cid for _, cid in pairs]
        if ids != BEST[:k]:
            fail(f"{what} gave back the chunks {ids}, but the {k} most similar are {BEST[:k]}. "
                 "Score every chunk with vectors @ query_vector, then keep the k highest.",
                 see=RANKING)
        for score, cid in pairs:
            want = math.cos(math.radians(ANGLES[cid]))
            if not math.isclose(score, want, abs_tol=1e-4):
                fail(f"{what} gives {cid} the score {score:.3f}, but its similarity to the query "
                     f"is {want:.3f}: the score is the vector's dot product with query_vector.",
                     see=RANKING)
    got, error = call_learner("rank(query_vector, chunks, vectors)", rank, QUERY, CHUNKS, VECTORS)
    if error is None and isinstance(got, (list, tuple)) and len(got) != 3:
        fail(f"rank(query_vector, chunks, vectors) gave back {len(got)} pairs. Without k it should "
             "give 3: keep the default, k=3, in the def line.", see=RANKING)


def test_search_the_sample_chunks():
    """search() embeds the question and finds the sample chunk about undoing a commit"""
    module = solution()
    get_model(module)
    chunks = module.SAMPLE_CHUNKS
    vectors = learner_embed(module, [chunk["text"] for chunk in chunks], see=TASK2)
    search = get_function(module, "search")
    for k in (3, 1):
        what = f"search({QUESTION!r}, SAMPLE_CHUNKS, vectors, k={k})"
        got, error = call_learner(what, search, QUESTION, chunks, vectors, k)
        if error is not None:
            explain_crash(what, error, RANKING)
        pairs = check_pairs(what, got, chunks, k, RANKING)
        top_score, top_id = pairs[0]
        if top_id != "sample#0":
            fail(f"{what} puts {top_id} first, but the chunk about undoing a commit, sample#0, "
                 "should be first. Embed the question with embed([query])[0], then rank the "
                 "chunks with it.", see=RANKING)
        if not 0.7 < top_score <= 1.0001:
            fail(f"{what} gives sample#0 the score {top_score:.2f}, but with the course's model it "
                 "is about 0.83. Embed the question with the same embed() as the chunks.",
                 see=RANKING)
