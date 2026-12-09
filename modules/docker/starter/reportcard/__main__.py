"""Print a report: python -m reportcard scores.csv (or, once installed: report scores.csv)"""

import csv
import sys

from .report import report_line


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if not argv:
        print("usage: python -m reportcard <scores.csv>")
        return 1
    try:
        with open(argv[0], newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                print(report_line(row["name"], int(row["score"])))
    except FileNotFoundError:
        print(f"error: can't find {argv[0]}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
