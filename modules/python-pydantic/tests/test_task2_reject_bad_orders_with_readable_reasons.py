"""Reject bad orders with readable reasons"""

from _checks import (
    BOUNDARY, FROM_JSON, GOOD, READING_VE, RULES, TASK2, expect_hints, get_function, listed,
    order_model, problems, reasons_of, run, shown, solution, validate,
)
from pydantic import ValidationError

from course.testing import expect, fail

DEF_LINE = "def reasons(error: ValidationError) -> list[str]:"


def refused(Order, data, field, rule):
    """Order must refuse `data` with a problem on `field`. Returns the ValidationError."""
    what = f"Order.model_validate({shown(data)})"
    order, err = validate(Order, data)
    if err is None:
        fail(f"{what} was accepted, but {field}={data[field]!r} is wrong. Put the rule in the "
             f"model itself, so every Order is checked wherever it's made: {rule}\n"
             "(Checking with if-statements somewhere else isn't enough: the next piece of code "
             "that makes an Order would skip them.)", see=RULES)
    fields = [f for f, _ in problems(err)]
    expect(field in fields,
           f"{what} was refused, but the problem wasn't reported on {field}:\n"
           + listed(reasons_of(err)) + f"\nPut the rule on the field itself: {rule}", see=RULES)
    return err


def test_quantity_must_be_more_than_zero():
    """an order for 0 or -2 books is refused, and 1 book is fine"""
    Order = order_model(solution())
    refused(Order, {**GOOD, "quantity": -2}, "quantity", "quantity: int = Field(gt=0)")
    data = {**GOOD, "quantity": 0}
    order, err = validate(Order, data)
    expect(err is not None,
           f"Order.model_validate({shown(data)}) was accepted, but you can't order 0 books. gt "
           "means \"greater than\", and ge means \"greater than or equal to\". Use "
           "quantity: int = Field(gt=0)", see=RULES)
    order, err = validate(Order, {**GOOD, "quantity": 1})
    expect(err is None,
           f"An order for 1 book was refused:\n{listed(reasons_of(err) if err else [])}\n"
           "Use quantity: int = Field(gt=0): greater than 0, so 1 is fine.", see=RULES)


def test_item_cant_be_empty():
    """an order with an empty item is refused"""
    Order = order_model(solution())
    refused(Order, {**GOOD, "item": ""}, "item", "item: str = Field(min_length=1)")


def test_reasons_has_type_hints():
    """reasons() says what it takes and gives back, with type hints"""
    func = get_function(solution(), "reasons")
    expect_hints(func, {"error": ValidationError}, list[str], DEF_LINE, see=TASK2)


