"""Reports"""

from _checks import check_report_command, check_report_functions, check_streak_command, check_today_parameter

OPTIONAL = False


def test_report_functions():
    """totals, study_days, week_start, streak and report_lines give the right answers"""
    check_report_functions()


def test_today_can_be_chosen():
    """main(argv, today=...) uses that day instead of the real date"""
    check_today_parameter()


def test_report_command():
    """study report and study report --week print the table, with a total line"""
    check_report_command()


def test_streak_command():
    """study streak counts the days in a row, ending today or yesterday"""
    check_streak_command()
