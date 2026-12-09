"""Log a session, validated"""

from _checks import check_bad_input, check_db_functions, check_log, check_model

OPTIONAL = False


def test_session_model():
    """Session strips the subject, keeps every field in range, and dates a session today by default"""
    check_model()


def test_database_functions():
    """connect(path) makes the sessions table, and add_session(conn, session) saves a row"""
    check_db_functions()


def test_log_saves_sessions():
    """study log saves sessions where STUDY_DB says (or in study.db)"""
    check_log()


def test_bad_input_is_explained():
    """bad input prints readable reasons, saves nothing, and returns 1"""
    check_bad_input()
