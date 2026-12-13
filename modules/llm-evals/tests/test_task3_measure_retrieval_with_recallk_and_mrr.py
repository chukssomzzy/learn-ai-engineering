"""Measure retrieval with recall@k and MRR"""

from _checks import (MRR, PREFIX_CHECK, RECALL, RETRIEVAL, TASK3, VERSIONS, answerable, close,
                     read_test_set, ref_ranks, ref_split, run, solution)

from course.testing import expect, fail


def chunk(chunk_id, text):
    lesson = chunk_id.split("#")[0]
    return {"id": chunk_id, "lesson": lesson, "title": "T", "track": "Git essentials", "text": text}


CASE = {"id": "q28", "question": "How do I undo a commit I already pushed?", "lesson": "git-undo",
        "phrase": "adds a new commit that reverses it", "must_say": "git revert"}
HIT = "`git revert <hash>` (adds a new commit that reverses it)"
RESULTS = [chunk("git-undo#9", "Rule of thumb: never rewrite history."),
           chunk("git-undo#8", HIT),
           chunk("git-undo#11", "Also " + HIT)]


def test_first_relevant_rank():
    """first_relevant_rank() counts from 1, and gives None when nothing is relevant"""
    s = solution()
    got = run(s, "first_relevant_rank", RESULTS, CASE, task="Task 3", see=TASK3)
    if got == 1:
        fail("first_relevant_rank() gave 1 when the relevant chunk is SECOND in the list. Ranks "
             "count from 1: `for rank, chunk in enumerate(chunks, start=1):`. (Without start=1, "
             "enumerate counts from 0.)", see=RETRIEVAL)
    expect(got == 2,
           f"first_relevant_rank() gave {got!r} for a list whose first relevant chunk is the "
           "second one (and the third is relevant too). It should give 2: return as soon as you "
           "find one, with is_relevant().", see=RETRIEVAL)
    got = run(s, "first_relevant_rank", RESULTS[:1], CASE, task="Task 3", see=TASK3)
    expect(got is None,
           f"first_relevant_rank() gave {got!r} when no chunk in the list is relevant. It should "
           "give None (after the loop, `return None`): 0 would read as a rank.", see=RETRIEVAL)


def test_recall_at_k():
    """recall_at_k() is the share of cases found in the top k"""
    s = solution()
    ranks = {"a": 1, "b": 3, "c": None, "d": 6}
    try:
        got = s.recall_at_k(ranks, 3)
    except TypeError as err:
        fail(f"recall_at_k({ranks}, 3) crashed with TypeError: {err}. A rank can be None (not "
             "found at all): check `rank is not None` before you compare it with k.", see=RECALL)
    except NotImplementedError:
        fail("recall_at_k() isn't written yet. Task 3 asks you to write it.", see=TASK3)
    if close(got, 0.25):
        fail(f"recall_at_k({ranks}, 3) gave 0.25, but rank 3 IS in the top 3: use `rank <= k`, "
             "not `rank < k`.", see=RECALL)
    if close(got, 2 / 3):
        fail(f"recall_at_k({ranks}, 3) gave 0.67: you divided by the cases that were found "
             "somewhere. Divide by ALL the cases, len(ranks): a case never found counts as a miss.",
             see=RECALL)
    expect(close(got, 0.5),
           f"recall_at_k({ranks}, 3) gave {got!r}, but it should be 0.5: 2 of the 4 cases (a and "
           "b) have their relevant chunk in the top 3.", see=RECALL)
    for k, want in ((1, 0.25), (6, 0.75)):
        got = run(s, "recall_at_k", ranks, k, task="Task 3", see=TASK3)
        expect(close(got, want),
               f"recall_at_k({ranks}, {k}) gave {got!r}, but it should be {want}. Use the "
               "parameter k, not a number.", see=RECALL)


def test_mean_reciprocal_rank():
    """mean_reciprocal_rank() averages 1 / rank, with None counting as 0"""
    s = solution()
    ranks = {"a": 1, "b": 2, "c": None, "d": 4}
    try:
        got = s.mean_reciprocal_rank(ranks)
    except TypeError as err:
        fail(f"mean_reciprocal_rank({ranks}) crashed with TypeError: {err}. A rank can be None: "
             "it counts as 0, so leave it out when you add up (but still count it when you divide).",
             see=MRR)
    except NotImplementedError:
        fail("mean_reciprocal_rank() isn't written yet. Task 3 asks you to write it.", see=TASK3)
    if close(got, 1.75 / 3):
        fail(f"mean_reciprocal_rank({ranks}) gave 0.58: you divided by the 3 cases that were "
             "found. Divide by all 4: a case never found adds 0 but still counts.", see=MRR)
    if close(got, 7 / 3) or close(got, 7 / 4):
        fail(f"mean_reciprocal_rank({ranks}) gave the average RANK. MRR averages 1 / rank: "
             "1/1, 1/2, 0 and 1/4.", see=MRR)
    expect(close(got, 0.4375),
           f"mean_reciprocal_rank({ranks}) gave {got!r}, but it should be 0.4375: "
           "(1/1 + 1/2 + 0 + 1/4) / 4.", see=MRR)


def test_retrieval_ranks_on_the_dev_set():
    """retrieval_ranks() searches each dev question and finds its relevant chunk's rank"""
    s = solution()
    dev, _ = ref_split(read_test_set())
    cases = answerable(dev)
    got = run(s, "retrieval_ranks", cases, task="Task 3", see=TASK3)
    want = ref_ranks(cases)
    expect(isinstance(got, dict),
           f"retrieval_ranks() should give back a dictionary, {{case id: rank}}, but gave back "
           f"{type(got).__name__}.", see=RETRIEVAL)
    expect(set(got) == set(want),
           f"retrieval_ranks() gave ranks for {sorted(got)}, but it should give one for each "
           f"case it's given, by its id: {sorted(want)}.", see=RETRIEVAL)
    wrong = [case_id for case_id in want if got[case_id] != want[case_id]]
    if wrong:
        case_id = wrong[0]
        fail(f"retrieval_ranks() gave {case_id} the rank {got[case_id]!r}, but searching for its "
             f"question with bot.search(question, k) finds its relevant chunk at "
             f"{want[case_id]!r}. Search with k (10 by default), then use first_relevant_rank().",
             see=RETRIEVAL)


def test_retrieval_ranks_uses_k_and_prefix():
    """retrieval_ranks() uses its k and prefix parameters"""
    s = solution()
    dev, _ = ref_split(read_test_set())
    cases = answerable(dev)
    got = run(s, "retrieval_ranks", cases, k=3, task="Task 3", see=TASK3)
    deep = [case_id for case_id, rank in got.items() if rank is not None and rank > 3]
    expect(not deep,
           f"retrieval_ranks(cases, k=3) found {deep[0] if deep else ''} at a rank below 3. "
           "Search with the parameter k: bot.search(question, k).", see=RETRIEVAL)
    got = run(s, "retrieval_ranks", cases, prefix=PREFIX_CHECK, task="Task 3", see=TASK3)
    want = ref_ranks(cases, prefix=PREFIX_CHECK)
    expect(got == want,
           "retrieval_ranks(cases, prefix=...) gave the same ranks as without the prefix, or "
           "others than searching for prefix + question. Search for `prefix + case[\"question\"]`.",
           see=VERSIONS)
