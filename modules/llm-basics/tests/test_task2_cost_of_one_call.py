"""Cost of one call"""

from _checks import check_call_cost, check_unknown_model, solution


def test_a_million_input_tokens():
    """a million input tokens on example-mini cost its input price, $0.15"""
    check_call_cost(solution(), "example-mini", 1_000_000, 0)


def test_input_and_output_prices():
    """input and output tokens are each charged at their own price"""
    module = solution()
    check_call_cost(module, "example-large", 2000, 500)
    check_call_cost(module, "example-reasoner", 0, 1_000_000)
    check_call_cost(module, "example-reasoner", 1234, 567)


def test_small_calls_are_not_rounded():
    """a small call's cost is kept in full, not rounded to zero"""
    check_call_cost(solution(), "example-mini", 37, 11)


def test_unknown_model():
    """a model with no price raises ValueError, naming the model"""
    check_unknown_model(solution())
