"""Top-k cosine search"""

import random

from _checks import TASK1, expect_raises, ref_top_k, solution, valid_top_k_order

from course.testing import call, expect, get_function


def _funcs():
    s = solution("top_k.py")
    return get_function(s, "cosine"), get_function(s, "top_k")


def test_cosine_of_identical_vectors_is_1():
    """cosine(v, v) is 1.0 for a non-zero vector"""
    cosine, _ = _funcs()
    got = call(cosine, [3.0, 4.0], [3.0, 4.0])
    expect(abs(got - 1.0) < 1e-9, f"cosine([3.0, 4.0], [3.0, 4.0]) gave {got!r}, but a vector "
           "compared with itself should score 1.0.", see=TASK1)


def test_cosine_of_opposite_vectors_is_minus_1():
    """cosine(v, -v) is -1.0"""
    cosine, _ = _funcs()
    got = call(cosine, [1.0, 0.0], [-1.0, 0.0])
    expect(abs(got - -1.0) < 1e-9, f"cosine([1.0, 0.0], [-1.0, 0.0]) gave {got!r}, but opposite "
           "vectors should score -1.0.", see=TASK1)


def test_cosine_of_perpendicular_vectors_is_0():
    """cosine(v, w) is 0.0 for two perpendicular vectors"""
    cosine, _ = _funcs()
    got = call(cosine, [1.0, 0.0], [0.0, 1.0])
    expect(abs(got - 0.0) < 1e-9, f"cosine([1.0, 0.0], [0.0, 1.0]) gave {got!r}, but perpendicular "
           "vectors should score 0.0.", see=TASK1)


def test_cosine_of_a_zero_vector_is_0_not_a_crash():
    """cosine() scores a zero vector 0.0, without dividing by zero"""
    cosine, _ = _funcs()
    got = call(cosine, [0.0, 0.0], [1.0, 2.0])
    expect(got == 0.0, f"cosine([0.0, 0.0], [1.0, 2.0]) gave {got!r}, but a zero vector has no "
           "direction, so the lesson's rule is to score it 0.0, not crash on the division.",
           see=TASK1)


def test_top_k_breaks_ties_by_index():
    """top_k() breaks a tie in score by returning the earlier index first"""
    _, top_k = _funcs()
    vectors = [[1.0, 0.0], [1.0, 0.0], [1.0, 0.0]]  # all identical: every score ties
    got = call(top_k, [1.0, 0.0], vectors, 2)
    expect(got == [0, 1], f"top_k([1.0, 0.0], {vectors!r}, 2) gave {got!r}, but with every score "
           "tied, it should return the earlier indices first: [0, 1].", see=TASK1)


def test_top_k_with_k_bigger_than_the_list_returns_everything():
    """top_k() with k > len(vectors) returns every index, never padding"""
    _, top_k = _funcs()
    vectors = [[1.0, 0.0], [0.0, 1.0]]
    got = call(top_k, [1.0, 0.0], vectors, 10)
    expect(len(got) == 2, f"top_k(..., k=10) on a list of 2 vectors gave back {len(got)} "
           f"indices ({got!r}), but k > len(vectors) should just return every index there is, "
           "never pad the list out to length 10.", see=TASK1)
    expect(sorted(got) == [0, 1], f"top_k(..., k=10) gave back {got!r}, which isn't every index "
           "in the list, each once.", see=TASK1)


def test_top_k_orders_by_score_best_first():
    """top_k() returns its indices best-score-first"""
    _, top_k = _funcs()
    vectors = [[1.0, 0.0], [0.0, 1.0], [0.9, 0.1]]
    got = call(top_k, [1.0, 0.0], vectors, 3)
    expect(got == [0, 2, 1], f"top_k([1.0, 0.0], {vectors!r}, 3) gave {got!r}, but vector 0 "
           "points the same way as the query, vector 2 is close, and vector 1 is perpendicular: "
           "best-first should be [0, 2, 1].", see=TASK1)


def test_top_k_raises_on_a_dimension_mismatch():
    """top_k() raises ValueError when a vector's length doesn't match the query's"""
    _, top_k = _funcs()
    expect_raises(top_k, ([1.0, 0.0], [[1.0, 0.0, 0.0]], 1), ValueError,
                  "a vector of the wrong length", TASK1)


def test_top_k_matches_a_reference_on_random_vectors():
    """top_k() agrees with a hand-computed ranking on many random sets of vectors"""
    _, top_k = _funcs()
    rng = random.Random(20261230)
    for _ in range(30):
        # Small integers, not continuous floats: real ties come up often this way (exercising
        # the index tie-break for real), with no risk of two implementations' float rounding
        # disagreeing about an ordering that's only a tie by a fraction of a float's precision.
        dim = rng.randint(1, 5)
        n = rng.randint(1, 8)
        vectors = [[rng.randint(-3, 3) for _ in range(dim)] for _ in range(n)]
        query = [rng.randint(-3, 3) for _ in range(dim)]
        k = rng.randint(1, n + 2)
        got = call(top_k, query, vectors, k)
        valid = valid_top_k_order(query, vectors, k, got)
        want = ref_top_k(query, vectors, k)  # one valid order, shown as a concrete example
        expect(valid, f"top_k({query!r}, {vectors!r}, {k}) gave {got!r}, but the best-first "
               f"order by cosine similarity, with ties by index, should be {want!r} (or "
               "another order that only differs within a true tie).", see=TASK1)
