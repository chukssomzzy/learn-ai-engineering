"""Handle missing fields"""

from _checks import (
    EXPECTED, MISSING, TASK7, attempt, email_fields, explain_crash, get_function, model_server,
    show_none, solution,
)

from course.testing import fail

OPTIONAL = True


def missing_of(module, fields, email, label):
    missing_fields = get_function(module, "missing_fields")
    what = f"missing_fields({label})"
    value, error, printed = attempt(what, missing_fields, fields, email)
    if error is not None:
        explain_crash(what, error, see=TASK7)
    if value is None:
        show_none(what, printed, "a list of field names, like [\"order_id\"]", see=TASK7)
    if not isinstance(value, list):
        fail(f"{what} gave back {value!r}. Give back a list, in the fields' order: "
             "missing = [], then missing.append(...).", see=TASK7)
    return what, value


def test_none_values_are_missing():
    """fields that came back None are missing, in the fields' order"""
    module = solution()
    cls = email_fields(module)
    cases = [
        ("AWAY", EXPECTED["AWAY"], ["sender_name", "order_id"]),
        ("LINUS", EXPECTED["LINUS"], ["order_id"]),
        ("ADA", EXPECTED["ADA"], []),
    ]
    for name, data, want in cases:
        what, value = missing_of(module, cls.model_validate(data), getattr(module, name),
                                 f"<{name}'s fields>, {name}")
        if value != want:
            fail(f"{what} gave back {value!r}, but it should be {want!r}. A field is missing when "
                 "its value is None. Check sender_name first, then order_id.", see=MISSING)


def test_made_up_values_are_missing():
    """a value that isn't written in the email was made up, so it's missing too"""
    module = solution()
    cls = email_fields(module)
    with model_server() as (llm, client):
        what = "extract_fields(client, JOAN)"
        fields, error, printed = attempt(what, get_function(module, "extract_fields"), client,
                                         module.JOAN)
    if error is not None:
        explain_crash(what, error, see=TASK7)
    what, value = missing_of(module, fields, module.JOAN, "extract_fields(client, JOAN), JOAN")
    if value != ["order_id"]:
        fail(f"{what} gave back {value!r}. The model said order_id={fields.order_id!r}, but "
             "Joan's email has no order number: the model made it up. Count a value as missing "
             "when it's None OR not in the email: fields.order_id not in email.", see=MISSING)
    other = cls.model_validate({**EXPECTED["ADA"], "sender_name": "Bob"})
    what, value = missing_of(module, other, module.ADA, "<sender_name='Bob'>, ADA")
    if value != ["sender_name"]:
        fail(f"{what} gave back {value!r}, but \"Bob\" isn't in Ada's email, so sender_name was "
             "made up too: it should be ['sender_name']. Check both fields the same way.",
             see=MISSING)
