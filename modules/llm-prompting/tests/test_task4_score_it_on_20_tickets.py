"""Score it on 20 tickets"""

from _checks import (
    LABELS, TASK4, check_accuracy, check_misses, check_score_shape, eval_items, expected_answers,
    expected_score, fail, get, model, run, solution,
)


def scored(llm, s, template, items):
    llm.clear()
    result = check_score_shape(run(llm, get(s, "score"), template, items))
    sent = len(llm.model_requests)
    if sent == 0:
        fail("score() didn't send anything to the model. For each item, call "
             'get_label(render(template, item["ticket"])).', see=TASK4)
    if sent != len(items):
        fail(f"score() was given {len(items)} items, so it should ask the model {len(items)} "
             f"times, once per ticket, but it asked {sent} times. Call get_label() once for each "
             "item, and keep its answer in a variable.", see=TASK4)
    answers = expected_answers(llm, s, template, items)
    return result, expected_score(answers, items)


def test_score_gives_accuracy_and_misses():
    """score(template, items) gives back (accuracy, misses)"""
    with model() as llm:
        s = solution()
        items = eval_items()[:4]
        (accuracy, misses), (want, want_misses) = scored(llm, s, get(s, "TEMPLATE"), items)
    check_accuracy(accuracy, want, items)


def test_accuracy_on_the_eval_set():
    """the accuracy on the 20 tickets is worked out right"""
    with model() as llm:
        s = solution()
        items = eval_items()
        (accuracy, misses), (want, want_misses) = scored(llm, s, get(s, "TEMPLATE"), items)
    check_accuracy(accuracy, want, items)


def test_misses_on_the_eval_set():
    """misses lists every wrong ticket, with the expected label and what came back"""
    with model() as llm:
        s = solution()
        items = eval_items()
        (accuracy, misses), (want, want_misses) = scored(llm, s, get(s, "TEMPLATE"), items)
    check_misses(misses, want_misses)


def test_score_uses_the_items_it_is_given():
    """score() judges the items it's given, with the template it's given"""
    items = []
    for i, item in enumerate(eval_items()[:6]):
        # The same tickets with some labels changed, so a score worked out in advance can't pass.
        label = LABELS[(LABELS.index(item["label"]) + 1) % 4] if i % 2 else item["label"]
        items.append({"ticket": item["ticket"], "label": label})
    plain = "Labels: {labels}. Answer with the label only.\n<ticket>\n{ticket}\n</ticket>"
    with model() as llm:
        s = solution()
        (accuracy, misses), (want, want_misses) = scored(llm, s, plain, items)
    check_accuracy(accuracy, want, items)
    check_misses(misses, want_misses)
