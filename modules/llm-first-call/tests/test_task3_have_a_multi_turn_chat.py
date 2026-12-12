"""Have a multi-turn chat"""

from _checks import (
    CHECK_KEY, ERROR, EXPLAINED, FIXED, FOLLOW_UP, MEMORY, NO_HISTORY, TASK3, attempt,
    call_and_check, env_for, expect_text, fake_llm, get_function, learner, show_none,
)

from course.testing import fail


def fresh_chat(module):
    """new_chat() must give back a new list holding only the system message."""
    new_chat = get_function(module, "new_chat")
    prompt = getattr(module, "SYSTEM_PROMPT", None)
    first, error, printed = attempt("new_chat()", new_chat)
    if error is not None:
        fail(f"new_chat() crashed with {type(error).__name__}: {error}", see=TASK3)
    if first is None:
        show_none("new_chat()", printed, "a list holding the system message", TASK3)
    want = [{"role": "system", "content": prompt}]
    if first != want:
        fail(f"new_chat() gave back {str(first)[:200]}. It should give back a list holding one "
             "message, the system message: [{\"role\": \"system\", \"content\": SYSTEM_PROMPT}].",
             see=TASK3)
    first.append({"role": "user", "content": "hello"})
    second = new_chat()
    if second != want:
        fail("Every call to new_chat() must give back a NEW list. After one conversation added a "
             f"message to its list, new_chat() gave back {str(second)[:200]}: the two "
             "conversations share one list. Build the list inside new_chat(), with return [...], "
             "rather than keeping one list outside it.", see=MEMORY)
    return new_chat()


def turn(module, llm, history, text, want):
    """chat_turn(history, text): check what it sent, and what it gave back. Returns the body."""
    sent_before = [dict(m) for m in history]
    what = f"chat_turn(history, {text!r})"
    value, printed, body = call_and_check(module, llm, "chat_turn", (history, text), what, TASK3)
    messages = body["messages"]
    expected = sent_before + [{"role": "user", "content": text}]
    if messages != expected:
        roles = [m.get("role") if isinstance(m, dict) else m for m in messages]
        if len(messages) == 2 and len(expected) > 2:
            fail(f"{what} sent only {roles}: the system message and the new question. The model "
                 "remembers nothing between requests, so send the WHOLE history every time: "
                 "add the new message to history, then send(history).", see=MEMORY)
        if len(messages) < len(expected) and "assistant" not in roles and len(expected) > 2:
            fail(f"{what} sent the roles {roles}, with no assistant message. After each reply, add "
                 "it to history as {\"role\": \"assistant\", \"content\": reply}, so the next "
                 "request shows the model what it said.", see=MEMORY)
        if roles and roles[-1] != "user":
            fail(f"{what} sent the roles {roles}. The new message should be last, as "
                 "{\"role\": \"user\", \"content\": text}: append it BEFORE you send.", see=MEMORY)
        fail(f"{what} sent these messages:\n  {messages}\nbut the history was\n  {sent_before}\n"
             "so it should have sent the history with {\"role\": \"user\", \"content\": text} added "
             "at the end.", see=MEMORY)
    if history == sent_before:
        fail(f"After {what}, history still holds only {len(history)} message(s), as before. Add to "
             "the list you were given, with history.append(...), rather than making a new list: "
             "the caller keeps using theirs, and the next turn sends it.", see=MEMORY)
    expect_text(what, value, printed, want, TASK3)
    return value


def test_new_chat_starts_with_the_system_prompt():
    """new_chat() gives back a new list holding only the system message"""
    with fake_llm() as llm, learner(env_for(llm), base_url=llm.base_url) as module:
        fresh_chat(module)


def test_the_whole_history_is_sent():
    """each turn sends the whole conversation, so a follow-up question makes sense"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm), base_url=llm.base_url) as module:
        history = fresh_chat(module)
        turn(module, llm, history, ERROR, EXPLAINED)
        turn(module, llm, history, FOLLOW_UP, FIXED)


def test_history_holds_both_sides():
    """after each turn, history holds the question and the reply, in order"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm), base_url=llm.base_url) as module:
        history = fresh_chat(module)
        prompt = history[0]["content"]
        turn(module, llm, history, ERROR, EXPLAINED)
        want = [{"role": "system", "content": prompt}, {"role": "user", "content": ERROR},
                {"role": "assistant", "content": EXPLAINED}]
        if history != want:
            roles = [m.get("role") if isinstance(m, dict) else type(m).__name__ for m in history]
            if len(history) == 1:
                fail("After chat_turn(history, ...), history still holds only the system message. "
                     "Add to the list you were given, with history.append(...), rather than "
                     "making a new list: the caller keeps using theirs.", see=MEMORY)
            if roles[:2] == ["system", "user"] and len(history) == 2:
                fail("After chat_turn(history, ...), history has the question but not the reply. "
                     "Append the reply too: history.append({\"role\": \"assistant\", \"content\": "
                     "reply}).", see=MEMORY)
            if len(history) == 3 and roles[2] != "assistant":
                fail(f"After chat_turn(history, ...), the reply is in history with the role "
                     f"{roles[2]!r}. The model's own messages have the role \"assistant\".",
                     see=MEMORY)
            if len(history) == 3 and history[2].get("content") != EXPLAINED:
                fail("After chat_turn(history, ...), the assistant message in history holds "
                     f"{str(history[2].get('content'))[:120]!r}. Store the reply's text: "
                     "{\"role\": \"assistant\", \"content\": reply}.", see=MEMORY)
            fail(f"After one chat_turn, history should be\n  {want}\nbut it's\n  {history}",
                 see=MEMORY)


def test_a_new_chat_forgets():
    """a new chat starts from nothing: a follow-up alone makes no sense to the model"""
    with fake_llm(api_key=CHECK_KEY) as llm, learner(env_for(llm), base_url=llm.base_url) as module:
        first = fresh_chat(module)
        turn(module, llm, first, ERROR, EXPLAINED)
        turn(module, llm, fresh_chat(module), FOLLOW_UP, NO_HISTORY)
