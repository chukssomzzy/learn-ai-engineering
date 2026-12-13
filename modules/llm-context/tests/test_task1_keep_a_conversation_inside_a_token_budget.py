"""Keep a conversation inside a token budget"""

import copy

from _checks import (
    APP_ANSWER, CONVERSATION, COUNTING, CRASH_ANSWER, ENV, HELLO_ANSWER, TRIMMING, call_pure,
    check_trim_result, expect_answers, expect_chat_requests_well_formed, expect_history_matches,
    run_chat, solution, tokens,
)

from course.testing import expect_env_not_tracked, expect_no_keys_committed, fail


def test_count():
    """count() adds up the tokens of every message's content"""
    module = solution()
    for messages in (CONVERSATION, CONVERSATION[:1], []):
        got = call_pure(module, "count", messages, shown=f"<{len(messages)} messages>")
        want = tokens(messages)
        if got == want:
            continue
        chars = sum(len(m["content"]) for m in messages)
        if got == chars:
            fail(f"count() of these {len(messages)} messages gave {got}: that's characters, not "
                 f"tokens. Count each content with count_tokens(...), and add them up ({want}).",
                 see=COUNTING)
        if got == len(messages):
            fail(f"count() of these {len(messages)} messages gave {got}, the number of messages. "
                 f"Add up the TOKENS of each message's content: {want}.", see=COUNTING)
        fail(f"count() of these {len(messages)} messages gave {got!r}, but their contents are "
             f"{want} tokens: sum(count_tokens(message[\"content\"]) for message in messages). "
             "Count only the contents, not the roles.", see=COUNTING)


def test_trim_keeps_a_conversation_that_fits():
    """trim() keeps a conversation that fits as it is, and drops nothing"""
    module = solution()
    for budget in (79, 500):
        got = call_pure(module, "trim", copy.deepcopy(CONVERSATION), budget,
                        shown=f"messages, {budget}")
        kept, dropped = check_trim_result(module, CONVERSATION, budget, got)
        if kept != CONVERSATION or dropped:
            fail(f"trim(messages, {budget}) changed a conversation of {tokens(CONVERSATION)} tokens, "
                 f"which fits in {budget}. Keep it as it is, and drop nothing.", see=TRIMMING)


def test_trim_drops_the_oldest_turns():
    """trim() drops whole turns, oldest first, until the rest fits, and keeps the system prompt"""
    module = solution()
    for budget, keep in ((70, 6), (60, 6), (40, 4), (10, 2)):
        got = call_pure(module, "trim", copy.deepcopy(CONVERSATION), budget,
                        shown=f"messages, {budget}")
        kept, _ = check_trim_result(module, CONVERSATION, budget, got)
        if len(kept) != keep:
            fail(f"trim(messages, {budget}) kept {len(kept)} messages, but it should keep {keep}.",
                 see=TRIMMING)


def test_trim_leaves_its_input_alone():
    """trim() doesn't change the list it was given"""
    module = solution()
    messages = copy.deepcopy(CONVERSATION)
    call_pure(module, "trim", messages, 40, shown="messages, 40")
    if messages != CONVERSATION:
        fail(f"After trim(messages, 40), messages itself had changed: it has {len(messages)} "
             f"messages instead of {len(CONVERSATION)}. Work on slices, which are copies: "
             "system, rest = messages[:1], messages[1:].", see=TRIMMING)


def test_send_keeps_the_chat_inside_the_budget():
    """send() sends the conversation so far, trimmed to the budget, and keeps the answers"""
    module = solution()
    texts = list(module.DEMO_FIRST)
    run = run_chat(module, texts, 200)
    expect_answers(module, run, [HELLO_ANSWER, APP_ANSWER, CRASH_ANSWER, None], TRIMMING)
    expect_chat_requests_well_formed(run, 200, texts)
    expect_history_matches(run)


def test_env_stays_out_of_git():
    """your .env file (and any real key) stays out of Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=["work/llm-context"])
