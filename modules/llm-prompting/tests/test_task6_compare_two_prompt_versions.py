"""Compare two prompt versions"""

from _checks import (
    COMPARING, TASK6, _short, check_accuracy, check_basics, eval_items, expected_answers,
    expected_score, fail, get, has_examples, model, run, solution, ticket,
)

OPTIONAL = True


def zero_shot_template(s):
    template = get(s, "ZERO_SHOT_TEMPLATE", TASK6)
    if not isinstance(template, str) or not template.strip():
        fail("ZERO_SHOT_TEMPLATE is still empty. Write your Task 1 prompt in it, with {labels} and "
             "{ticket} in place of the labels and the ticket.", see=TASK6)
    return template


def test_zero_shot_template():
    """ZERO_SHOT_TEMPLATE is the Task 1 prompt, as a template"""
    with model() as llm:
        s = solution()
        template = zero_shot_template(s)
        missing = [v for v in ("{labels}", "{ticket}") if v not in template]
        if missing:
            fail(f"ZERO_SHOT_TEMPLATE should have {', '.join(missing)} in it.", see=TASK6)
        prompt = run(llm, get(s, "render"), template, ticket(1))
        check_basics(prompt, ticket(1), "render(ZERO_SHOT_TEMPLATE, ...)", TASK6)
        if "{examples}" in template or has_examples(prompt):
            fail("ZERO_SHOT_TEMPLATE should have no examples: it's the zero-shot version, to "
                 "compare with TEMPLATE, which has them.", see=TASK6)


def compared(llm, s, a, b, items):
    llm.clear()
    result = run(llm, get(s, "compare"), a, b, items)
    if not isinstance(result, dict):
        fail(f"compare() should give back a dictionary with the keys \"a\", \"b\", \"fixed\" and "
             f"\"broken\", but gave back {_short(result)}.", see=COMPARING)
    if set(result) != {"a", "b", "fixed", "broken"}:
        fail(f"compare()'s dictionary should have exactly the keys \"a\", \"b\", \"fixed\" and "
             f"\"broken\", but has {sorted(result)}.", see=COMPARING)
    if len(llm.model_requests) != 2 * len(items):
        fail(f"compare() should label each of the {len(items)} tickets once with each template: "
             f"{2 * len(items)} requests. It sent {len(llm.model_requests)}. Call score() once "
             "for each template.", see=COMPARING)
    want_a = expected_score(expected_answers(llm, s, a, items, "compare()"), items)
    want_b = expected_score(expected_answers(llm, s, b, items, "compare()"), items)
    return result, want_a, want_b


def check_compare(result, want_a, want_b, items):
    check_accuracy(result["a"], want_a[0], items, 'compare()["a"]')
    check_accuracy(result["b"], want_b[0], items, 'compare()["b"]')
    missed_a = [m["ticket"] for m in want_a[1]]
    missed_b = [m["ticket"] for m in want_b[1]]
    fixed = [t for t in missed_a if t not in missed_b]
    broken = [t for t in missed_b if t not in missed_a]
    for key, want, meaning in (("fixed", fixed, "template_a got wrong and template_b got right"),
                               ("broken", broken, "template_a got right and template_b got wrong")):
        got = result[key]
        if got == want:
            continue
        other = broken if key == "fixed" else fixed
        if got == other and want != other:
            fail("compare()'s \"fixed\" and \"broken\" are swapped. \"fixed\" lists the tickets "
                 "template_a got wrong and template_b got right.", see=COMPARING)
        if isinstance(got, list) and got and isinstance(got[0], dict):
            fail(f"compare()[{key!r}] should list the tickets' text, not whole misses. Take "
                 'miss["ticket"] from each miss.', see=COMPARING)
        fail(f"compare()[{key!r}] should list the tickets {meaning}, in the order of the items: "
             f"{_short(want)}. It gave {_short(got)}.", see=COMPARING)


def test_compare_zero_shot_with_template():
    """compare() scores both templates and lists the tickets that changed"""
    with model() as llm:
        s = solution()
        a, b = zero_shot_template(s), get(s, "TEMPLATE")
        items = eval_items()
        result, want_a, want_b = compared(llm, s, a, b, items)
    check_compare(result, want_a, want_b, items)


def test_compare_the_other_way_round():
    """compare() works with the templates the other way round"""
    with model() as llm:
        s = solution()
        a, b = get(s, "TEMPLATE"), zero_shot_template(s)
        items = eval_items()
        result, want_a, want_b = compared(llm, s, a, b, items)
    check_compare(result, want_a, want_b, items)
