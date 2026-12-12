"""An adapter for Anthropic's Messages API"""

from _checks import (
    ANTHROPIC, CHECK_KEY, ERROR, ERRORS, EXPLAINED, FIXED, FOLLOW_UP, PARAMS, TASK5, WRONG_KEY,
    attempt,
    check_body, env_for, error_class, expect_text, expect_timeout, explain_crash, fake_llm,
    get_function, httpx, learner, mask, model_requests, read_timeouts,
)

from course.testing import expect, fail

PATH = "/v1/messages"


def system_text(system):
    """The text of Anthropic's top-level system field: a string, or a list of text blocks."""
    if isinstance(system, str):
        return system
    if isinstance(system, list):
        return "".join(b.get("text", "") for b in system if isinstance(b, dict))
    return None


def adapted(module, llm, messages, what):
    """Call send_anthropic(messages); check the request's headers and shape. Returns (value, body)."""
    send_anthropic = get_function(module, "send_anthropic")
    before = len(llm.model_requests)
    with read_timeouts() as timeouts:
        value, error, printed = attempt(what, send_anthropic, messages)
    sent = model_requests(llm, before)
    if not sent:
        wrong = [r for r in llm.requests if r["path"] != PATH]
        if wrong:
            path = wrong[-1]["path"]
            if path.startswith("/v1/v1/"):
                fail(f"{what} sent its request to {path}: /v1 twice. LLM_BASE_URL already ends "
                     "in /v1, so add only /messages: f\"{base_url}/messages\".", see=ANTHROPIC)
            fail(f"{what} sent its request to {path}. Anthropic's Messages API is at "
                 "/v1/messages: f\"{base_url}/messages\".", see=ANTHROPIC)
        if error is not None:
            explain_crash(what, error, TASK5)
        fail(f"{what} didn't send anything to the model the checks started. Use "
             "base_url, key, model = settings(), and post to f\"{base_url}/messages\".", see=TASK5)
    req = sent[-1]
    if req["path"] == "/v1/chat/completions":
        fail(f"{what} sent its request to /v1/chat/completions, the OpenAI-compatible address. "
             "Anthropic's own API is at /v1/messages: f\"{base_url}/messages\".", see=ANTHROPIC)
    if req["path"] != PATH:
        fail(f"{what} sent its request to {req['path']}. It should go to {PATH}.", see=ANTHROPIC)
    headers = req["headers"]
    if "x-api-key" not in headers:
        if "authorization" in headers:
            fail(f"{what} sent the key as Authorization: Bearer .... Anthropic's API wants it in "
                 "a header of its own: headers={\"x-api-key\": key, ...}.", see=ANTHROPIC)
        fail(f"{what} sent no key. Anthropic's API wants it in the x-api-key header: "
             "headers={\"x-api-key\": key, \"anthropic-version\": ANTHROPIC_VERSION}.", see=ANTHROPIC)
    if headers["x-api-key"] != mask(CHECK_KEY):
        fail(f"{what} sent a key that isn't the one in .env (it ends in {headers['x-api-key']!r}). "
             "Take it from settings().", see=ANTHROPIC)
    if not headers.get("anthropic-version"):
        fail(f"{what} sent no anthropic-version header, and Anthropic's API refuses a request "
             "without one. Add \"anthropic-version\": ANTHROPIC_VERSION to the headers.",
             see=ANTHROPIC)
    if headers["anthropic-version"] != module.ANTHROPIC_VERSION:
        fail(f"{what} sent the header anthropic-version: {headers['anthropic-version']}. Send "
             f"ANTHROPIC_VERSION from the top of the file ({module.ANTHROPIC_VERSION}): the "
             "version your code is written for.", see=ANTHROPIC)
    body = check_body(what, req, see=ANTHROPIC)
    roles = [m.get("role") if isinstance(m, dict) else m for m in body["messages"]]
    if "system" in roles:
        fail(f"{what} sent a message with the role \"system\" (the roles were {roles}). Anthropic's "
             "API has no system role: take the system message out of the list, and send its "
             "content in the top-level \"system\" field instead.", see=ANTHROPIC)
    if "max_tokens" not in body:
        fail(f"{what} sent no max_tokens. On Anthropic's API it isn't optional: every request must "
             "say it. Add \"max_tokens\": MAX_TOKENS to the body.", see=ANTHROPIC)
    if body["max_tokens"] != module.MAX_TOKENS:
        fail(f"{what} sent max_tokens {body['max_tokens']!r}. Send MAX_TOKENS.", see=ANTHROPIC)
    if body["model"] != "course-model":
        fail(f"{what} asked for the model {body['model']!r}, but LLM_MODEL in .env is "
             "course-model. Take it from settings().", see=ANTHROPIC)
    if "temperature" in body:
        fail(f"{what} sent a temperature. Anthropic's API (since its version 2026-10-21) refuses "
             "temperature with a 400: leave it out of the body.", see=PARAMS)
    if "stream" in body and body["stream"]:
        fail(f"{what} sent \"stream\": true. send_anthropic() waits for the whole reply: leave "
             "stream out.", see=ANTHROPIC)
    if error is not None:
        if httpx is not None and isinstance(error, httpx.HTTPStatusError):
            explain_crash(what, error, ANTHROPIC)
        if isinstance(error, KeyError) and error.args and error.args[0] == "choices":
            fail(f"{what} crashed with KeyError: 'choices'. That's where an OpenAI-compatible "
                 "reply keeps its text. Anthropic's reply has a list of blocks in \"content\": "
                 "join the \"text\" of each block whose \"type\" is \"text\".", see=ANTHROPIC)
        explain_crash(what, error, ANTHROPIC)
    if isinstance(value, list):
        fail(f"{what} gave back the list of content blocks ({str(value)[:120]}). Give back their "
             "text, joined into one string: \"\".join(block[\"text\"] for block in blocks if "
             "block[\"type\"] == \"text\").", see=ANTHROPIC)
    expect_timeout(what, timeouts, see=TASK5)
    return value, printed, body


