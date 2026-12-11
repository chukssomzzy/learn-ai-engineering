"""Test it"""

from _checks import check_catches, check_tests_pass_on_a_correct_studytrack, check_tests_pass_on_your_code

OPTIONAL = False


def test_your_tests_pass_on_your_code():
    """your tests in work/python-capstone/tests pass on your own code"""
    check_tests_pass_on_your_code()


def test_your_tests_pass_on_a_correct_studytrack():
    """they also pass on the checks' own, correct studytrack (they test only what the brief promises)"""
    check_tests_pass_on_a_correct_studytrack()


def test_they_catch_validation_bugs():
    """they catch planted bugs in the Session rules"""
    check_catches("validation")


def test_they_catch_totals_bugs():
    """they catch planted bugs in the report's totals"""
    check_catches("totals")


def test_they_catch_week_bugs():
    """they catch planted bugs in the week's window"""
    check_catches("week")


def test_they_catch_streak_bugs():
    """they catch planted bugs in the streak, including the "nothing today yet" case"""
    check_catches("streak")


def test_they_catch_report_bugs():
    """they catch planted bugs in the report's lines (the Total line, the padding)"""
    check_catches("report")


def test_they_catch_log_bugs():
    """they catch planted bugs in the log command (they call main, with STUDY_DB set to a file of their own, as the db fixture does)"""
    check_catches("log")
