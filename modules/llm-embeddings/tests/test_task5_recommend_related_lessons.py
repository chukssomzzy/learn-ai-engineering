"""Recommend related lessons"""

OPTIONAL = True

import math

import numpy as np
from _checks import TASK5, as_float, call_learner, explain_crash, get_function, solution

from course.testing import fail


def unit(degrees):
    return [math.cos(math.radians(degrees)), math.sin(math.radians(degrees))]


# Hand-made chunks of four lessons, mixed up, with vectors of two numbers. Lesson a points at 0°.
# b's one chunk is at 30° (similarity 0.87). c's two chunks are at +60° and -60°: their average
# points at 0° too, but it's only 0.5 long, so c is the MOST like a (1.0) once the average is
# scaled back to length 1, and only 0.5 if it isn't. d is at 90° (0.0).
LAYOUT = [("a", 0), ("c", 60), ("b", 30), ("a", 0), ("c", -60), ("d", 90)]
CHUNKS = [{"id": f"{lesson}#{n}", "lesson": lesson, "title": lesson.upper(), "track": "T",
           "text": f"chunk {n} of {lesson}"} for n, (lesson, _) in enumerate(LAYOUT)]
VECTORS = np.array([unit(degrees) for _, degrees in LAYOUT], dtype=np.float32)
WANT = [(1.0, "c"), (math.cos(math.radians(30)), "b"), (0.0, "d")]


def run(k):
    related = get_function(solution(), "related_lessons")
    what = f"related_lessons(\"a\", chunks, vectors, k={k})"
    got, error = call_learner(what, related, "a", CHUNKS, VECTORS, k)
    if error is not None:
        explain_crash(what, error, TASK5)
    if got is None:
        fail(f"{what} gave back None, which means no `return` line ran. Return the pairs: "
             "return pairs[:k].", see=TASK5)
    if not isinstance(got, (list, tuple)):
        fail(f"{what} gave back {type(got).__name__}, but it should be a list of (score, slug) "
             "pairs.", see=TASK5)
    pairs = []
    for item in got:
        if not (isinstance(item, (list, tuple)) and len(item) == 2):
            fail(f"{what} gave back {item!r:.80} in its list, but each item should be a pair: "
                 "(score, slug).", see=TASK5)
        score, slug = item
        if isinstance(score, str) and as_float(slug) is not None:
            fail(f"{what} gave back pairs as (slug, score). Put the score first: (score, slug).",
                 see=TASK5)
        if as_float(score) is None or not isinstance(slug, str):
            fail(f"{what} gave back {item!r:.80}, but each pair should be (score, slug): a number "
                 "and a lesson's slug.", see=TASK5)
        pairs.append((as_float(score), slug))
    return what, pairs


def test_other_lessons_best_first():
    """related_lessons() gives the k other lessons, best first, never the lesson itself"""
    what, pairs = run(3)
    slugs = [slug for _, slug in pairs]
    if "a" in slugs:
        fail(f"{what} gave back {slugs}, with \"a\" itself in it. A lesson is always most like "
             "itself (score 1.0): leave it out, `if lesson != slug`.", see=TASK5)
    if len(pairs) != 3:
        fail(f"{what} gave back {len(pairs)} lessons, but it should give k=3. Use the parameter k: "
             "pairs[:k].", see=TASK5)
    scores = [score for score, _ in pairs]
    if scores != sorted(scores, reverse=True):
        fail(f"{what} gave back scores {[round(s, 2) for s in scores]}, but best first means the "
             "highest first: sort with reverse=True.", see=TASK5)
    what2, pairs2 = run(1)
    if len(pairs2) != 1:
        fail(f"{what2} gave back {len(pairs2)} lessons, but it should give 1.", see=TASK5)


def test_average_scaled_to_length_1():
    """each lesson's vector is the average of its chunks' vectors, scaled back to length 1"""
    what, pairs = run(3)
    slugs = [slug for _, slug in pairs]
    if slugs == ["b", "c", "d"] and math.isclose(pairs[1][0], 0.5, abs_tol=0.01):
        fail(f"{what} gave back {[(round(s, 2), x) for s, x in pairs]}: lesson c scores 0.5, but "
             "its average points exactly the way lesson a's does, so it should score 1.0. An "
             "average of vectors is shorter than 1: scale it back with "
             "average / np.linalg.norm(average) before you compare.", see=TASK5)
    for (score, slug), (want_score, want_slug) in zip(pairs, WANT):
        if slug != want_slug or not math.isclose(score, want_score, abs_tol=0.01):
            fail(f"{what} gave back {[(round(s, 2), x) for s, x in pairs]}, but it should be "
                 f"{[(round(s, 2), x) for s, x in WANT]}. For each lesson, average the vectors "
                 "of ITS chunks (chunk[\"lesson\"] says which lesson a chunk is from), scale the "
                 "average to length 1, then score it against lesson a's with @.", see=TASK5)
