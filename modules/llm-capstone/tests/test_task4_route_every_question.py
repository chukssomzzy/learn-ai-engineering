"""Route every question"""

from _checks import (
    BOOSTING, HISTORY, HISTORY_CHUNKS, HISTORY_ROUTED, TASK4, UNDO, UNDO_CHUNKS, ask, assistant,
    chats, function, ids, pipeline, predict_always, run, session,
)

from course.testing import fail

LOST = "How do I get back a commit I lost?"  # e06: the trained router sends it to git-commits


def test_route():
    """route() turns the router's pick into {"lesson", "confidence"}"""
    module = pipeline()
    got = run("route(question, predict)", function(module, "route"), UNDO,
              predict_always("git-undo", 0.81))
    if got != {"lesson": "git-undo", "confidence": 0.81}:
        fail(f"route({UNDO!r}, predict) gave {got!r}, but predict() said (\"git-undo\", 0.81): it "
             "should give back {\"lesson\": \"git-undo\", \"confidence\": 0.81}.", see=TASK4)


def test_retrieve_boosts_the_routed_lesson():
    """retrieve() ranks the routed lesson's chunks BOOST higher, keeps their real scores, and
    never filters"""
    module = pipeline()
    retrieve = function(module, "retrieve")
    with session() as (llm, client, idx, settings):
        plain = run(f"retrieve(..., {HISTORY!r})", retrieve, client, idx, settings, HISTORY)
        routed = run(f"retrieve(..., {HISTORY!r}, lesson=\"git-commits\")", retrieve, client, idx,
                     settings, HISTORY, lesson="git-commits")
        wrong = run(f"retrieve(..., {UNDO!r}, lesson=\"python-dicts\")", retrieve, client, idx,
                    settings, UNDO, lesson="python-dicts")
        vector = assistant().embed(client, settings["embed_model"], [HISTORY], None)[0]
        raw = {chunk["id"]: score for score, chunk in assistant().search(idx, vector, k=len(idx["chunks"]))}
    if ids(plain) != HISTORY_CHUNKS:
        fail(f"retrieve() with no lesson gave {ids(plain)}, but it should be {HISTORY_CHUNKS}, "
             "as in Task 1: with no lesson, nothing is boosted.", see=TASK4)
    if wrong and all(c.get("lesson") == "python-dicts" for c in wrong):
        fail("retrieve(..., lesson=\"python-dicts\") for a question about undoing a commit gave "
             "back only python-dicts chunks. Routing must be a boost, not a filter: a router "
             "that's wrong would hide every right chunk.", see=BOOSTING)
    if ids(wrong) != UNDO_CHUNKS:
        fail(f"retrieve(..., {UNDO!r}, lesson=\"python-dicts\") gave {ids(wrong)}, but the boost "
             f"(BOOST, {module.BOOST}) is too small to lift python-dicts chunks over the right "
             f"ones: it should still be {UNDO_CHUNKS}.", see=BOOSTING)
    if ids(routed) != HISTORY_ROUTED:
        fail(f"retrieve(..., lesson=\"git-commits\") gave {ids(routed)}, but it should be "
             f"{HISTORY_ROUTED}: git-commits#9 (0.740) ranks as 0.790, over git-branches#11 "
             "(0.744). Rank every chunk by its score plus BOOST when chunk[\"lesson\"] is the "
             "lesson, then keep the first k.", see=BOOSTING)
    for chunk in routed:
        if abs(chunk["score"] - raw[chunk["id"]]) > 1e-6:
            fail(f"retrieve(..., lesson=\"git-commits\") gave {chunk['id']} the score "
                 f"{chunk['score']:.4f}, but its real score is {raw[chunk['id']]:.4f}. The boost "
                 "only changes the order: keep each chunk's real \"score\", so the \"I don't "
                 "know\" check isn't fooled.", see=BOOSTING)


def test_answer_routes():
    """answer() with "route" asks the router, retrieves with its lesson, and records the route"""
    module = pipeline()
    with session() as bits:
        llm = bits[0]
        result = ask(module, bits, HISTORY, ("structured", "route"), predict_always("git-commits"))
        if result["route"] != {"lesson": "git-commits", "confidence": 0.9}:
            fail(f"With \"route\", answer()'s result[\"route\"] is {result['route']!r}: it should "
                 "be what route(question, predict) gives, {\"lesson\": \"git-commits\", "
                 "\"confidence\": 0.9}.", see=TASK4)
        if result["lesson"] != "git-commits":
            fail("With \"route\", result[\"lesson\"] should be the routed lesson.", see=TASK4)
        if ids(result["chunks"]) != HISTORY_ROUTED or result["citations"] != ["git-commits#9"]:
            fail(f"With \"route\" (git-commits), answer() retrieved {ids(result['chunks'])} and "
                 f"cites {result['citations']}. Pass the routed lesson to retrieve(): then "
                 "git-commits#9 is retrieved, and the answer cites it.", see=TASK4)
        llm.clear()
        strict = (bits[0], bits[1], bits[2], {**bits[3], "min_score": 0.80})
        ask(module, strict, UNDO, ("structured", "route"), predict_always("git-undo"))
        if chats(llm):
            fail(f"With min_score 0.80, answer() asked the model about {UNDO!r}, whose best chunk "
                 "really scores 0.796 (0.846 only with the boost). The \"I don't know\" check "
                 "reads each chunk's real score, never the boosted one.", see=BOOSTING)
        llm.clear()
        lost = (bits[0], bits[1], bits[2], {**bits[3], "min_score": 0.78})
        ask(module, lost, LOST, ("structured", "route"), predict_always("git-commits", 0.43))
        if not chats(llm):
            fail(f"With min_score 0.78 and the router's real mistake (git-commits), answer() said "
                 f"\"I don't know\" to {LOST!r}. Its best chunk, git-undo#17, really scores "
                 "0.795, but the boost puts git-commits#6 (0.757) first. After the boost the first "
                 "chunk isn't always the best: compare max(chunk[\"score\"] for chunk in chunks) "
                 "with min_score, not chunks[0][\"score\"].", see=BOOSTING)
        plain = ask(module, bits, HISTORY, ("structured",))
        if plain["route"] is not None:
            fail("Without \"route\", answer() should leave result[\"route\"] as None and never "
                 "call predict.", see=TASK4)
