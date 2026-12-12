"""See how temperature and top-p change the output"""

from _checks import (
    SCORES, check_keep_top_p, check_sample_basics, check_sample_odds, check_sample_repeats,
    check_softmax, check_try_settings, ref_softmax, solution,
)

# Scores of a different shape, out of order, so a hard-coded answer can't pass.
OTHER_SCORES = {"cat": 0.5, "dog": 3.0, "fish": -0.5, "bird": 1.25}


def test_softmax_at_temperature_1():
    """softmax() at temperature 1 turns scores into probabilities that add up to 1"""
    module = solution()
    check_softmax(module, SCORES, 1)
    check_softmax(module, OTHER_SCORES, 1)


def test_softmax_temperature():
    """a low temperature sharpens the probabilities, a high one flattens them"""
    module = solution()
    for temperature in (0.2, 2, 0.7):
        check_softmax(module, SCORES, temperature)
    check_softmax(module, OTHER_SCORES, 1.5)


def test_softmax_temperature_0():
    """temperature 0 always picks the top-scoring token"""
    module = solution()
    check_softmax(module, SCORES, 0)
    check_softmax(module, OTHER_SCORES, 0)


def test_keep_top_p():
    """keep_top_p() keeps the likeliest tokens until they reach top_p, and scales them to add up to 1"""
    module = solution()
    probs = ref_softmax(SCORES, 1)
    for top_p in (0.5, 0.9, 1.0):
        check_keep_top_p(module, probs, top_p)


def test_keep_top_p_one_token():
    """when the top token alone reaches top_p, only it is kept"""
    check_keep_top_p(solution(), ref_softmax(SCORES, 1), 0.4)


def test_keep_top_p_stops_exactly_at_top_p():
    """a total that lands exactly on top_p is enough: no more tokens are kept"""
    module = solution()
    exact = {"a": 0.5, "b": 0.375, "c": 0.125}  # sums that floats hold exactly
    for top_p in (0.5, 0.875):
        check_keep_top_p(module, exact, top_p)


def test_keep_top_p_sorts_first():
    """keep_top_p() keeps the MOST likely tokens, whatever order they come in"""
    module = solution()
    check_keep_top_p(module, ref_softmax(OTHER_SCORES, 1), 0.8)
    check_keep_top_p(module, {"kiwi": 0.1, "mango": 0.6, "apple": 0.3}, 0.7)


def test_sample_gives_one_token():
    """sample() gives back one of the tokens"""
    check_sample_basics(solution())


def test_sample_uses_the_seed():
    """the same seed picks the same tokens again"""
    check_sample_repeats(solution())


def test_sample_follows_the_probabilities():
    """sample() picks each token about as often as its probability says"""
    check_sample_odds(solution())


def test_try_settings():
    """try_settings() shows temperature and top-p at work"""
    check_try_settings(solution())
