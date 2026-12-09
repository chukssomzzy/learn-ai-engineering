"""Totals, the week and the streak"""

from _checks import check_database_reads, check_report_functions

OPTIONAL = False


def test_totals_and_study_days():
    """totals(conn, since) adds up the minutes per subject, and study_days(conn) lists the days with a session"""
    check_database_reads()


def test_week_streak_and_report_lines():
    """week_start, streak and report_lines give the right answers"""
    check_report_functions()
