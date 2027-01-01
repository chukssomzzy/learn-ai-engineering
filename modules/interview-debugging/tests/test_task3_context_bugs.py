"""Context bugs"""

from _checks import check_bug

OPTIONAL = False


def test_truncation_bug_is_fixed_and_documented():
    """Fix the truncation bug, with your own regression test and a BUGS.md entry"""
    check_bug(4)


def test_citation_bug_is_fixed_and_documented():
    """Fix the citation-shift bug, with your own regression test and a BUGS.md entry"""
    check_bug(5)
