"""Save and log"""

from _checks import check_bad_input, check_db_functions, check_future_day, check_log, check_today_parameter

OPTIONAL = False


def test_database_functions():
    """connect(path) makes the sessions table, and add_session(conn, session) saves a row"""
    check_db_functions()


def test_log_saves_sessions():
    """study log saves sessions where STUDY_DB says (or in study.db)"""
    check_log()


def test_today_can_be_chosen():
    """main(argv, today=...) uses that day instead of the real date"""
    check_today_parameter()


def test_bad_input_is_explained():
    """bad input prints readable reasons, saves nothing, and returns 1"""
    check_bad_input()


def test_a_day_in_the_future_is_refused():
    """a --day after today is refused with an error line, and nothing is saved (today itself is fine)"""
    check_future_day()
