"""Rerank"""

from _checks import (DEV_IDS, EXPERIMENTS, HELD_OUT, HELD_OUT_AGAIN, HELD_OUT_IDS, HEADERS, PIPELINES,
                     RERANK, TASK5, baseline_index, check_entry, check_experiments, chunk_list,
                     dev_cases, ids, lessons, read_results, ref_rerank, ref_section_chunks,
                     ref_vector, run, solution)

from course.testing import expect, fail


def test_rerank_search_reads_candidates_from_the_first_stage():
    """rerank_search() takes CANDIDATES chunks from first_stage, and gives back k"""
    s = solution()
    index = baseline_index()
    question = dev_cases()[1]["question"]
    asked = []

    def first_stage(index_, question_, k):
        asked.append(k)
        return ref_vector(index, question_, k)

    got = chunk_list(run(s, "rerank_search", index, question, 5, first_stage, task="Task 5",
                         see=TASK5), "rerank_search(index, question, 5)", TASK5)
    if not asked:
        fail("rerank_search(index, question, k, first_stage) never called first_stage. Take the "
             "candidates from the function it's given: first_stage(index, question, CANDIDATES).",
             see=RERANK)
    if asked == [5]:
        fail("rerank_search(index, question, 5) asked the first stage for only 5 chunks, so the "
             "reranker can only reorder those. Ask for CANDIDATES (20), rerank them, then keep "
             "the best k.", see=RERANK)
    expect(asked == [20],
           f"rerank_search() asked the first stage for {asked} chunks: ask once, for CANDIDATES.",
           see=RERANK)
    expect(len(got) == 5,
           f"rerank_search(index, question, 5) gave back {len(got)} chunks: keep the best k.",
           see=RERANK)


def test_rerank_search_orders_by_the_reranker():
    """rerank_search() orders the candidates by the reranker's scores, best first"""
    s = solution()
    index = baseline_index()
    for case in dev_cases()[:3]:
        candidates = ref_vector(index, case["question"], 20)
        want = ids(ref_rerank(case["question"], candidates))
        got = ids(chunk_list(run(s, "rerank_search", index, case["question"], 10, task="Task 5",
                                 see=TASK5), "rerank_search(index, question, 10)", TASK5))
        if got == ids(candidates[:10]):
            fail("rerank_search() gave back the first stage's chunks in their first-stage order. "
                 "Score each (question, search_text(chunk)) pair with "
                 "load_reranker().predict(...), and sort the candidates by those scores.",
                 see=RERANK)
        if got == list(reversed(want))[:10] or got == want[::-1][:10]:
            fail("rerank_search() put the reranker's WORST candidates first. A higher score is a "
                 "better answer: sort with reverse=True.", see=RERANK)
        expect(got == want[:10],
               f"rerank_search(index, {case['question']!r}, 10) gave {got[:4]}..., but reranking "
               f"the first stage's 20 candidates gives {want[:4]}... Score (question, "
               "search_text(chunk)) for each candidate, and sort by the scores, best first.",
               see=RERANK)


# Two candidates: by its text alone, the plain one answers better; with its header, the other one
# does (the reranker scores them about -0.3 and -10.6 by text, and -0.3 and 7.8 by search text).
QUESTION = "How do I make my own exception type?"
HEADED = [{"id": "e#0", "lesson": "e", "title": "Errors", "track": "Test",
           "text": "Python has many exception types: ValueError, TypeError and KeyError are the "
                   "common ones."},
          {"id": "e#1", "lesson": "e", "title": "Errors", "track": "Test",
           "header": "Errors › Making your own exception type",
           "text": "It takes two lines. Then raise it like any other."}]


def test_rerank_search_reads_the_headers():
    """rerank_search() scores each candidate's search_text(), header included"""
    s = solution()

    def two_candidates(index, question, k):
        return [dict(chunk) for chunk in HEADED]

    index = {"chunks": HEADED, "vectors": None}
    got = ids(chunk_list(run(s, "rerank_search", index, QUESTION, 2, two_candidates, task="Task 5",
                             see=TASK5), "rerank_search(index, question, 2)", TASK5))
    want = ids(ref_rerank(QUESTION, HEADED))
    if got == want[::-1]:
        fail("rerank_search() scored each candidate's chunk[\"text\"] alone, so the reranker never "
             "saw the headers. Score (question, search_text(chunk)): search_text() puts the header "
             "in front of the text, and the header often says what a chunk is about.", see=HEADERS)
    expect(got == want,
           f"rerank_search() ordered two candidates, one with a header, as {got}, but the reranker "
           f"on (question, search_text(chunk)) gives {want}.", see=RERANK)


def test_final_pipeline_is_chosen():
    """final_choice() picks one of your experiments, with a reason"""
    s = solution()
    got = run(s, "final_choice", task="Task 5", see=TASK5)
    if not isinstance(got, tuple) or len(got) != 2:
        fail(f"final_choice() gave back {got!r:.80}, but it should give back a pair: the name of "
             "the experiment you pick and one line on why, like `return \"hybrid\", \"...\"`.",
             see=TASK5)
    name, why = got
    if name not in PIPELINES:
        fail(f"final_choice() picked {name!r}, which isn't one of the experiments in the report: "
             f"{', '.join(PIPELINES)}. Write its name exactly as the report does.", see=TASK5)
    if not isinstance(why, str) or not why.strip():
        fail(f"final_choice() picked {name!r} but gave no reason. Say in one line why: what the "
             "dev set showed, and how far you trust it.", see=TASK5)
    expect("\n" not in why.strip(),
           "final_choice()'s reason runs over several lines: keep it to one.", see=TASK5)
    log = read_results("Task 5", TASK5)
    expect(name in log["dev"],
           f"final_choice() picked {name!r}, but results.json has no {name!r} result: pick one of "
           "the experiments you ran, and run tune.py if you haven't since.", see=TASK5)


def test_experiment_is_recorded():
    """results.json records the reranked pipeline, with its verdict"""
    solution()
    log = check_experiments(5, TASK5)
    base = log["dev"]["baseline"]["ranks"]
    count = sum(len(ref_section_chunks(lesson)) for lesson in lessons())
    for name in EXPERIMENTS[5]:
        check_entry(name, log["dev"][name], DEV_IDS, TASK5, before=base, chunks=count)


def test_held_out_is_scored_once():
    """results.json records the held-out set, scored once with the baseline and the final pipeline"""
    solution()
    log = read_results("Task 5", TASK5)
    held = log.get("held_out")
    if held is None:
        fail("results.json has no held-out results yet. When Tasks 1 to 5 are done, score the "
             "held-out set, once: `uv run python work/llm-retrieval-tuning/tune.py --held-out`. "
             "Then commit results.json.", see=HELD_OUT)
    if not isinstance(held, dict) or "baseline" not in held or "final" not in held:
        fail("results.json's held-out results should have a \"baseline\" and a \"final\" result, "
             "as `tune.py --held-out` writes them. Don't edit results.json by hand.", see=HELD_OUT)
    check_entry("held-out baseline", held["baseline"], HELD_OUT_IDS, HELD_OUT, again=HELD_OUT_AGAIN)
    check_entry("held-out final", held["final"], HELD_OUT_IDS, HELD_OUT,
                before=held["baseline"]["ranks"], again=HELD_OUT_AGAIN)
    dev = set(log["dev"].get("baseline", {}).get("ranks", {}))
    expect(not dev & set(held["final"]["ranks"]),
           "results.json's held-out results contain dev questions: the held-out set is the other "
           "half of the split. Don't edit results.json by hand.", see=HELD_OUT)
