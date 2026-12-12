"""A full Pydantic model"""

import json

from _checks import (
    CATEGORIES, EXPECTED, FIELD_NAMES, SCHEMAS, TASK2, attempt, check_messages,
    email_fields, expect_fields, explain_crash, get_function, model_server, nothing_sent,
    pydantic, sent_since, solution, type_advice,
)

from course.testing import fail


def accepts(cls, data):
    try:
        return cls.model_validate(data), None
    except pydantic.ValidationError as err:
        return None, err


def test_the_model_has_the_four_fields():
    """EmailFields has sender_name, order_id, category and urgent, with the right types"""
    module = solution()
    cls = email_fields(module)
    names = list(cls.model_fields)
    if sorted(names) != sorted(FIELD_NAMES):
        missing = [n for n in FIELD_NAMES if n not in names]
        extra = [n for n in names if n not in FIELD_NAMES]
        fail(f"EmailFields has the fields {names}. It needs exactly these four: {FIELD_NAMES}."
             + (f" Missing: {missing}." if missing else "")
             + (f" Not wanted (check the spelling): {extra}." if extra else ""), see=TASK2)
    good = EXPECTED["ADA"]
    got, err = accepts(cls, good)
    if err is not None:
        fail(f"EmailFields refused a good answer, {good}:\n{err}\n{type_advice(err)}", see=TASK2)
    if got.model_dump() != good:
        fail(f"EmailFields.model_validate({good}) gave {got!r}: a value changed on the way. "
             "urgent is a bool, the other fields are text.", see=TASK2)
    for field in ("sender_name", "order_id"):
        _, err = accepts(cls, {**good, field: None})
        if err is not None:
            fail(f"EmailFields refused {field}=None. An email may not give a {field}, and the "
                 f"model then sends null: write {field}: str | None.", see=SCHEMAS)
    _, err = accepts(cls, {**good, "category": "billing"})
    if err is None:
        fail("EmailFields accepted the category \"billing\", which isn't one of the four. Write "
             f"category: Literal{CATEGORIES!r}, so that anything else is refused.".replace("'", '"'),
             see=SCHEMAS)
    _, err = accepts(cls, {**good, "urgent": "very"})
    if err is None:
        fail("EmailFields accepted urgent=\"very\". urgent is true or false: write urgent: bool.",
             see=SCHEMAS)


def fields_of(module, llm, client, name):
    """Run extract_fields(client, <name>) and check the messages it sent."""
    extract_fields = get_function(module, "extract_fields")
    email = getattr(module, name)
    what = f"extract_fields(client, {name})"
    before = len(llm.model_requests)
    value, error, printed = attempt(what, extract_fields, client, email)
    sent = sent_since(llm, before)
    if not sent:
        if error is not None:
            explain_crash(what, error, see=TASK2)
        nothing_sent(what)
    body = sent[-1]["body"] or {}
    if body.get("model") != module.MODEL:
        fail(f"{what} sent \"model\": {body.get('model')!r}. Send \"model\": MODEL.", see=TASK2)
    check_messages(what, body, "FIELDS_PROMPT", module.FIELDS_PROMPT, email, TASK2)
    if error is not None:
        if pydantic is not None and isinstance(error, pydantic.ValidationError) \
                and "json_invalid" not in str(error):
            fail(f"{what} crashed with ValidationError: the model sent "
                 f"{json.dumps(EXPECTED.get(name))}, and your EmailFields refused it:\n"
                 f"{error}\n{type_advice(error)}", see=TASK2)
        explain_crash(what, error, see=TASK2)
    return what, value, printed


def test_ada_becomes_email_fields():
    """extract_fields(client, ADA) gives back an EmailFields with Ada's fields"""
    module = solution()
    with model_server() as (llm, client):
        what, value, printed = fields_of(module, llm, client, "ADA")
    expect_fields(module, what, value, printed, "ADA")


def test_other_emails():
    """null values and other categories come through: GRACE, LINUS and AWAY"""
    module = solution()
    with model_server() as (llm, client):
        for name in ("GRACE", "LINUS", "AWAY"):
            what, value, printed = fields_of(module, llm, client, name)
            expect_fields(module, what, value, printed, name)
