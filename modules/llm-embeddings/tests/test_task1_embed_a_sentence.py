"""Embed a sentence"""

import numpy as np
from _checks import EMBEDDING, TASK1, expect_revision, get_model, learner_embed, solution

from course.testing import fail

SENTENCES = ["How do I undo a commit?", "git revert makes a new commit",
             "A dictionary maps keys to values."]


def test_revision_is_pinned():
    """REVISION pins the model to one commit on Hugging Face"""
    expect_revision(solution())


def test_load_model():
    """load_model() loads the pinned model, on the CPU, once"""
    get_model(solution())


def test_embed_gives_one_row_per_text():
    """embed() gives one row of 384 numbers per text, each of length 1"""
    module = solution()
    get_model(module)
    learner_embed(module, SENTENCES)


def test_embed_gives_the_course_models_vectors():
    """embed() gives the same vectors as the course's model, so similar texts score higher"""
    from course.embeddings import embed as course_embed

    module = solution()
    get_model(module)
    got = learner_embed(module, SENTENCES)
    want = course_embed(SENTENCES)
    agreement = np.sum(got * want, axis=1)
    if not np.all(agreement > 0.99):
        fail("embed() gives other vectors than the course's model does for the same texts. Embed "
             "the texts exactly as they are (no prefix, nothing added) with the model from "
             "load_model(): model.encode(texts, normalize_embeddings=True).", see=EMBEDDING)
    if not float(got[0] @ got[1]) > float(got[0] @ got[2]) + 0.1:
        fail("With your vectors, \"How do I undo a commit?\" isn't closer to \"git revert makes a "
             "new commit\" than to a sentence about dictionaries. Embed each text in the list, in "
             "order.", see=TASK1)
