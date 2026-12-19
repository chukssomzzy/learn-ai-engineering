"""Try a second embedding model"""

OPTIONAL = True

from _checks import (DEV_IDS, MODELS, TASK7, check_entry, dev_cases, given, lessons, read_results,
                     ref_rank, ref_rerank, ref_section_chunks, run, solution)

from course.testing import expect, fail


def test_second_model_result():
    """second_model_result() measures the reranked pipeline with the chunks embedded by MiniLM"""
    s = solution()
    undo = next(lesson for lesson in lessons() if lesson["slug"] == "git-undo")
    chunks = ref_section_chunks(undo, header=True)
    cases = [case for case in dev_cases() if case["lesson"] == "git-undo"]
    built = []
    real_build = s.build_index

    def spy(chunks_, model=given("index").MODEL):
        built.append(model)
        return real_build(chunks_, model=model)

    reranked = []
    real_rerank = s.rerank_search

    def rerank_spy(index_, question, k, *args, **kwargs):
        reranked.append(index_.get("model"))
        return real_rerank(index_, question, k, *args, **kwargs)

    s.build_index, s.rerank_search = spy, rerank_spy
    try:
        got = run(s, "second_model_result", chunks, cases, task="Task 7", see=TASK7)
    finally:
        s.build_index, s.rerank_search = real_build, real_rerank
    if not built:
        fail("second_model_result() never built an index. Embed the chunks with the second "
             "model: build_index(chunks, model=SECOND_MODEL).", see=MODELS)
    expect(built == [s.SECOND_MODEL],
           f"second_model_result() built its index with {built}: embed the chunks with "
           "SECOND_MODEL, build_index(chunks, model=SECOND_MODEL).", see=MODELS)
    expect(reranked and set(reranked) == {s.SECOND_MODEL},
           "second_model_result() didn't search with rerank_search on the second model's index. "
           "Measure the reranked pipeline: measure(index, cases, rerank_search).", see=TASK7)
    index = real_build(chunks, model=s.SECOND_MODEL)
    want = {}
    for case in cases:
        candidates = [chunk for _, chunk in given("index").search(index, case["question"], 20)]
        want[case["id"]] = ref_rank(ref_rerank(case["question"], candidates)[:10], case)
    expect(isinstance(got, dict) and got.get("ranks") == want,
           f"second_model_result() gave the ranks {got.get('ranks') if isinstance(got, dict) else got!r:.120}, "
           f"but the reranked pipeline on MiniLM's index gives {want}. Measure it with "
           "measure(index, cases, rerank_search).", see=TASK7)


def test_second_model_is_recorded():
    """results.json records the second model, compared with rerank"""
    solution()
    log = read_results("Task 7", TASK7)
    if "second model" not in log["dev"] or "rerank" not in log["dev"]:
        fail("results.json has no \"second model\" result yet. Run "
             "`uv run python work/llm-retrieval-tuning/tune.py`, and commit results.json.", see=TASK7)
    check_entry("second model", log["dev"]["second model"], DEV_IDS, TASK7,
                before=log["dev"]["rerank"]["ranks"])
