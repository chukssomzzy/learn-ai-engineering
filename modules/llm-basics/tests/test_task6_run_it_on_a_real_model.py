"""Run it on a real model"""

from _checks import (
    QUESTION_FOR_CHECKS, check_compare, check_env_is_ignored, check_live_run, check_main,
    response, solution,
)


def test_compare():
    """compare() puts your tokenizer's estimate next to the real usage"""
    module = solution()
    check_compare(module, QUESTION_FOR_CHECKS, response(prompt=17, completion=480, reasoning=448,
                                                         reply="No: 1,001 is 7 × 11 × 13."))
    check_compare(module, QUESTION_FOR_CHECKS, response("example-mini", 30, 22, details=False,
                                                         reply="No, it is 7 × 11 × 13."))
    check_compare(module, QUESTION_FOR_CHECKS, response("example-mini", 30, 3, reasoning=0, reply=None))


def test_compare_with_any_usage():
    """compare() copes with a usage that doesn't report reasoning tokens, or total_tokens"""
    module = solution()
    check_compare(module, QUESTION_FOR_CHECKS, response("example-mini", 17, 30, reasoning=None,
                                                         reply="No, it is 7 × 11 × 13."))
    check_compare(module, QUESTION_FOR_CHECKS, response("example-mini", 17, 30, details="empty",
                                                         total=False, reply="No, it is 7 × 11 × 13."))


def test_main_runs_on_the_fake_model():
    """main() asks the model named in the environment, and prints the comparison"""
    check_main(solution())


def test_key_stays_out_of_git():
    """.env is ignored by Git, and no key is committed"""
    check_env_is_ignored()


def test_live_run_is_committed():
    """work/llm-basics/live_run.json, from `uv run course live llm-basics`, is committed"""
    check_live_run()
