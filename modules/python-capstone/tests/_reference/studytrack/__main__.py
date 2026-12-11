"""The study command: log study sessions and see your progress.

    study log <subject> <minutes> [--day YYYY-MM-DD] [--note TEXT]
    study report [--week]
    study streak
"""

import os
import sys
from datetime import date

from pydantic import ValidationError

from .db import add_session, connect, study_days, totals
from .models import Session
from .reports import report_lines, streak, week_start

USAGE = "usage: study log <subject> <minutes> [--day YYYY-MM-DD] [--note TEXT] | study report [--week] | study streak"


def database():
    """Where the sessions are saved: STUDY_DB if it's set, or study.db in this folder."""
    return os.environ.get("STUDY_DB", "study.db")


def split_options(args):
    """["Python", "45", "--day", "2026-03-10"] -> (["Python", "45"], {"day": "2026-03-10"})"""
    words = []
    options = {}
    i = 0
    while i < len(args):
        if args[i] in ("--day", "--note"):
            if i + 1 == len(args):
                raise ValueError(f"{args[i]} needs a value after it")
            options[args[i][2:]] = args[i + 1]
            i = i + 2
        elif args[i].startswith("--"):
            raise ValueError(f"unknown option {args[i]}")
        else:
            words.append(args[i])
            i = i + 1
    return words, options


def log(args, today):
    try:
        words, options = split_options(args)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    if len(words) != 2:
        print(USAGE, file=sys.stderr)
        return 1
    fields = {"subject": words[0], "minutes": words[1],
              "day": options.get("day", today), "note": options.get("note")}
    try:
        session = Session.model_validate(fields)
    except ValidationError as err:
        for problem in err.errors():
            where = ".".join([str(part) for part in problem["loc"]])
            print(f"error: {where}: {problem['msg']}", file=sys.stderr)
        return 1
    if session.day > today:
        print(f"error: day: {session.day.isoformat()} is in the future", file=sys.stderr)
        return 1
    conn = connect(database())
    add_session(conn, session)
    conn.close()
    print(f"Logged {session.minutes} min of {session.subject} on {session.day.isoformat()}.")
    return 0


def report(args, today):
    if args == ["--week"]:
        since = week_start(today)
    elif args == []:
        since = None
    else:
        print(USAGE, file=sys.stderr)
        return 1
    conn = connect(database())
    rows = totals(conn, since)
    conn.close()
    if not rows:
        print("No sessions yet.")
        return 0
    for line in report_lines(rows):
        print(line)
    return 0


def show_streak(args, today):
    if args:
        print(USAGE, file=sys.stderr)
        return 1
    conn = connect(database())
    days = study_days(conn)
    conn.close()
    count = streak(days, today)
    if count == 1:
        print("Streak: 1 day")
    else:
        print(f"Streak: {count} days")
    return 0


def main(argv=None, today=None):
    if argv is None:
        argv = sys.argv[1:]
    if today is None:
        today = date.today()
    if not argv:
        print(USAGE, file=sys.stderr)
        return 1
    command = argv[0]
    args = argv[1:]
    if command == "log":
        return log(args, today)
    if command == "report":
        return report(args, today)
    if command == "streak":
        return show_streak(args, today)
    print(f"error: unknown command {command}", file=sys.stderr)
    print(USAGE, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
