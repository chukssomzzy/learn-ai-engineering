"""Production bugs"""

from _checks import check_bug

OPTIONAL = False


def test_retry_bug_is_fixed_and_documented():
    """Fix the retry-on-400 bug, with your own regression test and a BUGS.md entry"""
    check_bug(8)


def test_cache_key_bug_is_fixed_and_documented():
    """Fix the cache-key bug, with your own regression test and a BUGS.md entry"""
    check_bug(9)