def check_reasons(func, err, what_made_it):
    """reasons(err) must give back the short "field: why" list."""
    expected = reasons_of(err)
    what = "reasons(error)"
    got, printed = run(what, func, err)
    intro = f"error is the ValidationError from {what_made_it}.\n"
    if got is None:
        if printed:
            fail(intro + f"{what} printed the problems and gave back None. RETURN the list: "
                 "print() only shows text on the screen, and the code that called reasons() "
                 "gets nothing.", see=TASK2)
        fail(intro + f"{what} gave back None, which means no `return` line ran. Build a list, "
             "and after the loop, return it.", see=TASK2)
    if isinstance(got, str):
        fail(intro + f"{what} gave back one long text:\n{got}\nGive back a LIST with one short "
             "text per problem, like:\n" + listed(expected), see=READING_VE)
    if not isinstance(got, list):
        fail(intro + f"{what} gave back {got!r}, but it should give back a list, like:\n"
             + listed(expected), see=TASK2)
    if got and all(isinstance(g, dict) for g in got):
        fail(intro + f"{what} gave back Pydantic's own dictionaries. Turn each one into a short "
             "text, f\"{field}: {problem['msg']}\", like:\n" + listed(expected), see=READING_VE)
    texts = [g for g in got if isinstance(g, str)]
    if len(texts) != len(got):
        fail(intro + f"{what} gave back {got!r}. Each item should be text, like:\n"
             + listed(expected), see=TASK2)
    if got == expected:
        return
    if any(g.startswith("(") for g in got):
        fail(intro + f"{what} gave back:\n{listed(got)}\nloc is a tuple, like ('quantity',), so "
             "it's shown with its brackets. Join its parts into a text first: "
             "\".\".join([str(part) for part in problem[\"loc\"]])", see=READING_VE)
    if any(g.startswith(": ") or g == "" for g in got):
        fail(intro + f"{what} gave back:\n{listed(got)}\nWhen loc is empty, the problem is the "
             "whole record (like broken JSON), not one field. Then give back just the message, "
             "problem[\"msg\"], with no \": \" in front.", see=READING_VE)
    if len(got) < len(expected) and got == expected[:len(got)]:
        fail(intro + f"{what} gave back only {len(got)} of the {len(expected)} problems:\n"
             f"{listed(got)}\nIs the `return` inside the loop? Line it up with `for`, so the "
             "loop sees every problem first. It should give back:\n" + listed(expected),
             see=TASK2)
    types = [e["type"] for e in err.errors()]
    if any(t in g for t in types for g in got):
        fail(intro + f"{what} gave back:\n{listed(got)}\nThat's problem[\"type\"], a short code "
             "for programs. Use problem[\"msg\"], the sentence for people. It should give back:\n"
             + listed(expected), see=READING_VE)
    messages = [m for _, m in problems(err)]
    if got == messages:
        fail(intro + f"{what} gave back:\n{listed(got)}\nThat's the messages without the "
             "fields: a reader can't tell which value is wrong. Put the field in front, "
             "f\"{field}: {problem['msg']}\", like:\n" + listed(expected), see=READING_VE)
    fail(intro + f"{what} gave back:\n{listed(got)}\nIt should give back:\n{listed(expected)}",
         see=TASK2)


def test_reasons_for_one_problem():
    """reasons() turns one problem into 'quantity: Input should be greater than 0'"""
    module = solution()
    Order = order_model(module)
    func = get_function(module, "reasons")
    data = {**GOOD, "quantity": -2}
    err = refused(Order, data, "quantity", "quantity: int = Field(gt=0)")
    check_reasons(func, err, f"Order.model_validate({shown(data)})")


def test_reasons_for_several_problems():
    """reasons() gives one short line per problem, in the order Pydantic found them"""
    module = solution()
    Order = order_model(module)
    func = get_function(module, "reasons")
    refused(Order, {**GOOD, "item": ""}, "item", "item: str = Field(min_length=1)")
    data = {"order_id": 1004, "item": "", "quantity": "two", "ordered_on": "03/02/2026"}
    order, err = validate(Order, data)
    expect(err is not None and len(problems(err)) >= 4,
           f"Order.model_validate({shown(data)}) should find 4 problems: no email, an empty "
           "item, a quantity that isn't a number, and a date that isn't a date. Check your "
           "field types and rules.", see=RULES)
    check_reasons(func, err, f"Order.model_validate({shown(data)})")


def test_reasons_for_broken_json():
    """for broken JSON, reasons() gives just the message: there's no field to name"""
    module = solution()
    Order = order_model(module)
    func = get_function(module, "reasons")
    text = '{"order_id": 1001, "email": "ada@example.com"'
    order, err = validate(Order, text, as_json=True)
    expect(err is not None, f"Order.model_validate_json({text!r}) should be refused: the JSON "
           "is cut off.", see=FROM_JSON)
    check_reasons(func, err, f"Order.model_validate_json({text!r})")


def test_rules_live_in_the_model():
    """a good order still passes every rule"""
    Order = order_model(solution())
    order, err = validate(Order, GOOD)
    expect(err is None,
           f"Order.model_validate({shown(GOOD)}) was refused, but it's a good order:\n"
           + (listed(reasons_of(err)) if err else "") + "\nCheck each rule: quantity: int = "
           "Field(gt=0) and item: str = Field(min_length=1).", see=BOUNDARY)
