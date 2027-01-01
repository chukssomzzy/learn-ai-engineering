"""Agent bugs"""

from _checks import check_bug

OPTIONAL = False


def test_repeat_bug_is_fixed_and_documented():
    """Fix the tool-error-and-repeat bug, with your own regression test and a BUGS.md entry"""
    check_bug(6)


def test_parallel_tool_call_bug_is_fixed_and_documented():
    """Fix the parallel-tool-call bug, with your own regression test and a BUGS.md entry"""
    check_bug(7)
