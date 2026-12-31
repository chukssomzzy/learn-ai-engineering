"""Eval metrics"""

from _checks import TASK8, expect_raises, solution

from course.testing import call, expect, get_function

OPTIONAL = True


def _funcs():
    s = solution("eval_metrics.py")
    return (get_function(s, "recall_at_k"), get_function(s, "reciprocal_rank"),
            get_function(s, "mrr"), get_function(s, "ndcg_at_k"), get_function(s, "pass_hat_k"))


def test_recall_at_k_counts_a_duplicate_id_once():
    """recall_at_k() counts a duplicate retrieved id once, not once per appearance"""
    recall_at_k, *_ = _funcs()
    got = call(recall_at_k, {1, 2, 3}, [1, 1, 1, 2], 4)
    expect(got == 2 / 3, f"recall_at_k({{1, 2, 3}}, [1, 1, 1, 2], 4) gave {got!r}, but only ids "
           "1 and 2 were ever found (1 three times over doesn't count three times): 2/3.",
           see=TASK8)


def test_recall_at_k_is_1_when_nothing_is_relevant():
    """recall_at_k() is 1.0 when `relevant` is empty: nothing to find, so nothing was missed"""
    recall_at_k, *_ = _funcs()
    got = call(recall_at_k, set(), [1, 2, 3], 2)
    expect(got == 1.0, f"recall_at_k(set(), [1, 2, 3], 2) gave {got!r}, but with nothing "
           "relevant, nothing was missed: it should be 1.0.", see=TASK8)


def test_recall_at_k_is_0_when_k_is_0():
    """recall_at_k() is 0.0 when k is 0 and there IS something relevant to find"""
    recall_at_k, *_ = _funcs()
    got = call(recall_at_k, {1}, [1, 2, 3], 0)
    expect(got == 0.0, f"recall_at_k({{1}}, [1, 2, 3], 0) gave {got!r}, but looking at zero "
           "retrieved items can't find anything relevant: 0.0.", see=TASK8)


def test_reciprocal_rank_uses_the_first_relevant_occurrence():
    """reciprocal_rank() is 1/rank of the FIRST relevant id, counting the first position as 1"""
    _, reciprocal_rank, *_ = _funcs()
    got = call(reciprocal_rank, {2, 5}, [1, 2, 3, 5])
    expect(got == 0.5, f"reciprocal_rank({{2, 5}}, [1, 2, 3, 5]) gave {got!r}, but the first "
           "relevant id (2) is at position 2, so it should be 1/2 = 0.5.", see=TASK8)


def test_reciprocal_rank_is_0_when_nothing_relevant_is_retrieved():
    """reciprocal_rank() is 0.0 when none of `retrieved` is relevant"""
    _, reciprocal_rank, *_ = _funcs()
    got = call(reciprocal_rank, {9}, [1, 2, 3])
    expect(got == 0.0, f"reciprocal_rank({{9}}, [1, 2, 3]) gave {got!r}, but none of these are "
           "relevant: it should be 0.0.", see=TASK8)


def test_mrr_averages_reciprocal_rank_over_every_case():
    """mrr() is the mean of reciprocal_rank() over every (relevant, retrieved) case"""
    recall_at_k, reciprocal_rank, mrr_fn, ndcg_at_k, pass_hat_k = _funcs()
    cases = [({3}, [1, 2, 3]), ({1}, [1, 2, 3])]
    got = call(mrr_fn, cases)
    want = (1 / 3 + 1.0) / 2
    expect(abs(got - want) < 1e-9, f"mrr({cases!r}) gave {got!r}, but the mean of 1/3 and 1 is "
           f"{want!r}.", see=TASK8)


def test_ndcg_at_k_is_1_for_the_ideal_ranking():
    """ndcg_at_k() is 1.0 when `retrieved` is already the best possible order"""
    recall_at_k, reciprocal_rank, mrr_fn, ndcg_at_k, pass_hat_k = _funcs()
    relevance = {"a": 3, "b": 2, "c": 1}
    got = call(ndcg_at_k, relevance, ["a", "b", "c"], 3)
    expect(abs(got - 1.0) < 1e-9, f"ndcg_at_k({relevance!r}, ['a', 'b', 'c'], 3) gave {got!r}, "
           "but that's already the ideal order (best score first): it should be 1.0.", see=TASK8)


