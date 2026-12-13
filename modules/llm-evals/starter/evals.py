"""Grade your Q&A bot: a test set, a dev and a held-out set, and metrics with their noise.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-evals

Then, in your first terminal, grade the bot on the dev set:

    uv run python work/llm-evals/evals.py
"""

import json
import math
import random
import sys
from pathlib import Path

import bot  # the Q&A bot, ready-made: bot.search(), bot.ask(), bot.chat()

HERE = Path(__file__).parent  # work/llm-evals/
TEST_SET = HERE / "test_set.jsonl"
SEED = 42  # Task 2: the split's seed. Once you've split, never change it
DEV_SHARE = 0.5  # Task 2: the share of the questions that go in the dev set
SEARCH_K = 10  # Task 3: how far down the search results to look for the relevant chunk
# Task 4: version B of the search, with the query instruction from the model's own docs.
PREFIX = "Represent this sentence for searching relevant passages: "


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def load_test_set(path=TEST_SET):
    """Task 1: the test cases in test_set.jsonl, as a list of dictionaries, in file order."""
    raise NotImplementedError


def is_relevant(chunk, case):
    """Task 1: True if the chunk answers the case's question: it comes from the case's lesson,
    and its text contains the case's phrase."""
    raise NotImplementedError


def split(cases, seed=SEED, dev_share=DEV_SHARE):
    """Task 2: shuffle a copy of cases with random.Random(seed), and cut it in two. Give back
    (dev, held_out): the first dev_share of the shuffled cases, then the rest."""
    raise NotImplementedError


def first_relevant_rank(chunks, case):
    """Task 3: the rank (1 for the first) of the first relevant chunk in chunks, or None if
    there isn't one."""
    raise NotImplementedError


def retrieval_ranks(cases, k=SEARCH_K, prefix=""):
    """Task 3: search for each case's question (prefix + question) with bot.search, k results.
    Give back {case id: the rank of the first relevant chunk, or None}."""
    raise NotImplementedError


def recall_at_k(ranks, k):
    """Task 3: the share of the cases in ranks whose relevant chunk is in the top k."""
    raise NotImplementedError


def mean_reciprocal_rank(ranks):
    """Task 3: the average of 1 / rank over the cases in ranks, counting None as 0."""
    raise NotImplementedError


def standard_error(p, n):
    """Task 4: the standard error of a share p measured on n cases."""
    raise NotImplementedError


def flips(before, after):
    """Task 4: two {case id: True or False} results of the same cases. Give back
    (fixed, broken): the sorted ids that went from False to True, and from True to False."""
    raise NotImplementedError


def says_dont_know(answer):
    """Task 5: True if the answer says "I don't know"."""
    raise NotImplementedError


def grade_answer(case, reply):
    """Task 5: grade one reply from bot.ask(). Give back a dictionary of True or False:
    "key_phrase", "cites_lesson" and "dont_know" for a case with a lesson, only "dont_know"
    for a case without one."""
    raise NotImplementedError


def grade_answers(cases):
    """Task 5: ask the bot every question, and grade each reply. Give back
    {"key_phrase": {case id: True or False}, "cites_lesson": {...}, "dont_know": {...}}."""
    raise NotImplementedError


# Task 7 (optional): the shape of the model's reply when it writes test cases. Ready-made.
GENERATED = {
    "type": "json_schema",
    "json_schema": {
        "name": "test_cases",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "cases": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "question": {"type": "string"},
                            "phrase": {"type": "string"},
                            "must_say": {"type": "string"},
                        },
                        "required": ["question", "phrase", "must_say"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["cases"],
            "additionalProperties": False,
        },
    },
}


def keep_grounded(candidates, chunk):
    """Task 7 (optional): keep only the candidates whose phrase is really in the chunk's text.
    Give back each one as a test case: id "<chunk id>-gen<n>" (n = 1, 2, ... for the ones kept),
    question, lesson (the chunk's), phrase and must_say."""
    raise NotImplementedError


def generate_cases(chunk, n=3):
    """Task 7 (optional): ask the model for n test cases that the chunk answers, and keep the
    grounded ones."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# The report: ready-made


def share(results):
    """The share of True values in a {case id: True or False} dictionary."""
    return sum(results.values()) / len(results)


def line(name, p, n):
    """One line of the report: the name, the share p and, once Task 4 is done, its standard
    error on n cases."""
    try:
        return f"  {name:<24}{p:.2f} ± {standard_error(p, n):.2f}"
    except NotImplementedError:
        return f"  {name:<24}{p:.2f}"


def report_retrieval(cases):
    ranks = retrieval_ranks([case for case in cases if case["lesson"]])
    print(f"Retrieval: {len(ranks)} questions with a lesson")
    for k in (1, 3, 5):
        print(line(f"recall@{k}", recall_at_k(ranks, k), len(ranks)))
    print(f"  {'MRR':<24}{mean_reciprocal_rank(ranks):.2f}")
    missed = [case_id for case_id, rank in ranks.items() if rank is None or rank > 5]
    print(f"  not in the top 5: {', '.join(missed) or 'none'}")


def report_answers(cases):
    grades = grade_answers(cases)
    print(f"Answers: {len(cases)} questions")
    # "dont_know" mixes two failures, so it's shown as two lines: giving up on a question a
    # lesson answers, and making up an answer to one that no lesson answers.
    no_lesson = {case["id"] for case in cases if case["lesson"] is None}
    dont_know = grades["dont_know"]
    groups = {"says the key phrase": grades["key_phrase"],
              "cites the right lesson": grades["cites_lesson"],
              "answers when it should": {i: ok for i, ok in dont_know.items() if i not in no_lesson},
              "refuses when it should": {i: ok for i, ok in dont_know.items() if i in no_lesson}}
    for name, results in groups.items():
        if not results:
            continue
        wrong = [case_id for case_id, ok in results.items() if not ok]
        print(f"{line(name, share(results), len(results))}  "
              f"({sum(results.values())} of {len(results)}; wrong: {', '.join(wrong) or 'none'})")


def main(args):
    try:
        cases = load_test_set()
    except NotImplementedError:
        print("Task 1 isn't written yet: write load_test_set() first.")
        return 1
    unlabelled = [case["id"] for case in cases if "?" in (case["lesson"], case["phrase"])]
    if unlabelled:
        print(f"Label these test cases in test_set.jsonl first (Task 1): {', '.join(unlabelled)}")
        return 1
    try:
        dev, held_out = split(cases)
    except NotImplementedError:
        print(f"{len(cases)} test cases. Task 2 isn't written yet: write split() next.")
        return 1
    chosen, name = (held_out, "held-out") if "--held-out" in args else (dev, "dev")
    print(f"The {name} set: {len(chosen)} of {len(cases)} questions")
    for task, report in ((3, report_retrieval), (5, report_answers)):
        print()
        try:
            report(chosen)
        except NotImplementedError:
            print(f"Task {task} isn't written yet.")
    return 0


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    sys.exit(main(sys.argv[1:]))
