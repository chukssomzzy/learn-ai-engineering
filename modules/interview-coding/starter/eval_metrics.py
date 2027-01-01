"""Task 8 (optional): eval metrics, from scratch.

llm-evals and llm-agents gave you recall@k, MRR and pass^k already wired into a harness. Here
they're the whole exercise: given a ranked list (with whatever duplicates and ties a real
retriever or a real set of task runs actually produces), get the numbers right.

Check your work with: uv run course check interview-coding
"""

import math


def recall_at_k(relevant: set, retrieved: list, k: int) -> float:
    """The share of `relevant` found anywhere in the first k of `retrieved`. A duplicate id in
    `retrieved` counts once, not once per appearance. 1.0 when `relevant` is empty (nothing to
    find, so nothing was missed); 0.0 when k is 0."""
    raise NotImplementedError


def reciprocal_rank(relevant: set, retrieved: list) -> float:
    """1 / (the rank of the first relevant id in `retrieved`, counting the first position as 1),
    or 0.0 if none of `retrieved` is relevant. A duplicate's FIRST appearance is the one that
    counts."""
    raise NotImplementedError


def mrr(cases: list[tuple[set, list]]) -> float:
    """The mean of reciprocal_rank(relevant, retrieved) over every (relevant, retrieved) pair in
    `cases`."""
    raise NotImplementedError


def ndcg_at_k(relevance: dict, retrieved: list, k: int) -> float:
    """Normalised discounted cumulative gain at k. `relevance` maps an id to its graded
    relevance (0 or missing: not relevant at all); `retrieved` is the ranked list to score.

    DCG@k = sum over the first k of retrieved, position i counting from 1, of
    relevance.get(id, 0) / log2(i + 1). A duplicate id is scored again at its later position
    (a retriever that repeats itself doesn't get a free pass). IDCG@k is the best possible
    DCG@k: every id in `relevance` with a positive score, each counted ONCE, sorted by relevance
    descending (ties -- equal relevance -- keep the id with the lower sort position first, so
    the ideal ranking is always the same list). nDCG@k is DCG@k / IDCG@k, or 0.0 if IDCG@k is 0
    (nothing in `relevance` has a positive score)."""
    raise NotImplementedError


def pass_hat_k(records: list[dict], k: int) -> float:
    """pass^k (the unbiased estimator llm-agents uses), averaged over the distinct task ids in
    `records`: for a task run n times with c passes, the chance that k runs chosen at random
    (without replacement) from those n would ALL have passed is math.comb(c, k) /
    math.comb(n, k). Each record is {"id": ..., "passed": bool}; every task must have at least k
    runs, or there's no such chance to compute (raise ValueError, naming the task id)."""
    raise NotImplementedError
