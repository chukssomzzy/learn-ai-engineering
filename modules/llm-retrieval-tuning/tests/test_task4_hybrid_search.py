"""Hybrid search"""


from _checks import (DEV_IDS, BM25, BM25_EXAMPLE, EXPERIMENTS, RRF, TASK4, baseline_index,
                     check_entry, check_experiments, chunk_list, close, dev_cases, ids,
                     lessons, ref_bm25_index, ref_bm25_scores, ref_bm25_search, ref_hybrid,
                     ref_section_chunks, run, solution)

from course.testing import expect, fail

DOCS = [{"id": "d#0", "lesson": "d", "text": "git stash saves your changes"},
        {"id": "d#1", "lesson": "d", "text": "git commit saves a snapshot of your changes in history"},
        {"id": "d#2", "lesson": "d", "text": "the stash is a hidden shelf"}]


def bm25_of(s, chunks):
    got = run(s, "bm25_index", chunks, task="Task 4", see=TASK4)
    if not isinstance(got, dict):
        fail(f"bm25_index() should give back a dictionary, but gave back {type(got).__name__}.",
             see=TASK4)
    missing = [key for key in ("counts", "lengths", "average", "df", "n") if key not in got]
    if missing:
        fail(f"bm25_index()'s dictionary has no {', '.join(repr(m) for m in missing)}. It needs "
             "\"counts\", \"lengths\", \"average\", \"df\" and \"n\".", see=TASK4)
    return got


def test_bm25_index():
    """bm25_index() counts each chunk's words, the lengths, and how many chunks have each word"""
    s = solution()
    got = bm25_of(s, DOCS)
    want = ref_bm25_index(DOCS)
    expect([dict(c) for c in got["counts"]] == [dict(c) for c in want["counts"]],
           f"bm25_index()'s counts for the three documents are {got['counts']!r:.150}: count the "
           "words of each chunk's search_text(), cut up with tokenize(): Counter(tokenize(...)).",
           see=BM25_EXAMPLE)
    expect(list(got["lengths"]) == [5, 10, 6] and close(got["average"], 7.0),
           f"bm25_index() gave the lengths {got['lengths']} and average {got['average']!r}: the "
           "three documents have 5, 10 and 6 words, 7 on average.", see=BM25_EXAMPLE)
    repeated = bm25_of(s, [{"id": "x#0", "lesson": "x", "text": "stash the stash"}])
    if list(repeated["lengths"]) != [3]:
        fail(f"bm25_index() gave {repeated['lengths']} as the length of \"stash the stash\": it's "
             "3 words long. A chunk's length counts every word, repeats too: the sum of its counts, "
             "sum(counts.values()), not len(counts), which is the number of different words.",
             see=BM25)
    if repeated["df"].get("stash") != 1:
        fail("bm25_index()'s \"df\" counts a word once for each time it appears. It's the number "
             "of chunks that have the word: update it with each chunk's set of words, "
             "df.update(count.keys()).", see=BM25)
    expect(got["df"].get("stash") == 2 and got["df"].get("changes") == 2 and got["n"] == 3,
           f"bm25_index() gave df['stash'] = {got['df'].get('stash')!r}, df['changes'] = "
           f"{got['df'].get('changes')!r} and n = {got['n']!r}. Two of the three documents have "
           "\"stash\", two have \"changes\", and there are 3 documents.", see=BM25_EXAMPLE)
    headed = [dict(DOCS[0], header="Undo › Reflog")]
    got = bm25_of(s, headed)
    expect(got["counts"][0].get("reflog") == 1,
           "bm25_index() didn't count the words of a chunk's header. Count the words of "
           "search_text(chunk), which puts the header in front of the text, so keyword search "
           "sees what the embedding model sees.", see=BM25)


