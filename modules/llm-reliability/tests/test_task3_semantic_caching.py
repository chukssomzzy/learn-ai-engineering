"""Semantic caching"""

import math

from _checks import (
    EMBED, ONE_TEST, SEMANTIC, TASK3, TUNING, UNDO, WRONG, constant, cosines, expected_tuning,
    get_function, index, model, pairs, run_local, run_with, settings, solution,
)

from course.testing import fail


def test_lookup_and_add():
    """SemanticCache finds the closest kept question, and only above its threshold"""
    s = solution()
    cache = s.SemanticCache(0.9)
    run = run_local("SemanticCache(0.9).lookup(<a vector>) when it's empty", cache.lookup, [1.0, 0.0])
    if run.value is not None:
        fail(f"lookup() on an empty cache gave back {run.value!r}: give back None.", see=SEMANTIC)
    run_local("cache.add([3, 4], \"q1\", {...})", cache.add, [3.0, 4.0], "q1", {"answer": "A1"})
    entries = getattr(cache, "entries", None)
    if not entries or not isinstance(entries[-1], dict):
        fail("add() didn't keep anything in self.entries. Append "
             "{\"vector\": normalise(vector), \"question\": question, \"result\": result}.",
             see=TASK3)
    entry = entries[-1]
    vector = entry.get("vector")
    if not isinstance(vector, (list, tuple)) or len(vector) != 2 or \
            any(abs(a - b) > 1e-9 for a, b in zip(vector, (0.6, 0.8))):
        fail(f"add([3, 4], ...) kept the vector {vector!r}, but it should keep it normalised to "
             "length 1, [0.6, 0.8], so a dot product is the cosine: normalise(vector).",
             see=SEMANTIC)
    if entry.get("question") != "q1" or entry.get("result") != {"answer": "A1"}:
        fail("add() should keep the question and the result as they are: "
             "{\"vector\": ..., \"question\": question, \"result\": result}.", see=TASK3)
    run_local("cache.add([0, 1], \"q2\", {...})", cache.add, [0.0, 1.0], "q2", {"answer": "A2"})
    cache.hits = cache.misses = 0
    found = run_local("lookup([0.3, 0.4])", cache.lookup, [0.3, 0.4]).value
    if found is None:
        fail("lookup([0.3, 0.4]) missed, but it points exactly the same way as q1's [0.6, 0.8]: "
             "their cosine is 1.0. Normalise the query too, then take the dot product with each "
             "kept vector.", see=SEMANTIC)
    if isinstance(found, tuple) and len(found) == 2 and isinstance(found[0], dict):
        fail("lookup() gave back (entry, score): give back (score, entry), the score first.",
             see=TASK3)
    if not (isinstance(found, tuple) and len(found) == 2):
        fail(f"lookup() of a vector pointing exactly like q1's gave back {found!r}, but it should "
             "give back (score, entry), the score first.", see=TASK3)
    score, entry = found
    if not isinstance(score, (int, float)) or abs(score - 1.0) > 1e-6:
        fail(f"lookup([0.3, 0.4]) scored {score!r} against q1's [0.6, 0.8], but it points the same "
             "way, so the cosine is 1.0. Normalise the query too, then take the dot product.",
             see=SEMANTIC)
    if entry.get("question") != "q1":
        fail("lookup() gave back the wrong entry: give back the closest one.", see=SEMANTIC)
    found = run_local("lookup([0.1, 1.0])", cache.lookup, [0.1, 1.0]).value
    if not found or found[1].get("question") != "q2":
        fail("lookup([0.1, 1.0]) should find q2 (cosine 0.995), the closest of the two, not the "
             "first one kept: compare every entry and keep the best.", see=SEMANTIC)
    found = run_local("lookup([1.0, 0.0])", cache.lookup, [1.0, 0.0]).value
    if found is not None:
        fail(f"lookup([1, 0]) gave back a hit with score {found[0]!r}, but the closest kept "
             "question scores only 0.60 against it, under the threshold 0.9. A score under "
             "self.threshold is a miss: give back None.", see=SEMANTIC)
    if (cache.hits, cache.misses) != (2, 1):
        fail(f"After two hits and a miss, hits is {cache.hits} and misses {cache.misses}: count "
             "each lookup once.", see=TASK3)
    edge = s.SemanticCache(1.0)
    run_local("SemanticCache(1.0).add([1, 0], \"q3\", {...})", edge.add, [1.0, 0.0], "q3",
              {"answer": "A3"})
    if run_local("SemanticCache(1.0).lookup([2, 0])", edge.lookup, [2.0, 0.0]).value is None:
        fail("SemanticCache(1.0).lookup([2, 0]) missed, but [2, 0] points exactly like the kept "
             "[1, 0]: it scores 1.0, equal to the threshold. A score equal to the threshold is a "
             "hit: miss only when the best score is under it (best_score < self.threshold).",
             see=SEMANTIC)


