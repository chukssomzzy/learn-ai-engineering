"""Add few-shot examples"""

import re

from _checks import (
    FEW_SHOT, HARD, LABELS, NEVER_TEST, TASK2, _short, check_basics, eval_items, expect_right, fail,
    get, has_examples, model, run, solution, text_from, ticket,
)


def examples_of(s):
    examples = get(s, "EXAMPLES", TASK2)
    if not isinstance(examples, (list, tuple)):
        fail(f"EXAMPLES should be a list of (ticket, label) pairs, but it is {_short(examples)}.",
             see=FEW_SHOT)
    if not examples:
        fail("EXAMPLES is still empty. Write at least four examples, one for each label, as "
             '(ticket, label) pairs: ("The page freezes when I upload a photo.", "bug").',
             see=TASK2)
    for pair in examples:
        if not (isinstance(pair, (tuple, list)) and len(pair) == 2
                and all(isinstance(x, str) for x in pair)):
            fail(f"Each example should be a pair of two strings, (ticket, label), but EXAMPLES has "
                 f"{_short(pair)}.", see=FEW_SHOT)
        if pair[1] not in LABELS:
            hint = " Did you swap them? The ticket comes first." if pair[0] in LABELS else ""
            fail(f"The example {_short(tuple(pair))} has the label {pair[1]!r}, which isn't one of "
                 f"the four: {', '.join(LABELS)}. Spell it exactly like that, in lower case.{hint}",
                 see=FEW_SHOT)
    return examples


def test_one_example_per_label():
    """EXAMPLES has at least one example for each label"""
    with model():
        examples = examples_of(solution())
    missing = [label for label in LABELS if label not in {pair[1] for pair in examples}]
    if missing:
        fail(f"EXAMPLES has no example for {', '.join(missing)}. Give at least one example of "
             "every label, so the model sees each one used.", see=FEW_SHOT)


def _words(text):
    return " ".join(re.findall(r"[a-z0-9']+", text.lower()))


def test_examples_are_not_from_the_eval_set():
    """your examples aren't tickets from the eval set"""
    with model():
        examples = examples_of(solution())
    for example, _ in examples:
        for item in eval_items():
            mine, theirs = _words(example), _words(item["ticket"])
            if mine and (mine == theirs or (len(mine) > 20 and (mine in theirs or theirs in mine))):
                fail(f"Your example {example!r} is a ticket from eval_set.jsonl. Examples must be "
                     "tickets of your own: a prompt that has seen the test's answers scores well on "
                     "the test and tells you nothing about new tickets. Write a new ticket instead.",
                     see=NEVER_TEST)


def test_format_examples():
    """format_examples(examples) writes each ticket in <ticket> tags, then a Label: line"""
    given = [("The first test ticket.", "bug"), ("A second test ticket.", "account")]
    with model() as llm:
        s = solution()
        text = text_from(llm, s, "format_examples", given)
        mine = get(s, "EXAMPLES", TASK2)
    if not any(t in text for t, _ in given):
        if isinstance(mine, list) and any(isinstance(p, tuple) and p and p[0] in text for p in mine):
            fail("format_examples(examples) wrote your EXAMPLES, not the examples it was given. Loop "
                 "over its parameter: for ticket, label in examples:", see=TASK2)
        fail(f"format_examples({_short(given)}) should have both tickets in its text, but gave "
             f"back:\n{text}", see=TASK2)
    place = 0
    for t, label in given:
        found = re.compile(r"<ticket>\s*" + re.escape(t) + r"\s*</ticket>\s*\n\s*Label:[ \t]*"
                           + label + r"\b").search(text, place)
        if not found:
            fail(f"format_examples() should write each example as the ticket between <ticket> and "
                 f"</ticket>, then a new line with Label: and its label, like:\n<ticket>{t}</ticket>"
                 f"\nLabel: {label}\nWith {_short(given)} it gave back:\n{text}", see=TASK2)
        place = found.end()


def test_few_shot_prompt():
    """few_shot_prompt(ticket) keeps the zero-shot instructions and adds your examples"""
    with model() as llm:
        s = solution()
        examples = examples_of(s)
        prompt = text_from(llm, s, "few_shot_prompt", ticket(13))
        check_basics(prompt, ticket(13), "few_shot_prompt", TASK2)
        missing = [t for t, _ in examples if t not in prompt]
        if missing:
            fail(f"few_shot_prompt() should include all your EXAMPLES, but {missing[0]!r} isn't in "
                 "it. Put format_examples(EXAMPLES) in the prompt.", see=TASK2)
        if not has_examples(prompt):
            fail("few_shot_prompt() has your examples, but not as `Label: ...` lines after each "
                 "ticket. Use format_examples(EXAMPLES).", see=TASK2)


def test_examples_fix_the_tricky_tickets():
    """with examples, the tricky tickets come back right"""
    with model() as llm:
        s = solution()
        for n in HARD:
            prompt = text_from(llm, s, "few_shot_prompt", ticket(n))
            expect_right(llm, s, prompt, n, "few_shot_prompt", TASK2)