def test_ndcg_at_k_scores_a_worse_order_below_1():
    """ndcg_at_k() scores a worse-than-ideal order strictly below 1.0"""
    recall_at_k, reciprocal_rank, mrr_fn, ndcg_at_k, pass_hat_k = _funcs()
    relevance = {"a": 3, "b": 2, "c": 1}
    got = call(ndcg_at_k, relevance, ["c", "b", "a"], 3)
    expect(0.0 < got < 1.0, f"ndcg_at_k({relevance!r}, ['c', 'b', 'a'], 3) gave {got!r}, but "
           "that's the worst order: strictly below 1.0 (and above 0, since every id is still "
           "found, just out of order).", see=TASK8)


def test_ndcg_at_k_is_0_when_nothing_in_relevance_is_positive():
    """ndcg_at_k() is 0.0 when every id in `relevance` has a zero (or missing) score"""
    recall_at_k, reciprocal_rank, mrr_fn, ndcg_at_k, pass_hat_k = _funcs()
    got = call(ndcg_at_k, {"a": 0}, ["a", "b"], 2)
    expect(got == 0.0, f"ndcg_at_k({{'a': 0}}, ['a', 'b'], 2) gave {got!r}, but nothing in "
           "`relevance` has a positive score, so IDCG is 0: the result should be 0.0, not a "
           "division error.", see=TASK8)


def test_ndcg_at_k_scores_a_repeated_id_again_at_its_later_position():
    """ndcg_at_k() scores a duplicate id again at its later position: no free pass for repeats"""
    recall_at_k, reciprocal_rank, mrr_fn, ndcg_at_k, pass_hat_k = _funcs()
    relevance = {"a": 1}
    once = call(ndcg_at_k, relevance, ["a", "b"], 2)
    twice = call(ndcg_at_k, relevance, ["a", "a"], 2)
    expect(twice > once, f"ndcg_at_k({relevance!r}, ['a', 'a'], 2) gave {twice!r}, which should "
           f"be MORE than ndcg_at_k({relevance!r}, ['a', 'b'], 2)'s {once!r}: scoring 'a' again "
           "at position 2 adds to DCG, a real retriever that repeats itself doesn't get a free "
           "pass.", see=TASK8)


def test_pass_hat_k_is_the_unbiased_estimator():
    """pass_hat_k() is math.comb(c, k) / math.comb(n, k), averaged over each task id"""
    recall_at_k, reciprocal_rank, mrr_fn, ndcg_at_k, pass_hat_k = _funcs()
    records = [{"id": "t1", "passed": p} for p in [True, False, True, True]]
    got = call(pass_hat_k, records, 2)
    # 4 runs, 3 passes, k=2: C(3,2)/C(4,2) = 3/6 = 0.5
    expect(abs(got - 0.5) < 1e-9, f"pass_hat_k(..., 2) on 4 runs with 3 passes gave {got!r}, but "
           "math.comb(3, 2) / math.comb(4, 2) is 0.5.", see=TASK8)


def test_pass_hat_k_averages_over_distinct_task_ids():
    """pass_hat_k() averages its per-task estimate over every distinct task id"""
    recall_at_k, reciprocal_rank, mrr_fn, ndcg_at_k, pass_hat_k = _funcs()
    records = ([{"id": "t1", "passed": True}] * 2 + [{"id": "t2", "passed": False}] * 2)
    got = call(pass_hat_k, records, 2)
    # t1: C(2,2)/C(2,2) = 1.0; t2: C(0,2)/C(2,2) = 0.0; mean = 0.5
    expect(abs(got - 0.5) < 1e-9, f"pass_hat_k(...) over two tasks (one all passes, one all "
           f"failures) gave {got!r}, but the mean of 1.0 and 0.0 is 0.5.", see=TASK8)


def test_pass_hat_k_raises_when_a_task_has_too_few_runs():
    """pass_hat_k() raises ValueError, naming the task, when a task has fewer than k runs"""
    recall_at_k, reciprocal_rank, mrr_fn, ndcg_at_k, pass_hat_k = _funcs()
    records = [{"id": "only-one-run", "passed": True}]
    exc = expect_raises(pass_hat_k, (records, 2), ValueError,
                        "a task with only 1 run, fewer than k=2", TASK8)
    expect("only-one-run" in str(exc), f"pass_hat_k() raised ValueError({exc}), but it should "
           "name the task id that didn't have enough runs.", see=TASK8)
