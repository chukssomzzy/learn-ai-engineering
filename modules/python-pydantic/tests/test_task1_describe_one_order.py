"""Describe one order"""

from datetime import date, datetime

from _checks import (
    CONVERTS, DEFAULTS, FIELD_LINES, FIELDS, FIRST_MODEL, GOOD, GOOD_TEXT, OLD, TASK1,
    old_api_message, order_model, problems, reasons_of, shown, solution, validate,
)

from course.testing import expect, fail

KINDS = {"order_id": "int", "email": "str", "item": "str", "quantity": "int", "ordered_on": "date",
         "shipped_on": "date | None"}


def model():
    module = solution()
    Order = order_model(module)
    config = [w for w in module._old_api if "config" in w.lower()]
    if config:
        fail(old_api_message("Your Order", config), see=OLD)
    return Order


def explain_refusal(data, err):
    """A good order was refused: say which field's type or default is wrong."""
    what = f"Order.model_validate({shown(data)})"
    head = f"{what} refused a good order:\n" + "\n".join(f"  {r}" for r in reasons_of(err)) + "\n"
    for field, msg in problems(err):
        if field == "shipped_on" and msg == "Field required":
            fail(head + "This order hasn't shipped yet, so it has no shipped_on. `date | None` "
                 "only says None is ALLOWED; it doesn't make the field optional. Give it a "
                 "default too: shipped_on: date | None = None", see=DEFAULTS)
        if field == "shipped_on":
            fail(head + "shipped_on holds a date, or None while the order hasn't shipped: "
                 "shipped_on: date | None = None", see=DEFAULTS)
        if msg == "Input should be a valid string":
            fail(head + f"{field} holds a whole number in the export, and a str field refuses "
                 f"numbers. Give it the right type: {field}: {KINDS.get(field, 'int')}",
                 see=CONVERTS)
        if field in KINDS:
            fail(head + f"Check the type of {field}: it should be {field}: {KINDS[field]}",
                 see=FIRST_MODEL)
    fail(head + "The fields should be exactly these, in this order:\n\n    " + FIELD_LINES,
         see=TASK1)


def test_order_is_a_pydantic_model():
    """Order is a Pydantic model with its fields listed"""
    model()


def test_order_has_the_six_fields_in_order():
    """Order has the fields order_id, email, item, quantity, ordered_on and shipped_on, in that order"""
    Order = model()
    got = list(Order.model_fields)
    missing = [f for f in FIELDS if f not in got]
    extra = [f for f in got if f not in FIELDS]
    if missing or extra:
        fail(f"Order's fields are {', '.join(got)}.\n"
             + (f"Missing: {', '.join(missing)}. " if missing else "")
             + (f"Not expected: {', '.join(extra)}. " if extra else "")
             + "Check the spelling: the names must match the keys in the export exactly, or "
             "Pydantic can't find the values. The fields should be:\n\n    " + FIELD_LINES,
             see=TASK1)
    expect(got == FIELDS,
           f"Order's fields are in the order {', '.join(got)}. List them in the same order as the "
           "export, so the report lists problems in that order too:\n\n    " + FIELD_LINES,
           see=TASK1)


def test_a_good_order_is_accepted():
    """a good order is accepted, with every value kept"""
    Order = model()
    order, err = validate(Order, GOOD)
    if err is not None:
        explain_refusal(GOOD, err)
    what = f"Order.model_validate({shown(GOOD)})"
    expect(isinstance(order, Order),
           f"{what} gave back {order!r}, not an Order.", see=FIRST_MODEL)
    want = {"order_id": 1001, "email": "ada@example.com", "item": "Dune", "quantity": 1,
            "ordered_on": date(2026, 3, 1), "shipped_on": date(2026, 3, 2)}
    got = {f: getattr(order, f, "(missing)") for f in FIELDS}
    for field in ("ordered_on", "shipped_on"):
        if isinstance(got[field], str):
            fail(f"{what} kept {field} as the text {got[field]!r}. Give it the type date, and "
                 f"Pydantic turns the text into a real date for you: {field}: "
                 f"{KINDS[field]}", see=CONVERTS)
        if isinstance(got[field], datetime):
            fail(f"{what} made {field} a datetime, {got[field]!r}: a date AND a time. The export "
                 "only has days, so use date, not datetime.", see=CONVERTS)
    wrong = [f"{f}={shown(got[f])} (should be {shown(want[f])})" for f in FIELDS if got[f] != want[f]]
    expect(not wrong, f"{what} gave back an order with " + ", ".join(wrong) + ".", see=TASK1)


def test_text_is_turned_into_numbers_and_dates():
    """numbers and dates written as text become real numbers and dates"""
    Order = model()
    order, err = validate(Order, GOOD_TEXT)
    if err is not None:
        explain_refusal(GOOD_TEXT, err)
    what = f"Order.model_validate({shown(GOOD_TEXT)})"
    for field, want in [("order_id", 1002), ("quantity", 2), ("ordered_on", date(2026, 3, 1))]:
        got = getattr(order, field)
        if isinstance(got, str):
            fail(f"{what} kept {field} as the text {got!r}. With the type str, Pydantic keeps "
                 f"text as it is. Give the field its real type, {field}: {KINDS[field]}, and "
                 f"Pydantic turns {got!r} into {shown(want)} for you.", see=CONVERTS)
        expect(got == want and type(got) is type(want),
               f"{what} gave {field}={shown(got)}, but it should be {shown(want)}. Check its "
               f"type: {field}: {KINDS[field]}", see=CONVERTS)


def test_shipped_on_may_be_missing_or_none():
    """shipped_on is None when it's missing or null, and a date when it's there"""
    Order = model()
    for data, want in [(GOOD_TEXT, None), ({**GOOD_TEXT, "shipped_on": None}, None),
                       ({**GOOD_TEXT, "shipped_on": "2026-03-02"}, date(2026, 3, 2))]:
        order, err = validate(Order, data)
        if err is not None:
            explain_refusal(data, err)
        got = order.shipped_on
        expect(got == want,
               f"Order.model_validate({shown(data)}) gave shipped_on={shown(got)}, but it should "
               f"be {shown(want)}. Write the field as shipped_on: date | None = None",
               see=DEFAULTS)
