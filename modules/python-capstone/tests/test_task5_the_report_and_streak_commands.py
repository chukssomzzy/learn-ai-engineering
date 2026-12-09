"""The report and streak commands"""

from _checks import check_report_command, check_streak_command

OPTIONAL = False


def test_report_command():
    """study report and study report --week print the table, with a total line"""
    check_report_command()


def test_streak_command():
    """study streak counts the days in a row, ending today or yesterday"""
    check_streak_command()
