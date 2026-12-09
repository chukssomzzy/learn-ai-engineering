"""The Session model"""

from _checks import check_model

OPTIONAL = False


def test_session_model():
    """Session strips the subject, keeps every field in range, and dates a session today by default"""
    check_model()