def test_bm25_scores():
    """bm25_scores() gives each chunk its BM25 score, as the worked example does"""
    s = solution()
    bm25 = ref_bm25_index(DOCS)
    got = run(s, "bm25_scores", bm25, "stash my changes", task="Task 4", see=TASK4)
    want = ref_bm25_scores(bm25, "stash my changes")
    if not isinstance(got, list) or len(got) != 3:
        fail(f"bm25_scores(bm25, query) should give back a list with one score per chunk, in "
             f"chunk order, but gave {got!r:.120}.", see=BM25)
    if not all(close(g, w, 1e-6) for g, w in zip(got, want)):
        if any(isinstance(g, (int, float)) and g < 0 for g in got):
            fail(f"bm25_scores() gave {[round(g, 2) for g in got]}: a word in most chunks gets a "
                 "negative weight. Use IDF = math.log(1 + (n - df + 0.5) / (df + 0.5)): the 1 + "
                 "inside the log keeps it above 0.", see=BM25)
        flat = ref_bm25_scores(bm25, "stash my changes", b=0)
        if all(close(g, w, 1e-6) for g, w in zip(got, flat)):
            fail(f"bm25_scores() gave {[round(g, 2) for g in got]}: the same as with no length "
                 "normalisation. Divide by tf + k1 * (1 - b + b * length / average), with this "
                 "chunk's length.", see=BM25)
        fail(f"bm25_scores(bm25, \"stash my changes\") gave {[round(g, 2) for g in got]}, but the "
             f"worked example gives {[round(w, 2) for w in want]}. Go through its steps for d1.",
             see=BM25_EXAMPLE)
    twice = run(s, "bm25_scores", bm25, "stash stash changes", task="Task 4", see=TASK4)
    expect(all(close(g, w, 1e-6) for g, w in zip(twice, want)),
           f"bm25_scores(bm25, \"stash stash changes\") gave {[round(g, 2) for g in twice]}, not "
           "the same as for \"stash changes\". Count each query word once: loop over "
           "set(tokenize(query)).", see=BM25)
    other = run(s, "bm25_scores", bm25, "stash my changes", 1.2, 0.5, task="Task 4", see=TASK4)
    want = ref_bm25_scores(bm25, "stash my changes", 1.2, 0.5)
    expect(all(close(g, w, 1e-6) for g, w in zip(other, want)),
           f"bm25_scores(bm25, query, 1.2, 0.5) gave {[round(g, 2) for g in other]}, but it should "
           f"give {[round(w, 2) for w in want]}. Use the parameters k1 and b, not K1 and B.",
           see=BM25)


def test_bm25_search():
    """bm25_search() gives back the best-scoring chunks, and none that score 0"""
    s = solution()
    index = {"chunks": DOCS, "vectors": None, "bm25": ref_bm25_index(DOCS)}
    got = chunk_list(run(s, "bm25_search", index, "stash my changes", 5, task="Task 4", see=TASK4),
                     "bm25_search(index, question, k)", TASK4)
    expect(ids(got)[:1] == ["d#0"],
           f"bm25_search() put {ids(got)} first: best first, so sort by score from the highest "
           "(reverse=True).", see=BM25)
    try:  # only d3 scores more than 0: d1 and d2 tie, at 0
        s.bm25_search(index, "hidden", 5)
    except TypeError as err:
        if "between instances of 'dict' and 'dict'" in str(err):
            fail("bm25_search(index, \"hidden\", 5) crashed with TypeError: '<' not supported "
                 "between instances of 'dict' and 'dict'. Two chunks scored the same (0 here), so "
                 "sorting (score, chunk) pairs went on to compare the chunks, and Python can't put "
                 "two dictionaries in order. Sort the chunks' positions by their scores instead: "
                 "order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True), then "
                 "[index[\"chunks\"][i] for i in order if scores[i] > 0][:k].", see=TASK4)
    except Exception:  # noqa: BLE001 - run() below explains any other crash
        pass
    got = run(s, "bm25_search", index, "hidden", 5, task="Task 4", see=TASK4)
    expect(ids(got) == ["d#2"],
           f"bm25_search(index, \"hidden\", 5) gave {ids(got)}: only d3 has the word. Leave out "
           "chunks that score 0: they share no word with the question.", see=BM25)
    got = run(s, "bm25_search", index, "stash changes", 1, task="Task 4", see=TASK4)
    expect(ids(got) == ["d#0"],
           f"bm25_search(index, question, 1) gave {ids(got)}: use the parameter k.", see=TASK4)


