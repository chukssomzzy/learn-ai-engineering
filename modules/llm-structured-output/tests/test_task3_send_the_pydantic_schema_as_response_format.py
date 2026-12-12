"""Send the Pydantic schema as response_format"""

import re

from _checks import (
    ENFORCED, STRICT, TASK3, attempt, email_fields, expect_fields, explain_crash, get_function,
    model_server, nothing_sent, pydantic, sent_since, show_none, solution, strict_advice,
    strict_schema_problem,
)

from course.testing import fail


def format_for(module, cls, label):
    """response_format_for(cls), checked for its shape (not yet for strictness)."""
    response_format_for = get_function(module, "response_format_for")
    what = f"response_format_for({label})"
    value, error, printed = attempt(what, response_format_for, cls)
    if error is not None:
        explain_crash(what, error, see=TASK3)
    if value is None:
        show_none(what, printed, "a dictionary: {\"type\": \"json_schema\", \"json_schema\": {...}}",
                  see=TASK3)
    if not isinstance(value, dict):
        fail(f"{what} gave back {value!r}. It should give back a dictionary: "
             "{\"type\": \"json_schema\", \"json_schema\": {\"name\": ..., \"strict\": True, "
             "\"schema\": ...}}.", see=ENFORCED)
    if value.get("type") == "json_object":
        fail(f"{what} gave back type \"json_object\": that's JSON mode, which only promises JSON, "
             "not your fields. Use \"type\": \"json_schema\".", see=ENFORCED)
    if value.get("type") != "json_schema":
        fail(f"{what} gave back {value!r}. Its \"type\" should be \"json_schema\".", see=ENFORCED)
    inner = value.get("json_schema")
    if not isinstance(inner, dict):
        fail(f"{what} has no \"json_schema\" dictionary inside it: {value!r}. The name, strict and "
             "schema go in there: {\"type\": \"json_schema\", \"json_schema\": {\"name\": ..., "
             "\"strict\": True, \"schema\": ...}}.", see=ENFORCED)
    name = inner.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name):
        fail(f"{what} gave the name {name!r}. A name is 1 to 64 letters, digits, _ or -, with no "
             "spaces: model_class.__name__ is a good one.", see=ENFORCED)
    if inner.get("strict") is not True:
        fail(f"{what} has \"strict\": {inner.get('strict')!r}. Strict mode is off unless you turn "
             "it on, and without it the model may still drift from your schema. Add "
             "\"strict\": True (Python's True, no quotes).", see=ENFORCED)
    schema = inner.get("schema")
    if isinstance(schema, type):
        fail(f"{what} put the class itself in \"schema\". The API wants the schema, a "
             "dictionary: model_class.model_json_schema().", see=ENFORCED)
    if isinstance(schema, str):
        fail(f"{what} put the schema in as text. Give the dictionary itself, "
             "model_class.model_json_schema(), with no json.dumps: post_chat turns the whole body "
             "into JSON for you.", see=ENFORCED)
    if schema != cls.model_json_schema():
        fail(f"{what} sent a schema that isn't {label}'s. Use \"schema\": "
             "model_class.model_json_schema(), the schema of the class you were given.", see=TASK3)
    return value


def test_response_format_for_email_fields():
    """response_format_for(EmailFields) is a strict json_schema response_format"""
    module = solution()
    format_for(module, email_fields(module), "EmailFields")


def test_response_format_for_any_model():
    """response_format_for works for any model it's given, not only EmailFields"""
    module = solution()

    class Ticket(pydantic.BaseModel):
        model_config = pydantic.ConfigDict(extra="forbid")
        film: str
        seats: int

    value = format_for(module, Ticket, "Ticket")
    if value["json_schema"]["name"] == "EmailFields":
        fail("response_format_for(Ticket) is named \"EmailFields\". Use the name of the class "
             "you were given: model_class.__name__.", see=TASK3)


def test_email_fields_is_strict_compatible():
    """EmailFields's schema follows strict mode's rules"""
    module = solution()
    cls = email_fields(module)
    schema = cls.model_json_schema()
    problem = strict_schema_problem(schema)
    if problem:
        fail(f"Strict mode would refuse EmailFields's schema: {problem}\n{strict_advice(problem)}",
             see=STRICT)
    defaults = [name for name, prop in schema.get("properties", {}).items() if "default" in prop]
    if defaults:
        fail(f"In EmailFields, {', '.join(defaults)} has a default. Remove it: in strict mode "
             "every field is required, so a default is never used.", see=STRICT)


def test_extract_fields_sends_the_schema():
    """extract_fields sends response_format_for(EmailFields), and still gives back the fields"""
    module = solution()
    cls = email_fields(module)
    extract_fields = get_function(module, "extract_fields")
    with model_server() as (llm, client):
        for name in ("ADA", "LINUS"):
            what = f"extract_fields(client, {name})"
            before = len(llm.model_requests)
            value, error, printed = attempt(what, extract_fields, client, getattr(module, name))
            sent = sent_since(llm, before)
            if not sent:
                if error is not None:
                    explain_crash(what, error, see=TASK3)
                nothing_sent(what)
            body = sent[-1]["body"] or {}
            rf = body.get("response_format")
            if rf is None:
                fail(f"{what} sent no response_format, so nothing holds the model to your schema. "
                     "Add \"response_format\": response_format_for(EmailFields) to the body.",
                     see=TASK3)
            if rf != format_for(module, cls, "EmailFields"):
                fail(f"{what} sent a response_format that isn't response_format_for(EmailFields): "
                     f"{str(rf)[:200]}. Put exactly that in the body.", see=TASK3)
            if error is not None:
                explain_crash(what, error, see=TASK3)
            expect_fields(module, what, value, printed, name, see=TASK3)
