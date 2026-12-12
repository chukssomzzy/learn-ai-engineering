"""Read the real cost from a reasoning model's usage"""

from _checks import (
    check_actual_cost, check_estimated_cost, check_read_usage, check_reasoning_tokens, models,
    record, response, solution,
)


def test_usage_models():
    """CompletionTokensDetails and Usage are Pydantic models"""
    models(solution())


def test_read_usage():
    """read_usage() reads a response's usage into a Usage"""
    check_read_usage(solution(), response(prompt=41, completion=1576, reasoning=1536))


def test_read_usage_without_details():
    """a usage without completion_tokens_details (left out, or null) reads too"""
    module = solution()
    check_read_usage(module, response("example-mini", 30, 22, details=False))
    check_read_usage(module, response("example-mini", 30, 22, details=None))


def test_read_usage_as_providers_send_it():
    """a usage with reasoning_tokens null or left out, or without total_tokens, reads too"""
    module = solution()
    check_read_usage(module, response("example-reasoner", 30, 220, reasoning=None))
    check_read_usage(module, response("example-mini", 30, 22, details="empty"))
    check_read_usage(module, response("example-mini", 30, 22, total=False))


def test_reasoning_tokens():
    """reasoning_tokens() says how many output tokens were hidden reasoning, or 0"""
    module = solution()
    check_reasoning_tokens(module, response(reasoning=1536), 1536)
    check_reasoning_tokens(module, response("example-mini", reasoning=0), 0)
    check_reasoning_tokens(module, response("example-mini", details=False), 0)
    check_reasoning_tokens(module, response("example-mini", details=None), 0)
    check_reasoning_tokens(module, response("example-mini", reasoning=None), 0)
    check_reasoning_tokens(module, response("example-mini", details="empty"), 0)


def test_actual_cost():
    """actual_cost() prices the usage, with the reasoning tokens counted once"""
    module = solution()
    check_actual_cost(module, response("example-reasoner", 41, 1576, 1536))
    check_actual_cost(module, response("example-reasoner", 120, 3000, 2600))
    check_actual_cost(module, response("example-large", 500, 80, details=False))
    check_actual_cost(module, response("example-large", 500, 80, total=False, reasoning=None))


def test_estimated_cost():
    """estimated_cost() prices the request's messages and the visible reply, by the tokenizer"""
    module = solution()
    check_estimated_cost(module, record(
        [{"role": "user", "content": "Is 1,001 a prime number?"}],
        "No: 1,001 is 7 × 11 × 13."))
    check_estimated_cost(module, record(
        [{"role": "system", "content": "Answer in one word."},
         {"role": "user", "content": "What colour is the sky on a clear day?"}],
        "Blue.", model="example-mini", prompt=40, completion=2, reasoning=0))