def test_rrf():
    """rrf() adds up 1 / (k + rank) for each ranking, ranks counting from 1"""
    s = solution()
    got = run(s, "rrf", [["a", "b", "c"], ["c", "a", "d"]], task="Task 4", see=TASK4)
    if not isinstance(got, list):
        fail(f"rrf() should give back a list of ids, best first, but gave {type(got).__name__}. "
             "Sort the ids by their fused score: sorted(fused, key=..., reverse=True).", see=RRF)
    expect(sorted(got) == ["a", "b", "c", "d"],
           f"rrf() gave {got}: give back every id from every ranking, once each.", see=RRF)
    expect(got == ["a", "c", "b", "d"],
           f"rrf([['a', 'b', 'c'], ['c', 'a', 'd']]) gave {got}, but it should be ['a', 'c', 'b', "
           "'d']: a scores 1/61 + 1/62, c 1/63 + 1/61, b 1/62, d 1/63. Best first.", see=RRF)
    got = run(s, "rrf", [["x", "y"], ["y", "x"], ["y", "z"]], task="Task 4", see=TASK4)
    expect(got[:1] == ["y"], f"rrf() with three rankings gave {got}: add up over EVERY ranking.",
           see=RRF)
    rankings = [["a", "b"], ["c", "d", "e", "b"]]
    try:
        got = s.rrf(rankings, 0)
    except ZeroDivisionError:
        fail("rrf(rankings, k=0) divided by zero: your ranks start at 0. Ranks count from 1, "
             "`for rank, chunk_id in enumerate(ranking, start=1):`, so the first result adds "
             "1 / (k + 1).", see=RRF)
    expect(got[:1] == ["a"],
           f"rrf({rankings}, k=0) gave {got}: with k = 0, a scores 1/1 and b 1/2 + 1/4, so a "
           "comes first. Use the parameter k, not RRF_K.", see=RRF)
    got = run(s, "rrf", rankings, task="Task 4", see=TASK4)
    expect(got[:1] == ["b"],
           f"rrf({rankings}) gave {got}: with k = 60, b (1/62 + 1/64) beats a (1/61), because "
           "it's in both rankings.", see=RRF)


def test_hybrid_search():
    """hybrid_search() fuses the vector and BM25 rankings of the same question"""
    s = solution()
    index = dict(baseline_index())
    index["bm25"] = ref_bm25_index(index["chunks"])
    asked = []
    real = {name: getattr(s, name) for name in ("vector_search", "bm25_search")}

    def spying(name):
        def search_fn(index_, question, k):
            asked.append((name, k))
            return real[name](index_, question, k)
        return search_fn

    for name in real:
        setattr(s, name, spying(name))
    try:
        run(s, "hybrid_search", index, dev_cases()[0]["question"], 10, task="Task 4", see=TASK4)
    finally:
        for name, func in real.items():
            setattr(s, name, func)
    for name in real:
        depths = [k for searched, k in asked if searched == name]
        if not depths:
            fail(f"hybrid_search() never called {name}(). Fuse the rankings of both searches: "
                 "vector_search and bm25_search.", see=RRF)
        expect(depths == [s.DEPTH],
               f"hybrid_search(index, question, 10) asked {name}() for {depths} results. Search "
               "each with DEPTH results, then keep the first k after the fusion.", see=RRF)
    for case in dev_cases()[:4]:
        got = chunk_list(run(s, "hybrid_search", index, case["question"], 10, task="Task 4", see=TASK4),
                         "hybrid_search(index, question, 10)", TASK4)
        want = ref_hybrid(index, case["question"], 10)
        if ids(got) == ids(ref_bm25_search(index, case["question"], 10)):
            fail("hybrid_search() gave the same chunks as bm25_search alone: fuse both rankings, "
                 "rrf([vector ids, bm25 ids]).", see=RRF)
        expect(ids(got) == ids(want),
               f"hybrid_search(index, {case['question']!r}, 10) gave {ids(got)[:5]}..., but fusing "
               f"the top {50} of vector_search and of bm25_search gives {ids(want)[:5]}... Search "
               "each with DEPTH results, fuse their ids with rrf(), and give back the chunks of "
               "the first k ids.", see=RRF)


def test_experiments_are_recorded():
    """results.json records BM25 alone and hybrid search, with their verdicts"""
    solution()
    log = check_experiments(4, TASK4)
    base = log["dev"]["baseline"]["ranks"]
    count = sum(len(ref_section_chunks(lesson)) for lesson in lessons())
    for name in EXPERIMENTS[4]:
        check_entry(name, log["dev"][name], DEV_IDS, TASK4, before=base, chunks=count)
