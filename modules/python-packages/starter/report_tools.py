"""Report-card tools, all in one file. In this module you'll turn them into a package.

Run it from the course folder:   python work/python-packages/report_tools.py
"""


def initials(name):
    """The first letter of each part of a name, each followed by a dot.

    initials("Ada Lovelace") is "A.L.", and initials("grace brewster hopper") is "G.B.H.".
    """
    return "".join(part[0].upper() + "." for part in name.split())


def grade(score):
    """The letter for a score out of 100.

    90 or more is "A", 80 or more "B", 70 or more "C", 60 or more "D", and anything lower "F".
    """
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def report_line(name, score):
    """One line of the report.

    report_line("Ada Lovelace", 91) is "Ada Lovelace (A.L.): 91, grade A".
    """
    return f"{name} ({initials(name)}): {score}, grade {grade(score)}"


if __name__ == "__main__":
    print(report_line("Ada Lovelace", 91))
    print(report_line("Alan Turing", 78))
