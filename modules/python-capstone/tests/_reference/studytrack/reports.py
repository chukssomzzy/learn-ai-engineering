"""Turning saved sessions into a report and a streak."""

from datetime import timedelta


def week_start(today):
    """The first of the last 7 days, today included: 6 days before today."""
    return today - timedelta(days=6)


def streak(days, today):
    """How many days in a row have a session, ending today (or yesterday, if there's
    nothing today yet)."""
    if today in days:
        day = today
    elif today - timedelta(days=1) in days:
        day = today - timedelta(days=1)
    else:
        return 0
    count = 0
    while day in days:
        count += 1
        day = day - timedelta(days=1)
    return count


def report_lines(rows):
    """The report's lines for rows like [("Python", 120), ("Git", 45)], then a total line."""
    total = sum(row[1] for row in rows)
    names = [row[0] for row in rows] + ["Total"]
    width = max(len(name) for name in names)
    digits = len(str(total))
    lines = []
    for subject, minutes in rows:
        lines.append(f"{subject:<{width}}  {minutes:>{digits}} min")
    lines.append(f"{'Total':<{width}}  {total:>{digits}} min")
    return lines
