"""Extract one field"""

from _checks import (
    ASK_JSON, TASK1, attempt, check_messages, explain_crash, get_function, model_server,
    nothing_sent, sent_since, show_none, solution,
)

from course.testing import fail


def order_id_of(module, llm, client, name):
    """Run extract_order_id(client, <name>) and check what it sent. Returns what, value."""
    extract_order_id = get_function(module, "extract_order_id")
    email = getattr(module, name)
    what = f"extract_order_id(client, {name})"
    before = len(llm.model_requests)
    value, error, printed = attempt(what, extract_order_id, client, email)
    sent = sent_since(llm, before)
    if not sent:
        if error is not None:
            explain_crash(what, error, see=TASK1)
        nothing_sent(what)
    body = sent[-1]["body"] or {}
    if body.get("model") != module.MODEL:
        fail(f"{what} sent \"model\": {body.get('model')!r}. Send \"model\": MODEL, the starter's "
             "setting.", see=TASK1)
    check_messages(what, body, "ORDER_ID_PROMPT", module.ORDER_ID_PROMPT, email, TASK1)
    if error is not None:
        explain_crash(what, error, see=TASK1)
    return what, value, printed


def expect_order_id(what, value, printed, want):
    if value is None and want is not None:
        show_none(what, printed, f"the order number, {want!r}")
    if isinstance(value, dict):
        fail(f"{what} gave back the dictionary {value!r}. Pick the order number out of it: "
             "json.loads(content)[\"order_id\"].", see=ASK_JSON)
    if isinstance(value, str) and value.lstrip().startswith("{"):
        fail(f"{what} gave back the text {value!r}: that's JSON, still as text. Read it with "
             "json.loads(content), then take [\"order_id\"].", see=ASK_JSON)
    if value != want:
        if want is None and value in ("null", "None", ""):
            fail(f"{what} gave back {value!r}. The model sent JSON null, which json.loads turns "
                 "into Python's None: give back exactly what json.loads(content)[\"order_id\"] "
                 "gives you.", see=ASK_JSON)
        fail(f"{what} gave back {value!r}, but the model said {want!r}. Give back "
             "json.loads(content)[\"order_id\"], unchanged.", see=TASK1)


def test_ada_order_number():
    """extract_order_id(client, ADA) gives back 'A-1042'"""
    module = solution()
    with model_server() as (llm, client):
        what, value, printed = order_id_of(module, llm, client, "ADA")
    expect_order_id(what, value, printed, "A-1042")


def test_each_email_gets_its_own_answer():
    """each email's order number comes from the model, and None when there is none"""
    module = solution()
    with model_server() as (llm, client):
        for name, want in (("GRACE", "B-2001"), ("LINUS", None)):
            what, value, printed = order_id_of(module, llm, client, name)
            expect_order_id(what, value, printed, want)