def test_pair_scores():
    """pair_scores() embeds the pairs through the assistant, in one request"""
    s = solution()
    func = get_function(s, "pair_scores")
    sample = pairs()[:6]
    with model() as (llm, client):
        run = run_with(llm, "pair_scores(client, settings, <6 pairs>)", func, client,
                       settings(llm), sample)
        want = cosines(client, [p["a"] for p in sample], [p["b"] for p in sample])
    if not run.embeddings:
        fail("pair_scores() didn't ask the model API for embeddings. Use the assistant's "
             "embed(client, settings[\"embed_model\"], texts, settings[\"embed_dimensions\"]): the "
             "same path, and the same model, as the questions the cache will see.", see=TUNING)
    if len(run.embeddings) > 1:
        fail(f"pair_scores() sent {len(run.embeddings)} embedding requests for 6 pairs: put all "
             "12 questions in one list, and call embed() once.", see=TUNING)
    sent = run.embeddings[0]["body"]
    if sent.get("model") != EMBED:
        fail(f"pair_scores() asked for the embedding model {sent.get('model')!r}: use "
             "settings[\"embed_model\"].", see=TUNING)
    got = run.value
    if not isinstance(got, list) or len(got) != len(sample):
        fail(f"pair_scores() of 6 pairs gave back {str(got)[:120]!r}: one score per pair, in "
             "order, as a list.", see=TUNING)
    for g, w, p in zip(got, want, sample):
        if not isinstance(g, (int, float)) or abs(g - w) > 0.01:
            fail(f"pair_scores() scored \"{p['a']}\" against \"{p['b']}\" {g!r}, but their cosine "
                 f"is {w:.2f}. Normalise both vectors (normalise()), and take the dot product of "
                 "each pair's a and b.", see=TUNING)


def test_threshold_table():
    """threshold_table() gives each threshold's hit rate and wrong hits"""
    s = solution()
    func = get_function(s, "threshold_table")
    scores = [0.95, 0.91, 0.85, 0.93, 0.80]
    labels = [True, True, True, False, False]
    got = run_local("threshold_table(scores, labels, (0.82, 0.90, 0.94))", func, scores, labels,
                    (0.82, 0.90, 0.94)).value
    want = [{"threshold": 0.82, "hit_rate": 1.0, "wrong_hits": 1},
            {"threshold": 0.90, "hit_rate": 2 / 3, "wrong_hits": 1},
            {"threshold": 0.94, "hit_rate": 1 / 3, "wrong_hits": 0}]
    if not isinstance(got, list) or len(got) != 3 or not all(isinstance(r, dict) for r in got):
        fail(f"threshold_table() gave back {str(got)[:150]!r}: one dictionary per threshold, "
             "{\"threshold\", \"hit_rate\", \"wrong_hits\"}, in a list.", see=TUNING)
    for g, w in zip(got, want):
        t = w["threshold"]
        if g.get("threshold") != t:
            fail(f"A row of threshold_table() has threshold {g.get('threshold')!r}: give each row "
                 "its threshold, in the order they came.", see=TUNING)
        rate = g.get("hit_rate")
        if isinstance(rate, (int, float)) and rate > 1:
            fail(f"At {t}, hit_rate is {rate!r}: give a fraction from 0 to 1, not a percentage.",
                 see=TUNING)
        if not isinstance(rate, (int, float)) or abs(rate - w["hit_rate"]) > 1e-9:
            fail(f"At {t}, threshold_table() gave hit_rate {rate!r}, but {w['hit_rate']:.3f} of the "
                 "same-meaning pairs score at least that (a score equal to the threshold is a hit). "
                 "Divide by the number of same-meaning pairs, not all pairs.", see=TUNING)
        if g.get("wrong_hits") != w["wrong_hits"]:
            fail(f"At {t}, threshold_table() gave wrong_hits {g.get('wrong_hits')!r}, but "
                 f"{w['wrong_hits']} different-meaning pair(s) score at least that: count them.",
                 see=TUNING)
    got = run_local("threshold_table([0.9, 0.9], [True, False], (0.9,))", func, [0.9, 0.9],
                    [True, False], (0.9,)).value
    row = got[0] if isinstance(got, list) and got and isinstance(got[0], dict) else {}
    if row.get("hit_rate") != 1.0 or row.get("wrong_hits") != 1:
        fail(f"threshold_table([0.9, 0.9], [True, False], (0.9,)) gave {str(got)[:150]!r}, but "
             "both pairs score exactly 0.9, and a score equal to the threshold is a hit: hit_rate "
             "1.0 and wrong_hits 1. Count s >= t, not s > t.", see=TUNING)


