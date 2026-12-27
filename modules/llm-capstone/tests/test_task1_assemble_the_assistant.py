"""Assemble the assistant"""

from _checks import (
    ENV, FEATURES, KEYERROR, PIZZA, TASK1, UNDO, UNDO_CHUNKS, ask, assistant, chats, function, ids,
    pipeline, run, session,
)

from course.testing import expect_env_not_tracked, expect_no_keys_committed, fail


def test_no_env_or_key_committed():
    """no .env file and no API key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV)


def test_retrieve():
    """retrieve() gives back the k closest chunks, best first, each with its score"""
    module = pipeline()
    retrieve = function(module, "retrieve")
    with session() as (llm, client, idx, settings):
        got = run(f"retrieve(client, index, settings, {UNDO!r})", retrieve, client, idx, settings, UNDO)
        two = run(f"retrieve(client, index, settings, {UNDO!r}, k=2)", retrieve, client, idx,
                  settings, UNDO, k=2)
    if not isinstance(got, list) or not all(isinstance(c, dict) for c in got):
        fail(f"retrieve() gave back {type(got).__name__}, but it should give back a list of "
             "chunks (dictionaries), best first.", see=TASK1)
    if len(got) != module.K:
        fail(f"retrieve() gave back {len(got)} chunks, but with no k given it should give back "
             f"K = {module.K}: use the parameter k, whose default is K.", see=TASK1)
    if not isinstance(two, list) or len(two) != 2:
        fail("retrieve(..., k=2) didn't give back 2 chunks. Use the parameter k, not the "
             "constant K.", see=TASK1)
    if any("score" not in c for c in got):
        fail("retrieve()'s chunks have no \"score\". assistant.search() gives (score, chunk) "
             "pairs: give back each chunk with its score added, {**chunk, \"score\": score}.",
             see=TASK1)
    if ids(got) != UNDO_CHUNKS:
        fail(f"retrieve() for {UNDO!r} gave back {ids(got)}, but the closest chunks are "
             f"{UNDO_CHUNKS}, in that order. Embed the question with assistant.embed() (the "
             "settings' embed_model and embed_dimensions), then rank every chunk with "
             "assistant.search(), best first.", see=TASK1)
    scores = [c["score"] for c in got]
    if scores != sorted(scores, reverse=True) or not 0.79 < scores[0] < 0.80:
        fail(f"retrieve()'s scores are {scores}: they should be each chunk's real similarity "
             "from assistant.search(), best first (about 0.796 for the first).", see=TASK1)


def test_answer_asks_once_and_cites():
    """answer() with no features: one model call, with the canary's system prompt, and citations"""
    module = pipeline()
    with session() as bits:
        llm = bits[0]
        result = ask(module, bits, UNDO)
        sent = chats(llm)
    if len(sent) != 1:
        fail(f"answer() for {UNDO!r} sent {len(sent)} requests to the model. With no features, "
             "it asks exactly once.", see=TASK1)
    body = sent[0]
    if body.get("tools") or body.get("response_format"):
        fail("With no features, answer() should send a plain request: no tools and no "
             "response_format. Those are the structured and tools features (Tasks 2 and 5).",
             see=FEATURES)
    system = body["messages"][0].get("content") if body.get("messages") else None
    if system != module.SYSTEM:
        fail("The system prompt answer() sent isn't SYSTEM, the one with the canary in it. "
             "Build the messages with messages_for(question, chunks) (given), not "
             "assistant.build_messages().", see=TASK1)
    if ids(result["chunks"]) != UNDO_CHUNKS:
        fail(f"answer()'s result[\"chunks\"] is {ids(result['chunks'])}: it should be the chunks "
             f"retrieve() gave, {UNDO_CHUNKS}.", see=TASK1)
    if result["citations"] != ["git-undo#8", "git-undo#9"]:
        fail(f"answer()'s citations are {result['citations']}, but the reply cites git-undo#8 "
             "and git-undo#9. Find them with assistant.cite(text, chunks).", see=TASK1)
    if not result["answer"].startswith("Run `git reset --soft HEAD~1`"):
        fail(f"answer()'s result[\"answer\"] is {result['answer'][:120]!r}: it should be the "
             "text of the model's reply, reply[\"choices\"][0][\"message\"][\"content\"].",
             see=TASK1)
    if result["model"] != "course-model" or not isinstance(result["usage"], dict):
        fail("answer()'s result should keep the reply's \"model\" and \"usage\": "
             "result[\"model\"] = reply.get(\"model\") and the same for \"usage\".", see=TASK1)


def test_answer_cites_only_retrieved_chunks():
    """a citation of a chunk that wasn't retrieved is dropped"""
    module = pipeline()
    with session() as bits:
        result = ask(module, bits, KEYERROR)
    if "python-errors#5" in result["citations"]:
        fail("The reply cites python-errors#5, which retrieve() didn't give back, and your "
             "citations kept it. Only the chunks the model was really given count: "
             "assistant.cite(text, chunks) drops the others.", see=TASK1)
    if result["citations"] != ["python-errors#6"]:
        fail(f"answer() for {KEYERROR!r} cites {result['citations']}, but the reply cites "
             "python-errors#6 (and python-errors#5, which wasn't retrieved).", see=TASK1)


def test_off_topic_asks_nothing():
    """an off-topic question gets "I don't know" with no model call, by the settings' min_score"""
    module = pipeline()
    with session() as bits:
        llm = bits[0]
        result = ask(module, bits, PIZZA)
        sent = chats(llm)
        if sent or result["answer"] != assistant().NO_ANSWER:
            fail(f"answer() for {PIZZA!r} (its best chunk scores about 0.55) sent {len(sent)} "
                 f"request(s) and answered {result['answer'][:80]!r}. When the best chunk scores "
                 "under settings[\"min_score\"], return the blank result, whose answer is "
                 "assistant.NO_ANSWER, without asking the model.", see=TASK1)
        llm.clear()
        strict = (bits[0], bits[1], bits[2], {**bits[3], "min_score": 0.95})
        result = ask(module, strict, UNDO)
        if chats(llm):
            fail(f"With settings[\"min_score\"] at 0.95, answer() still asked the model about "
                 f"{UNDO!r}, whose best chunk scores 0.796. Compare with the settings' "
                 "min_score, not a number of your own (each embedding model needs its own).",
                 see=TASK1)
