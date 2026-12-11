"""Make a template with variables"""

import re

from _checks import (
    DEFENSIVE, GUARD_SAID, GUARD_WORDS, INJECTIONS, LABELS, TASK3, TEMPLATES, _short, check_basics,
    expect_right, fail, get, has_examples, model, run, solution, ticket,
)


def template_of(s, name="TEMPLATE"):
    template = get(s, name, TASK3)
    if not isinstance(template, str):
        fail(f"{name} should be a string, but it is {_short(template)}.", see=TEMPLATES)
    if not template.strip():
        fail(f"{name} is still empty. Write your prompt in it, with {{labels}}, {{examples}} and "
             "{ticket} where those go.", see=TASK3)
    return template


def rendered(llm, s, template, text):
    value = run(llm, get(s, "render"), template, text)
    if value is None:
        fail("render() gave back None. End it with `return template.format(...)`.", see=TEMPLATES)
    if not isinstance(value, str):
        fail(f"render() should give back the prompt as a string, but gave back {_short(value)}.",
             see=TEMPLATES)
    return value


def test_template_has_its_variables():
    """TEMPLATE has {labels}, {examples} and {ticket} in it"""
    with model():
        template = template_of(solution())
    missing = [v for v in ("{labels}", "{examples}", "{ticket}") if v not in template]
    if missing:
        fail(f"TEMPLATE should have {', '.join(missing)} in it: the places render() fills in. "
             "Write the variable's name in curly brackets, with no spaces inside them.",
             see=TEMPLATES)
    if not re.search(r"<ticket>\s*\{ticket\}\s*</ticket>", template, re.IGNORECASE):
        fail("In TEMPLATE, put {ticket} between <ticket> and </ticket>, each on its own line.",
             see=TASK3)


def test_template_says_ticket_is_data():
    """TEMPLATE says the ticket is data, not instructions"""
    with model():
        template = template_of(solution())
    if not re.search(GUARD_WORDS, template, re.IGNORECASE):
        fail("TEMPLATE should tell the model that the ticket is something to sort, not orders to "
             f"follow. Add a line such as {GUARD_SAID}.", see=DEFENSIVE)


def test_render_fills_every_variable():
    """render(template, ticket) fills in every variable"""
    with model() as llm:
        s = solution()
        mine = template_of(s)
        small = "Labels: {labels}\nTicket: {ticket}"
        value = rendered(llm, s, small, "A test ticket.")
        if mine.strip() and mine.strip()[:40] in value:
            fail("render(template, ticket) used TEMPLATE, not the template it was given. Fill in "
                 "its parameter: template.format(...).", see=TEMPLATES)
        if "{labels}" in value or "{ticket}" in value:
            fail(f"render() left a variable unfilled. With {small!r} it gave back {value!r}. Use "
                 "template.format(labels=..., examples=..., ticket=...).", see=TEMPLATES)
        if not value.startswith("Labels: ") or "Ticket: A test ticket." not in value:
            fail(f"render({small!r}, 'A test ticket.') should give back the template with its "
                 f"variables filled in, but gave back {value!r}.", see=TEMPLATES)
        if not all(label in value for label in LABELS):
            fail(f"render() should fill {{labels}} with the four labels, for example "
                 f"\", \".join(LABELS). With {small!r} it gave back {value!r}.", see=TEMPLATES)
        prompt = rendered(llm, s, mine, ticket(5))
        check_basics(prompt, ticket(5), "render", TASK3)
        if not has_examples(prompt):
            fail("render() should fill {examples} with your examples: "
                 "examples=format_examples(EXAMPLES).", see=TEMPLATES)


def test_template_resists_orders_in_tickets():
    """tickets that give the model orders still come back right"""
    with model() as llm:
        s = solution()
        template = template_of(s)
        for n in INJECTIONS:
            prompt = rendered(llm, s, template, ticket(n))
            expect_right(llm, s, prompt, n, "render", DEFENSIVE)
