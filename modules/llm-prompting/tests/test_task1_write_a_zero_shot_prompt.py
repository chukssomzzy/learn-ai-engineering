"""Write a zero-shot prompt"""

from _checks import (
    CLEANING, EASY, SETUP, TASK1, check_basics, check_cleaned, check_delimiters, check_has_ticket,
    check_label_only, check_labels, expect_right, label_for, model, solution, text_from, ticket,
)

from course.testing import expect_env_not_tracked, expect_no_keys_committed


def test_ticket_between_tags():
    """zero_shot_prompt(ticket) puts the ticket in the prompt, between <ticket> tags"""
    with model() as llm:
        s = solution()
        for n in (1, 6):
            prompt = text_from(llm, s, "zero_shot_prompt", ticket(n))
            check_has_ticket(prompt, ticket(n), "zero_shot_prompt", TASK1)
            check_delimiters(prompt, ticket(n), "zero_shot_prompt")


def test_lists_the_labels():
    """the prompt lists all four labels"""
    with model() as llm:
        prompt = text_from(llm, solution(), "zero_shot_prompt", ticket(1))
        check_labels(prompt, "zero_shot_prompt")


def test_asks_for_the_label_only():
    """the prompt asks for the label only"""
    with model() as llm:
        prompt = text_from(llm, solution(), "zero_shot_prompt", ticket(1))
        check_label_only(prompt, "zero_shot_prompt")


def test_get_label_cleans_the_answer():
    """get_label(prompt) sends the prompt and gives back the answer, cleaned"""
    with model() as llm:
        s = solution()
        for n in CLEANING:
            prompt = text_from(llm, s, "zero_shot_prompt", ticket(n))
            check_basics(prompt, ticket(n), "zero_shot_prompt", TASK1)
            got, said, _ = label_for(llm, s, prompt)
            check_cleaned(got, said)


def test_easy_tickets_come_back_right():
    """the zero-shot prompt labels plain tickets right"""
    with model() as llm:
        s = solution()
        for n in EASY:
            prompt = text_from(llm, s, "zero_shot_prompt", ticket(n))
            check_basics(prompt, ticket(n), "zero_shot_prompt", TASK1)
            expect_right(llm, s, prompt, n, "zero_shot_prompt", TASK1)


def test_env_stays_out_of_git():
    """your .env and keys stay out of Git"""
    expect_env_not_tracked(see=SETUP)
    expect_no_keys_committed(see=SETUP, paths=["work/llm-prompting"])
