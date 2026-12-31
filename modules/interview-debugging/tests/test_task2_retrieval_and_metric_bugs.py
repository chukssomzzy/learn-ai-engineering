"""Retrieval and metric bugs"""

from _checks import check_bug

OPTIONAL = False


def test_cosine_bug_is_fixed_and_documented():
    """Fix the cosine-similarity bug, with your own regression test and a BUGS.md entry"""
    check_bug(2)


def test_recall_bug_is_fixed_and_documented():
    """Fix the recall@k bug, with your own regression test and a BUGS.md entry"""
    check_bug(3)
