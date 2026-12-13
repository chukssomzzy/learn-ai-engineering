"""Cite sources"""

import re

from _checks import (
    CITING, KEYERROR, KEYERROR_ANSWER, KEYERROR_CHUNKS, REBASE, REBASE_ANSWER, TASK3, UNDO,
    UNDO_ANSWER, UNDO_CHUNKS, context_ids, expect_answer_dict, fresh_index, get_function,
    get_value, picked, reference, run_local, run_with_model, solution,
)

from course.testing import fail


def test_system_prompt_asks_for_citations():
    """SYSTEM asks the model to cite chunk ids in square brackets, like [git-undo#3]"""
    system = get_value(solution(), "SYSTEM")
    if not isinstance(system, str) or not re.search(r"\[[a-z0-9-]+#\d+\]", system):
        fail("SYSTEM should ask the model to cite its sources, and show it how, with an example "
             "id in square brackets: \"After each sentence, cite the ids of the chunks it came "
             f"from in square brackets, like [git-undo#3].\" It says: {str(system)[:200]!r}.",
             see=CITING)


CASES = [
    # (text, chunks, sources, what it tests)
    (UNDO_ANSWER, UNDO_CHUNKS, ["git-undo#8", "git-undo#9"],
     "git-undo#8 is cited twice, and [git-undo#8, git-undo#9] holds two ids in one pair of brackets"),
    (KEYERROR_ANSWER, KEYERROR_CHUNKS, ["python-errors#6"],
     "python-errors#5 is cited, but it wasn't one of the chunks sent: drop it"),
    ("Use `git revert` [git-undo#9]. Or `git reset --soft HEAD~1` [git-undo#8].", UNDO_CHUNKS,
     ["git-undo#9", "git-undo#8"], "the sources come in the order the answer first cites them"),
    ("I don't know.", UNDO_CHUNKS, [], "an answer with no citations has no sources"),
]


def test_cite_keeps_only_retrieved_chunks():
    """cite() gives back the ids the answer cites, each once, in order, and only of chunks it was given"""
    module = solution()
    cite = get_function(module, "cite")
    for text, pairs, want, why in CASES:
        chunks = picked(pairs)
        ids = [chunk["id"] for chunk in chunks]
        run = run_local(f"cite({text!r}, <the chunks {', '.join(ids)}>)", cite, text, chunks)
        got = run.value
        if not isinstance(got, list):
            fail(f"{run.what} gave back {str(got)[:150]!r}, but it should give back a list of chunk "
                 "ids, like [\"git-undo#8\"].", see=CITING)
        if any(isinstance(item, dict) for item in got):
            fail(f"{run.what} gave back chunk dictionaries. Give back their ids only: "
                 "[\"git-undo#8\", ...].", see=CITING)
        if got == want:
            continue
        invented = [item for item in got if item not in ids]
        if invented:
            fail(f"{run.what} gave back {got}, but {invented[0]!r} isn't one of the chunks the "
                 "model was given. Models sometimes cite ids they made up: keep only the ids of "
                 "the chunks you sent.", see=CITING)
        if len(got) != len(set(got)):
            fail(f"{run.what} gave back {got}: list each source once, however often the answer "
                 "cites it.", see=CITING)
        if sorted(got) == sorted(want):
            fail(f"{run.what} gave back {got}, but it should be {want}: {why}. Keep the order "
                 "the answer cites them in.", see=CITING)
        fail(f"{run.what} gave back {got}, but it should be {want}: {why}. Find every id with "
             "re.findall(r\"[a-z0-9-]+#\\d+\", text), not only the ones alone in brackets.",
             see=CITING)


def test_ask_retrieves_answers_and_cites():
    """ask() retrieves the chunks, sends them to the model, and gives back its answer with the sources it cited"""
    module = solution()
    ask = get_function(module, "ask")
    index = fresh_index()
    cases = [(UNDO, UNDO_ANSWER), (KEYERROR, KEYERROR_ANSWER), (REBASE, REBASE_ANSWER)]
    for question, answer in cases:
        # min_score=None: optional Task 5's threshold never gets in the way here.
        run = run_with_model(f"ask(client, model, index, {question!r}, min_score=None)", ask, index,
                             question, min_score=None)
        got = expect_answer_dict(run, TASK3)
        if len(run.requests) != 1:
            fail(f"{run.what} sent {len(run.requests)} request(s) to the model, but it should "
                 "send one.", see=TASK3)
        sent = context_ids(run.bodies[0])
        want = reference(question, 4)
        if sent != want:
            fail(f"{run.what} sent the model the chunks {sent or 'none'}, but it should send the "
                 f"{len(want)} that retrieve(index, question, k) finds: {want}. Use retrieve, "
                 "then answer(client, model, question, chunks).", see=TASK3)
        if got["answer"] != answer:
            fail(f"{run.what} gave back the answer {str(got['answer'])[:200]!r}, but the model "
                 f"answered {answer!r}.", see=TASK3)
        cited = [i for i in dict.fromkeys(re.findall(r"[a-z0-9-]+#\d+", answer)) if i in want]
        invented = [i for i in got["sources"] if i not in sent]
        if invented:
            fail(f"{run.what} gave back the sources {got['sources']}, but {invented[0]} was never "
                 "sent to the model. Use cite(text, chunks), with the chunks you sent.", see=TASK3)
        if got["sources"] != cited:
            fail(f"{run.what} gave back the sources {got['sources']}, but it should be {cited}: "
                 "\"sources\": cite(text, chunks).", see=TASK3)
    run = run_with_model(f"ask(client, model, index, {UNDO!r}, k=2, min_score=None)", ask, index,
                         UNDO, k=2, min_score=None)
    expect_answer_dict(run, TASK3)
    sent = context_ids(run.bodies[0]) if run.requests else []
    if len(sent) != 2:
        fail(f"{run.what} sent {len(sent)} chunks to the model, but it should send 2: pass k on, "
             "retrieve(index, question, k).", see=TASK3)
