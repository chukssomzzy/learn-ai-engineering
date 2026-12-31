"""The failing test"""

from _checks import check_bug

OPTIONAL = False


def test_chunk_overlap_is_fixed_and_documented():
    """Fix the chunk-overlap bug, and your given test passes"""
    check_bug(1)
