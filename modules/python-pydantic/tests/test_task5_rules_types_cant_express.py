"""Rules types can't express"""

from _checks import (
    DATES_RULE, EMAIL_RULE, GOOD, OLD, TASK5, VALIDATORS, get_function, listed, old_api_message,
    order_model, problems, pristine_export, reasons_of, run, shown, solution, validate,
    working_reasons,
)

from course.testing import expect, fail

OPTIONAL = True

EMAIL_VALIDATOR = '''    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:'''
DATES_VALIDATOR = '''    @model_validator(mode="after")
    def check_dates(self):'''


def model():
    module = solution()
    if module._old_api:
        fail(old_api_message("Your Order", module._old_api), see=OLD)
    return module, order_model(module)


def test_email_is_tidied_up():
    """an email is stored without spaces, in small letters"""
    module, Order = model()
    data = {**GOOD, "email": "  Ada@Example.COM "}
    order, err = validate(Order, data)
    what = f"Order.model_validate({shown(data)})"
    expect(err is None, f"{what} was refused:\n{listed(reasons_of(err) if err else [])}\nThat's "
           "a good email, once it's tidied up: strip the spaces and lower-case it before you "
           "check it.", see=VALIDATORS)
    got = order.email
    if got is None:
        fail(f"{what} gave email=None. A field validator must end by giving back the value to "
             "keep: return value", see=VALIDATORS)
    expect(got == "ada@example.com",
           f"{what} gave email={got!r}, but it should be 'ada@example.com'. Write a field "
           "validator for email that tidies the value and gives it back:\n\n" + EMAIL_VALIDATOR
           + "\n        value = value.strip().lower()\n        ...\n        return value",
           see=VALIDATORS)


def test_bad_emails_are_refused():
    """an email with no @, two @s or no dot after the @ is refused"""
    module, Order = model()
    for email in ["alan@example", "alan.example.com", "alan@@example.com", "@example.com",
                  "alan.smith@example"]:
        data = {**GOOD, "email": email}
        what = f"Order.model_validate({shown(data)})"
        order, err = validate(Order, data)
        if err is None:
            fail(f"{what} was accepted, but {email!r} isn't an email. Add a field validator for "
                 "email, inside class Order:\n\n" + EMAIL_VALIDATOR + "\n\nthat raises "
                 f"ValueError(\"{EMAIL_RULE}\") unless the value has exactly one @, something "
                 "before it, and a dot somewhere after it.", see=VALIDATORS)
        found = problems(err)
        on_email = [msg for field, msg in found if field == "email"]
        expect(any(EMAIL_RULE in msg for msg in on_email),
               f"{what} was refused with:\n{listed(reasons_of(err))}\nIt should say "
               f"\"email: Value error, {EMAIL_RULE}\". Raise ValueError(\"{EMAIL_RULE}\") in a "
               "validator made with @field_validator(\"email\"), so the problem is reported on "
               "the email field.", see=VALIDATORS)


def test_good_emails_still_pass():
    """ordinary emails are still accepted"""
    module, Order = model()
    for email in ["grace@example.com", "grace.hopper@navy.example.org", "a@b.co"]:
        data = {**GOOD, "email": email}
        order, err = validate(Order, data)
        expect(err is None,
               f"Order.model_validate({shown(data)}) was refused:\n"
               f"{listed(reasons_of(err) if err else [])}\nbut {email!r} is a fine email. Refuse "
               "only an email without exactly one @, something before it, and a dot after it.",
               see=VALIDATORS)
        expect(order.email == email, f"The email {email!r} came back as {order.email!r}.",
               see=VALIDATORS)


def test_shipped_before_ordered_is_refused():
    """an order can't ship before it was ordered"""
    module, Order = model()
    data = {**GOOD, "ordered_on": "2026-03-05", "shipped_on": "2026-03-04"}
    what = f"Order.model_validate({shown(data)})"
    order, err = validate(Order, data)
    if err is None:
        fail(f"{what} was accepted, but it shipped the day BEFORE it was ordered. Two fields "
             "are involved, so it's a model validator's job, inside class Order:\n\n"
             + DATES_VALIDATOR + "\n\nthat raises ValueError(\"" + DATES_RULE + "\") when "
             "shipped_on is earlier, and otherwise ends with return self.", see=VALIDATORS)
    expect(any(DATES_RULE in msg for _, msg in problems(err)),
           f"{what} was refused with:\n{listed(reasons_of(err))}\nIt should say "
           f"\"Value error, {DATES_RULE}\": raise ValueError(\"{DATES_RULE}\").", see=VALIDATORS)


def test_same_day_or_not_shipped_is_fine():
    """an order shipped the same day, or not shipped yet, is fine"""
    module, Order = model()
    for data in [{**GOOD, "ordered_on": "2026-03-05", "shipped_on": "2026-03-05"},
                 {**GOOD, "ordered_on": "2026-03-05", "shipped_on": None},
                 {k: v for k, v in GOOD.items() if k != "shipped_on"}]:
        what = f"Order.model_validate({shown(data)})"
        order, err = validate(Order, data)
        if err is not None and any(DATES_RULE in m for _, m in problems(err)) and \
                data.get("shipped_on"):
            fail(f"{what} was refused:\n{listed(reasons_of(err))}\nbut shipping on the same day "
                 "is fine. Refuse only a shipped_on that's EARLIER: self.shipped_on < "
                 "self.ordered_on (not <=).", see=VALIDATORS)
        expect(err is None, f"{what} was refused:\n{listed(reasons_of(err) if err else [])}\n"
               "An order that hasn't shipped (shipped_on is None) is fine.", see=VALIDATORS)


def test_the_partner_export_now_reports_these_too(tmp_path):
    """load_orders() now also reports line 7's email and line 9's dates in the partner's export"""
    module, Order = model()
    working_reasons(module, Order)
    func = get_function(module, "load_orders")
    path = pristine_export(tmp_path)
    got, printed = run("load_orders(HERE / 'orders.jsonl')", func, path)
    expect(isinstance(got, (tuple, list)) and len(got) == 2,
           "load_orders() isn't working yet. Get Task 3 passing first.", see=TASK5)
    orders, report = got
    for wanted in [f"line 7: email: Value error, {EMAIL_RULE}", f"line 9: Value error, {DATES_RULE}"]:
        expect(wanted in report,
               f"load_orders(HERE / 'orders.jsonl') gave back the report:\n{listed(report)}\n"
               f"It should also have {wanted!r}.", see=TASK5)
    ids = [o.order_id for o in orders]
    expect(ids == [1001, 1002, 1011],
           f"load_orders(HERE / 'orders.jsonl') gave back the orders {ids}, but only 1001, 1002 "
           "and 1011 are good now.", see=TASK5)
