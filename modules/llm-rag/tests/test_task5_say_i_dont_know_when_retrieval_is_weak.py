"""Say "I don't know" when retrieval is weak"""

OPTIONAL = True

from _checks import (  # noqa: E402
    EXAMPLES, PASTA, PASTA_ANSWER, TASK5, UNDO, UNDO_ANSWER, WEAK, expect_answer_dict,
    fresh_index, get_function, get_value, given, index, run_with_model, solution,
)

from course.testing import fail  # noqa: E402


def top_scores():
    """Each example's best score, from the given search()."""
    return [(question, on_topic, given().search(index(), question, 1)[0][0])
            for question, on_topic in EXAMPLES]


def test_min_score_is_tuned():
    """MIN_SCORE lets every answerable example through, and stops every off-topic one"""
    min_score = get_value(solution(), "MIN_SCORE")
    if isinstance(min_score, bool) or not isinstance(min_score, (int, float)):
        fail(f"MIN_SCORE should be a number, like 0.5, but it's {min_score!r}.", see=TASK5)
    scores = top_scores()
    table = "; ".join(f"{score:.2f} {'yes' if on else 'no'} {q!r}" for q, on, score in scores)
    stopped = [q for q, on, score in scores if on and score < min_score]
    passed = [q for q, on, score in scores if not on and score >= min_score]
    if stopped:
        fail(f"With MIN_SCORE = {min_score}, the bot would refuse {stopped[0]!r}, which the lessons "
             f"do answer. The examples' top scores (score, answerable, question): {table}. Pick a "
             "number between the highest 'no' and the lowest 'yes'.", see=WEAK)
    if passed:
        fail(f"With MIN_SCORE = {min_score}, the bot would still ask the model {passed[0]!r}, "
             f"which the lessons don't answer. The examples' top scores (score, answerable, "
             f"question): {table}. Pick a number between the highest 'no' and the lowest 'yes'.",
             see=WEAK)


def test_weak_retrieval_never_calls_the_model():
    """when even the best chunk scores under min_score, ask() answers NO_ANSWER without calling the model"""
    module = solution()
    get_value(module, "MIN_SCORE")
    ask = get_function(module, "ask")
    run = run_with_model(f"ask(client, model, index, {PASTA!r})", ask, fresh_index(), PASTA)
    got = expect_answer_dict(run, TASK5)
    if run.requests:
        fail(f"{run.what} asked the model, but the best chunk for that question scores about "
             "0.62, under MIN_SCORE. Check the top score first, and when it's too low, give back "
             "{\"answer\": NO_ANSWER, \"sources\": []} without calling the model.", see=WEAK)
    if got != {"answer": module.NO_ANSWER, "sources": []}:
        fail(f"{run.what} gave back {got}, but it should be "
             f"{{'answer': NO_ANSWER, 'sources': []}}, with NO_ANSWER from the top of the file.",
             see=WEAK)
    run = run_with_model(f"ask(client, model, index, {PASTA!r}, min_score=0.3)", ask,
                         fresh_index(), PASTA, min_score=0.3)
    got = expect_answer_dict(run, TASK5)
    if len(run.requests) != 1 or got["answer"] != PASTA_ANSWER:
        fail(f"{run.what} didn't ask the model, but with min_score=0.3 the best chunk is good "
             "enough. Use the parameter min_score in ask(), not MIN_SCORE.", see=TASK5)


def test_strong_retrieval_still_asks():
    """when the best chunk is good enough, ask() asks the model as before"""
    module = solution()
    get_value(module, "MIN_SCORE")
    ask = get_function(module, "ask")
    run = run_with_model(f"ask(client, model, index, {UNDO!r})", ask, fresh_index(), UNDO)
    got = expect_answer_dict(run, TASK5)
    if len(run.requests) != 1 or got["answer"] != UNDO_ANSWER:
        fail(f"{run.what} gave back {got}, without asking the model, but its best chunk scores "
             "about 0.80. Only a top score under min_score means no call.", see=WEAK)
    run = run_with_model(f"ask(client, model, index, {UNDO!r}, min_score=0.99)", ask,
                         fresh_index(), UNDO, min_score=0.99)
    expect_answer_dict(run, TASK5)
    if run.requests:
        fail(f"{run.what} asked the model, but with min_score=0.99 no chunk is good enough. Use "
             "the parameter min_score in ask(), not MIN_SCORE.", see=TASK5)
    # The best chunk scores about 0.80, the last of the 4 about 0.77: only the best one counts.
    run = run_with_model(f"ask(client, model, index, {UNDO!r}, min_score=0.78)", ask,
                         fresh_index(), UNDO, min_score=0.78)
    got = expect_answer_dict(run, TASK5)
    if len(run.requests) != 1 or got["answer"] != UNDO_ANSWER:
        fail(f"{run.what} gave back {got}, without asking the model. Its best chunk scores about "
             "0.80, over min_score; only its lower chunks score under it. Compare the best "
             "chunk's score, chunks[0][\"score\"], with min_score, not the last chunk's or the "
             "lowest.", see=TASK5)