def test_sends_anthropics_shape():
    """send_anthropic() sends x-api-key, anthropic-version, max_tokens, and the system prompt on top"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm)) as module:
        prompt = "You explain Python errors to beginners, in plain words, in under 80 words."
        messages = [{"role": "system", "content": prompt}, {"role": "user", "content": ERROR}]
        what = "send_anthropic([system message, user message])"
        value, printed, body = adapted(module, llm, messages, what)
        system = system_text(body.get("system"))
        if system is None:
            fail(f"{what} sent no top-level \"system\" field, so the model never saw your "
                 "instructions. Put the system message's content there: body[\"system\"] = ...",
                 see=ANTHROPIC)
        if system != prompt:
            fail(f"{what} sent the system field {str(body.get('system'))[:160]!r}. It should hold "
                 f"the system message's content, {prompt!r}.", see=ANTHROPIC)
        if body["messages"] != [{"role": "user", "content": ERROR}] and body["messages"] != [
                {"role": "user", "content": [{"type": "text", "text": ERROR}]}]:
            fail(f"{what} sent the messages {str(body['messages'])[:200]}. Send every message "
                 "except the system one, as it is.", see=ANTHROPIC)
        expect_text(what, value, printed, EXPLAINED, ANTHROPIC)


def test_works_for_a_whole_conversation():
    """send_anthropic() takes the same history as send(), and gives back the reply's text"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm)) as module:
        prompt = "You explain Python errors to beginners."
        history = [{"role": "system", "content": prompt}, {"role": "user", "content": ERROR},
                   {"role": "assistant", "content": EXPLAINED}, {"role": "user", "content": FOLLOW_UP}]
        what = "send_anthropic(history of 4 messages)"
        value, printed, body = adapted(module, llm, [dict(m) for m in history], what)
        if len(body["messages"]) != 3:
            fail(f"{what} sent {len(body['messages'])} messages. It should send the 3 that aren't "
                 "the system message (user, assistant, user), in order.", see=ANTHROPIC)
        expect_text(what, value, printed, FIXED, ANTHROPIC)


def test_no_system_message_no_system_field():
    """with no system message, send_anthropic() sends no system field, and only the user message"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm)) as module:
        what = "send_anthropic([user message])"
        message = {"role": "user", "content": "hello"}
        value, printed, body = adapted(module, llm, [dict(message)], what)
        if system_text(body.get("system")):
            fail(f"{what} sent the system field {str(body['system'])[:160]!r}, but there was no "
                 "system message. Take the system text only from the messages whose role is "
                 "\"system\" (not from messages[0]), and add body[\"system\"] only if there is "
                 "some: if system: body[\"system\"] = system.", see=TASK5)
        if body["messages"] != [message] and body["messages"] != [
                {"role": "user", "content": [{"type": "text", "text": "hello"}]}]:
            fail(f"{what} sent the messages {str(body['messages'])[:200]}. With no system message, "
                 "send every message as it is: here, the one user message.", see=TASK5)
        expect_text(what, value, printed, "Hello! Paste a Python error message and I'll explain it.",
                    ANTHROPIC)


def test_errors_say_why():
    """when Anthropic's API says no, send_anthropic() raises LLMError with the status and reason"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm, LLM_API_KEY=WRONG_KEY)) as module:
        LLMError = error_class(module)
        send_anthropic = get_function(module, "send_anthropic")
        what = "send_anthropic(...) with a wrong key"
        value, error, printed = attempt(what, send_anthropic, [{"role": "user", "content": ERROR}])
        if error is None:
            fail(f"{what} gave back {value!r} instead of raising an error. Check the status with "
                 "response.raise_for_status(), and turn its error into an LLMError, as in send().",
                 see=ERRORS)
        if httpx is not None and isinstance(error, httpx.HTTPStatusError):
            fail(f"{what} crashed with httpx's own error: {error}\nCatch it and raise LLMError, "
                 "with the status and err.response.text, as send() does.", see=ERRORS)
        if not isinstance(error, LLMError):
            explain_crash(what, error, ERRORS)
        message = str(error)
        expect(WRONG_KEY not in message,
               f"{what} raised an error that repeats the key: {message!r}. Never put a key in a "
               "message.", see=ERRORS)
        expect("401" in message and "invalid x-api-key" in message,
               f"{what} raised LLMError({message!r}). Put the status and the API's reason in the "
               "message: err.response.status_code and err.response.text.", see=ERRORS)
