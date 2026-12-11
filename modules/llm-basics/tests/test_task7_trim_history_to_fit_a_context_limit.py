"""Trim history to fit a context limit"""

from _checks import CHAT, check_trim, ref_count_messages, solution

OPTIONAL = True

NO_SYSTEM = [m for m in CHAT if m["role"] != "system"]


def test_fits_already():
    """a chat that already fits comes back whole"""
    check_trim(solution(), CHAT, 500)


def test_drops_the_oldest():
    """the oldest messages go first, and the system prompt and newest message stay"""
    module = solution()
    for limit in (80, 60, 40):
        check_trim(module, CHAT, limit)


def test_exact_fit():
    """a chat exactly at the limit isn't trimmed"""
    module = solution()
    check_trim(module, CHAT, ref_count_messages(CHAT))
    check_trim(module, CHAT, ref_count_messages([CHAT[0]] + CHAT[3:]))


def test_without_a_system_prompt():
    """a chat with no system prompt drops from the start too"""
    check_trim(solution(), NO_SYSTEM, 50)


def test_too_small():
    """a limit too small for the system prompt and newest message raises ValueError"""
    check_trim(solution(), CHAT, 20)
