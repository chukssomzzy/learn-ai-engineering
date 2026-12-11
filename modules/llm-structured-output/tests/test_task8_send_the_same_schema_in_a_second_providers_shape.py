"""Send the same schema in a second provider's shape"""

from _checks import (
    KEY, MESSAGES_API, TASK8, attempt, email_fields, error_classes, expect_fields, expect_raised,
    explain_crash, get_function, model_server, solution, strict_advice, strict_schema_problem,
)

from course.testing import fail

OPTIONAL = True


def via_messages(module, llm, name):
    """extract_via_messages(llm.url, KEY, <name>), checked for what it sent."""
    extract_via_messages = get_function(module, "extract_via_messages")
    email = getattr(module, name)
    what = f"extract_via_messages(url, \"{KEY}\", {name})"
    llm.clear()
    value, error, printed = attempt(what, extract_via_messages, llm.url, KEY, email)
    sent = llm.requests
    if not sent:
        if error is not None:
            explain_crash(what, error, see=TASK8)
        fail(f"{what} didn't send anything to the URL it was given. Make a client with "
             "httpx.Client(base_url=base_url, ...) and post to \"/v1/messages\".", see=TASK8)
    req = sent[-1]
    if req["path"] != "/v1/messages":
        if req["path"] == "/v1/chat/completions":
            fail(f"{what} sent its request to /v1/chat/completions, the OpenAI-style address. "
                 "Anthropic's API is at \"/v1/messages\".", see=MESSAGES_API)
        fail(f"{what} sent {req['method']} {req['path']}. Post to \"/v1/messages\" on the base_url "
             "you were given: client.post(\"/v1/messages\", json=body).", see=MESSAGES_API)
    if not req["auth_ok"]:
        headers = req["headers"]
        if "authorization" in headers and "x-api-key" not in headers:
            fail(f"{what} sent the key as Authorization: Bearer. Anthropic's API wants it in "
                 "its own header: {\"x-api-key\": api_key}.", see=MESSAGES_API)
        fail(f"{what} didn't send the key it was given. Put it in the header "
             "{\"x-api-key\": api_key}.", see=MESSAGES_API)
    if "anthropic-version" not in req["headers"]:
        fail(f"{what} sent no anthropic-version header. Anthropic's API wants one on every "
             "request: {\"anthropic-version\": ANTHROPIC_VERSION}.", see=MESSAGES_API)
    body = req["body"] or {}
    if "response_format" in body:
        fail(f"{what} sent response_format, the OpenAI-style field. In Anthropic's shape the "
             "schema goes in \"output_config\": {\"format\": {\"type\": \"json_schema\", "
             "\"schema\": ...}}.", see=MESSAGES_API)
    if any(isinstance(m, dict) and m.get("role") == "system" for m in body.get("messages", [])):
        fail(f"{what} sent a system message inside \"messages\". In Anthropic's shape the system "
             "prompt is a top-level field: \"system\": FIELDS_PROMPT.", see=MESSAGES_API)
    if body.get("system") != module.FIELDS_PROMPT:
        fail(f"{what} sent \"system\": {str(body.get('system'))[:80]!r}. Send "
             "\"system\": FIELDS_PROMPT.", see=TASK8)
    if body.get("messages") != [{"role": "user", "content": email}]:
        fail(f"{what} sent messages={str(body.get('messages'))[:160]}. Send one message, the "
             "email: [{\"role\": \"user\", \"content\": email}].", see=TASK8)
    fmt = (body.get("output_config") or {}).get("format") if isinstance(
        body.get("output_config"), dict) else None
    if not isinstance(fmt, dict) or fmt.get("type") != "json_schema":
        fail(f"{what} sent output_config={body.get('output_config')!r}. It should be "
             "{\"format\": {\"type\": \"json_schema\", \"schema\": "
             "EmailFields.model_json_schema()}}.", see=MESSAGES_API)
    schema = fmt.get("schema")
    if schema != email_fields(module).model_json_schema():
        fail(f"{what} sent a schema that isn't EmailFields's. Use the same one as before: "
             "\"schema\": EmailFields.model_json_schema().", see=MESSAGES_API)
    problem = strict_schema_problem(schema)
    if problem:
        fail(f"{what} sent a schema Anthropic would refuse too: {problem}\n{strict_advice(problem)}",
             see=MESSAGES_API)
    if req["status"] >= 400 and error is not None:
        explain_crash(what, error, see=MESSAGES_API)
    return what, value, error, printed


def test_ada_through_the_messages_api():
    """extract_via_messages sends EmailFields's schema in output_config, and parses the reply"""
    module = solution()
    with model_server(api_key=KEY) as (llm, _):
        what, value, error, printed = via_messages(module, llm, "ADA")
    if error is not None:
        if isinstance(error, (KeyError, IndexError, TypeError)):
            fail(f"{what} crashed with {type(error).__name__}: {error}\nThe reply's JSON is in a "
                 "text block: reply[\"content\"] is a list of blocks, and the one with "
                 "\"type\": \"text\" holds it in \"text\".", see=MESSAGES_API)
        explain_crash(what, error, see=TASK8)
    expect_fields(module, what, value, printed, "ADA", see=TASK8)


def test_stop_reasons_become_your_errors():
    """stop_reason "max_tokens" raises CutOffError, and "refusal" raises RefusalError"""
    module = solution()
    _, cut, refused = error_classes(module)
    with model_server(api_key=KEY) as (llm, _):
        for name, want, reason in (("MARGARET", cut, "max_tokens"), ("MALLORY", refused, "refusal")):
            what, value, error, printed = via_messages(module, llm, name)
            error = expect_raised(what, value, error, printed, f"raise {want.__name__}", TASK8)
            if not isinstance(error, want):
                fail(f"{what} crashed with {type(error).__name__}: {error}\nThe reply's "
                     f"stop_reason is \"{reason}\". Check reply[\"stop_reason\"] before you read "
                     f"the content, and raise {want.__name__}.", see=MESSAGES_API)
