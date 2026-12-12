"""Add a system prompt"""

from _checks import (
    CHECK_KEY, ERROR, EXPLAINED, PARAMS, ROLES, TASK2, call_and_check, env_for, expect_text,
    fake_llm, learner,
)

from course.testing import expect, fail


def system_prompt(module):
    prompt = getattr(module, "SYSTEM_PROMPT", None)
    if prompt is None:
        fail("I can't find SYSTEM_PROMPT in your file. Keep the line SYSTEM_PROMPT = \"...\" from "
             "the starter, at the left edge, and write your prompt between the quotes.", see=TASK2)
    if not isinstance(prompt, str):
        fail(f"SYSTEM_PROMPT should be text (a string), but it's {prompt!r}.", see=TASK2)
    if not prompt.strip():
        fail("SYSTEM_PROMPT is still empty. Write your instructions for the model between the "
             "quotes: who it's helping, what to do, and how long to make it.", see=ROLES)
    expect(len(prompt.split()) >= 8,
           f"SYSTEM_PROMPT is {prompt!r}: too short to tell the model much. Say who it's helping "
           "(beginners), what to do (explain the error, its likely cause, a fix) and how long to "
           "make it.", see=ROLES)
    return prompt


def test_system_prompt_is_written():
    """SYSTEM_PROMPT tells the model how to answer"""
    with fake_llm() as llm, learner(env_for(llm), base_url=llm.base_url) as module:
        system_prompt(module)


def test_explain_sends_the_system_prompt_first():
    """explain() sends the system prompt first, then the error, and gives back the explanation"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm), base_url=llm.base_url) as module:
        prompt = system_prompt(module)
        what = f"explain({ERROR!r})"
        value, printed, body = call_and_check(module, llm, "explain", (ERROR,), what, TASK2)
        messages = body["messages"]
        if not isinstance(messages, list) or not messages:
            fail(f"{what} sent the messages {messages!r}. It should send a list of two.", see=ROLES)
        roles = [m.get("role") if isinstance(m, dict) else None for m in messages]
        if "system" not in roles:
            if "developer" in roles:
                fail(f"{what} sent the system prompt with the role \"developer\". OpenAI's own API "
                     "accepts that, but other providers don't: use \"system\".", see=ROLES)
            if any(isinstance(m, dict) and m.get("content") == prompt for m in messages):
                fail(f"{what} sent SYSTEM_PROMPT with the role {roles[0]!r}. Its role must be "
                     "\"system\", so the model treats it as your instructions, not as something "
                     "the user said.", see=ROLES)
            fail(f"{what} sent no system message (the roles were {roles}). Put "
                 "{\"role\": \"system\", \"content\": SYSTEM_PROMPT} first in the list.", see=ROLES)
        if roles[0] != "system":
            fail(f"{what} sent the roles {roles}: the system message must come first.", see=ROLES)
        if messages[0].get("content") != prompt:
            fail(f"{what} sent the system message {str(messages[0].get('content'))[:120]!r}. Its "
                 "content should be SYSTEM_PROMPT itself.", see=ROLES)
        if len(messages) != 2 or roles != ["system", "user"]:
            fail(f"{what} sent {len(messages)} messages, with the roles {roles}. It should send two: "
                 "the system message, then the error as a user message.", see=ROLES)
        if ERROR not in str(messages[1].get("content")):
            fail(f"{what} sent the user message {str(messages[1].get('content'))[:120]!r}. It should "
                 "hold the error it was given: {\"role\": \"user\", \"content\": error}.", see=TASK2)
        expect_text(what, value, printed, EXPLAINED, TASK2)


def test_asks_for_at_most_max_tokens():
    """every request asks for at most MAX_TOKENS tokens, with max_tokens"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm), base_url=llm.base_url) as module:
        limit = getattr(module, "MAX_TOKENS", None)
        if not isinstance(limit, int):
            fail(f"Keep the starter's line MAX_TOKENS = 1000 (it's {limit!r} in your file).",
                 see=PARAMS)
        what = "send([{'role': 'user', 'content': ...}])"
        _, _, body = call_and_check(module, llm, "send", ([{"role": "user", "content": ERROR}],),
                                    what, TASK2)
        if "max_tokens" not in body:
            if "max_completion_tokens" in body:
                fail(f"{what} sent max_completion_tokens. That's the name on OpenAI's own API, but "
                     "most other OpenAI-compatible providers (Ollama, OpenRouter) read max_tokens. "
                     "Send \"max_tokens\": MAX_TOKENS.", see=PARAMS)
            fail(f"{what} sent no max_tokens, so a reply could run on (and cost) as long as the "
                 "model likes. Add \"max_tokens\": MAX_TOKENS to the body in send(): every request "
                 "goes through it.", see=PARAMS)
        expect(body["max_tokens"] == limit,
               f"{what} sent max_tokens {body['max_tokens']!r}. Send MAX_TOKENS, the constant from the "
               "starter: \"max_tokens\": MAX_TOKENS.", see=PARAMS)
