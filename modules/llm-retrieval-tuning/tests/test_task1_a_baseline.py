"""A baseline"""

from _checks import (DEV_IDS, ENV, SEARCH, TASK1, baseline_index, check_entry, chunk_list, close,
                     dev_cases, get_function, ids, read_results, ref_rank, ref_vector, run,
                     solution)

from course.testing import expect, expect_env_not_tracked, fail

QUESTION = "How do I make my own exception type?"


def test_no_env_file_is_tracked():
    """Git doesn't track a .env file"""
    expect_env_not_tracked(see=ENV)


def test_vector_search():
    """vector_search() gives back the k closest chunks, without their scores"""
    s = solution()
    index = baseline_index()
    got = chunk_list(run(s, "vector_search", index, QUESTION, 3, task="Task 1", see=TASK1),
                     "vector_search(index, question, 3)", TASK1)
    want = ids(ref_vector(index, QUESTION, 3))
    expect(len(got) == 3,
           f"vector_search(index, question, 3) gave back {len(got)} chunks. Use the parameter k: "
           "search(index, question, k).", see=TASK1)
    expect(ids(got) == want,
           f"vector_search(index, question, 3) gave back {ids(got)}, but search() puts {want} "
           "first, best first. Keep search()'s order.", see=SEARCH)
    got = run(s, "vector_search", index, QUESTION, 7, task="Task 1", see=TASK1)
    expect(isinstance(got, list) and len(got) == 7,
           "vector_search(index, question, 7) should give back 7 chunks. Use the parameter k, not "
           "a number.", see=TASK1)


CASES = [{"id": "a", "question": "Qa", "lesson": "git-undo", "phrase": "the answer", "must_say": "x"},
         {"id": "b", "question": "Qb", "lesson": "git-undo", "phrase": "the answer", "must_say": "x"},
         {"id": "c", "question": "Qc", "lesson": "git-undo", "phrase": "the answer", "must_say": "x"}]


def chunk(n, text):
    return {"id": f"git-undo#{n}", "lesson": "git-undo", "title": "T", "track": "Git", "text": text}


HIT = chunk(1, "Here is the answer.")
MISS = chunk(2, "Something else.")
CANNED = {"Qa": [HIT, MISS, MISS], "Qb": [MISS, MISS, HIT], "Qc": [MISS, MISS, MISS]}


def test_measure_uses_search_fn():
    """measure() searches with search_fn and k, and gives back the metrics and the ranks"""
    s = solution()
    asked = []

    def canned_search(index, question, k):
        asked.append(k)
        return CANNED[question][:k]

    index = {"chunks": [], "vectors": None, "model": "a model that isn't there"}
    try:
        got = get_function(s, "measure")(index, CASES, canned_search, 3)
    except NotImplementedError:
        got = run(s, "measure", index, CASES, canned_search, 3, task="Task 1", see=TASK1)
    except Exception:  # noqa: BLE001 - explained below, or by run()
        if asked:  # it crashed in its own code: run() explains the crash
            run(s, "measure", index, CASES, canned_search, 3, task="Task 1", see=TASK1)
        got = None
    if not asked:
        fail("measure(index, cases, search_fn, k) never called search_fn. Search with the "
             "function it's given: `search_fn(index, case[\"question\"], k)`, not "
             "vector_search() itself (Task 4 and 5 pass other searches).", see=TASK1)
    expect(set(asked) == {3},
           f"measure(..., k=3) called search_fn with k = {sorted(set(asked))}. Pass the parameter "
           "k on: search_fn(index, case[\"question\"], k).", see=TASK1)
    expect(isinstance(got, dict),
           f"measure() should give back a dictionary, but gave back {type(got).__name__}.", see=TASK1)
    missing = [key for key in ("recall@1", "recall@3", "recall@5", "mrr", "ranks") if key not in got]
    expect(not missing,
           f"measure()'s dictionary has no {', '.join(repr(m) for m in missing)}. It needs exactly "
           "these keys: \"recall@1\", \"recall@3\", \"recall@5\", \"mrr\" and \"ranks\".", see=TASK1)
    expect(got["ranks"] == {"a": 1, "b": 3, "c": None},
           f"measure()'s \"ranks\" are {got['ranks']!r}, but they should be {{'a': 1, 'b': 3, 'c': "
           "None}: the rank of each case's first relevant chunk (first_relevant_rank()), by its "
           "id.", see=TASK1)
    if close(got["recall@1"], 1 / 3) and close(got["recall@3"], 1 / 3):
        fail("measure()'s recall@3 is the same as its recall@1: pass 3 to recall_at_k for "
             "\"recall@3\", and 5 for \"recall@5\".", see=TASK1)
    for key, want in (("recall@1", 1 / 3), ("recall@3", 2 / 3), ("recall@5", 2 / 3),
                      ("mrr", (1 + 1 / 3) / 3)):
        expect(close(got[key], want),
               f"measure()'s {key!r} is {got[key]!r}, but these ranks give {want:.4f}. Use the "
               "given recall_at_k(ranks, k) and mean_reciprocal_rank(ranks).", see=TASK1)


def test_measure_the_baseline():
    """measure() finds the baseline's ranks on the dev set"""
    s = solution()
    index = baseline_index()
    cases = dev_cases()
    got = run(s, "measure", index, cases, task="Task 1", see=TASK1)
    want = {case["id"]: ref_rank(ref_vector(index, case["question"], 10), case) for case in cases}
    expect(isinstance(got, dict) and got.get("ranks") == want,
           f"measure(index, dev) gave the ranks {got.get('ranks') if isinstance(got, dict) else got!r:.200}, "
           f"but searching each dev question with vector_search, 10 results, gives {want}. "
           "By default, search with vector_search and SEARCH_K (the default parameters).",
           see=TASK1)


def test_baseline_is_recorded():
    """results.json records the baseline, measured on the dev set"""
    solution()
    log = read_results("Task 1", TASK1)
    entry = log["dev"].get("baseline")
    if entry is None:
        fail("results.json has no \"baseline\" result. Run "
             "`uv run python work/llm-retrieval-tuning/tune.py` again, and commit results.json.",
             see=TASK1)
    check_entry("baseline", entry, DEV_IDS, TASK1, chunks=256)
    index = baseline_index()
    want = {case["id"]: ref_rank(ref_vector(index, case["question"], 10), case) for case in dev_cases()}
    moved = [case_id for case_id in want if entry["ranks"].get(case_id) != want[case_id]]
    expect(len(moved) <= 2,
           f"results.json's baseline ranks differ from what the baseline search gives here for "
           f"{', '.join(moved)}. Run `uv run python work/llm-retrieval-tuning/tune.py` again with "
           "your finished Task 1, and commit the new results.json.", see=TASK1)
