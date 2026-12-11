"""Cost of a conversation"""

from _checks import (
    CHAT, check_conversation_cost, check_count_messages, check_turn_tokens, solution,
)

# A chat with no system prompt and two questions in a row, so a hard-coded answer can't pass.
OTHER_CHAT = [
    {"role": "user", "content": "Hi! Can you help me with Git?"},
    {"role": "assistant", "content": "Of course. What would you like to do?"},
    {"role": "user", "content": "Undo my last commit."},
    {"role": "user", "content": "But keep the changes, please."},
    {"role": "assistant", "content": "Run git reset --soft HEAD~1: the commit goes, your changes stay staged."},
]


def test_count_messages():
    """count_messages() adds up the tokens of every message's content"""
    module = solution()
    check_count_messages(module, CHAT)
    check_count_messages(module, OTHER_CHAT)
    check_count_messages(module, [])


def test_turn_tokens():
    """turn_tokens() gives (input, output) for each reply, and the input is the whole history"""
    module = solution()
    check_turn_tokens(module, CHAT)
    check_turn_tokens(module, OTHER_CHAT)


def test_conversation_cost():
    """conversation_cost() adds up the cost of every call in the chat"""
    module = solution()
    check_conversation_cost(module, "example-mini", CHAT)
    check_conversation_cost(module, "example-large", CHAT)
    check_conversation_cost(module, "example-reasoner", OTHER_CHAT)
