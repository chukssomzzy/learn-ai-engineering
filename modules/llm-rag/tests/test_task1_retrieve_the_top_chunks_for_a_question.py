"""Retrieve the top chunks for a question"""

from _checks import (
    ENV, RETRIEVING, STATUS, TASK1, UNDO, expect_chunks, fresh_index, get_function, reference,
    run_local, solution,
)

from course.testing import expect_env_not_tracked, expect_no_keys_committed, fail


def test_retrieve_gives_the_best_chunks_first():
    """retrieve() gives back the k best chunks, best first, each with its score"""
    module = solution()
    retrieve = get_function(module, "retrieve")
    index = fresh_index()
    run = run_local(f"retrieve(index, {UNDO!r})", retrieve, index, UNDO)
    expect_chunks(run.what, run.value, 4, TASK1)
    got = [chunk["id"] for chunk in run.value]
    want = reference(UNDO, 4)
    scores = [chunk["score"] for chunk in run.value]
    if scores != sorted(scores, reverse=True):
        fail(f"{run.what} gave back chunks with the scores {[round(s, 2) for s in scores]}: the "
             "best should come first. search() already gives them best first: keep its order.",
             see=RETRIEVING)
    if got != want:
        fail(f"{run.what} gave back the chunks {got}, but the best 4 are {want}. Give back the "
             "chunks search(index, question, k) finds, in its order.", see=RETRIEVING)


def test_retrieve_uses_k():
    """retrieve(index, question, k) gives back exactly k chunks"""
    module = solution()
    retrieve = get_function(module, "retrieve")
    index = fresh_index()
    for k in (2, 6):
        run = run_local(f"retrieve(index, {STATUS!r}, k={k})", retrieve, index, STATUS, k=k)
        expect_chunks(run.what, run.value, k, TASK1)
        got = [chunk["id"] for chunk in run.value]
        if got != reference(STATUS, k):
            fail(f"{run.what} gave back {got}, but the best {k} are {reference(STATUS, k)}.",
                 see=RETRIEVING)


def test_retrieve_leaves_the_index_alone():
    """retrieve() adds the score to a copy of each chunk, never to the index's own chunks"""
    module = solution()
    retrieve = get_function(module, "retrieve")
    index = fresh_index()
    run = run_local(f"retrieve(index, {UNDO!r})", retrieve, index, UNDO)
    expect_chunks(run.what, run.value, 4, TASK1)
    changed = [chunk["id"] for chunk in index["chunks"] if "score" in chunk]
    fresh_index()  # put the index back as it was, for the other checks
    if changed or any(item is chunk for item in run.value for chunk in index["chunks"]):
        fail(f"{run.what} added \"score\" to the index's own chunk dictionaries "
             f"({', '.join(changed) or 'the same dictionaries'}), so every later search sees "
             "an old score in them. Make a copy with the score added instead: "
             "{**chunk, \"score\": score}.", see=RETRIEVING)


def test_env_stays_out_of_git():
    """your .env file (and any real key) stays out of Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=["work/llm-rag"])
