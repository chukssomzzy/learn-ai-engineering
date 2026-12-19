"""Given code: the eval from "Evals 1: test sets and metrics". You don't change this file.

- load_test_set() reads test_set.jsonl: the 30 questions, all labelled;
- split() cuts them into a dev set and a held-out set, the same way every time (seed 42);
- is_relevant() and first_relevant_rank() find the chunk that answers a question;
- recall_at_k(), mean_reciprocal_rank(), standard_error() and flips() are the metrics;
- coin_chance() is new: how often pure luck would split the flips this unevenly.
"""

import json
import math
import random
from pathlib import Path

HERE = Path(__file__).parent  # work/llm-retrieval-tuning/
TEST_SET = HERE / "test_set.jsonl"
SEED = 42  # the split's seed: never change it, or held-out questions move into the dev set
DEV_SHARE = 0.5


def load_test_set(path=TEST_SET):
    """The test cases in test_set.jsonl, as a list of dictionaries, in file order."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def split(cases, seed=SEED, dev_share=DEV_SHARE):
    """(dev, held_out): a copy of cases shuffled with the seed, cut in two."""
    shuffled = list(cases)
    random.Random(seed).shuffle(shuffled)
    cut = round(len(shuffled) * dev_share)
    return shuffled[:cut], shuffled[cut:]


def is_relevant(chunk, case):
    """True if the chunk answers the case's question: it comes from the case's lesson, and its
    text contains the case's phrase."""
    return chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]


def first_relevant_rank(chunks, case):
    """The rank (1 for the first) of the first relevant chunk in chunks, or None."""
    for rank, chunk in enumerate(chunks, start=1):
        if is_relevant(chunk, case):
            return rank
    return None


def recall_at_k(ranks, k):
    """The share of the cases in ranks ({case id: rank or None}) found in the top k."""
    found = [rank for rank in ranks.values() if rank is not None and rank <= k]
    return len(found) / len(ranks)


def mean_reciprocal_rank(ranks):
    """The average of 1 / rank over the cases in ranks, counting None as 0."""
    total = 0
    for rank in ranks.values():
        if rank is not None:
            total += 1 / rank
    return total / len(ranks)


def standard_error(p, n):
    """The standard error of a share p measured on n cases."""
    return math.sqrt(p * (1 - p) / n)


def flips(before, after):
    """(fixed, broken): the sorted ids of two {case id: True or False} results of the same cases
    that went from False to True, and from True to False."""
    fixed = sorted(case_id for case_id in before if not before[case_id] and after[case_id])
    broken = sorted(case_id for case_id in before if before[case_id] and not after[case_id])
    return fixed, broken


def coin_chance(fixed, broken):
    """How often tossing a fair coin once per flipped case splits them at least this unevenly,
    either way: the chance that a change which does nothing gives `fixed` fixed and `broken`
    broken (or worse). 1.0 when nothing flipped. Below 0.05, luck alone rarely does it."""
    n = fixed + broken
    if n == 0:
        return 1.0
    most = max(fixed, broken)
    ways = sum(math.comb(n, i) for i in range(most, n + 1))
    return min(1.0, 2 * ways / 2 ** n)