def test_pick_threshold():
    """pick_threshold() takes the lowest threshold with no wrong hits"""
    s = solution()
    func = get_function(s, "pick_threshold")
    rows = [{"threshold": t, "hit_rate": h, "wrong_hits": w}
            for t, h, w in ((0.80, 1.0, 3), (0.85, 0.8, 1), (0.90, 0.6, 0), (0.95, 0.2, 0))]
    got = run_local("pick_threshold(rows)", func, rows).value
    if got == 0.95:
        fail("pick_threshold() took 0.95, but 0.90 has no wrong hits either and a higher hit "
             "rate: take the LOWEST threshold with none.", see=TUNING)
    if got != 0.90:
        fail(f"pick_threshold() gave back {got!r}: of the rows with wrong_hits 0, give back the "
             "lowest threshold (here 0.90).", see=TUNING)
    none = run_local("pick_threshold(<every row has wrong hits>)", func, rows[:2]).value
    if none is not None:
        fail(f"pick_threshold() gave back {none!r} when every row has wrong hits: give back None.",
             see=TUNING)


def test_threshold_is_tuned_on_the_pairs():
    """THRESHOLD is the one tune picks, and tune reports the held-out wrong hit"""
    s = solution()
    with model() as (llm, client):
        pick, held = expected_tuning(client)
        run = run_with(llm, "tune(client, settings)", s.tune, client, settings(llm))
    threshold = constant(s, "THRESHOLD", "Task 3", TASK3)
    if not isinstance(threshold, (int, float)) or not math.isclose(threshold, pick, abs_tol=1e-9):
        fail(f"THRESHOLD is {threshold!r}, but on the dev pairs the lowest threshold with no wrong "
             f"hits is {pick:.2f}. Run `uv run python work/llm-reliability/reliable.py tune` and "
             "use the pick it prints.", see=TASK3)
    picked, row = run.value if isinstance(run.value, tuple) else (None, None)
    if picked != pick or not row or row.get("wrong_hits") != held["wrong_hits"]:
        fail(f"tune() should pick {pick:.2f} on the dev pairs, then find {held['wrong_hits']} "
             f"wrong hit(s) on the held-out pairs at it; it gave back {run.value!r}.", see=TUNING)
    if held["wrong_hits"] and "wrong hit:" not in run.printed:
        fail("tune() didn't print the held-out wrong hit.", see=WRONG)


def test_ask_uses_the_semantic_cache():
    """with the semantic cache, a question that means the same reuses the answer"""
    s = solution()
    idx = index()
    semantic = s.SemanticCache(0.94)  # the pick on the course's pairs
    with model() as (llm, client):
        first = run_with(llm, f"ask(..., \"{ONE_TEST}\", semantic=...)", s.ask, client, idx,
                         settings(llm), ONE_TEST, semantic=semantic)
        again = "How can I run a single pytest file?"
        second = run_with(llm, f"ask(..., \"{again}\", semantic=...)", s.ask, client, idx,
                          settings(llm), again, semantic=semantic)
        other = run_with(llm, f"ask(..., \"{UNDO}\", semantic=...)", s.ask, client, idx,
                         settings(llm), UNDO, semantic=semantic)
    if len(first.chats) != 1:
        fail(f"The first question made {len(first.chats)} model call(s) with an empty semantic "
             "cache: it should make 1, so lookup() should give back None when nothing is kept.",
             see=SEMANTIC)
    if second.chats or second.value.get("cache") != "semantic":
        fail(f"\"{again}\" means the same as \"{ONE_TEST}\" (cosine about 0.95), but it still "
             "called the model. Does add() keep the first answer, and does lookup() give back "
             "(score, entry) for a score at least the threshold?", see=SEMANTIC)
    if len(other.chats) != 1:
        fail(f"\"{UNDO}\" got the cached answer to another question: lookup() should miss when "
             "the best score is under the threshold.", see=SEMANTIC)
